"""Unit and CLI tests for the paired UE5 rendering evaluation harness."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from harness.paired_eval import (
    compute_run_stats,
    evaluate_paired_runs,
    evaluate_suite,
    evaluate_visual_manifest,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "harness" / "fixtures"
VALID_SHA256 = "a" * 64


class FixtureSuiteTests(unittest.TestCase):
    def test_passing_120fps_fixture(self) -> None:
        report = evaluate_suite(FIXTURES_DIR / "passing_120fps")
        self.assertTrue(report["passed"])
        self.assertEqual(report["rejection_codes"], [])
        self.assertTrue(report["render_profile"]["valid"])
        summary = report["performance"]["summary"]
        self.assertEqual(summary["pair_count"], 5)
        self.assertLessEqual(summary["candidate_mean_ms"], 8.33)
        self.assertGreaterEqual(summary["candidate_mean_fps"], 120.0)
        self.assertEqual(summary["candidate_hard_stutter_total"], 0)
        self.assertTrue(report["visual"]["passed"])

    def test_rejected_async_df_spikes_fixture(self) -> None:
        report = evaluate_suite(FIXTURES_DIR / "rejected_async_df_spikes")
        self.assertFalse(report["passed"])
        self.assertEqual(
            report["rejection_codes"],
            ["REJECT_STUTTER_SPIKE", "REJECT_TARGET_NOT_MET"],
        )
        summary = report["performance"]["summary"]
        self.assertLess(summary["candidate_mean_ms"], summary["control_mean_ms"])
        self.assertLess(summary["candidate_p99_ms"], summary["control_p99_ms"])
        self.assertEqual(summary["control_hard_stutter_total"], 0)
        self.assertEqual(summary["candidate_hard_stutter_total"], 2)
        self.assertTrue(report["visual"]["passed"])

    def test_rejected_unwarmed_capture_fixture(self) -> None:
        report = evaluate_suite(FIXTURES_DIR / "rejected_unwarmed_capture")
        self.assertFalse(report["passed"])
        self.assertEqual(report["rejection_codes"], ["REJECT_WARMUP_TOO_SHORT"])
        self.assertTrue(report["performance"]["passed"])
        self.assertFalse(report["visual"]["passed"])
        self.assertEqual(report["visual"]["details"]["warmup_frames"], 29)


class GateUnitTests(unittest.TestCase):
    def test_compute_run_stats_deterministic(self) -> None:
        stats = compute_run_stats([8.0] * 98 + [17.5, 35.0])
        self.assertEqual(stats["frame_count"], 100)
        self.assertEqual(stats["soft_stutter_frames"], 2)
        self.assertEqual(stats["hard_stutter_frames"], 1)
        self.assertEqual(stats["p99_ms"], 17.5)
        self.assertEqual(stats["max_ms"], 35.0)

    def test_insufficient_pairs(self) -> None:
        control = [[10.0] * 20 for _ in range(3)]
        candidate = [[7.9] * 20 for _ in range(3)]
        result = evaluate_paired_runs(control, candidate, min_pairs=5)
        self.assertFalse(result["passed"])
        self.assertIn("REJECT_INSUFFICIENT_PAIRS", result["rejection_codes"])

    def test_mismatched_pair_counts(self) -> None:
        control = [[10.0] * 20 for _ in range(5)]
        candidate = [[7.9] * 20 for _ in range(4)]
        result = evaluate_paired_runs(control, candidate, min_pairs=5)
        self.assertFalse(result["passed"])
        self.assertIn("REJECT_INSUFFICIENT_PAIRS", result["rejection_codes"])

    def test_p99_regression(self) -> None:
        control = [[7.8] * 98 + [8.5, 8.6] for _ in range(5)]
        candidate = [[7.8] * 98 + [9.5, 9.6] for _ in range(5)]
        result = evaluate_paired_runs(control, candidate, max_p99_regression_ms=0.25)
        self.assertFalse(result["passed"])
        self.assertIn("REJECT_P99_REGRESSION", result["rejection_codes"])

    def test_visual_mixed_with_perf(self) -> None:
        manifest = {
            "captured_separately_from_perf": False,
            "camera_pose_matched": True,
            "route_speed_matched": True,
            "exposure_matched": True,
            "warmup_frames": 400,
            "captures": [{"name": "frame_01.png", "sha256": VALID_SHA256}],
        }
        result = evaluate_visual_manifest(manifest)
        self.assertFalse(result["passed"])
        self.assertEqual(result["rejection_codes"], ["REJECT_VISUAL_MIXED_WITH_PERF"])

    def test_visual_mismatch(self) -> None:
        manifest = {
            "captured_separately_from_perf": True,
            "camera_pose_matched": True,
            "route_speed_matched": False,
            "exposure_matched": True,
            "warmup_frames": 400,
            "captures": [{"name": "frame_01.png", "sha256": VALID_SHA256}],
        }
        result = evaluate_visual_manifest(manifest)
        self.assertFalse(result["passed"])
        self.assertEqual(result["rejection_codes"], ["REJECT_VISUAL_MISMATCH"])

    def test_missing_visual_evidence(self) -> None:
        manifest = {
            "captured_separately_from_perf": True,
            "camera_pose_matched": True,
            "route_speed_matched": True,
            "exposure_matched": True,
            "warmup_frames": 400,
            "captures": [{"name": "frame_01.png", "sha256": "bad-hash"}],
        }
        result = evaluate_visual_manifest(manifest)
        self.assertFalse(result["passed"])
        self.assertEqual(result["rejection_codes"], ["REJECT_MISSING_VISUAL_EVIDENCE"])

    def test_invalid_render_profile(self) -> None:
        import tempfile

        suite_dir = FIXTURES_DIR / "passing_120fps"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = json.loads((suite_dir / "manifest.json").read_text(encoding="utf-8"))
            manifest["render_profile"]["frame_generation"] = True
            # Copy relative CSV files into temp dir so paths resolve cleanly.
            for pair in manifest["pairs"]:
                for key in ("control", "candidate"):
                    dest = tmp_path / pair[key]
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text((suite_dir / pair[key]).read_text(encoding="utf-8"), encoding="utf-8")
            (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            report = evaluate_suite(tmp_path)
            self.assertFalse(report["passed"])
            self.assertFalse(report["render_profile"]["valid"])
            self.assertEqual(report["rejection_codes"], ["REJECT_INVALID_RENDER_PROFILE"])


class CLITests(unittest.TestCase):
    def _run_cli(self, suite_name: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "harness.paired_eval",
                "--suite",
                str(FIXTURES_DIR / suite_name),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_passing_exit_zero(self) -> None:
        proc = self._run_cli("passing_120fps")
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["rejection_codes"], [])

    def test_cli_rejected_exit_one(self) -> None:
        proc = self._run_cli("rejected_async_df_spikes")
        self.assertEqual(proc.returncode, 1, msg=proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertFalse(payload["passed"])
        self.assertIn("REJECT_STUTTER_SPIKE", payload["rejection_codes"])
        self.assertIn("REJECT_TARGET_NOT_MET", payload["rejection_codes"])


if __name__ == "__main__":
    unittest.main()
