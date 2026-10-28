import argparse
import csv
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = (
    ROOT / "experiments" / "datasets" / "constant-10m-traffic.csv"
)
DEFAULT_VALIDATION_REPORT = (
    ROOT
    / "experiments"
    / "results"
    / "constant-10m-validation-final-20261028T101722Z.json"
)
PROCESSED_DIR = ROOT / "experiments" / "datasets" / "processed"
RESULTS_DIR = ROOT / "experiments" / "results"
TARGET = "api_request_rate_rps"
LAG_COUNT = 3
RIDGE_LAG_CANDIDATES = (1, 2, 3)
RIDGE_ALPHA_CANDIDATES = (0.000001, 0.0001, 0.001, 0.01, 0.1, 1.0)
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
PREDICTION_COLUMNS = [
    "timestamp_utc",
    "split",
    "actual_api_request_rate_rps",
    "persistence_prediction_rps",
    "moving_average_3_prediction_rps",
    "model_prediction_rps",
]
LIMITATIONS = [
    "This analysis uses only one ten-minute constant-load run with 120 "
    "closely spaced, autocorrelated samples.",
    "The target is Prometheus api_request_rate_rps, a rolling one-minute "
    "rate sampled every five seconds, not an exact five-second request count.",
    "The experiment mostly measures behavior near a fixed 5 RPS workload; "
    "results may not generalize to ramp-up, periodic, burst, or production traffic.",
    "The learned autoregressive model is exploratory and is not a production "
    "autoscaling controller.",
    "Evaluate on separately collected ramp-up, spike, and periodic workloads "
    "before drawing broader conclusions.",
]


def parse_utc_timestamp(value):
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.utcoffset() is None or timestamp.utcoffset().total_seconds() != 0:
        raise ValueError(f"Timestamp is not UTC-aware: {value}")
    return timestamp


def load_and_validate(dataset_path, validation_path):
    with validation_path.open(encoding="utf-8") as file:
        validation_report = json.load(file)

    report_validation = validation_report.get("validation", {})
    if report_validation.get("passed") is not True:
        raise ValueError("Milestone 3 validation report is not marked passed.")

    with dataset_path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != EXPECTED_COLUMNS:
            raise ValueError(
                f"Unexpected CSV columns: {reader.fieldnames!r}; "
                f"expected {EXPECTED_COLUMNS!r}"
            )
        rows = list(reader)

    if len(rows) != report_validation.get("sample_count"):
        raise ValueError(
            "CSV row count does not match the Milestone 3 validation report."
        )
    if not rows:
        raise ValueError("The dataset contains no rows.")

    parsed_rows = []
    previous_timestamp = None
    for row_number, row in enumerate(rows, start=2):
        if row.get("experiment") != "constant-10m":
            raise ValueError(
                f"Unexpected experiment label at CSV row {row_number}."
            )
        try:
            timestamp = parse_utc_timestamp(row["timestamp_utc"])
            target = float(row[TARGET])
        except (KeyError, ValueError) as error:
            raise ValueError(
                f"Invalid timestamp or target at CSV row {row_number}: {error}"
            ) from error
        if not math.isfinite(target) or target < 0:
            raise ValueError(
                f"Target must be finite and non-negative at CSV row {row_number}."
            )
        if previous_timestamp is not None and timestamp <= previous_timestamp:
            raise ValueError(
                f"Timestamps are not strictly increasing at CSV row {row_number}."
            )
        previous_timestamp = timestamp
        parsed_rows.append(
            {
                "timestamp_utc": row["timestamp_utc"],
                "timestamp": timestamp,
                "target": target,
            }
        )

    missing_target_values = report_validation.get(
        "missing_values_by_column", {}
    ).get(TARGET)
    if missing_target_values != 0:
        raise ValueError(
            "Milestone 3 validation report does not confirm zero missing "
            f"{TARGET} values."
        )

    return parsed_rows, {
        "passed": True,
        "milestone3_report": str(validation_path.relative_to(ROOT)),
        "reported_sample_count": report_validation["sample_count"],
        "target_missing_values": missing_target_values,
        "timestamps_strictly_increasing": True,
        "target_values_finite_and_nonnegative": True,
    }


