import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from ml.training.train_workload import DEVELOPMENT, TEST, evaluate, fit_model, scores
from ml.training.workload import RATE, load_examples, make_examples, make_features, preprocess

DATASETS = Path(__file__).resolve().parents[2] / "experiments" / "datasets"


def observations():
    return pd.DataFrame(
        {
            "timestamp_utc": pd.date_range("2026-01-01", periods=30, freq="5s", tz="UTC")
            .strftime("%Y-%m-%dT%H:%M:%SZ"),
            "experiment": "constant",
            RATE: np.arange(30, dtype=float),
            "p95_latency_ms": 2.0,
            "jvm_memory_mb": 120.0,
            "total_requests": np.arange(30, dtype=float) * 5,
        }
    )


class WorkloadTests(unittest.TestCase):
    def test_features_only_use_present_and_past(self):
        raw = observations()
        original = make_features(preprocess(raw, "constant")[0])
        raw.loc[11:, RATE] = 999
        changed = make_features(preprocess(raw, "constant")[0])
        pd.testing.assert_frame_equal(original.iloc[:11], changed.iloc[:11])
        self.assertEqual(original.loc[10, "rate_lag_6"], 4)
        self.assertEqual(original.loc[10, "rate_mean_3"], 9)

    def test_target_is_six_samples_ahead(self):
        examples = make_examples(preprocess(observations(), "constant")[0])
        self.assertEqual(len(examples), 18)
        self.assertEqual(examples.iloc[0]["actual_rps"], 12)
        self.assertTrue((examples["horizon_seconds"] == 30).all())

    def test_gaps_and_counter_resets_split_windows(self):
        raw = observations().drop(index=12).reset_index(drop=True)
        raw.loc[20:, "total_requests"] -= 100
        frame, quality = preprocess(raw, "constant")
        self.assertEqual(quality["off_cadence_breaks"], 1)
        self.assertEqual(quality["counter_resets"], 1)
        self.assertEqual(quality["segments"], [12, 8, 9])
        self.assertTrue(frame.loc[[12, 20], "counter_rps"].isna().all())
        self.assertEqual(frame.loc[21, "counter_rps"], 1)
        self.assertTrue(make_examples(frame).empty)

    def test_missing_metrics_do_not_turn_into_zero_or_targets(self):
        raw = observations()
        raw.loc[12, RATE] = np.nan
        raw.loc[8, "total_requests"] = np.nan
        raw.loc[7, "p95_latency_ms"] = np.inf
        frame, quality = preprocess(raw, "constant")
        self.assertEqual(quality["missing_or_invalid"][RATE], 1)
        self.assertEqual(quality["invalid_nonempty"]["p95_latency_ms"], 1)
        self.assertTrue(frame.loc[[8, 9], "counter_rps"].isna().all())
        examples = make_examples(frame)
        self.assertFalse(examples["actual_rps"].isna().any())
        self.assertFalse((examples["actual_rps"] == 12).any())
        self.assertTrue(examples["p95_latency_ms"].isna().any())

    def test_rejects_duplicate_timestamps_and_missing_required_column(self):
        raw = observations()
        raw.loc[1, "timestamp_utc"] = raw.loc[0, "timestamp_utc"]
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            preprocess(raw, "constant")
        with self.assertRaisesRegex(ValueError, "missing columns"):
            preprocess(raw.drop(columns=RATE), "constant")

    def test_imputer_uses_training_data_and_preserves_empty_feature(self):
        frame = make_examples(preprocess(observations(), "constant")[0])
        frame["p95_latency_ms"] = np.nan
        model = fit_model("linear_regression", frame)
        imputer = model.named_steps["simpleimputer"]
        transformed = imputer.transform(frame.loc[:, imputer.feature_names_in_])
        self.assertEqual(transformed.shape[1], len(imputer.feature_names_in_))
        self.assertTrue(np.isfinite(transformed).all())

    def test_final_workload_cannot_affect_model_selection_or_predictions(self):
        examples, _ = load_examples(DATASETS)
        report, predictions, _ = evaluate(examples)
        examples.loc[examples["experiment"] == TEST, "actual_rps"] += 1000
        revised, revised_predictions, _ = evaluate(examples)
        self.assertEqual(report["selected_model"], revised["selected_model"])
        self.assertEqual(report["validation_folds"], revised["validation_folds"])
        pd.testing.assert_frame_equal(
            predictions.drop(columns="actual_rps"), revised_predictions.drop(columns="actual_rps")
        )
        for name, fold in report["validation_folds"].items():
            self.assertEqual(set(fold["training_workloads"]), set(DEVELOPMENT) - {name})
        self.assertNotEqual(report["test_metrics"], revised["test_metrics"])

    def test_constant_target_has_undefined_r2(self):
        self.assertIsNone(scores([2, 2], [3, 1])["r2"])


if __name__ == "__main__":
    unittest.main()
