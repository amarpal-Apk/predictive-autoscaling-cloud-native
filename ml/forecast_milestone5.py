"""Compare one-step forecasts on original holdouts or independent repeat runs."""

import argparse
import csv
import json
import math
import statistics
from datetime import datetime, timezone

from forecast_constant_10m import (
    LAG_COUNT,
    PROCESSED_DIR,
    RESULTS_DIR,
    ROOT,
    TARGET,
    calculate_metrics,
    fit_ridge,
    parse_utc_timestamp,
    predict_ridge,
)


RUNS = {
    "ramp-up": "20261210T151108Z",
    "spike": "20261210T151619Z",
    "repeated-burst": "20261210T152237Z",
    "variable": "20261210T152908Z",
}
ALPHA = 1e-6  # Fixed at the Milestone 4 setting before scoring the M5 folds.
METHODS = ("persistence", "moving_average_3", "ridge_3")


def load_run(workload, run_id):
    stem = f"{workload}-{run_id}"
    dataset = ROOT / "experiments" / "datasets" / f"{stem}-traffic.csv"
    validation = RESULTS_DIR / f"{stem}-validation.json"
    validated = json.loads(validation.read_text(encoding="utf-8"))
    if (validated["experiment"], validated["run_id"]) != (workload, run_id):
        raise ValueError(f"Validation report identifies a different run: {validation}")
    outcome = validated["validation"]["outcome"]
    if outcome not in ("passed", "passed_with_warnings"):
        raise ValueError(f"Run did not pass validation: {validation}")

    times, targets = [], []
    with dataset.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            if (row["experiment"], row["run_id"]) != (workload, run_id):
                raise ValueError(f"Unexpected workload or run ID in {dataset}")
            timestamp = parse_utc_timestamp(row["timestamp_utc"])
            if times and timestamp <= times[-1]:
                raise ValueError(f"Timestamps are not strictly increasing in {dataset}")
            raw_value = row[TARGET].strip()
            value = float(raw_value) if raw_value else None
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"Invalid {TARGET} at {timestamp} in {dataset}")
            times.append(timestamp)
            targets.append(value)

    missing = [time.isoformat() for time, value in zip(times, targets) if value is None]
    checks = validated["validation"]
    if len(times) != checks["sample_count"] or len(missing) != checks["missing_values_by_column"][TARGET]:
        raise ValueError(f"Dataset counts differ from saved validation: {dataset}")

    examples, exclusions = [], []
    for index in range(LAG_COUNT, len(times)):
        prior = targets[index - LAG_COUNT:index]
        recent_times = times[index - LAG_COUNT:index + 1]
        if targets[index] is None:
            reason = "missing target"
        elif None in prior:
            reason = "missing lag"
        elif any(not 4 <= (right - left).total_seconds() <= 6
                 for left, right in zip(recent_times, recent_times[1:])):
            reason = "nonconsecutive five-second samples"
        else:
            examples.append({
                "timestamp_utc": times[index].isoformat(),
                "actual": targets[index],
                "features": list(reversed(prior)),
            })
            continue
        exclusions.append({"timestamp_utc": times[index].isoformat(), "reason": reason})

    if not examples:
        raise ValueError(f"No eligible forecasting examples in {dataset}")
    evidence = {
        "source_run_id": run_id,
        "dataset": dataset.relative_to(ROOT).as_posix(),
        "validation_report": validation.relative_to(ROOT).as_posix(),
        "validation_outcome": outcome,
        "dropped_iterations": validated["k6_summary"]["dropped_iterations"],
        "source_rows": len(times),
        "first_source_timestamp_utc": times[0].isoformat(),
        "last_source_timestamp_utc": times[-1].isoformat(),
        "warmup_rows": LAG_COUNT,
        "missing_target_timestamps_utc": missing,
        "excluded_examples": exclusions,
        "eligible_examples": len(examples),
        "first_scored_timestamp_utc": examples[0]["timestamp_utc"],
        "last_scored_timestamp_utc": examples[-1]["timestamp_utc"],
    }
    return examples, evidence


def score(predictions):
    actual = [row["actual_rps"] for row in predictions]
    return {
        method: calculate_metrics(actual, [row[f"{method}_rps"] for row in predictions])
        for method in METHODS
    }


def load_runs(runs):
    examples, evidence = {}, {}
    for workload, run_id in runs.items():
        examples[workload], evidence[workload] = load_run(workload, run_id)
    return examples, evidence


