"""Command-line runner for paired UE5 benchmark evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from .evaluator import evaluate_suite


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m harness.paired_eval",
        description="Evaluate paired UE5 cooked-route frame times and visual-parity manifests.",
    )
    parser.add_argument(
        "--suite",
        type=Path,
        required=True,
        help="Path to benchmark suite directory containing manifest.json.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the structured JSON evaluation report.",
    )
    parser.add_argument(
        "--target-ms",
        type=float,
        default=8.33,
        help="Target mean frame time in milliseconds (default: 8.33 ms / 120 FPS).",
    )
    parser.add_argument(
        "--min-pairs",
        type=int,
        default=5,
        help="Minimum number of paired control/candidate runs required (default: 5).",
    )
    parser.add_argument(
        "--min-warmup-frames",
        type=int,
        default=300,
        help="Minimum engine warm-up frames required for visual captures (default: 300).",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    report = evaluate_suite(
        suite_dir=args.suite,
        target_ms=args.target_ms,
        min_pairs=args.min_pairs,
        min_warmup_frames=args.min_warmup_frames,
    )

    indent = 2 if args.pretty else None
    serialized = json.dumps(report, indent=indent, sort_keys=False)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized + "\n", encoding="utf-8")

    print(serialized)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
