"""Dependency-free inference for the versioned hello workload model."""

import argparse
import json
import math
from pathlib import Path
from statistics import fmean

SAMPLE_SECONDS = 5
HORIZON_SECONDS = 30
WINDOW = 6
FEATURES = ("current_rps", "lag_1_rps", "lag_3_rps", "mean_6_rps", "trend_6_rps_per_second")


def features(observed_rates):
    """Use exactly six consecutive observations ordered oldest to newest."""
    if len(observed_rates) != WINDOW:
        raise ValueError(f"Expected {WINDOW} consecutive request rates")
    rates = tuple(float(rate) for rate in observed_rates)
    if any(not math.isfinite(rate) or rate < 0 for rate in rates):
        raise ValueError("Every observed rate must be finite and nonnegative")
    return (
        rates[-1], rates[-2], rates[-4], fmean(rates),
        (rates[-1] - rates[0]) / ((WINDOW - 1) * SAMPLE_SECONDS),
    )


def predict(model, observed_rates):
    """Return a clipped 30-second forecast from the latest observed service rates."""
    if (model["schema_version"] != 1 or tuple(model["feature_order"]) != FEATURES
            or model["sampling_interval_seconds"] != SAMPLE_SECONDS
            or model["prediction_horizon_seconds"] != HORIZON_SECONDS):
        raise ValueError("Unsupported model schema or sampling contract")
    scaler = model["preprocessing"]
    scaled = ((value - mean) / scale for value, mean, scale in
              zip(features(observed_rates), scaler["mean"], scaler["scale"], strict=True))
    estimate = model["intercept"] + sum(coef * value for coef, value in
                                         zip(model["coefficients"], scaled, strict=True))
    if not math.isfinite(estimate):
        raise ValueError("Model returned a nonfinite prediction")
    return max(0.0, estimate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("rates", type=float, nargs=WINDOW, metavar="observed_rate")
    args = parser.parse_args()
    model = json.loads(args.model.read_text(encoding="utf-8"))
    print(json.dumps({"predicted_offered_rps": predict(model, args.rates)}))


if __name__ == "__main__":
    main()
