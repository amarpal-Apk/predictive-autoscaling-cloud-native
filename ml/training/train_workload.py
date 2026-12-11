"""Select a 30-second workload predictor and score it on an untouched workload."""

import argparse
import hashlib
import json
import platform
from pathlib import Path
import re
import subprocess

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.pipeline import make_pipeline

from ml.training import workload
from ml.training.workload import FEATURES, HORIZON_SECONDS, WORKLOADS, PersistenceRegressor, load_examples

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
DEVELOPMENT = WORKLOADS[:-1]
TEST = WORKLOADS[-1]
METHODS = ("persistence", "linear_regression", "random_forest")


def fit_model(method, training):
    if method == "persistence":
        model = PersistenceRegressor()
    else:
        estimator = {
            "linear_regression": LinearRegression,
            "random_forest": lambda: RandomForestRegressor(
                n_estimators=80, max_depth=5, min_samples_leaf=4, random_state=42, n_jobs=1
            ),
        }[method]()
        model = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), estimator)
    x, y = training[list(FEATURES)], training["actual_rps"]
    if method == "persistence":
        return model.fit(x, y)
    # Equal total weight per workload despite different capture lengths.
    counts = training.groupby("experiment")["experiment"].transform("size")
    weights = len(training) / (training["experiment"].nunique() * counts)
    return model.fit(x, y, **{f"{model.steps[-1][0]}__sample_weight": weights})


def predict(model, frame):
    return np.maximum(model.predict(frame.loc[:, list(FEATURES)]), 0.0)


def scores(actual, predicted):
    return {
        "samples": len(actual),
        "mae_rps": float(mean_absolute_error(actual, predicted)),
        "rmse_rps": float(root_mean_squared_error(actual, predicted)),
        "r2": None if np.ptp(actual) == 0 else float(r2_score(actual, predicted)),
    }


def evaluate(examples):
    development = examples.loc[examples["experiment"].isin(DEVELOPMENT)]
    folds = {}
    for validation in DEVELOPMENT:
        training = development.loc[development["experiment"] != validation]
        held_out = development.loc[development["experiment"] == validation]
        folds[validation] = {
            "training_workloads": list(training["experiment"].unique()),
            "metrics": {
                method: scores(held_out["actual_rps"], predict(fit_model(method, training), held_out))
                for method in METHODS
            },
        }
    selection_mae = {
        method: float(np.mean([fold["metrics"][method]["mae_rps"] for fold in folds.values()]))
        for method in METHODS
    }
    selected = min(METHODS, key=selection_mae.__getitem__)
    # Selection is complete before building or scoring the final-test predictions.
    models = {method: fit_model(method, development) for method in METHODS}
    held_out = examples.loc[examples["experiment"] == TEST]
    predictions = held_out[
        ["experiment", "timestamp_utc", "target_timestamp_utc", "horizon_seconds", "actual_rps"]
    ].copy()
    for method, model in models.items():
        predictions[f"{method}_rps"] = predict(model, held_out)
    report = {
        "selection_metric": "mean of development workload MAEs, equally weighted",
        "development_workloads": list(DEVELOPMENT),
        "validation_folds": folds,
        "selection_mae_rps": selection_mae,
        "selected_model": selected,
        "test_workload": TEST,
        "test_metrics": {
            method: scores(predictions["actual_rps"], predictions[f"{method}_rps"])
            for method in METHODS
        },
    }
    return report, predictions, models[selected]


def plot_predictions(predictions, report, output):
    elapsed = (predictions["target_timestamp_utc"] - predictions["target_timestamp_utc"].iloc[0])
    seconds = elapsed.dt.total_seconds()
    figure, axes = plt.subplots(3, 1, sharex=True, figsize=(9, 7), layout="constrained")
    for axis, method in zip(axes, METHODS, strict=True):
        label = method.replace("_", " ").title()
        if method == report["selected_model"]:
            label += " (selected)"
        axis.plot(seconds, predictions["actual_rps"], color="#222222", label="Actual")
        axis.plot(seconds, predictions[f"{method}_rps"], color="#005b99", linestyle="--", label=label)
        axis.set_ylabel("Requests/s")
        axis.legend(loc="best")
    axes[-1].set_xlabel("Seconds since first scored target")
    figure.suptitle("30-second request-rate forecasts on the held-out periodic workload")
    figure.savefig(output, dpi=140)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, help="Unique UTC identifier YYYYMMDDTHHMMSSZ")
    parser.add_argument("--dataset-dir", type=Path, default=ROOT / "experiments" / "datasets")
    parser.add_argument("--output-root", type=Path, default=ROOT / "experiments" / "results")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", args.run_id):
        parser.error("--run-id must match YYYYMMDDTHHMMSSZ")
    output = args.output_root / f"workload-prediction-{args.run_id}"
    output.mkdir(parents=True, exist_ok=False)
    examples, quality = load_examples(args.dataset_dir)
    report, predictions, model = evaluate(examples)
    report.update(
        run_id=args.run_id,
        horizon_seconds=HORIZON_SECONDS,
        features=list(FEATURES),
        datasets=quality,
        base_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        source_sha256={
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__), Path(workload.__file__))
        },
        versions={
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit-learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "matplotlib": matplotlib.__version__,
        },
    )
    predictions.to_csv(output / "predictions.csv", index=False)
    plot_predictions(predictions, report, output / "actual-vs-predicted.png")
    joblib.dump(
        {
            "estimator": model,
            "method": report["selected_model"],
            "features": list(FEATURES),
            "horizon_seconds": HORIZON_SECONDS,
            "versions": report["versions"],
        },
        output / "model.joblib",
        compress=3,
    )
    (output / "metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"Selected {report['selected_model']} on development workloads")
    print(json.dumps(report["test_metrics"], indent=2))
    print(output)


if __name__ == "__main__":
    main()
