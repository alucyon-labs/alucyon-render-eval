"""Deterministic paired evaluation harness for UE5 cooked rendering benchmarks."""

from .evaluator import (
    compute_run_stats,
    evaluate_paired_runs,
    evaluate_suite,
    evaluate_visual_manifest,
    load_frame_times,
)

__all__ = [
    "compute_run_stats",
    "evaluate_paired_runs",
    "evaluate_suite",
    "evaluate_visual_manifest",
    "load_frame_times",
]