def evaluate(repeat_runs=None):
    original_examples, original_evidence = load_runs(RUNS)
    if repeat_runs:
        examples, evidence = load_runs(repeat_runs)
        training_end = max(parse_utc_timestamp(run["last_source_timestamp_utc"])
                           for run in original_evidence.values())
        repeat_start = min(parse_utc_timestamp(run["first_source_timestamp_utc"])
                           for run in evidence.values())
        if repeat_start <= training_end:
            raise ValueError("Repeat test runs must start after all original runs have finished")
        training_examples = [
            row for run_examples in original_examples.values() for row in run_examples
        ]
        frozen_coefficients = fit_ridge(training_examples, ALPHA)
        split = "fit on four original runs and test on four later independent runs"
    else:
        examples, evidence = original_examples, original_evidence
        split = "leave one complete workload run out"

    all_predictions, folds = [], {}
    for holdout, test in examples.items():
        if repeat_runs:
            training_workloads = list(RUNS)
            train = training_examples
            coefficients = frozen_coefficients
        else:
            training_workloads = [workload for workload in RUNS if workload != holdout]
            train = [row for workload in training_workloads for row in original_examples[workload]]
            coefficients = fit_ridge(train, ALPHA)
        predictions = []
        for row in test:
            lags = row["features"]
            predictions.append({
                "workload": holdout,
                "source_run_id": evidence[holdout]["source_run_id"],
                "timestamp_utc": row["timestamp_utc"],
                "actual_rps": row["actual"],
                "persistence_rps": lags[0],
                "moving_average_3_rps": statistics.mean(lags),
                "ridge_3_rps": max(0.0, predict_ridge(coefficients, lags)),
            })
        folds[holdout] = {
            "training_workloads": training_workloads,
            "training_run_ids": {workload: RUNS[workload] for workload in training_workloads},
            "train_examples": len(train),
            "test_examples": len(test),
            "ridge_intercept_and_lag_coefficients": coefficients,
            "metrics": score(predictions),
        }
        all_predictions.extend(predictions)
    return all_predictions, {
        "target": TARGET,
        "horizon_samples": 1,
        "nominal_horizon_seconds": 5,
        "evaluation_mode": "independent_repeats" if repeat_runs else "original_holdouts",
        "split": split,
        "ridge_alpha": ALPHA,
        "ridge_lags": LAG_COUNT,
        "ridge_negative_predictions_clipped_to_zero": True,
        "inputs": evidence,
        "training_inputs": original_evidence,
        "folds": folds,
        "pooled_test_examples": len(all_predictions),
        "pooled_metrics": score(all_predictions),
    }