def build_examples(rows):
    examples = []
    for index in range(LAG_COUNT, len(rows)):
        examples.append(
            {
                "row_index": index,
                "timestamp_utc": rows[index]["timestamp_utc"],
                "actual": rows[index]["target"],
                "features": [
                    rows[index - lag]["target"]
                    for lag in range(1, LAG_COUNT + 1)
                ],
            }
        )
    return examples


def solve_linear_system(matrix, vector):
    size = len(vector)
    augmented = [
        [float(value) for value in matrix[row]] + [float(vector[row])]
        for row in range(size)
    ]

    for column in range(size):
        pivot = max(
            range(column, size),
            key=lambda row: abs(augmented[row][column]),
        )
        if abs(augmented[pivot][column]) < 1e-12:
            raise ValueError("Ridge regression system is singular.")
        augmented[column], augmented[pivot] = (
            augmented[pivot],
            augmented[column],
        )

        divisor = augmented[column][column]
        augmented[column] = [
            value / divisor for value in augmented[column]
        ]
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [
                value - factor * pivot_value
                for value, pivot_value in zip(
                    augmented[row], augmented[column]
                )
            ]

    return [augmented[row][-1] for row in range(size)]


def fit_ridge(examples, alpha, lag_count=LAG_COUNT):
    feature_count = lag_count + 1
    matrix = [[0.0] * feature_count for _ in range(feature_count)]
    vector = [0.0] * feature_count

    for example in examples:
        design = [1.0, *example["features"][:lag_count]]
        target = example["actual"]
        for row in range(feature_count):
            vector[row] += design[row] * target
            for column in range(feature_count):
                matrix[row][column] += design[row] * design[column]

    for index in range(1, feature_count):
        matrix[index][index] += alpha

    return solve_linear_system(matrix, vector)


def predict_ridge(coefficients, features, lag_count=LAG_COUNT):
    return coefficients[0] + sum(
        coefficient * feature
        for coefficient, feature in zip(
            coefficients[1:], features[:lag_count]
        )
    )


def calculate_metrics(actual, predicted):
    errors = [prediction - observation for observation, prediction in zip(actual, predicted)]
    return {
        "mae_rps": statistics.mean(abs(error) for error in errors),
        "rmse_rps": math.sqrt(
            statistics.mean(error * error for error in errors)
        ),
    }


def split_examples(examples, row_count):
    train_end = int(row_count * 0.60)
    validation_end = int(row_count * 0.80)
    splits = {
        "train": [
            example
            for example in examples
            if example["row_index"] < train_end
        ],
        "validation": [
            example
            for example in examples
            if train_end <= example["row_index"] < validation_end
        ],
        "test": [
            example
            for example in examples
            if example["row_index"] >= validation_end
        ],
    }
    if any(not splits[name] for name in ("train", "validation", "test")):
        raise ValueError(
            "Not enough valid samples for chronological train/validation/test splits."
        )
    return splits, train_end, validation_end


def split_summary(examples):
    return {
        "sample_count": len(examples),
        "first_timestamp_utc": (
            examples[0]["timestamp_utc"] if examples else None
        ),
        "last_timestamp_utc": (
            examples[-1]["timestamp_utc"] if examples else None
        ),
    }


