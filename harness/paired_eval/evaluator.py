"""Pure-stdlib evaluator for paired UE5 frame-time and visual-parity gates."""

from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path
from typing import Any

_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


def _nearest_rank_percentile(sorted_values: list[float], percentile: float) -> float:
    """Return the deterministic nearest-rank percentile for a non-empty sorted list."""
    if not sorted_values:
        raise ValueError("Cannot compute percentile of an empty sequence.")
    if not (0.0 < percentile <= 100.0):
        raise ValueError(f"Percentile must be in (0, 100], got {percentile}.")
    rank = math.ceil((percentile / 100.0) * len(sorted_values))
    index = max(0, min(len(sorted_values) - 1, rank - 1))
    return sorted_values[index]


def _round_ms(value: float) -> float:
    return round(value, 4)


def _round_fps(value: float) -> float:
    return round(value, 2)


def _parse_positive_float(raw: Any, source: Path, index: int) -> float:
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid frame time at {source} item {index}: {raw!r}") from exc
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"Frame time must be a finite positive number at {source} item {index}: {raw!r}")
    return value


def load_frame_times(path: Path) -> list[float]:
    """Load positive frame times (in ms) from a CSV or JSON file."""
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            raw_values = payload.get("frame_times_ms")
            if not isinstance(raw_values, list):
                raise ValueError(f"JSON object in {path} must contain a 'frame_times_ms' list.")
        elif isinstance(payload, list):
            raw_values = payload
        else:
            raise ValueError(f"JSON in {path} must be a list or an object with 'frame_times_ms'.")
        values = [_parse_positive_float(item, path, idx) for idx, item in enumerate(raw_values)]
    elif suffix == ".csv":
        values = []
        with path.open("r", encoding="utf-8", newline="") as handle:
            rows = [row for row in csv.reader(handle) if any(cell.strip() for cell in row)]
        if not rows:
            raise ValueError(f"CSV file {path} is empty.")

        header = [cell.strip().lower() for cell in rows[0]]
        if "frame_ms" in header:
            col_idx = header.index("frame_ms")
            data_rows = rows[1:]
        else:
            # Accept single-column headerless numeric CSVs.
            col_idx = 0
            try:
                float(rows[0][0].strip())
                data_rows = rows
            except ValueError as exc:
                raise ValueError(
                    f"CSV file {path} must have a 'frame_ms' header or a single numeric column."
                ) from exc

        for row_idx, row in enumerate(data_rows):
            if col_idx >= len(row):
                raise ValueError(f"Missing column {col_idx} at {path} row {row_idx + 1}.")
            values.append(_parse_positive_float(row[col_idx].strip(), path, row_idx))
    else:
        raise ValueError(f"Unsupported frame-time file format for {path} (expected .csv or .json).")

    if not values:
        raise ValueError(f"No frame times found in {path}.")
    return values


def compute_run_stats(
    frame_times_ms: list[float],
    stutter_soft_ms: float = 16.67,
    stutter_hard_ms: float = 33.0,
) -> dict[str, Any]:
    """Compute deterministic frame-time and stutter metrics for a single run."""
    if not frame_times_ms:
        raise ValueError("frame_times_ms must be non-empty.")

    cleaned = [float(v) for v in frame_times_ms]
    for idx, val in enumerate(cleaned):
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"Frame time at index {idx} must be finite and > 0, got {val!r}.")

    ordered = sorted(cleaned)
    mean_ms = statistics.fmean(ordered)
    median_ms = statistics.median(ordered)
    p95_ms = _nearest_rank_percentile(ordered, 95.0)
    p99_ms = _nearest_rank_percentile(ordered, 99.0)
    max_ms = ordered[-1]
    soft_stutter = sum(1 for val in ordered if val > stutter_soft_ms)
    hard_stutter = sum(1 for val in ordered if val > stutter_hard_ms)

    return {
        "frame_count": len(ordered),
        "mean_ms": _round_ms(mean_ms),
        "median_ms": _round_ms(median_ms),
        "p95_ms": _round_ms(p95_ms),
        "p99_ms": _round_ms(p99_ms),
        "max_ms": _round_ms(max_ms),
        "mean_fps": _round_fps(1000.0 / mean_ms),
        "soft_stutter_frames": soft_stutter,
        "hard_stutter_frames": hard_stutter,
    }


