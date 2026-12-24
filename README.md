# alucyon-render-eval

Deterministic paired performance and visual-parity verification harness for Unreal Engine 5 cooked rendering benchmarks, accompanied by the static landing site for **Alucyon Labs**.

Zero third-party dependencies: the evaluation harness uses only the Python standard library (`python3 >= 3.10`).

## Structure

- `harness/paired_eval/`: Pure-stdlib CLI evaluator computing deterministic frame-time percentiles (nearest-rank), paired control vs. candidate deltas, stutter-spike counts (`> 16.67 ms` soft / `> 33.0 ms` hard), render-profile enforcement, and visual-capture manifest checks.
- `harness/fixtures/`: Synthetic CSV/JSON fixture suites modeling:
  - `passing_120fps`: 5 compliant pairs meeting native 1920x1080 @ 120 FPS (`<= 8.33 ms/frame`), 0 hard spikes, and warmed visual evidence (`408` warm-up frames).
  - `rejected_async_df_spikes`: 5 pairs modeling an optimization that improves mean FPS (`93.19 -> 96.56`) and P99 (`13.37 -> 12.90 ms`) while introducing 2 frames `> 33 ms` (rejected with `REJECT_STUTTER_SPIKE` and `REJECT_TARGET_NOT_MET`).
  - `rejected_unwarmed_capture`: 5 passing 120 FPS pairs paired with an early visual capture (`29` warm-up frames, rejected with `REJECT_WARMUP_TOO_SHORT`).
- `tests/test_paired_eval.py`: `unittest` coverage for all rejection gates and CLI exit codes.
- `site/`: Minimal static single-page site ready for GitHub Pages (`index.html`, `styles.css`).
- `voyager-application/draft.md`: Field-by-field OpenAI Voyager application draft and pre-submission checklist.

## Quickstart

Run the unit and CLI tests:

```bash
python3 -m unittest discover -s tests -v
```

Run the evaluator CLI against a suite directory:

```bash
python3 -m harness.paired_eval --suite harness/fixtures/passing_120fps --pretty
python3 -m harness.paired_eval --suite harness/fixtures/rejected_async_df_spikes --pretty
python3 -m harness.paired_eval --suite harness/fixtures/rejected_unwarmed_capture --pretty
```

Exit code is `0` when all gates pass and `1` when any rejection code is triggered.

## Suite Manifest Schema (`manifest.json`)

```json
{
  "suite_name": "example_suite",
  "render_profile": {
    "resolution": "1920x1080",
    "render_scale_pct": 100,
    "dynamic_resolution": false,
    "frame_generation": false
  },
  "pairs": [
    { "id": "pair-1", "control": "pair_1_control.csv", "candidate": "pair_1_candidate.csv" }
  ],
  "visual_evidence": {
    "captured_separately_from_perf": true,
    "camera_pose_matched": true,
    "route_speed_matched": true,
    "exposure_matched": true,
    "warmup_frames": 408,
    "captures": [
      { "name": "route_overview.png", "sha256": "<64-char-hex>" }
    ]
  }
}
```

## Configuration Status

All public identifiers are configured for **Alucyon Labs**:

1. Domain: `alucyon.dev` (`site/CNAME` and `.github/workflows/pages.yml` ready)
2. Work email: `founder@alucyon.dev` (activate mailbox before submitting Voyager form)
3. GitHub Organization: `alucyon-labs` (`https://github.com/alucyon-labs/alucyon-render-eval`)

## Privacy & Asset Boundary

All fixtures in this repository are strictly synthetic. No proprietary Unreal Engine project files, `.uasset` binaries, or Fab Library assets are included.
