"""Fit a lightweight 30-second offered-rate forecast using validated hello batches."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.forecast_runtime import FEATURES, HORIZON_SECONDS, SAMPLE_SECONDS, WINDOW, features, predict

WORKLOADS = ("constant", "ramp-up", "spike", "periodic")
METHODS = ("persistence", "moving_average", "linear_regression")
HORIZON = HORIZON_SECONDS // SAMPLE_SECONDS


def load_run(batch, workload):
    dataset = batch / f"{workload}-traffic.csv"
    manifest = json.loads((batch / workload / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["valid"] is not True or manifest["endpoint"] != "/api/hello"
            or manifest["sample_interval_seconds"] != SAMPLE_SECONDS
            or manifest["duration_seconds"] != 180 or manifest["workload"] != workload):
        raise ValueError(f"{dataset} is not a validated 180-second hello run")
    with dataset.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != manifest["rows"] or len(rows) != 180 // SAMPLE_SECONDS:
        raise ValueError(f"{dataset} has an unexpected row count")

    run_id = manifest["run_id"]
    stamps = [datetime.fromisoformat(row["timestamp_utc"]) for row in rows]
    if (any(stamp.utcoffset() != timezone.utc.utcoffset(None) for stamp in stamps)
            or any((b - a).total_seconds() != SAMPLE_SECONDS for a, b in zip(stamps, stamps[1:]))
            or any(row["run_id"] != run_id or row["workload"] != workload
                   or row["target_endpoint"] != "/api/hello" or float(row["replica_count"]) != 1
                   for row in rows)):
        raise ValueError(f"{dataset} contains mixed runs, non-UTC timestamps or a sampling gap")

    records = []
    for index in range(WINDOW - 1, len(rows) - HORIZON):
        history = rows[index - WINDOW + 1:index + 1]
        target = rows[index + HORIZON]
        if any(not row["actual_rps"] for row in history) or not target["offered_rps"]:
            continue
        observed = tuple(float(row["actual_rps"]) for row in history)
        actual = float(target["offered_rps"])
        if not math.isfinite(actual) or actual < 0:
            raise ValueError(f"{dataset} contains an invalid label")
        records.append(dict(
            batch=batch.name, run_id=run_id, workload=workload, origin=rows[index]["timestamp_utc"],
            target_timestamp=target["timestamp_utc"], observed=observed, features=features(observed),
            actual=actual, target_throughput=float(target["actual_rps"]) if target["actual_rps"] else None,
        ))
    if len(records) < 2:
        raise ValueError(f"{dataset} has insufficient eligible examples. Collect more independent runs.")
    return records, dict(run_id=run_id, rows=len(rows), eligible_examples=len(records),
                         sha256=hashlib.sha256(dataset.read_bytes()).hexdigest())


def load_batches(root, test_batch):
    batches = sorted(p for p in root.iterdir() if p.is_dir() and (p / "configuration.json").is_file())
    if len(batches) < 2:
        raise ValueError("Two complete independent hello batches are required. Collect another batch.")
    if test_batch is None:
        test_batch = batches[-1].name
    if test_batch not in {batch.name for batch in batches}:
        raise ValueError(f"Unknown test batch: {test_batch}")

    train, test, evidence, seen_runs = [], [], {}, set()
    revision = None
    for batch in batches:
        config = json.loads((batch / "configuration.json").read_text(encoding="utf-8"))
        if (config["profile"] != "demo" or config["replicas"] != 1 or config["autoscaling"] is not False
                or config["scrape_interval_seconds"] != SAMPLE_SECONDS
                or config["cgroup_cpu_quota"] * 5 != config["cgroup_cpu_period"]
                or config["cgroup_memory_bytes"] != 256 * 1024**2):
            raise ValueError(f"{batch} uses an incompatible workload configuration")
        if revision is None:
            revision = config["git_sha"]
        elif config["git_sha"] != revision:
            raise ValueError("Train and test batches must use the same Order Service revision")
        evidence[batch.name] = {}
        for workload in WORKLOADS:
            records, details = load_run(batch, workload)
            if details["run_id"] in seen_runs:
                raise ValueError(f"Repeated run ID: {details['run_id']}")
            seen_runs.add(details["run_id"])
            evidence[batch.name][workload] = details
            (test if batch.name == test_batch else train).extend(records)
    return train, test, evidence, test_batch


def score(actual, estimate):
    return dict(samples=len(actual), mae_rps=float(mean_absolute_error(actual, estimate)),
                rmse_rps=float(root_mean_squared_error(actual, estimate)),
                r2=None if len(actual) < 2 or np.ptp(actual) == 0 else float(r2_score(actual, estimate)))


def fit(records, version):
    x = np.array([row["features"] for row in records])
    y = [row["actual"] for row in records]
    trained = make_pipeline(StandardScaler(), LinearRegression()).fit(x, y)
    scaler, regressor = trained.steps[0][1], trained.steps[1][1]
    bundle = dict(
        schema_version=1, model_version=version, model_type="linear_regression",
        coefficients=regressor.coef_.tolist(), intercept=float(regressor.intercept_),
        feature_order=list(FEATURES), preprocessing=dict(mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist()),
        sampling_interval_seconds=SAMPLE_SECONDS, prediction_horizon_seconds=HORIZON_SECONDS,
        target="offered_rps", input="prometheus_actual_rps", minimum_prediction=0,
    )
    return trained, bundle


def evaluate(trained, bundle, records):
    linear = np.maximum(trained.predict(np.array([row["features"] for row in records])), 0)
    portable = [predict(bundle, row["observed"]) for row in records]
    np.testing.assert_allclose(portable, linear, rtol=1e-10, atol=1e-10)
    predictions = []
    for row, estimate in zip(records, portable, strict=True):
        predictions.append(dict(
            batch=row["batch"], run_id=row["run_id"], workload=row["workload"], origin_utc=row["origin"],
            target_utc=row["target_timestamp"], actual_offered_rps=row["actual"],
            observed_throughput_at_target_rps=row["target_throughput"],
            persistence=row["features"][0], moving_average=row["features"][3],
            linear_regression=estimate,
        ))
    return predictions


def metrics_for(rows):
    return {method: score([r["actual_offered_rps"] for r in rows], [r[method] for r in rows])
            for method in METHODS}


def plot(rows, output):
    figure, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for axis, workload in zip(axes.flat, WORKLOADS, strict=True):
        subset = [row for row in rows if row["workload"] == workload]
        timestamps = [datetime.fromisoformat(row["target_utc"]) for row in subset]
        elapsed = [(stamp - timestamps[0]).total_seconds() for stamp in timestamps]
        for method, label, style in (
            ("actual_offered_rps", "Offered (target)", "-"),
            ("persistence", "Persistence", ":"),
            ("moving_average", "Moving average", "-."),
            ("linear_regression", "Linear regression", "--"),
        ):
            axis.plot(elapsed, [row[method] for row in subset], style, label=label)
        axis.set(title=workload.title(), xlabel="Seconds after first scored target", ylabel="Requests/s")
    axes.flat[0].legend(fontsize=8)
    figure.suptitle("30-second offered-rate forecasts on independent hello workloads")
    figure.savefig(output, dpi=140)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory for this training run")
    parser.add_argument("--version", required=True)
    parser.add_argument("--test-batch", help="Whole held-out batch. Defaults to last batch ID in sorted order.")
    args = parser.parse_args()

    train, test, evidence, test_batch = load_batches(args.dataset_root, args.test_batch)
    trained, bundle = fit(train, args.version)
    # Round-trip the exact JSON representation before evaluating portable inference.
    encoded = json.dumps(bundle, indent=2, allow_nan=False) + "\n"
    predictions = evaluate(trained, json.loads(encoded), test)
    pooled = metrics_for(predictions)
    report = dict(
        model_version=args.version, test_batch=test_batch,
        train_batches=sorted({row["batch"] for row in train}),
        train_examples=len(train), evidence=evidence, target=bundle["target"], input=bundle["input"],
        pooled=pooled, by_workload={
            workload: metrics_for([row for row in predictions if row["workload"] == workload])
            for workload in WORKLOADS
        }, inference_parity=True, sklearn_version=sklearn.__version__, numpy_version=np.__version__,
        source_sha256={
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__), Path(__file__).resolve().parents[1] / "forecast_runtime.py")
        },
    )
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "model.json").write_text(encoded, encoding="utf-8")
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    with (args.output / "predictions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, predictions[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(predictions)
    plot(predictions, args.output / "actual-vs-predicted.png")
    comparison = ["# Held-out hello workload comparison", "", f"Test batch: `{test_batch}`.", "",
                  "| Model | MAE (RPS) | RMSE (RPS) | R² |", "| --- | ---: | ---: | ---: |"]
    for method, values in pooled.items():
        r2 = "undefined" if values["r2"] is None else f"{values['r2']:.3f}"
        comparison.append(f"| {method} | {values['mae_rps']:.3f} | {values['rmse_rps']:.3f} | {r2} |")
    comparison += ["", "Inputs are historical measured service throughput. Labels are controlled offered rates 30 seconds ahead.",
                   "The holdout is one independent batch. Saturated throughput cannot identify unseen excess demand."]
    (args.output / "comparison.md").write_text("\n".join(comparison) + "\n", encoding="utf-8")
    print(json.dumps(pooled, indent=2))


if __name__ == "__main__":
    main()
