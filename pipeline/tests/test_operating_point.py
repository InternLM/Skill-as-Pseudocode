"""Regression tests for missing negative-control calibration evidence."""
import sys
import unittest
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE_DIR))

from sap_core.operating_point import calibrate_policy, build_operating_curve


class MissingNegativeControlTests(unittest.TestCase):
    def setUp(self):
        self.profiles = [
            {"binding_rate": 1.0, "coverage": 1.0, "replacement_rate": 1.0, "risk": 0.0},
            {"binding_rate": 0.6, "coverage": 0.4, "replacement_rate": 0.3, "risk": 0.1},
        ]

    def test_missing_controls_are_unassessed_not_zero(self):
        result = calibrate_policy(self.profiles, negative_profiles=None)
        self.assertFalse(result["fp_assessed"])
        self.assertIsNone(result["best_fp_rate"])
        self.assertIsNone(result["fp_constraint_satisfied"])
        self.assertTrue(all(row["fp_auto"] is None for row in result["grid_results"]))
        self.assertIsNone(result["best_policy"])

    def test_empty_controls_are_unassessed_not_zero(self):
        result = calibrate_policy(self.profiles, negative_profiles=[])
        self.assertFalse(result["fp_assessed"])
        self.assertIsNone(result["best_fp_rate"])
        self.assertIsNone(result["best_policy"])

    def test_gold_can_select_operating_point_without_certifying_fp_constraint(self):
        result = calibrate_policy(
            self.profiles,
            gold_labels=["accept", "reject"],
            negative_profiles=[],
        )
        self.assertIsNotNone(result["best_policy"])
        self.assertFalse(result["fp_assessed"])
        self.assertIsNone(result["best_fp_rate"])
        self.assertIsNone(result["fp_constraint_satisfied"])

    def test_measured_controls_produce_numeric_fp_rate(self):
        negatives = [
            {"binding_rate": 1.0, "coverage": 1.0, "replacement_rate": 1.0, "risk": 0.0},
            {"binding_rate": 0.0, "coverage": 0.0, "replacement_rate": 0.0, "risk": 1.0},
        ]
        result = calibrate_policy(self.profiles, negative_profiles=negatives)
        self.assertTrue(result["fp_assessed"])
        self.assertIsInstance(result["best_fp_rate"], float)
        self.assertIsNotNone(result["fp_constraint_satisfied"])

    def test_operating_curve_keeps_missing_fp_unassessed(self):
        curve = build_operating_curve(self.profiles, negative_profiles=[])
        self.assertTrue(curve)
        self.assertTrue(all(row["fp_auto"] is None for row in curve))


    def test_fp_constraint_uses_unrounded_rate(self):
        # 151 / 3000 = 5.0333...%; rounding to 3 decimals gives 0.050
        # and would incorrectly pass a 5% constraint.
        positive = {
            "binding_rate": 1.0, "coverage": 1.0,
            "replacement_rate": 1.0, "risk": 0.0,
        }
        negative = {
            "binding_rate": 0.0, "coverage": 0.0,
            "replacement_rate": 0.0, "risk": 1.0,
        }
        result = calibrate_policy(
            profiles=[positive],
            negative_profiles=[positive] * 151 + [negative] * 2849,
            fp_target=0.05,
            auto_thresh_grid=[0.30],
            review_thresh_grid=[0.10],
        )
        self.assertAlmostEqual(result["best_fp_rate"], 151 / 3000)
        self.assertGreater(result["best_fp_rate"], 0.05)
        self.assertFalse(result["fp_constraint_satisfied"])
        self.assertEqual(result["feasible_count"], 0)


if __name__ == "__main__":
    unittest.main()