def evaluate_paired_runs(
    control_runs: list[list[float]],
    candidate_runs: list[list[float]],
    target_ms: float = 8.33,
    min_pairs: int = 5,
    stutter_soft_ms: float = 16.67,
    stutter_hard_ms: float = 33.0,
    max_p99_regression_ms: float = 0.25,
) -> dict[str, Any]:
    """Evaluate paired control vs. candidate frame-time runs against regression gates."""
    codes: set[str] = set()
    pair_count = min(len(control_runs), len(candidate_runs))

    if len(control_runs) != len(candidate_runs) or pair_count < min_pairs:
        codes.add("REJECT_INSUFFICIENT_PAIRS")

    pairs_report: list[dict[str, Any]] = []
    ctrl_means: list[float] = []
    cand_means: list[float] = []
    ctrl_p99s: list[float] = []
    cand_p99s: list[float] = []
    ctrl_soft_total = 0
    cand_soft_total = 0
    ctrl_hard_total = 0
    cand_hard_total = 0

    for idx in range(pair_count):
        ctrl_stats = compute_run_stats(
            control_runs[idx],
            stutter_soft_ms=stutter_soft_ms,
            stutter_hard_ms=stutter_hard_ms,
        )
        cand_stats = compute_run_stats(
            candidate_runs[idx],
            stutter_soft_ms=stutter_soft_ms,
            stutter_hard_ms=stutter_hard_ms,
        )
        ctrl_means.append(ctrl_stats["mean_ms"])
        cand_means.append(cand_stats["mean_ms"])
        ctrl_p99s.append(ctrl_stats["p99_ms"])
        cand_p99s.append(cand_stats["p99_ms"])
        ctrl_soft_total += ctrl_stats["soft_stutter_frames"]
        cand_soft_total += cand_stats["soft_stutter_frames"]
        ctrl_hard_total += ctrl_stats["hard_stutter_frames"]
        cand_hard_total += cand_stats["hard_stutter_frames"]

        pairs_report.append(
            {
                "pair_index": idx + 1,
                "control": ctrl_stats,
                "candidate": cand_stats,
                "mean_delta_ms": _round_ms(cand_stats["mean_ms"] - ctrl_stats["mean_ms"]),
                "p99_delta_ms": _round_ms(cand_stats["p99_ms"] - ctrl_stats["p99_ms"]),
                "hard_stutter_delta": cand_stats["hard_stutter_frames"] - ctrl_stats["hard_stutter_frames"],
            }
        )

    if pair_count > 0:
        control_mean_ms = statistics.fmean(ctrl_means)
        candidate_mean_ms = statistics.fmean(cand_means)
        control_p99_ms = statistics.fmean(ctrl_p99s)
        candidate_p99_ms = statistics.fmean(cand_p99s)
        mean_delta_ms = candidate_mean_ms - control_mean_ms
        p99_delta_ms = candidate_p99_ms - control_p99_ms

        if candidate_mean_ms > target_ms:
            codes.add("REJECT_TARGET_NOT_MET")
        if cand_hard_total > ctrl_hard_total:
            codes.add("REJECT_STUTTER_SPIKE")
        if p99_delta_ms > max_p99_regression_ms:
            codes.add("REJECT_P99_REGRESSION")

        summary: dict[str, Any] = {
            "pair_count": pair_count,
            "control_pair_count": len(control_runs),
            "candidate_pair_count": len(candidate_runs),
            "min_pairs_required": min_pairs,
            "target_ms": target_ms,
            "target_fps": _round_fps(1000.0 / target_ms),
            "stutter_soft_ms": stutter_soft_ms,
            "stutter_hard_ms": stutter_hard_ms,
            "max_p99_regression_ms": max_p99_regression_ms,
            "control_mean_ms": _round_ms(control_mean_ms),
            "candidate_mean_ms": _round_ms(candidate_mean_ms),
            "mean_delta_ms": _round_ms(mean_delta_ms),
            "control_mean_fps": _round_fps(1000.0 / control_mean_ms),
            "candidate_mean_fps": _round_fps(1000.0 / candidate_mean_ms),
            "control_p99_ms": _round_ms(control_p99_ms),
            "candidate_p99_ms": _round_ms(candidate_p99_ms),
            "p99_delta_ms": _round_ms(p99_delta_ms),
            "control_soft_stutter_total": ctrl_soft_total,
            "candidate_soft_stutter_total": cand_soft_total,
            "control_hard_stutter_total": ctrl_hard_total,
            "candidate_hard_stutter_total": cand_hard_total,
        }
    else:
        summary = {
            "pair_count": 0,
            "control_pair_count": len(control_runs),
            "candidate_pair_count": len(candidate_runs),
            "min_pairs_required": min_pairs,
            "target_ms": target_ms,
            "target_fps": _round_fps(1000.0 / target_ms),
            "stutter_soft_ms": stutter_soft_ms,
            "stutter_hard_ms": stutter_hard_ms,
            "max_p99_regression_ms": max_p99_regression_ms,
        }

    rejection_codes = sorted(codes)
    return {
        "passed": len(rejection_codes) == 0,
        "rejection_codes": rejection_codes,
        "summary": summary,
        "pairs": pairs_report,
    }


def _is_valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(ch in _HEX_CHARS for ch in value)


