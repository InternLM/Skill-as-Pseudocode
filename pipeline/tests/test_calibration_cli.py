"""CLI integration tests for calibration with absent/present negative controls."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parents[1]
CALIBRATE = PIPELINE_DIR / "calibrate.py"


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class CalibrationCliMissingControlsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / "library"
        self.neg = self.root / "negative_controls"
        profiles = [
            {"candidate_id": "cand-1", "evidence_profile": {
                "binding_rate": 1.0, "coverage": 1.0,
                "replacement_rate": 1.0, "risk": 0.0}},
            {"candidate_id": "cand-2", "evidence_profile": {
                "binding_rate": 0.7, "coverage": 0.6,
                "replacement_rate": 0.5, "risk": 0.1}},
        ]
        write_json(self.lib / "evidence_reports.json", profiles)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, with_gold=False, with_negatives=False):
        args = [
            sys.executable, str(CALIBRATE),
            "--lib-dir", str(self.lib),
            "--negative-controls-dir", str(self.neg),
        ]
        if with_gold:
            gold_path = self.lib / "gold_calibration.json"
            write_json(gold_path, [
                {"candidate_id": "cand-1", "gold_decision": "accept"},
                {"candidate_id": "cand-2", "gold_decision": "reject"},
            ])
            args += ["--gold", str(gold_path)]
        if with_negatives:
            write_json(self.neg / "evidence_reports.json", [
                {"candidate_id": "neg-1", "evidence_profile": {
                    "binding_rate": 1.0, "coverage": 1.0,
                    "replacement_rate": 1.0, "risk": 0.0}},
                {"candidate_id": "neg-2", "evidence_profile": {
                    "binding_rate": 0.0, "coverage": 0.0,
                    "replacement_rate": 0.0, "risk": 1.0}},
            ])
        return subprocess.run(
            args, cwd=PIPELINE_DIR, capture_output=True, text=True, check=False
        )

    def test_no_controls_no_gold_does_not_emit_policy_or_stale_policy(self):
        out = self.lib / "calibration"
        out.mkdir(parents=True)
        stale = out / "policy_calibrated.json"
        stale.write_text('{"stale": true}')
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertFalse(stale.exists())
        report = json.loads((out / "calibration_report.json").read_text())
        self.assertFalse(report["fp_assessed"])
        self.assertIsNone(report["best_policy_dict"])
        self.assertIsNone(report["best_fp_rate"])
        self.assertIn("UNASSESSED", (out / "calibration_report.txt").read_text())

    def test_gold_without_controls_selects_policy_but_does_not_certify_fp(self):
        proc = self.run_cli(with_gold=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = self.lib / "calibration"
        report = json.loads((out / "calibration_report.json").read_text())
        self.assertFalse(report["fp_assessed"])
        self.assertIsNone(report["best_fp_rate"])
        self.assertIsNone(report["fp_constraint_satisfied"])
        self.assertTrue((out / "policy_calibrated.json").exists())
        self.assertIn("UNASSESSED", (out / "calibration_report.txt").read_text())

    def test_measured_controls_produce_numeric_fp_results(self):
        proc = self.run_cli(with_gold=True, with_negatives=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = self.lib / "calibration"
        report = json.loads((out / "calibration_report.json").read_text())
        self.assertTrue(report["fp_assessed"])
        self.assertIsInstance(report["best_fp_rate"], (int, float))
        curve = json.loads((out / "operating_curve.json").read_text())
        self.assertTrue(curve)
        self.assertTrue(all(row["fp_auto"] is not None for row in curve))


if __name__ == "__main__":
    unittest.main()
