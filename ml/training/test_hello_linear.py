import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from ml.forecast_runtime import FEATURES, features, predict
from ml.training.train_hello_linear import WORKLOADS, evaluate, fit, load_batches, load_run, score


def fixture_run(batch, workload, shift):
    folder = batch / workload
    folder.mkdir(parents=True)
    run_id = f"{batch.name}-{workload}"
    manifest = dict(valid=True, endpoint="/api/hello", sample_interval_seconds=5,
                    duration_seconds=180, workload=workload, run_id=run_id, rows=36)
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with (batch / f"{workload}-traffic.csv").open("w", newline="") as stream:
        fields = ["timestamp_utc", "run_id", "target_endpoint", "workload", "replica_count",
                  "actual_rps", "offered_rps"]
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for index in range(36):
            writer.writerow(dict(timestamp_utc=(start + timedelta(seconds=5 * index)).isoformat(),
                                 run_id=run_id, target_endpoint="/api/hello", workload=workload,
                                 replica_count=1, actual_rps=index + shift, offered_rps=index + shift + 2))


class HelloLinearTests(unittest.TestCase):
    def test_feature_order_and_trend(self):
        self.assertEqual(features([5, 6, 7, 8, 9, 10]), (10, 9, 7, 7.5, 0.2))
        for invalid in ([1, 2], [1, 2, 3, 4, 5, float("nan")], [-1, 1, 2, 3, 4, 5]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                features(invalid)

    def test_alignment_and_validity_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            batch = Path(folder) / "b1"
            fixture_run(batch, "ramp-up", 10)
            records, evidence = load_run(batch, "ramp-up")
            self.assertEqual(len(records), 25)
            first = records[0]
            self.assertEqual(first["observed"], (10, 11, 12, 13, 14, 15))
            self.assertEqual(first["actual"], 23)
            self.assertEqual(first["target_throughput"], 21)
            self.assertEqual(evidence["eligible_examples"], 25)
            path = batch / "ramp-up" / "manifest.json"
            manifest = json.loads(path.read_text())
            manifest["valid"] = False
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "not a validated"):
                load_run(batch, "ramp-up")

    def test_independent_batches_and_json_parity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for label, shift in (("b1", 10), ("b2", 20)):
                batch = root / label
                for workload in WORKLOADS:
                    fixture_run(batch, workload, shift)
                (batch / "configuration.json").write_text(json.dumps(
                    dict(profile="demo", replicas=1, autoscaling=False, scrape_interval_seconds=5,
                         git_sha="fixture", cgroup_cpu_quota=20000, cgroup_cpu_period=100000,
                         cgroup_memory_bytes=256 * 1024**2)
                ))
            train, test, _, held_out = load_batches(root, None)
            self.assertEqual(held_out, "b2")
            self.assertEqual(len(train), 100)
            self.assertEqual(len(test), 100)
            self.assertTrue({row["run_id"] for row in train}.isdisjoint({row["run_id"] for row in test}))
            estimator, bundle = fit(train, "fixture")
            self.assertEqual(bundle["preprocessing"]["mean"][0], 27)
            restored = json.loads(json.dumps(bundle))
            predictions = evaluate(estimator, restored, test)
            self.assertAlmostEqual(predictions[0]["linear_regression"], 33.0)

    def test_insufficient_batches_fail(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, "independent"):
            load_batches(Path(folder), None)

    def test_r2_undefined_for_constant_target_and_inference_clips(self):
        self.assertIsNone(score([3, 3], [2, 4])["r2"])
        model = dict(schema_version=1, feature_order=FEATURES, sampling_interval_seconds=5,
                     prediction_horizon_seconds=30, preprocessing=dict(mean=[0]*5, scale=[1]*5),
                     coefficients=[0]*5, intercept=-5)
        self.assertEqual(predict(model, [1, 2, 3, 4, 5, 6]), 0)
