import argparse
import csv
import importlib.util
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

COLLECTOR_PATH = Path(__file__).with_name("collect-metrics-m5.py")
COLLECTOR_SPEC = importlib.util.spec_from_file_location(
    "collect_metrics_m5", COLLECTOR_PATH
)
if COLLECTOR_SPEC is None or COLLECTOR_SPEC.loader is None:
    raise ImportError(f"Cannot load M5 collector configuration from {COLLECTOR_PATH}")
COLLECTOR = importlib.util.module_from_spec(COLLECTOR_SPEC)
COLLECTOR_SPEC.loader.exec_module(COLLECTOR)
CSV_COLUMNS = COLLECTOR.CSV_COLUMNS
WORKLOADS = COLLECTOR.WORKLOADS
RUN_ID_PATTERN = COLLECTOR.RUN_ID_PATTERN
output_paths = COLLECTOR.output_paths

NUMERIC_COLUMNS = CSV_COLUMNS[3:]
NONNEGATIVE_COLUMNS = [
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
REQUIRED_MEASUREMENTS = [
    "request_rate_rps",
    "api_request_rate_rps",
    "api_http_failures_rps",
    "api_p95_latency_ms",
    "request_p95_latency_ms",
    "total_requests",
]


def parse_timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp is not text")
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.utcoffset() is None or timestamp.utcoffset().total_seconds() != 0:
        raise ValueError("timestamp is not UTC-aware")
    return timestamp


def summarize(values):
    if not values:
        return None
    return {
        "count": len(values),
        "min": min(values),
        "median": statistics.median(values),
        "max": max(values),
        "mean": statistics.fmean(values),
    }


def metric_summary(metrics, name):
    value = metrics.get(name, {})
    if not isinstance(value, dict):
        raise ValueError(f"Invalid k6 metric object for {name}")
    return value


def read_k6_execution(path, workload, run_id):
    with path.open(encoding="utf-8") as file:
        execution = json.load(file)
    if not isinstance(execution, dict) or (
        execution.get("workload"), execution.get("run_id")
    ) != (workload, run_id):
        raise ValueError("k6 execution record does not identify this run")
    arguments = execution.get("arguments")
    if not isinstance(arguments, list) or any(not isinstance(arg, str) for arg in arguments):
        raise ValueError("k6 execution record has no valid argument vector")
    return execution


def extract_k6_summary(summary_path, execution):
    try:
        return parse_k6_summary(summary_path, execution)
    except (OSError, ValueError, TypeError, OverflowError) as error:
        return {"available": False, "error": f"Unusable k6 summary: {error}"}


def parse_k6_summary(summary_path, execution):
    if not summary_path.is_file():
        return {
            "available": False,
            "error": f"Missing k6 summary: {summary_path}",
        }

    try:
        with summary_path.open(encoding="utf-8") as file:
            summary = json.load(file)
    except json.JSONDecodeError as error:
        return {
            "available": False,
            "error": f"Invalid k6 summary JSON: {error}",
        }
    if not isinstance(summary, dict) or not isinstance(summary.get("metrics"), dict):
        return {
            "available": False,
            "error": "K6 summary must be an object containing a metrics object.",
        }
    metrics = summary.get("metrics", {})
    requests = metric_summary(metrics, "http_reqs")
    iterations = metric_summary(metrics, "iterations")
    failed = metric_summary(metrics, "http_req_failed")
    checks = metric_summary(metrics, "checks")
    duration = metric_summary(metrics, "http_req_duration")
    dropped = metric_summary(metrics, "dropped_iterations")
    start_metric = metric_summary(metrics, "experiment_first_iteration_epoch_ms")
    end_metric = metric_summary(metrics, "experiment_last_iteration_epoch_ms")

    start_epoch_ms = start_metric.get("min") if start_metric else None
    end_epoch_ms = end_metric.get("max") if end_metric else None

    def count(metric, key):
        value = metric.get(key)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError(f"Invalid k6 count {key}: {value!r}")
        return value

    def measurement(metric, key, maximum=math.inf):
        value = metric.get(key)
        if value is not None and (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= maximum
        ):
            raise ValueError(f"Invalid k6 measurement {key}: {value!r}")
        return value

    def epoch_to_iso(value):
        if value is None:
            return None
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid k6 epoch timestamp: {value!r}")
        return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat()

    completed_requests = count(requests, "count")
    completed_iterations = count(iterations, "count")
    failed_requests = count(failed, "passes")
    failure_rate = measurement(failed, "value", maximum=1)
    check_passes = count(checks, "passes")
    check_failures = count(checks, "fails")
    latency = {key: measurement(duration, key) for key in ("avg", "med", "p(90)", "p(95)", "max")}
    dropped_count = count(dropped, "count")
    dropped_source = "exported counter" if dropped_count is not None else "unavailable"
    # The pinned legacy exporter omits counters that received no samples.
    if (
        "dropped_iterations" not in metrics
        and execution.get("image") == "grafana/k6:0.57.0"
        and execution.get("exit_code") == 0
        and execution.get("summary_published") is True
        and completed_requests
        and completed_iterations
        and all(value is not None for value in (
            failure_rate, failed_requests, check_passes, check_failures,
            latency["p(95)"], start_epoch_ms, end_epoch_ms,
        ))
    ):
        dropped_count = 0
        dropped_source = "omitted counter in successful pinned legacy export"

    return {
        "available": True,
        "summary_file": str(summary_path),
        "completed_http_requests": completed_requests,
        "completed_iterations": completed_iterations,
        "dropped_iterations": dropped_count,
        "dropped_iterations_source": dropped_source,
        "http_request_failure_rate": failure_rate,
        "http_request_failure_count": failed_requests,
        "checks_passed": check_passes,
        "checks_failed": check_failures,
        "http_request_duration_ms": latency,
        "k6_started_utc": epoch_to_iso(start_epoch_ms),
        "k6_finished_utc": epoch_to_iso(end_epoch_ms),
        "start_timestamp_source": (
            "first k6 iteration custom Trend"
            if start_epoch_ms is not None
            else None
        ),
        "finish_timestamp_source": (
            "last k6 iteration custom Trend"
            if end_epoch_ms is not None
            else None
        ),
    }


def load_dataset(dataset_path):
    with dataset_path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        return reader.fieldnames or [], list(reader)


def validate_rows(header, rows, workload, run_id):
    timestamp_errors = []
    timestamps = []
    for row_number, row in enumerate(rows, start=2):
        try:
            timestamps.append(parse_timestamp(row.get("timestamp_utc", "")))
        except (ValueError, TypeError) as error:
            timestamps.append(None)
            timestamp_errors.append({"row": row_number, "error": str(error)})

    intervals = []
    interval_outliers = []
    long_gaps = []
    estimated_missing_slots = 0
    for index, (previous, current) in enumerate(zip(timestamps, timestamps[1:])):
        if previous is None or current is None:
            continue
        seconds = (current - previous).total_seconds()
        intervals.append(seconds)
        if seconds >= 8:
            estimated_missing_slots += max(0, round(seconds / COLLECTOR.SAMPLE_INTERVAL_SECONDS) - 1)
        if seconds < 4 or seconds > 6:
            interval_outliers.append({"after_row": index + 2, "seconds": seconds})
        if seconds > 10:
            long_gaps.append({"after_row": index + 2, "seconds": seconds})

    duplicates = []
    non_increasing = []
    for index, (previous, current) in enumerate(zip(timestamps, timestamps[1:])):
        if previous is None or current is None:
            continue
        if current == previous:
            duplicates.append(index + 3)
        if current <= previous:
            non_increasing.append(index + 3)

    missing_values = {column: 0 for column in NUMERIC_COLUMNS}
    invalid_numeric = {column: [] for column in NUMERIC_COLUMNS}
    negative_values = {column: [] for column in NONNEGATIVE_COLUMNS}
    values_by_column = {column: [] for column in NUMERIC_COLUMNS}
    counter_decreases = []
    api_rate_exceeds_service_rate = []
    malformed_rows = []
    previous_total = None
    for row_number, row in enumerate(rows, start=2):
        if None in row or any(value is None for value in row.values()):
            malformed_rows.append(row_number)
        measured = {}
        for column in NUMERIC_COLUMNS:
            raw_value = row.get(column)
            if raw_value is None or not raw_value.strip():
                missing_values[column] += 1
                continue
            try:
                value = float(raw_value)
                if not math.isfinite(value):
                    raise ValueError("value is not finite")
            except ValueError as error:
                invalid_numeric[column].append(
                    {"row": row_number, "value": raw_value, "error": str(error)}
                )
                continue

            values_by_column[column].append(value)
            measured[column] = value
            if column in NONNEGATIVE_COLUMNS and value < 0:
                negative_values[column].append({"row": row_number, "value": value})
            if column == "total_requests":
                if previous_total is not None and value < previous_total:
                    counter_decreases.append(
                        {
                            "row": row_number,
                            "previous": previous_total,
                            "current": value,
                        }
                    )
                previous_total = value
        api_rate = measured.get("api_request_rate_rps")
        service_rate = measured.get("request_rate_rps")
        if api_rate is not None and service_rate is not None and (
            api_rate > service_rate
            and not math.isclose(api_rate, service_rate, rel_tol=1e-6, abs_tol=1e-6)
        ):
            api_rate_exceeds_service_rate.append(row_number)

    label_mismatches = [
        row_number
        for row_number, row in enumerate(rows, start=2)
        if row.get("experiment") != workload or row.get("run_id") != run_id
    ]
    valid_timestamps = [value for value in timestamps if value is not None]
    elapsed = (
        (valid_timestamps[-1] - valid_timestamps[0]).total_seconds()
        if len(valid_timestamps) >= 2
        else None
    )
    summaries = {
        column: summarize(values) for column, values in values_by_column.items()
    }

    return {
        "header_matches": header == CSV_COLUMNS,
        "sample_count": len(rows),
        "expected_sample_count": (
            WORKLOADS[workload]["duration_seconds"] // COLLECTOR.SAMPLE_INTERVAL_SECONDS
        ),
        "estimated_missing_interior_slots": estimated_missing_slots,
        "first_sample_utc": valid_timestamps[0].isoformat() if valid_timestamps else None,
        "last_sample_utc": valid_timestamps[-1].isoformat() if valid_timestamps else None,
        "timestamps_utc_and_parseable": (
            len(valid_timestamps) == len(rows) and not timestamp_errors
        ),
        "timestamp_errors": timestamp_errors,
        "timestamps_strictly_increasing": not non_increasing,
        "non_increasing_rows": non_increasing,
        "duplicate_timestamp_rows": duplicates,
        "observed_span_seconds": elapsed,
        "sample_interval_seconds": {
            "count": len(intervals),
            "median": statistics.median(intervals) if intervals else None,
            "min": min(intervals) if intervals else None,
            "max": max(intervals) if intervals else None,
            "outliers_outside_4_to_6_seconds": interval_outliers,
            "gaps_over_10_seconds": long_gaps,
        },
        "labels_match_requested_run": not label_mismatches,
        "label_mismatch_rows": label_mismatches,
        "malformed_rows": malformed_rows,
        "api_rate_exceeds_service_rate_rows": api_rate_exceeds_service_rate,
        "missing_values_by_column": missing_values,
        "invalid_numeric_values": invalid_numeric,
        "negative_measurements": negative_values,
        "total_request_counter_decreases": counter_decreases,
        "measurement_summaries": summaries,
        "required_measurements_present": {
            column: bool(values_by_column[column]) for column in REQUIRED_MEASUREMENTS
        },
    }


def build_report(workload, run_id, paths, metadata, row_validation, k6_summary, execution):
    reasons = []
    warnings = []
    failed = []

    if not row_validation["header_matches"]:
        failed.append("CSV header does not match the M5 schema.")
    if row_validation["sample_count"] == 0:
        failed.append("CSV contains no samples.")
    if row_validation["sample_count"] != row_validation["expected_sample_count"]:
        warnings.append(
            f"Expected {row_validation['expected_sample_count']} samples; "
            f"observed {row_validation['sample_count']}."
        )
    if metadata.get("skipped_sample_slots"):
        warnings.append(f"Collector skipped {metadata['skipped_sample_slots']} sample slot(s).")
    if not row_validation["timestamps_utc_and_parseable"]:
        failed.append("One or more timestamps are missing, invalid, or not UTC-aware.")
    if not row_validation["timestamps_strictly_increasing"]:
        failed.append("Timestamps are duplicated or not strictly increasing.")
    if row_validation["label_mismatch_rows"]:
        failed.append("CSV workload or run ID labels do not match the requested run.")
    if row_validation["malformed_rows"]:
        failed.append("One or more CSV rows have an unexpected number of cells.")
    if row_validation["api_rate_exceeds_service_rate_rows"]:
        warnings.append("API-only request rate exceeded the service-wide rate in some samples.")
    if not metadata.get("prometheus_metric_verification") or not metadata.get("http_preflight"):
        failed.append("HTTP or Prometheus metric and label preflight verification is missing.")
    if execution.get("exit_code") != 0 or execution.get("summary_published") is not True:
        failed.append(execution.get("error") or "k6 launch did not finish with a published summary.")
    if metadata.get("status") != "collection_finished" or metadata.get("interrupted"):
        failed.append(
            "Metric collection did not finish normally "
            f"(status={metadata.get('status')!r})."
        )
    if not k6_summary.get("available"):
        failed.append(k6_summary.get("error", "K6 summary is unavailable."))
    else:
        if not k6_summary.get("completed_http_requests"):
            failed.append("K6 summary has no completed HTTP requests.")
        if not k6_summary.get("completed_iterations"):
            failed.append("K6 summary has no completed iterations.")
        if k6_summary.get("dropped_iterations") is None:
            failed.append("K6 summary does not report dropped iterations.")
        if k6_summary.get("http_request_failure_rate") is None or k6_summary.get(
            "http_request_failure_count"
        ) is None:
            failed.append("K6 summary does not contain the HTTP failure rate and count.")
        if k6_summary.get("checks_passed") is None or k6_summary.get("checks_failed") is None:
            failed.append("K6 summary does not contain HTTP check outcomes.")
        if k6_summary["http_request_duration_ms"].get("p(95)") is None:
            failed.append("K6 summary does not contain HTTP latency P95.")
        if not k6_summary.get("k6_started_utc") or not k6_summary.get("k6_finished_utc"):
            failed.append("K6 summary does not contain iteration start/end timestamps.")
    if row_validation["sample_interval_seconds"]["gaps_over_10_seconds"]:
        failed.append("One or more sampling gaps exceeded 10 seconds.")
    if row_validation["sample_interval_seconds"]["outliers_outside_4_to_6_seconds"]:
        warnings.append("Some sample intervals are outside the 4-6 second target.")
    if row_validation["total_request_counter_decreases"]:
        warnings.append(
            "The cumulative request counter decreased; this may indicate a process "
            "restart or counter reset and was not corrected."
        )
    if metadata.get("query_warnings"):
        warnings.append(
            f"Collector recorded {len(metadata['query_warnings'])} Prometheus query warning(s)."
        )
    if not row_validation["required_measurements_present"]["api_request_rate_rps"]:
        failed.append("No API-specific request-rate measurements are available.")
    for column, present in row_validation["required_measurements_present"].items():
        if not present and column != "api_request_rate_rps":
            failed.append(f"No values are available for required measurement {column}.")
    if any(row_validation["missing_values_by_column"].values()):
        warnings.append(
            "One or more metric cells are missing; blank CSV values remain missing "
            "and were not replaced with zero."
        )
    for column, entries in row_validation["invalid_numeric_values"].items():
        if entries:
            failed.append(f"Invalid numeric values were found in {column}.")
    for column, entries in row_validation["negative_measurements"].items():
        if entries:
            failed.append(f"Negative measurements were found in {column}.")
    if row_validation["observed_span_seconds"] is None:
        failed.append("Observed dataset span could not be calculated.")
    else:
        expected_span = WORKLOADS[workload]["duration_seconds"]
        span = row_validation["observed_span_seconds"]
        if span < expected_span - 20 or span > expected_span + 10:
            warnings.append(
                f"Observed span {span:.1f}s differs from the "
                f"{expected_span}s collection schedule."
            )
    if k6_summary.get("available"):
        if k6_summary.get("checks_failed", 0):
            warnings.append("One or more k6 checks failed.")
        if k6_summary.get("http_request_failure_count"):
            warnings.append("k6 reported HTTP request failures.")
        if k6_summary.get("dropped_iterations") not in (0, None):
            warnings.append("k6 reported dropped iterations.")
        if k6_summary.get("k6_started_utc") and k6_summary.get("k6_finished_utc"):
            metadata["k6_started_utc"] = k6_summary["k6_started_utc"]
            metadata["k6_finished_utc"] = k6_summary["k6_finished_utc"]
            try:
                collector_start = parse_timestamp(metadata["collector_started_utc"])
                k6_start = parse_timestamp(k6_summary["k6_started_utc"])
                k6_finish = parse_timestamp(k6_summary["k6_finished_utc"])
                metadata["k6_start_delay_seconds"] = (
                    k6_start - collector_start
                ).total_seconds()
                first = parse_timestamp(row_validation["first_sample_utc"])
                last = parse_timestamp(row_validation["last_sample_utc"])
                if not first <= k6_start < k6_finish <= last:
                    failed.append("CSV timestamps do not bracket the full k6 workload.")
                active_seconds = WORKLOADS[workload]["active_duration_seconds"]
                if (k6_finish - k6_start).total_seconds() < (
                    active_seconds - COLLECTOR.SAMPLE_INTERVAL_SECONDS
                ):
                    failed.append("Observed k6 workload is shorter than the configured schedule.")
            except (ValueError, TypeError, KeyError):
                failed.append("Could not verify collector coverage of the k6 workload.")

    reasons.extend(failed)
    reasons.extend(warnings)
    if failed:
        outcome = "failed"
    elif warnings:
        outcome = "passed_with_warnings"
    else:
        outcome = "passed"

    return {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": workload,
        "run_id": run_id,
        "dataset": str(paths["dataset"]),
        "k6_summary": k6_summary,
        "k6_execution": execution,
        "validation": {
            "outcome": outcome,
            "passed": outcome == "passed",
            "reasons": reasons,
            **row_validation,
            "query_warnings": metadata.get("query_warnings", []),
            "prometheus_metric_verification": metadata.get(
                "prometheus_metric_verification"
            ),
        },
    }


def render_summary(report, metadata):
    validation = report["validation"]
    k6 = report["k6_summary"]
    execution = report["k6_execution"]
    configured = metadata["configured_arrival_rate"]
    lines = [
        f"# Milestone 5 {report['experiment']} experiment",
        "",
        f"- **Run ID:** `{report['run_id']}`",
        f"- **Validation:** `{validation['outcome']}`",
        f"- **Dataset:** `{report['dataset']}`",
        f"- **Configured active duration:** "
        f"{metadata['configured_arrival_rate']['active_duration_seconds']} seconds",
        f"- **Collector duration:** {metadata['collection_duration_seconds']} seconds",
        f"- **Sample interval:** {metadata['sampling_interval_seconds']} seconds",
        f"- **Samples collected:** {validation['sample_count']} of "
        f"{validation['expected_sample_count']} expected",
        f"- **Estimated missing interior sample slots:** "
        f"{validation['estimated_missing_interior_slots']}",
        f"- **Observed dataset span:** {validation['observed_span_seconds']} seconds",
        f"- **Collector started (UTC):** {metadata.get('collector_started_utc')}",
        f"- **Collector finished (UTC):** {metadata.get('collector_finished_utc')}",
        f"- **k6 first iteration (UTC):** {metadata.get('k6_started_utc')}",
        f"- **k6 last iteration (UTC):** {metadata.get('k6_finished_utc')}",
        f"- **k6 start delay (seconds):** "
        f"{metadata.get('k6_start_delay_seconds')}",
        "",
        "## Configured workload",
        "",
        f"- Executor: `{metadata['configured_arrival_rate']['executor']}`",
        f"- Start rate: {metadata['configured_arrival_rate']['start_rate_rps']} RPS",
        "- Stage targets (configured, not measured): "
        + ", ".join(
            f"{stage['duration_seconds']}s -> {stage['target_rps']} RPS"
            for stage in metadata["configured_arrival_rate"]["stages"]
        ),
        f"- k6 script: `{metadata['k6_script']}`",
        f"- Target URL: `{execution.get('target_url', metadata.get('target_url'))}`",
        f"- VUs: {configured['pre_allocated_vus']} preallocated, "
        f"{configured['max_vus']} maximum",
        f"- Collector command: `{metadata.get('collector_command')}`",
        f"- Collector Docker command: `{metadata.get('powershell_collector_command_template')}`",
        "- k6 invocation (executable and argument vector): "
        f"`{json.dumps([execution.get('executable'), *execution.get('arguments', [])])}`",
        f"- k6 process started / finished: {execution.get('started_utc')} / "
        f"{execution.get('finished_utc')}",
        f"- k6 exit code: {execution.get('exit_code')}",
        "",
        "## Measured outcomes",
        "",
        "| Source/measurement | Result |",
        "|---|---:|",
        f"| k6 completed HTTP requests | {k6.get('completed_http_requests')} |",
        f"| k6 completed iterations | {k6.get('completed_iterations')} |",
        f"| k6 dropped iterations | {k6.get('dropped_iterations')} |",
        f"| k6 dropped iterations source | {k6.get('dropped_iterations_source')} |",
        f"| k6 HTTP failure rate | {k6.get('http_request_failure_rate')} |",
        f"| k6 HTTP failure count | {k6.get('http_request_failure_count')} |",
        f"| k6 check passes | {k6.get('checks_passed')} |",
        f"| k6 check failures | {k6.get('checks_failed')} |",
        f"| k6 HTTP latency P95 (ms) | "
        f"{k6.get('http_request_duration_ms', {}).get('p(95)')} |",
        f"| Prometheus API rate summary | "
        f"{validation['measurement_summaries']['api_request_rate_rps']} |",
        f"| Prometheus service-wide rate summary | "
        f"{validation['measurement_summaries']['request_rate_rps']} |",
        f"| Prometheus API HTTP failures per second | "
        f"{validation['measurement_summaries']['api_http_failures_rps']} |",
        f"| Prometheus API p95 latency (ms) | "
        f"{validation['measurement_summaries']['api_p95_latency_ms']} |",
        f"| Prometheus service-wide p95 latency (ms) | "
        f"{validation['measurement_summaries']['request_p95_latency_ms']} |",
        "",
        "Configured arrival rates are targets, not observed throughput. "
        "Prometheus rates use a rolling one-minute window sampled every five "
        "seconds; they are not exact five-second request counts.",
        "",
        "## Collection diagnostics",
        "",
        f"- Missing cells by metric: `{json.dumps(validation['missing_values_by_column'])}`",
        f"- HTTP preflight endpoints: `{json.dumps(metadata.get('http_preflight'))}`",
        f"- Verified labels: `{json.dumps(validation['prometheus_metric_verification'])}`",
        f"- Interruptions: `{json.dumps(metadata.get('interruptions', []))}`",
        f"- Query warnings: {len(validation['query_warnings'])} "
        "(see validation JSON for timestamps and messages)",
        "",
        "### PromQL",
        "",
        *[f"- {metric}: `{query}`" for metric, query in metadata.get("promql", {}).items()],
        "",
        "## Validation reasons",
        "",
    ]
    if validation["reasons"]:
        lines.extend(f"- {reason}" for reason in validation["reasons"])
    else:
        lines.append("- No validation warnings or failures.")
    lines.extend(
        [
            "",
            "## Limitations",
            "",
            "- One local service instance and one run do not establish production "
            "capacity or generalization.",
            "- Prometheus rates are rolling estimates and scrape/query times are "
            "not perfectly synchronized.",
            "- No predictive autoscaling claim is made by this experiment.",
            "",
        ]
    )
    return "\n".join(lines)


def write_exclusive(path, content):
    with path.open("x", encoding="utf-8", newline="") as file:
        file.write(content)
        file.flush()


def main():
    parser = argparse.ArgumentParser(
        description="Validate one Milestone 5 dataset and create its reports."
    )
    parser.add_argument("--workload", choices=sorted(WORKLOADS), required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    if not RUN_ID_PATTERN.fullmatch(args.run_id):
        raise ValueError("run-id must use UTC format YYYYMMDDTHHMMSSZ")

    paths = output_paths(args.workload, args.run_id)
    for key in ("validation_report", "experiment_summary"):
        if paths[key].exists():
            raise FileExistsError(f"Refusing to overwrite existing output: {paths[key]}")
    for key in ("dataset", "metadata"):
        if not paths[key].is_file():
            raise FileNotFoundError(f"Required run artifact is missing: {paths[key]}")

    with paths["metadata"].open(encoding="utf-8") as file:
        metadata = json.load(file)
    if metadata.get("experiment") != args.workload or metadata.get("run_id") != args.run_id:
        raise ValueError("Metadata workload or run ID does not match the requested run")
    if metadata.get("status") == "collecting":
        raise RuntimeError("Wait for the collector to finish before validating this run.")

    header, rows = load_dataset(paths["dataset"])
    row_validation = validate_rows(header, rows, args.workload, args.run_id)
    try:
        execution = read_k6_execution(paths["k6_execution"], args.workload, args.run_id)
    except PermissionError as error:
        raise RuntimeError("Cannot read the k6 execution record; wait for the launcher to exit.") from error
    except (OSError, ValueError) as error:
        execution = {"error": f"Unusable k6 execution record: {error}"}
    k6_summary = extract_k6_summary(paths["k6_summary"], execution)
    report = build_report(
        args.workload, args.run_id, paths, metadata, row_validation, k6_summary, execution
    )
    metadata["validation_outcome"] = report["validation"]["outcome"]
    metadata["validated_utc"] = report["created_utc"]
    metadata["k6_summary"] = k6_summary
    metadata["k6_execution"] = execution
    metadata["validation_report"] = str(paths["validation_report"])
    metadata["experiment_summary"] = str(paths["experiment_summary"])
    metadata["validation_summary"] = {
        "outcome": report["validation"]["outcome"],
        "sample_count": row_validation["sample_count"],
        "expected_sample_count": row_validation["expected_sample_count"],
        "estimated_missing_interior_slots": row_validation["estimated_missing_interior_slots"],
        "observed_span_seconds": row_validation["observed_span_seconds"],
        "sample_interval_seconds": row_validation["sample_interval_seconds"],
        "missing_values_by_column": row_validation["missing_values_by_column"],
        "measurement_summaries": row_validation["measurement_summaries"],
        "reasons": report["validation"]["reasons"],
    }

    report_text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    summary_text = render_summary(report, metadata)
    write_exclusive(paths["validation_report"], report_text)
    write_exclusive(paths["experiment_summary"], summary_text)
    COLLECTOR.save_metadata(paths["metadata"], metadata)

    print(
        f"Validation: {report['validation']['outcome']}; "
        f"samples={row_validation['sample_count']}"
    )
    print(f"Validation report: {paths['validation_report']}")
    print(f"Experiment summary: {paths['experiment_summary']}")
    if report["validation"]["outcome"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
