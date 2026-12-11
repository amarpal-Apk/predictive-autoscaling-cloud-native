"""Causal features for the legacy five-second Prometheus workload datasets."""

import hashlib

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin

WORKLOADS = ("constant", "ramp-up", "spike", "periodic")
METRICS = ("request_rate_rps", "p95_latency_ms", "jvm_memory_mb", "total_requests")
RATE = METRICS[0]
HORIZON_STEPS = 6
HORIZON_SECONDS = 30
LAGS = (1, 3, 6)
WINDOWS = (3, 6)
RATE_FEATURES = (
    RATE,
    *(f"rate_lag_{lag}" for lag in LAGS),
    *(f"rate_{stat}_{window}" for window in WINDOWS for stat in ("mean", "std")),
)
FEATURES = (*RATE_FEATURES, "p95_latency_ms", "jvm_memory_mb", "counter_rps")


class PersistenceRegressor(RegressorMixin, BaseEstimator):
    """Predict that the latest observed rate persists to the target time."""

    def fit(self, features, target):
        return self

    def predict(self, features):
        return features[RATE].to_numpy()


def preprocess(raw, workload):
    required = {"timestamp_utc", "experiment", *METRICS}
    if missing := required.difference(raw.columns):
        raise ValueError(f"{workload}: missing columns {sorted(missing)}")
    if raw.empty or not raw["experiment"].eq(workload).all():
        raise ValueError(f"{workload}: empty input or unexpected workload labels")

    frame = raw.loc[:, ["timestamp_utc", "experiment", *METRICS]].copy()
    timestamps = frame["timestamp_utc"].astype("string")
    if not timestamps.str.contains(r"(?:Z|[+]00:00)$", na=False).all():
        raise ValueError(f"{workload}: timestamps must explicitly identify UTC")
    frame["timestamp_utc"] = pd.to_datetime(timestamps, utc=True, format="ISO8601")
    if frame["timestamp_utc"].duplicated().any() or not frame["timestamp_utc"].is_monotonic_increasing:
        raise ValueError(f"{workload}: timestamps must be strictly increasing")

    invalid_counts = {}
    for metric in METRICS:
        original = frame[metric]
        numeric = pd.to_numeric(original, errors="coerce")
        valid = numeric.where(np.isfinite(numeric) & (numeric >= 0))
        invalid_counts[metric] = int((original.notna() & valid.isna()).sum())
        frame[metric] = valid

    interval = frame["timestamp_utc"].diff().dt.total_seconds()
    counter_delta = frame["total_requests"].diff()
    off_cadence = interval.notna() & ~interval.between(4, 6)
    reset = counter_delta.lt(0)
    frame["segment"] = (off_cadence | reset).cumsum()
    frame["counter_rps"] = counter_delta.where(interval.between(4, 6) & ~reset).div(interval)
    quality = {
        "rows": len(frame),
        "first_utc": frame["timestamp_utc"].iloc[0].isoformat(),
        "last_utc": frame["timestamp_utc"].iloc[-1].isoformat(),
        "median_interval_seconds": float(interval.median()) if len(frame) > 1 else None,
        "missing_or_invalid": {metric: int(frame[metric].isna().sum()) for metric in METRICS},
        "invalid_nonempty": invalid_counts,
        "off_cadence_breaks": int(off_cadence.sum()),
        "counter_resets": int(reset.sum()),
        "missing_counter_rate": int(frame["counter_rps"].isna().sum()),
        "segments": frame.groupby("segment").size().tolist(),
    }
    return frame, quality


def make_features(frame):
    """Create features at the observation time, using only that segment's history."""
    features = frame.copy()
    rate = features.groupby("segment", sort=False)[RATE]
    for lag in LAGS:
        features[f"rate_lag_{lag}"] = rate.shift(lag)
    for window in WINDOWS:
        features[f"rate_mean_{window}"] = rate.transform(lambda s: s.rolling(window).mean())
        features[f"rate_std_{window}"] = rate.transform(lambda s: s.rolling(window).std(ddof=0))
    return features


def make_examples(frame):
    """Pair historical features with an observed target approximately 30 seconds later."""
    examples = make_features(frame)
    segments = examples.groupby("segment", sort=False)
    examples["target_timestamp_utc"] = segments["timestamp_utc"].shift(-HORIZON_STEPS)
    examples["actual_rps"] = segments[RATE].shift(-HORIZON_STEPS)
    horizon = (examples["target_timestamp_utc"] - examples["timestamp_utc"]).dt.total_seconds()
    examples["horizon_seconds"] = horizon
    eligible = (
        examples[list(RATE_FEATURES)].notna().all(axis=1)
        & examples["actual_rps"].notna()
        & horizon.between(HORIZON_SECONDS - 2, HORIZON_SECONDS + 2)
    )
    return examples.loc[eligible].reset_index(drop=True)


def load_examples(dataset_dir):
    datasets, quality = [], {}
    for workload in WORKLOADS:
        path = dataset_dir / f"{workload}-traffic.csv"
        frame, details = preprocess(pd.read_csv(path), workload)
        examples = make_examples(frame)
        if len(examples) < 2:
            raise ValueError(f"{path}: insufficient eligible examples for evaluation")
        datasets.append(examples)
        quality[workload] = {
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            **details,
            "eligible_examples": len(examples),
            "excluded_rows": len(frame) - len(examples),
            "realized_horizon_seconds": {
                "min": float(examples["horizon_seconds"].min()),
                "max": float(examples["horizon_seconds"].max()),
            },
        }
    return pd.concat(datasets, ignore_index=True), quality
