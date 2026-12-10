import argparse
import csv
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

PROMETHEUS_URL = "http://host.docker.internal:9090"
API_URL = "http://host.docker.internal:8080"
DATASET_DIR = Path("experiments/datasets")
RESULTS_DIR = Path("experiments/results")
SAMPLE_INTERVAL_SECONDS = 5
QUERY_TIMEOUT_SECONDS = 3
RUN_ID_PATTERN = re.compile(r"^\d{8}T\d{6}Z$")

WORKLOADS = {
    "ramp-up": {
        "duration_seconds": 300,
        "active_duration_seconds": 240,
        "start_rate_rps": 2,
        "stages": [
            {"duration_seconds": 60, "target_rps": 5},
            {"duration_seconds": 60, "target_rps": 10},
            {"duration_seconds": 60, "target_rps": 15},
            {"duration_seconds": 60, "target_rps": 20},
        ],
        "script": "load-tests/k6/m5-ramp-up.js",
    },
    "spike": {
        "duration_seconds": 370,
        "active_duration_seconds": 310,
        "start_rate_rps": 5,
        "stages": [
            {"duration_seconds": 120, "target_rps": 5},
            {"duration_seconds": 5, "target_rps": 25},
            {"duration_seconds": 60, "target_rps": 25},
            {"duration_seconds": 5, "target_rps": 5},
            {"duration_seconds": 120, "target_rps": 5},
        ],
        "script": "load-tests/k6/m5-spike.js",
    },
    "repeated-burst": {
        "duration_seconds": 380,
        "active_duration_seconds": 320,
        "start_rate_rps": 3,
        "stages": [
            stage
            for _ in range(4)
            for stage in (
                {"duration_seconds": 30, "target_rps": 3},
                {"duration_seconds": 5, "target_rps": 20},
                {"duration_seconds": 10, "target_rps": 20},
                {"duration_seconds": 5, "target_rps": 3},
                {"duration_seconds": 30, "target_rps": 3},
            )
        ],
        "script": "load-tests/k6/m5-repeated-burst.js",
    },
    "variable": {
        "duration_seconds": 420,
        "active_duration_seconds": 360,
        "start_rate_rps": 3,
        "stages": [
            {"duration_seconds": 45, "target_rps": target}
            for target in (3, 8, 14, 6, 18, 8, 12, 3)
        ],
        "script": "load-tests/k6/m5-variable.js",
    },
}

CSV_COLUMNS = [
    "timestamp_utc",
    "experiment",
    "run_id",
    "request_rate_rps",
    "api_request_rate_rps",
    "api_http_failures_rps",
    "api_p95_latency_ms",
    "request_p95_latency_ms",
    "total_requests",
    "jvm_memory_mb",
    "process_cpu_usage",
    "system_cpu_usage",
]

QUERIES = {
    "request_rate_rps": """
        sum(rate(http_server_requests_seconds_count{job="order-service"}[1m]))
    """,
    "api_request_rate_rps": """
        sum(rate(http_server_requests_seconds_count{
            job="order-service", uri="/api/test"
        }[1m]))
    """,
    "api_http_failures_rps": """
        (
            sum(rate(http_server_requests_seconds_count{
                job="order-service", uri="/api/test", status=~"[1-5][0-9][0-9]", status!~"2.."
            }[1m]))
            or (
                0 * sum(rate(http_server_requests_seconds_count{
                    job="order-service", uri="/api/test", status=~"[1-5][0-9][0-9]"
                }[1m]))
                unless sum(http_server_requests_seconds_count{
                    job="order-service", uri="/api/test", status=~"[1-5][0-9][0-9]",
                    status!~"2.."
                })
            )
        )
        unless sum(http_server_requests_seconds_count{
            job="order-service", uri="/api/test", status!~"[1-5][0-9][0-9]"
        })
    """,
    "api_p95_latency_ms": """
        1000 * histogram_quantile(
            0.95,
            sum by (le) (
                rate(http_server_requests_seconds_bucket{
                    job="order-service", uri="/api/test"
                }[1m])
            )
        )
    """,
    "request_p95_latency_ms": """
        1000 * histogram_quantile(
            0.95,
            sum by (le) (
                rate(http_server_requests_seconds_bucket{
                    job="order-service"
                }[1m])
            )
        )
    """,
    "total_requests": """
        sum(http_server_requests_seconds_count{job="order-service"})
    """,
    "jvm_memory_mb": """
        sum(jvm_memory_used_bytes{job="order-service"}) / 1024 / 1024
    """,
    "process_cpu_usage": """
        max(process_cpu_usage{job="order-service"})
    """,
    "system_cpu_usage": """
        max(system_cpu_usage{job="order-service"})
    """,
}

