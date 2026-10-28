import argparse
import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_COLUMNS = [
    "timestamp_utc",
    "experiment",
    "request_rate_rps",
    "api_request_rate_rps",
    "p95_latency_ms",
    "jvm_memory_mb",
    "total_requests",
    "process_cpu_usage",
    "system_cpu_usage",
]
RATE_COLUMNS = ["request_rate_rps", "api_request_rate_rps"]
NUMERIC_COLUMNS = EXPECTED_COLUMNS[2:]


def parse_timestamp(value):
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.utcoffset() is None or timestamp.utcoffset().total_seconds() != 0:
        raise ValueError("timestamp is not UTC-aware")
    return timestamp


def metric_values(summary, metric_name):
    return summary.get("metrics", {}).get(metric_name, {})


def summarize(values):
    if not values:
        return None
    return {
        "count": len(values),
        "min": min(values),
        "median": statistics.median(values),
        "max": max(values),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Validate a constant-10m collector CSV and optional k6 summary."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path("experiments/datasets/constant-10m-traffic.csv"),
    )
    parser.add_argument("--k6-summary", type=Path)
    parser.add_argument("--k6-command")
    parser.add_argument("--k6-start-utc")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    with args.csv.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        actual_columns = reader.fieldnames or []
        rows = list(reader)

    timestamps = []
    timestamp_errors = []
    for row_number, row in enumerate(rows, start=2):
        try:
            timestamps.append(parse_timestamp(row["timestamp_utc"]))
        except (ValueError, KeyError) as error:
            timestamp_errors.append({"row": row_number, "error": str(error)})
            timestamps.append(None)

    valid_timestamps = [timestamp for timestamp in timestamps if timestamp]
    intervals = [
        (current - previous).total_seconds()
        for previous, current in zip(timestamps, timestamps[1:])
        if previous is not None and current is not None
    ]
    interval_outliers = [
        {"after_row": index + 2, "seconds": interval}
        for index, interval in enumerate(intervals)
        if interval < 4.0 or interval > 6.0
    ]

    missing_counts = {column: 0 for column in NUMERIC_COLUMNS}
    invalid_numeric = {column: 0 for column in NUMERIC_COLUMNS}
    negative_rates = {column: 0 for column in RATE_COLUMNS}
    numeric_values = {column: [] for column in NUMERIC_COLUMNS}
    counter_decreases = []
    previous_total = None

    for row_number, row in enumerate(rows, start=2):
        for column in NUMERIC_COLUMNS:
            raw_value = row.get(column, "")
            if raw_value is None or not raw_value.strip():
                missing_counts[column] += 1
                continue
            try:
                value = float(raw_value)
                if not math.isfinite(value):
                    raise ValueError("value is not finite")
            except ValueError:
                invalid_numeric[column] += 1
                continue

            numeric_values[column].append(value)
            if column in RATE_COLUMNS and value < 0:
                negative_rates[column] += 1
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

    experiment_mismatches = [
        row_number
        for row_number, row in enumerate(rows, start=2)
        if row.get("experiment") != "constant-10m"
    ]
    sample_count = len(rows)
    elapsed_seconds = (
        (valid_timestamps[-1] - valid_timestamps[0]).total_seconds()
        if len(valid_timestamps) >= 2
        else None
    )
    median_interval = statistics.median(intervals) if intervals else None
    overall_rate_summary = summarize(numeric_values["request_rate_rps"])
    api_rate_summary = summarize(numeric_values["api_request_rate_rps"])

    checks = {
        "expected_header": actual_columns == EXPECTED_COLUMNS,
        "sample_count_near_120": 110 <= sample_count <= 125,
        "timestamps_utc_and_parseable": not timestamp_errors
        and len(valid_timestamps) == sample_count,
        "timestamps_strictly_increasing": all(
            current > previous
            for previous, current in zip(timestamps, timestamps[1:])
            if previous is not None and current is not None
        )
        and not timestamp_errors,
        "sample_intervals_approximately_5_seconds": bool(intervals)
        and not interval_outliers,
        "experiment_label_constant_10m": not experiment_mismatches,
        "request_rates_numeric_and_nonnegative": all(
            invalid_numeric[column] == 0 and negative_rates[column] == 0
            for column in RATE_COLUMNS
        ),
        "total_requests_did_not_decrease": not counter_decreases,
    }

    k6_summary = None
    if args.k6_summary:
        with args.k6_summary.open(encoding="utf-8") as file:
            raw_summary = json.load(file)
        duration_values = metric_values(raw_summary, "http_req_duration")
        http_req_values = metric_values(raw_summary, "http_reqs")
        iteration_values = metric_values(raw_summary, "iterations")
        check_values = metric_values(raw_summary, "checks")
        failed_values = metric_values(raw_summary, "http_req_failed")
        k6_summary = {
            "summary_file": str(args.k6_summary),
            "completed_http_requests": http_req_values.get("count"),
            "completed_iterations": iteration_values.get("count"),
            "checks_passed": check_values.get("passes"),
            "checks_failed": check_values.get("fails"),
            "http_request_failure_rate": failed_values.get("value"),
            "http_request_duration_ms": {
                name: duration_values.get(name)
                for name in ("avg", "med", "p(90)", "p(95)", "max")
            },
        }

    report = {
        "metadata": {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "experiment": "constant-10m",
            "k6_script": "load-tests/k6/constant-traffic-10m.js",
            "k6_command": args.k6_command,
            "configured_arrival_rate_rps": 5,
            "configured_duration_seconds": 600,
            "k6_started_utc": args.k6_start_utc,
            "collector_csv": str(args.csv),
            "collector_start_utc": (
                valid_timestamps[0].isoformat() if valid_timestamps else None
            ),
            "collector_end_utc": (
                valid_timestamps[-1].isoformat() if valid_timestamps else None
            ),
            "k6_summary": k6_summary,
        },
        "validation": {
            "passed": all(checks.values()),
            "checks": checks,
            "sample_count": sample_count,
            "expected_sample_count": 120,
            "observed_span_seconds": elapsed_seconds,
            "sample_interval_seconds": {
                "count": len(intervals),
                "median": median_interval,
                "min": min(intervals) if intervals else None,
                "max": max(intervals) if intervals else None,
                "outliers_outside_4_to_6_seconds": interval_outliers,
            },
            "timestamp_errors": timestamp_errors,
            "experiment_label_mismatches": experiment_mismatches,
            "missing_values_by_column": missing_counts,
            "invalid_numeric_values_by_column": invalid_numeric,
            "negative_rate_values_by_column": negative_rates,
            "total_requests_decreases": counter_decreases,
            "request_rate_rps_summary": summarize(
                numeric_values["request_rate_rps"]
            ),
            "api_request_rate_rps_summary": api_rate_summary,
            "k6_api_traffic_comparison": {
                "k6_completed_http_requests": (
                    k6_summary["completed_http_requests"] if k6_summary else None
                ),
                "api_request_rate_rps": api_rate_summary,
                "all_endpoint_request_rate_rps": overall_rate_summary,
                "interpretation": (
                    "Compare the completed k6 request count with the API-only "
                    "rate trend, not as an exact count match: Prometheus "
                    "rate(...[1m]) is a rolling one-minute estimate."
                ),
            },
        },
        "limitations": [
            "Prometheus rate(...[1m]) is a rolling one-minute estimate, not an exact per-five-second request count.",
            "The collector and k6 start sequentially, so their start times are not perfectly synchronized; startup and warm-up may affect initial samples.",
            "A single ten-minute controlled test does not establish general forecasting accuracy or production capacity.",
            "Startup rows are retained; no target-based row selection or removal was performed.",
        ],
    }

    output = args.output or Path("experiments/results") / (
        "constant-10m-validation-"
        + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + ".json"
    )
    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
        file.write("\n")

    print(json.dumps(report, indent=2))
    print(f"Validation report saved to {output}")
    if not report["validation"]["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