def evaluate_visual_manifest(
    manifest: dict[str, Any],
    min_warmup_frames: int = 300,
) -> dict[str, Any]:
    """Validate visual-capture separation, parity flags, warm-up count, and checksums."""
    codes: set[str] = set()

    captured_separately = manifest.get("captured_separately_from_perf") is True
    camera_matched = manifest.get("camera_pose_matched") is True
    speed_matched = manifest.get("route_speed_matched") is True
    exposure_matched = manifest.get("exposure_matched") is True

    raw_warmup = manifest.get("warmup_frames", 0)
    try:
        warmup_frames = int(raw_warmup)
    except (TypeError, ValueError):
        warmup_frames = 0

    captures = manifest.get("captures")

    if not captured_separately:
        codes.add("REJECT_VISUAL_MIXED_WITH_PERF")

    if not (camera_matched and speed_matched and exposure_matched):
        codes.add("REJECT_VISUAL_MISMATCH")

    if warmup_frames < min_warmup_frames:
        codes.add("REJECT_WARMUP_TOO_SHORT")

    captures_valid = False
    capture_count = 0
    if isinstance(captures, list) and len(captures) > 0:
        capture_count = len(captures)
        captures_valid = all(
            isinstance(entry, dict)
            and isinstance(entry.get("name"), str)
            and bool(entry["name"].strip())
            and _is_valid_sha256(entry.get("sha256"))
            for entry in captures
        )
    if not captures_valid:
        codes.add("REJECT_MISSING_VISUAL_EVIDENCE")

    rejection_codes = sorted(codes)
    return {
        "passed": len(rejection_codes) == 0,
        "rejection_codes": rejection_codes,
        "details": {
            "captured_separately_from_perf": captured_separately,
            "camera_pose_matched": camera_matched,
            "route_speed_matched": speed_matched,
            "exposure_matched": exposure_matched,
            "warmup_frames": warmup_frames,
            "min_warmup_frames_required": min_warmup_frames,
            "capture_count": capture_count,
            "captures_valid": captures_valid,
        },
    }


def _validate_render_profile(profile: Any) -> tuple[bool, list[str]]:
    if not isinstance(profile, dict):
        return False, ["REJECT_INVALID_RENDER_PROFILE"]
    scale_ok = profile.get("render_scale_pct") == 100
    dynres_ok = profile.get("dynamic_resolution") is False
    framegen_ok = profile.get("frame_generation") is False
    if scale_ok and dynres_ok and framegen_ok:
        return True, []
    return False, ["REJECT_INVALID_RENDER_PROFILE"]


def evaluate_suite(
    suite_dir: Path,
    target_ms: float = 8.33,
    min_pairs: int = 5,
    stutter_soft_ms: float = 16.67,
    stutter_hard_ms: float = 33.0,
    max_p99_regression_ms: float = 0.25,
    min_warmup_frames: int = 300,
) -> dict[str, Any]:
    """Evaluate a benchmark suite directory driven by manifest.json."""
    suite_dir = Path(suite_dir)
    manifest_path = suite_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Suite manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    suite_name = str(manifest.get("suite_name") or suite_dir.name)
    render_profile = manifest.get("render_profile")
    profile_ok, profile_codes = _validate_render_profile(render_profile)

    pair_entries = manifest.get("pairs", [])
    if not isinstance(pair_entries, list):
        raise ValueError("'pairs' in manifest.json must be a list.")

    control_runs: list[list[float]] = []
    candidate_runs: list[list[float]] = []
    pair_ids: list[str] = []

    for idx, entry in enumerate(pair_entries):
        if not isinstance(entry, dict) or "control" not in entry or "candidate" not in entry:
            raise ValueError(f"Invalid pair entry at index {idx} in {manifest_path}.")
        pair_ids.append(str(entry.get("id") or f"pair-{idx + 1}"))
        control_runs.append(load_frame_times(suite_dir / entry["control"]))
        candidate_runs.append(load_frame_times(suite_dir / entry["candidate"]))

    perf_result = evaluate_paired_runs(
        control_runs=control_runs,
        candidate_runs=candidate_runs,
        target_ms=target_ms,
        min_pairs=min_pairs,
        stutter_soft_ms=stutter_soft_ms,
        stutter_hard_ms=stutter_hard_ms,
        max_p99_regression_ms=max_p99_regression_ms,
    )
    for pair_id, pair_item in zip(pair_ids, perf_result["pairs"]):
        pair_item["id"] = pair_id

    visual_evidence = manifest.get("visual_evidence")
    if isinstance(visual_evidence, dict):
        visual_result = evaluate_visual_manifest(
            visual_evidence,
            min_warmup_frames=min_warmup_frames,
        )
    else:
        visual_result = evaluate_visual_manifest({}, min_warmup_frames=min_warmup_frames)

    all_codes = sorted(
        set(profile_codes)
        | set(perf_result["rejection_codes"])
        | set(visual_result["rejection_codes"])
    )

    return {
        "suite_name": suite_name,
        "passed": len(all_codes) == 0,
        "rejection_codes": all_codes,
        "render_profile": {
            "valid": profile_ok,
            "config": render_profile if isinstance(render_profile, dict) else {},
        },
        "performance": perf_result,
        "visual": visual_result,
    }