def render_report(metrics, predictions_path, metrics_path):
    repeat_evaluation = metrics["evaluation_mode"] == "independent_repeats"
    if repeat_evaluation:
        title = "# Milestone 5 forecasting on independent repeats"
        protocol = (
            "Ridge was fitted once on the four original workload runs and then frozen. "
            "The four later repeat runs were held out of fitting and model selection. "
        )
        limitations = (
            "Each profile contributes one later test run on the same local stack. "
            "The rolling rate smooths changes and produces strongly overlapping observations. "
            "The results describe one-step forecasts with observed lag inputs. "
            "Replica readiness, scaling-relevant forecast horizons, and control outcomes "
            "remain unmeasured."
        )
    else:
        title = "# Milestone 5 exploratory forecasting"
        protocol = "Each fold trains on three complete workload runs and holds the fourth out. "
        limitations = (
            "Each profile has one run and passed validation with warnings. Dropped iterations "
            "affected delivered load. The rolling rate smooths changes and produces strongly "
            "overlapping observations. This retrospective cross-workload evaluation can train "
            "on runs collected after a held-out run. The results describe one-step forecasts "
            "with observed lag inputs. Replica readiness, control outcomes, and performance "
            "on independent repeat runs remain unmeasured."
        )
    lines = [
        title,
        "",
        f"Evaluation run `{metrics['evaluation_run_id']}`.",
        "",
        "Forecast the next observation of the Prometheus one-minute rolling API request rate "
        f"at a nominal five-second horizon. {protocol}"
        "Test forecasts use observed prior samples within the "
        "held-out run. The three-lag ridge model uses the fixed Milestone 4 alpha of 1e-6 "
        "and clips negative predictions to zero. Persistence uses the last observation, "
        "and the moving-average baseline uses the last three. All methods are scored on "
        "the same timestamps.",
        "",
        "| Held-out run | Scored rows | Persistence MAE / RMSE | Moving average MAE / RMSE | Ridge MAE / RMSE |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    rows = [(name, fold["test_examples"], fold["metrics"]) for name, fold in metrics["folds"].items()]
    rows.append(("Pooled", metrics["pooled_test_examples"], metrics["pooled_metrics"]))
    for name, count, scores in rows:
        cells = [f"{scores[method]['mae_rps']:.4f} / {scores[method]['rmse_rps']:.4f}"
                 for method in METHODS]
        lines.append(f"| {name} | {count} | {' | '.join(cells)} |")
    scores = metrics["pooled_metrics"]
    labels = dict(zip(METHODS, ("Persistence", "Moving average", "Ridge")))
    best_mae = labels[min(METHODS, key=lambda name: scores[name]["mae_rps"])]
    best_rmse = labels[min(METHODS, key=lambda name: scores[name]["rmse_rps"])]
    lines.extend([
        "",
        f"All errors are in RPS. {best_mae} had the lowest pooled MAE. "
        f"{best_rmse} had the lowest pooled RMSE. Pooled metrics weight each eligible "
        "test timestamp equally.",
        "",
        "## Coverage and missing data",
        "",
        "The first three observations of each run are used only as lag history. "
        "Examples with a missing target, missing lag, or an irregular interval within "
        "the four-row window are omitted. Original timestamps and raw values are preserved.",
        "",
    ])
    for workload, data in metrics["inputs"].items():
        lines.append(
            f"- {workload}, `{data['source_run_id']}` — {data['source_rows']} raw rows, "
            f"{data['eligible_examples']} scored examples, "
            f"{len(data['excluded_examples'])} exclusions beyond lag warm-up. "
            f"Validation `{data['validation_outcome']}` with "
            f"{data['dropped_iterations']} dropped iterations. "
            f"See `{data['validation_report']}`."
        )
        for exclusion in data["excluded_examples"]:
            lines.append(f"  - `{exclusion['timestamp_utc']}` — {exclusion['reason']}.")
    if repeat_evaluation:
        lines.extend(["", "## Training runs", ""])
        for workload, data in metrics["training_inputs"].items():
            lines.append(
                f"- {workload}, `{data['source_run_id']}` — "
                f"{data['eligible_examples']} training examples."
            )
    lines.extend([
        "",
        "## Limits",
        "",
        limitations,
        "",
        f"- Predictions `{predictions_path.relative_to(ROOT).as_posix()}`",
        f"- Metrics and fold provenance `{metrics_path.relative_to(ROOT).as_posix()}`",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    parser.add_argument(
        "--repeat-run-ids", nargs=len(RUNS), metavar=tuple(name.upper() for name in RUNS),
        help="Later run IDs in ramp-up, spike, repeated-burst, variable order",
    )
    args = parser.parse_args()
    repeat_ids = args.repeat_run_ids or []
    for run_id in [args.run_id, *repeat_ids]:
        try:
            canonical = datetime.strptime(run_id, "%Y%m%dT%H%M%SZ").strftime("%Y%m%dT%H%M%SZ")
        except ValueError:
            parser.error(f"Run ID must use YYYYMMDDTHHMMSSZ: {run_id}")
        if canonical != run_id:
            parser.error(f"Run ID must use YYYYMMDDTHHMMSSZ: {run_id}")
    if len(set(repeat_ids)) != len(repeat_ids) or set(repeat_ids) & set(RUNS.values()):
        parser.error("Repeat run IDs must be distinct from each other and from the original run IDs")
    repeat_runs = dict(zip(RUNS, repeat_ids))
    prefix = "milestone5-repeat-forecasting" if repeat_runs else "milestone5-forecasting"
    stem = f"{prefix}-{args.run_id}"
    predictions_path = PROCESSED_DIR / f"{stem}-predictions.csv"
    metrics_path = PROCESSED_DIR / f"{stem}-metrics.json"
    report_path = RESULTS_DIR / f"{stem}-report.md"
    paths = (predictions_path, metrics_path, report_path)
    for path in paths:
        if path.exists():
            raise FileExistsError(f"Forecast artifact already exists: {path}")

    predictions, metrics = evaluate(repeat_runs)
    metrics["evaluation_run_id"] = args.run_id
    report = render_report(metrics, predictions_path, metrics_path)
    with predictions_path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)
    with metrics_path.open("x", encoding="utf-8") as output:
        json.dump(metrics, output, indent=2, allow_nan=False)
        output.write("\n")
    with report_path.open("x", encoding="utf-8") as output:
        output.write(report)
    for path in paths:
        print(path.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