def describe_values(values):
    return {
        "count": len(values),
        "min": min(values),
        "max": max(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "population_standard_deviation": statistics.pstdev(values),
        "unique_exact_values": len(set(values)),
        "zero_count": sum(value == 0 for value in values),
    }


def format_metric(value):
    return f"{value:.6f}"


def build_report(metrics, run_id):
    results = metrics["test_metrics"]
    persistence_mae = results["persistence"]["mae_rps"]
    persistence_rmse = results["persistence"]["rmse_rps"]
    model_name = metrics["model"]["name"]
    method_labels = {
        "persistence": "persistence",
        "moving_average_3": "moving average 3",
        "selected_model": model_name.replace("_", " "),
    }
    rows = []
    for name in ("persistence", "moving_average_3", "selected_model"):
        method = results[name]
        rows.append(
            "| {name} | {count} | {mae} | {rmse} |".format(
                name=method_labels[name],
                count=metrics["splits"]["test"]["sample_count"],
                mae=format_metric(method["mae_rps"]),
                rmse=format_metric(method["rmse_rps"]),
            )
        )

    model_metrics = results["selected_model"]
    mae_change = model_metrics["mae_rps"] - persistence_mae
    rmse_change = model_metrics["rmse_rps"] - persistence_rmse
    relative_mae = metrics[
        "relative_improvement_vs_persistence_percent"
    ]["mae"]
    relative_rmse = metrics[
        "relative_improvement_vs_persistence_percent"
    ]["rmse"]
    comparison = (
        "The model improved over persistence"
        if mae_change < 0 and rmse_change < 0
        else "The model degraded relative to persistence"
        if mae_change > 0 or rmse_change > 0
        else "The model tied persistence on both reported errors"
    )
    moving_metrics = results["moving_average_3"]
    if (
        model_metrics["mae_rps"] < moving_metrics["mae_rps"]
        and model_metrics["rmse_rps"] < moving_metrics["rmse_rps"]
    ):
        moving_comparison = (
            "It also beat the moving-average baseline on both test metrics"
        )
    elif (
        model_metrics["mae_rps"] > moving_metrics["mae_rps"]
        and model_metrics["rmse_rps"] > moving_metrics["rmse_rps"]
    ):
        moving_comparison = (
            "It did not beat the moving-average baseline on either test metric"
        )
    else:
        moving_comparison = (
            "It did not improve on both moving-average test metrics"
        )

    split_lines = []
    for name in ("train", "validation", "test"):
        split = metrics["splits"][name]
        split_lines.append(
            f"| {name} | {split['sample_count']} | "
            f"{split['first_timestamp_utc']} | {split['last_timestamp_utc']} |"
        )

    limitations = "\n".join(f"- {limitation}" for limitation in LIMITATIONS)
    validation_candidates = "\n".join(
        "| {lags} | {alpha:g} | {mae} | {rmse} |".format(
            lags=candidate["lag_count"],
            alpha=candidate["alpha"],
            mae=format_metric(candidate["validation_metrics"]["mae_rps"]),
            rmse=format_metric(candidate["validation_metrics"]["rmse_rps"]),
        )
        for candidate in metrics["model_selection"]["candidates"]
    )
    train_profile = metrics["splits_target_profile"]["train"]
    validation_profile = metrics["splits_target_profile"]["validation"]
    test_profile = metrics["splits_target_profile"]["test"]
    validation_baselines = metrics["model_selection"]["validation_baselines"]
    previous_alpha_diagnostic = metrics["previous_ridge_alpha_1_diagnostic"]
    return f"""# Milestone 4 — Constant-10m Forecasting Evaluation

Run ID: `{run_id}`

## Forecasting problem and method

The target is `{metrics['target']}` from `{metrics['dataset']}`. Each forecast is a
one-sample-ahead prediction (approximately five seconds to the next sample) of
the next Prometheus rolling-rate observation; it is not an exact count of
requests in the next five seconds.

Model candidates use the most recent one, two, or three observed target
values. No current/future timestamp metrics or other contemporaneous
measurements are used. A regularized linear autoregression was selected by
validation MAE, with ties broken by validation RMSE, then fewer lags, then
lower alpha. The selected model is `{model_name}` with alpha
`{metrics['model']['alpha']}`. Each candidate was fit on training rows only;
after selection, coefficients were refit on train plus validation before the
final test. No preprocessing or scaling was used.

The first {metrics['warmup_rows_excluded']} rows are used only to initialize
lag history and are not scored. All methods use the same test timestamps and
the same observed prior target history for one-step walk-forward forecasts.
The persistence baseline uses the latest observed sample. The moving-average
baseline averages the latest three observed samples.
The first validation forecast uses only preceding training observations as lag
history; the first test forecast uses only preceding validation observations.
This is one-step walk-forward evaluation, where actual prior samples are
available before forecasting the next sample.

## Why the original ridge result was poor

The training target standard deviation was
{format_metric(train_profile['population_standard_deviation'])} RPS, compared
with {format_metric(validation_profile['population_standard_deviation'])} in
validation and {format_metric(test_profile['population_standard_deviation'])}
in test. Training includes startup/transition values down to
{format_metric(train_profile['min'])} RPS, while validation and test are near
the steady 5 RPS level. This is a distribution shift between training and
evaluation periods.

The earlier fixed-alpha model used alpha 1.0 on unscaled lag coefficients.
Its training-plus-validation fit has an intercept of
{format_metric(previous_alpha_diagnostic['coefficients'][0])} and lag
coefficients summing to
{format_metric(previous_alpha_diagnostic['lag_coefficient_sum'])}; the
unpenalized intercept plus shrunken slopes explains the prediction-level bias
in the historical run. Its validation MAE/RMSE was
{format_metric(previous_alpha_diagnostic['validation_metrics']['mae_rps'])}/
{format_metric(previous_alpha_diagnostic['validation_metrics']['rmse_rps'])}
RPS. This is excessive regularization for the raw feature scale, not
numerical instability. The historical test result remains in the prior,
unchanged run artifacts; this evaluation does not retune against or repeat it.

## Model selection on validation data only

All candidates were trained on the training partition only and scored on the
same validation timestamps. The final test partition was not used for
selection.

| Lag features | Alpha | Validation MAE (RPS) | Validation RMSE (RPS) |
|---:|---:|---:|---:|
{validation_candidates}

Validation persistence MAE/RMSE was
{format_metric(validation_baselines['persistence']['mae_rps'])}/
{format_metric(validation_baselines['persistence']['rmse_rps'])} RPS; the
moving-average baseline was
{format_metric(validation_baselines['moving_average_3']['mae_rps'])}/
{format_metric(validation_baselines['moving_average_3']['rmse_rps'])} RPS.
Even the best regularized regression candidate did not beat either baseline
on validation.

## Chronological partitions

| Split | Supervised samples | First target timestamp (UTC) | Last target timestamp (UTC) |
|---|---:|---|---|
{chr(10).join(split_lines)}

## Test results

| Method | Test samples | MAE (RPS) | RMSE (RPS) |
|---|---:|---:|---:|
{chr(10).join(rows)}

{comparison}. {moving_comparison}. Relative improvement versus
persistence is
{relative_mae if relative_mae is not None else "undefined"}% for MAE and
{relative_rmse if relative_rmse is not None else "undefined"}% for RMSE
(positive percentages mean lower error). MAPE is not reported because the
target includes zero-valued samples. The full target range is
{format_metric(metrics['target_profile']['min'])}–{format_metric(metrics['target_profile']['max'])}
RPS, with {metrics['target_profile']['unique_exact_values']} unique observed
values and {metrics['target_profile']['zero_count']} zero-valued samples.

## Validation and interpretation

Input validation passed: {metrics['input_validation']['passed']}. The dataset
contains {metrics['dataset_sample_count']} rows; {metrics['warmup_rows_excluded']}
rows were excluded from scored supervised examples for lag initialization.
No rows were dropped for missing or invalid target values. The test set contains
{metrics['splits']['test']['sample_count']} samples spanning
{metrics['splits']['test']['first_timestamp_utc']} through
{metrics['splits']['test']['last_timestamp_utc']}.

These are exploratory results, not evidence that the model is generally
predictive or production-ready. {LIMITATIONS[0]}

## Limitations and next step

{limitations}
"""


def write_exclusive(path, writer):
    with path.open("x", encoding="utf-8", newline="") as file:
        writer(file)


def run(dataset_path, validation_path, run_id):
    rows, input_validation = load_and_validate(dataset_path, validation_path)
    examples = build_examples(rows)
    splits, train_end, validation_end = split_examples(examples, len(rows))

    validation_actual = [
        example["actual"] for example in splits["validation"]
    ]
    validation_baselines = {
        "persistence": calculate_metrics(
            validation_actual,
            [example["features"][0] for example in splits["validation"]],
        ),
        "moving_average_3": calculate_metrics(
            validation_actual,
            [
                statistics.mean(example["features"])
                for example in splits["validation"]
            ],
        ),
    }

    candidates = []
    for lag_count in RIDGE_LAG_CANDIDATES:
        for alpha in RIDGE_ALPHA_CANDIDATES:
            candidate_coefficients = fit_ridge(
                splits["train"], alpha, lag_count
            )
            candidate_predictions = [
                predict_ridge(
                    candidate_coefficients,
                    example["features"],
                    lag_count,
                )
                for example in splits["validation"]
            ]
            candidates.append(
                {
                    "lag_count": lag_count,
                    "alpha": alpha,
                    "validation_metrics": calculate_metrics(
                        validation_actual, candidate_predictions
                    ),
                }
            )

    candidates.sort(
        key=lambda candidate: (
            candidate["validation_metrics"]["mae_rps"],
            candidate["validation_metrics"]["rmse_rps"],
            candidate["lag_count"],
            candidate["alpha"],
        )
    )
    selected_candidate = candidates[0]
    selected_lag_count = selected_candidate["lag_count"]
    selected_alpha = selected_candidate["alpha"]

    final_training_examples = splits["train"] + splits["validation"]
    coefficients = fit_ridge(
        final_training_examples, selected_alpha, selected_lag_count
    )
    test_examples = splits["test"]
    test_actual = [example["actual"] for example in test_examples]
    persistence_predictions = [
        example["features"][0] for example in test_examples
    ]
    moving_average_predictions = [
        statistics.mean(example["features"]) for example in test_examples
    ]
    model_predictions = [
        predict_ridge(
            coefficients, example["features"], selected_lag_count
        )
        for example in test_examples
    ]

    test_metrics = {
        "persistence": calculate_metrics(test_actual, persistence_predictions),
        "moving_average_3": calculate_metrics(
            test_actual, moving_average_predictions
        ),
        "selected_model": calculate_metrics(test_actual, model_predictions),
    }
    persistence_metrics = test_metrics["persistence"]
    model_test_metrics = test_metrics["selected_model"]
    relative_change = {}
    for metric_name in ("mae_rps", "rmse_rps"):
        baseline_value = persistence_metrics[metric_name]
        relative_change[metric_name.removesuffix("_rps")] = (
            100
            * (baseline_value - model_test_metrics[metric_name])
            / baseline_value
            if baseline_value != 0
            else None
        )

    split_details = {
        name: split_summary(split_rows)
        for name, split_rows in splits.items()
    }
    split_target_profile = {
        name: describe_values(
            [example["actual"] for example in split_rows]
        )
        for name, split_rows in splits.items()
    }
    target_profile = describe_values([row["target"] for row in rows])
    previous_alpha_candidate = next(
        candidate
        for candidate in candidates
        if candidate["lag_count"] == 3 and candidate["alpha"] == 1.0
    )
    previous_alpha_coefficients = fit_ridge(
        final_training_examples, 1.0, LAG_COUNT
    )
    metrics = {
        "run_id": run_id,
        "experiment": "constant-10m",
        "dataset": str(dataset_path.relative_to(ROOT)),
        "target": TARGET,
        "forecast_horizon": {
            "steps_ahead": 1,
            "approximately_seconds": 5,
            "interpretation": (
                "Next sample of the Prometheus one-minute rolling request-rate "
                "estimate, not an exact five-second request count."
            ),
        },
        "dataset_sample_count": len(rows),
        "warmup_rows_excluded": LAG_COUNT,
        "dropped_rows_after_validation": 0,
        "split_method": "chronological 60% train / 20% validation / 20% test",
        "split_row_boundaries": {
            "train_end_exclusive_dataset_row": train_end,
            "validation_end_exclusive_dataset_row": validation_end,
        },
        "splits": split_details,
        "splits_target_profile": split_target_profile,
        "target_profile": target_profile,
        "features": [
            f"lag_{lag}_api_request_rate_rps"
            for lag in range(1, selected_lag_count + 1)
        ],
        "model": {
            "name": f"ridge_autoregression_{selected_lag_count}",
            "configuration": (
                "Ridge regression with intercept and "
                f"{selected_lag_count} target lags"
            ),
            "alpha": selected_alpha,
            "intercept_penalized": False,
            "preprocessing": "None; lag values are used in native RPS units.",
            "validation_metrics": selected_candidate["validation_metrics"],
            "final_fit_samples": len(final_training_examples),
            "coefficients_intercept_then_lag_1_to_n": coefficients,
        },
        "model_selection": {
            "criterion": (
                "Minimum validation MAE; tie-break by validation RMSE, then "
                "fewer lags, then lower alpha."
            ),
            "fitting_scope": (
                "All candidates were fit on training samples only; the test "
                "period was not used for selection."
            ),
            "validation_baselines": validation_baselines,
            "selected_candidate": {
                "lag_count": selected_lag_count,
                "alpha": selected_alpha,
                "validation_metrics": selected_candidate["validation_metrics"],
            },
            "candidates": candidates,
        },
        "previous_ridge_alpha_1_diagnostic": {
            "fit_scope": "training plus validation only",
            "validation_metrics": previous_alpha_candidate[
                "validation_metrics"
            ],
            "coefficients": previous_alpha_coefficients,
            "lag_coefficient_sum": sum(previous_alpha_coefficients[1:]),
        },
        "test_metrics": test_metrics,
        "relative_improvement_vs_persistence_percent": relative_change,
        "input_validation": input_validation,
        "limitations": LIMITATIONS,
        "comparison_note": (
            "All methods are evaluated on exactly the same test timestamps. "
            "Baselines and model use only observed target values available "
            "before each one-step forecast."
        ),
    }

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    artifact_paths = {
        "predictions": PROCESSED_DIR
        / f"milestone4-constant-10m-{run_id}-predictions.csv",
        "metrics": PROCESSED_DIR
        / f"milestone4-constant-10m-{run_id}-metrics.json",
        "report": RESULTS_DIR / f"milestone4-forecasting-report-{run_id}.md",
        "metadata": RESULTS_DIR / f"milestone4-run-metadata-{run_id}.json",
    }
    existing_paths = [
        str(path.relative_to(ROOT))
        for path in artifact_paths.values()
        if path.exists()
    ]
    if existing_paths:
        raise FileExistsError(
            "Refusing to overwrite existing output(s): "
            + ", ".join(existing_paths)
        )

    def write_predictions(file):
        writer = csv.DictWriter(file, fieldnames=PREDICTION_COLUMNS)
        writer.writeheader()
        for example, persistence, moving_average, prediction in zip(
            test_examples,
            persistence_predictions,
            moving_average_predictions,
            model_predictions,
        ):
            writer.writerow(
                {
                    "timestamp_utc": example["timestamp_utc"],
                    "split": "test",
                    "actual_api_request_rate_rps": example["actual"],
                    "persistence_prediction_rps": persistence,
                    "moving_average_3_prediction_rps": moving_average,
                    "model_prediction_rps": prediction,
                }
            )

    metadata = {
        "run_id": run_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "command": (
            "docker run --rm -v \"${PWD}:/workspace\" -w /workspace "
            "python:3.12-slim python ml/forecast_constant_10m.py "
            f"--run-id {run_id}"
        ),
        "python_arguments": sys.argv,
        "dataset": str(dataset_path.relative_to(ROOT)),
        "validation_report": str(validation_path.relative_to(ROOT)),
        "artifacts": {
            key: str(path.relative_to(ROOT))
            for key, path in artifact_paths.items()
        },
        "split_method": metrics["split_method"],
        "limitations": LIMITATIONS,
    }
    report = build_report(metrics, run_id)

    write_exclusive(artifact_paths["predictions"], write_predictions)
    write_exclusive(
        artifact_paths["metrics"],
        lambda file: json.dump(metrics, file, indent=2),
    )
    write_exclusive(
        artifact_paths["report"], lambda file: file.write(report)
    )
    write_exclusive(
        artifact_paths["metadata"],
        lambda file: json.dump(metadata, file, indent=2),
    )

    validate_artifacts(artifact_paths, test_examples)
    return metrics, artifact_paths


def validate_artifacts(artifact_paths, test_examples):
    with artifact_paths["metrics"].open(encoding="utf-8") as file:
        metrics = json.load(file)
    with artifact_paths["metadata"].open(encoding="utf-8") as file:
        json.load(file)

    with artifact_paths["predictions"].open(
        newline="", encoding="utf-8"
    ) as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != PREDICTION_COLUMNS:
            raise ValueError("Prediction CSV header does not match the schema.")
        predictions = list(reader)

    expected_timestamps = [
        example["timestamp_utc"] for example in test_examples
    ]
    actual_timestamps = [
        row["timestamp_utc"] for row in predictions
    ]
    if actual_timestamps != expected_timestamps:
        raise ValueError(
            "Prediction timestamps are not ordered or do not match test samples."
        )
    if any(row["split"] != "test" for row in predictions):
        raise ValueError("Prediction CSV contains a non-test split row.")
    if len(predictions) != metrics["splits"]["test"]["sample_count"]:
        raise ValueError("Prediction count does not match test split size.")
    for row in predictions:
        for column in PREDICTION_COLUMNS[2:]:
            value = float(row[column])
            if not math.isfinite(value):
                raise ValueError(f"Non-finite value in prediction column {column}.")

    actual = [
        float(row["actual_api_request_rate_rps"]) for row in predictions
    ]
    metric_columns = {
        "persistence": "persistence_prediction_rps",
        "moving_average_3": "moving_average_3_prediction_rps",
        "selected_model": "model_prediction_rps",
    }
    for method, column in metric_columns.items():
        recomputed = calculate_metrics(
            actual, [float(row[column]) for row in predictions]
        )
        for metric_name, value in recomputed.items():
            saved_value = metrics["test_metrics"][method][metric_name]
            if not math.isclose(
                value, saved_value, rel_tol=1e-12, abs_tol=1e-15
            ):
                raise ValueError(
                    f"Saved {method} {metric_name} does not match "
                    "prediction CSV values."
                )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Run the leakage-safe Milestone 4 constant-10m forecasting "
            "comparison."
        )
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--validation-report",
        type=Path,
        default=DEFAULT_VALIDATION_REPORT,
    )
    parser.add_argument(
        "--run-id",
        default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
    )
    args = parser.parse_args()

    metrics, artifact_paths = run(args.dataset, args.validation_report, args.run_id)
    print("Milestone 4 exploratory forecasting evaluation")
    print(f"Dataset: {metrics['dataset']}")
    print(f"Target: {metrics['target']}, one sample ahead")
    print(
        "Split counts: "
        + ", ".join(
            f"{name}={metrics['splits'][name]['sample_count']}"
            for name in ("train", "validation", "test")
        )
    )
    print(f"Test samples: {metrics['splits']['test']['sample_count']}")
    print(
        "Selected model: "
        f"{metrics['model']['name']} (alpha={metrics['model']['alpha']})"
    )
    print("Method                  MAE (RPS)   RMSE (RPS)")
    for name, values in metrics["test_metrics"].items():
        print(
            f"{name:24s} {values['mae_rps']:.6f}    "
            f"{values['rmse_rps']:.6f}"
        )
    for name, path in artifact_paths.items():
        print(f"{name}: {path.relative_to(ROOT)}")
    print("Artifact validation: passed")


if __name__ == "__main__":
    main()
