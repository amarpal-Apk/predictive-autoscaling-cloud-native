import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
import forecast_constant_10m as forecast


class ForecastTests(unittest.TestCase):
    def test_validated_capture_and_chronological_splits(self):
        rows, validation = forecast.load_and_validate(
            forecast.DEFAULT_DATASET, forecast.DEFAULT_VALIDATION_REPORT
        )
        self.assertTrue(validation["passed"])
        examples = forecast.build_examples(rows)
        self.assertGreater(len(examples), 20)
        splits, _, _ = forecast.split_examples(examples, len(rows))
        self.assertLess(splits["train"][-1]["row_index"], splits["validation"][0]["row_index"])
        self.assertLess(splits["validation"][-1]["row_index"], splits["test"][0]["row_index"])

    def test_ridge_solves_a_small_system(self):
        self.assertEqual(forecast.solve_linear_system([[2, 0], [0, 3]], [4, 9]), [2, 3])