API_TOTAL_REQUESTS_QUERY = """
    sum(http_server_requests_seconds_count{
        job="order-service", uri="/api/test"
    })
"""

COUNTER_LABELS_QUERY = """
    count by (uri, status) (
        http_server_requests_seconds_count{
            job="order-service", uri="/api/test"
        }
    )
"""

API_HISTOGRAM_LABELS_QUERY = """
    count by (uri, le) (
        http_server_requests_seconds_bucket{
            job="order-service", uri="/api/test"
        }
    )
"""

SCRAPE_HEALTH_QUERY = """
    min(up{job="order-service"} and (time() - timestamp(up{job="order-service"}) <= 15))
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def output_paths(workload, run_id):
    stem = f"{workload}-{run_id}"
    return {
        "dataset": DATASET_DIR / f"{stem}-traffic.csv",
        "k6_summary": RESULTS_DIR / f"{stem}-k6-summary.json",
        "k6_execution": RESULTS_DIR / f"{stem}-k6-execution.json",
        "validation_report": RESULTS_DIR / f"{stem}-validation.json",
        "metadata": RESULTS_DIR / f"{stem}-metadata.json",
        "experiment_summary": RESULTS_DIR / f"{stem}-summary.md",
    }


def query_vector(query, timestamp=None):
    parameters = {"query": " ".join(query.split())}
    if timestamp is not None:
        parameters["time"] = timestamp
    params = urllib.parse.urlencode(parameters)
    request = urllib.request.Request(
        f"{PROMETHEUS_URL}/api/v1/query?{params}",
        headers={"Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=QUERY_TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if payload.get("status") != "success":
        raise RuntimeError(f"Prometheus query failed: {payload}")
    if payload.get("warnings"):
        raise RuntimeError(f"Prometheus query warnings: {payload['warnings']}")
    result = payload.get("data", {}).get("result")
    if not isinstance(result, list):
        raise RuntimeError("Prometheus response does not contain a result vector")
    return result


def query_value(query, timestamp=None):
    result = query_vector(query, timestamp)
    if not result:
        return None
    value = float(result[0]["value"][1])
    if not math.isfinite(value):
        raise ValueError(f"Prometheus returned a non-finite value: {value}")
    return value


def verify_http_endpoints():
    endpoints = {
        "api": f"{API_URL}/api/test",
        "prometheus_readiness": f"{PROMETHEUS_URL}/-/ready",
        "actuator": f"{API_URL}/actuator/prometheus",
    }
    for name, url in endpoints.items():
        with urllib.request.urlopen(url, timeout=QUERY_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise RuntimeError(f"{url} returned HTTP {response.status}")
            if name == "actuator":
                body = response.read().decode("utf-8")
                for metric in (
                    "http_server_requests_seconds_count",
                    "http_server_requests_seconds_bucket",
                ):
                    if not any(line.startswith(metric + "{") for line in body.splitlines()):
                        raise RuntimeError(f"Actuator is missing samples for {metric}")
    return endpoints


def verify_prometheus_metrics():
    if query_value(SCRAPE_HEALTH_QUERY) != 1:
        raise RuntimeError("Prometheus does not have a recent successful order-service scrape")
    counter_series = query_vector(COUNTER_LABELS_QUERY)
    if not counter_series:
        raise RuntimeError(
            "No http_server_requests_seconds_count series for "
            'job="order-service", uri="/api/test"'
        )
    if any(item.get("metric", {}).get("uri") != "/api/test" for item in counter_series):
        raise RuntimeError("Prometheus returned a counter series with an unexpected URI")
    if any(
        not re.fullmatch(r"[1-5][0-9]{2}", item.get("metric", {}).get("status", ""))
        for item in counter_series
    ):
        raise RuntimeError(
            "The API request counter lacks a valid HTTP status code label; "
            "cannot calculate HTTP failures safely"
        )
    statuses = sorted({item["metric"]["status"] for item in counter_series})

    histogram_series = query_vector(API_HISTOGRAM_LABELS_QUERY)
    if not histogram_series:
        raise RuntimeError(
            "No http_server_requests_seconds_bucket series for "
            'job="order-service", uri="/api/test"'
        )
    if any(item.get("metric", {}).get("uri") != "/api/test" for item in histogram_series):
        raise RuntimeError(
            "Prometheus returned a histogram series with an unexpected URI"
        )
    if any("le" not in item.get("metric", {}) for item in histogram_series):
        raise RuntimeError("The API histogram does not expose the expected le label")

    return {
        "counter_metric": "http_server_requests_seconds_count",
        "counter_labels_verified": ["job", "uri", "status"],
        "api_uri": "/api/test",
        "observed_status_values": statuses,
        "histogram_metric": "http_server_requests_seconds_bucket",
        "histogram_labels_verified": ["job", "uri", "le"],
    }


def save_metadata(path, metadata):
    temporary = path.with_suffix(".json.tmp")
    with temporary.open("x", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2, allow_nan=False)
        file.write("\n")
    temporary.replace(path)


def sample_metric(query, timestamp):
    try:
        value = query_value(query, timestamp)
        return value, "Prometheus returned no series" if value is None else None
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as error:
        return None, str(error)


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Collect run-ID-qualified Milestone 5 Prometheus metrics."
    )
    parser.add_argument("--workload", choices=sorted(WORKLOADS), required=True)
    parser.add_argument("--run-id", required=True)
    return parser.parse_args()


def main():
    args = parse_arguments()
    if not RUN_ID_PATTERN.fullmatch(args.run_id):
        raise ValueError("run-id must use UTC format YYYYMMDDTHHMMSSZ")

    workload = WORKLOADS[args.workload]
    paths = output_paths(args.workload, args.run_id)
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    collisions = [str(path) for path in paths.values() if path.exists()]
    if collisions:
        raise FileExistsError(
            "Refusing to start because output path(s) already exist: "
            + ", ".join(collisions)
        )

    print("Verifying Prometheus metric names and labels before creating outputs.")
    verified_endpoints = verify_http_endpoints()
    verified_labels = verify_prometheus_metrics()
    api_total_baseline = query_value(API_TOTAL_REQUESTS_QUERY)
    if api_total_baseline is None:
        raise RuntimeError("Prometheus has no API request counter baseline")

    command = " ".join(sys.argv)
    started_utc = utc_now()
    metadata = {
        "schema_version": 1,
        "experiment": args.workload,
        "run_id": args.run_id,
        "status": "collecting",
        "collector_command": command,
        "container_runtime": "Docker python:3.12-slim",
        "powershell_collector_command_template": (
            "docker run --rm -v <repo>:/workspace -w /workspace "
            "python:3.12-slim python "
            "experiments/scripts/collect-metrics-m5.py --workload <workload> "
            "--run-id <run-id>"
        ),
        "k6_script": workload["script"],
        "target_url": "http://host.docker.internal:8080/api/test",
        "prometheus_url": PROMETHEUS_URL,
        "sampling_interval_seconds": SAMPLE_INTERVAL_SECONDS,
        "configured_arrival_rate": {
            "executor": "ramping-arrival-rate",
            "time_unit": "1s",
            "pre_allocated_vus": 10,
            "max_vus": 40,
            "start_rate_rps": workload["start_rate_rps"],
            "active_duration_seconds": workload["active_duration_seconds"],
            "stages": workload["stages"],
            "configured_rates_are_targets_not_measured_throughput": True,
        },
        "collection_duration_seconds": workload["duration_seconds"],
        "collection_buffer_seconds": 60,
        "prometheus_metric_verification": verified_labels,
        "http_preflight": verified_endpoints,
        "promql": {
            **{name: " ".join(query.split()) for name, query in QUERIES.items()},
            "api_total_requests_baseline": " ".join(API_TOTAL_REQUESTS_QUERY.split()),
            "preflight_counter_labels": " ".join(COUNTER_LABELS_QUERY.split()),
            "preflight_histogram_labels": " ".join(API_HISTOGRAM_LABELS_QUERY.split()),
            "preflight_scrape_health": " ".join(SCRAPE_HEALTH_QUERY.split()),
        },
        "output_paths": {name: str(path) for name, path in paths.items()},
        "collector_started_utc": started_utc,
        "collector_finished_utc": None,
        "k6_started_utc": None,
        "k6_finished_utc": None,
        "api_counter_increase_first_observed_utc": None,
        "k6_start_observation_uncertainty_seconds": SAMPLE_INTERVAL_SECONDS,
        "activity_detection_note": (
            "The first increase in the API request counter is observed at a sample "
            "boundary and may include unrelated /api/test requests; k6 first/last "
            "iteration times are derived from custom k6 metrics during validation."
        ),
        "api_total_requests_before_collection": api_total_baseline,
        "query_warnings": [],
        "interruptions": [],
        "skipped_sample_slots": 0,
    }

    with paths["metadata"].open("x", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, indent=2, allow_nan=False)
        metadata_file.write("\n")
        metadata_file.flush()

    start = time.monotonic()
    next_sample = start
    sample_count = 0
    previous_api_total = api_total_baseline
    interrupted = False
    collection_completed = False

    try:
        with (
            paths["dataset"].open("x", newline="", encoding="utf-8") as output_file,
            ThreadPoolExecutor(max_workers=len(QUERIES) + 1) as executor,
        ):
            writer = csv.DictWriter(output_file, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            output_file.flush()
            print(f"Experiment: {args.workload}; run ID: {args.run_id}")
            print(f"Collection started UTC: {started_utc}")
            print(f"Collection duration: {workload['duration_seconds']} seconds")
            print(f"Sampling interval: {SAMPLE_INTERVAL_SECONDS} seconds")
            print(f"Dataset: {paths['dataset']}")
            print("Start the matching k6 command in Terminal B now.", flush=True)

            while time.monotonic() - start < workload["duration_seconds"]:
                row = {
                    "timestamp_utc": utc_now(),
                    "experiment": args.workload,
                    "run_id": args.run_id,
                }
                queries = {**QUERIES, "api_activity_counter": API_TOTAL_REQUESTS_QUERY}
                pending = {
                    name: executor.submit(sample_metric, query, row["timestamp_utc"])
                    for name, query in queries.items()
                }
                for name, future in pending.items():
                    value, error = future.result()
                    if error is not None:
                        metadata["query_warnings"].append(
                            {
                                "timestamp_utc": row["timestamp_utc"],
                                "metric": name,
                                "error": str(error),
                            }
                        )
                        print(f"Warning: {name}: {error}", file=sys.stderr)
                    if name != "api_activity_counter":
                        row[name] = value
                    elif value is not None:
                        if (
                            metadata["api_counter_increase_first_observed_utc"] is None
                            and value > previous_api_total
                        ):
                            metadata["api_counter_increase_first_observed_utc"] = row[
                                "timestamp_utc"
                            ]
                        previous_api_total = value

                writer.writerow(row)
                output_file.flush()
                sample_count += 1
                print(row)

                next_sample += SAMPLE_INTERVAL_SECONDS
                now = time.monotonic()
                while next_sample < min(now, start + workload["duration_seconds"]):
                    metadata["skipped_sample_slots"] += 1
                    next_sample += SAMPLE_INTERVAL_SECONDS
                time.sleep(max(0, next_sample - now))
        collection_completed = True
    except KeyboardInterrupt:
        interrupted = True
        metadata["interruptions"].append(
            {"timestamp_utc": utc_now(), "reason": "KeyboardInterrupt"}
        )
        raise
    except Exception as error:
        metadata["collection_error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        metadata["collector_finished_utc"] = utc_now()
        metadata["sample_count"] = sample_count
        metadata["interrupted"] = interrupted
        metadata["status"] = (
            "interrupted"
            if interrupted
            else "collection_finished"
            if collection_completed
            else "failed"
        )
        save_metadata(paths["metadata"], metadata)
        print(
            f"Collection {'interrupted' if interrupted else 'finished'}; "
            f"{sample_count} samples saved to {paths['dataset']}"
        )


if __name__ == "__main__":
    main()
