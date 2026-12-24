# OpenAI Voyager — Step 3 Submission Draft

Official form URL: <https://openai.com/index/voyager/>

## Pre-Submission Checklist

- [x] Register custom domain `alucyon.dev` (`.dev`).
- [ ] Configure bidirectional custom-domain email `founder@alucyon.dev` (MX/SPF/DKIM/DMARC verified with a test send & reply).
- [ ] Create GitHub Organization `alucyon-labs`, push this repo as public (`https://github.com/alucyon-labs/alucyon-render-eval`), and publish `site/` to GitHub Pages bound to `https://alucyon.dev` with HTTPS enabled.
- [x] Confirm zero placeholders remain across the repository and form draft.
- [ ] Verify the public site, public GitHub repo, and work email are all live before submitting.

## Form Fields

| Field | Value |
| --- | --- |
| **First name / Last name** | `<Your Legal Name in Pinyin>` |
| **Work email** | `founder@alucyon.dev` |
| **Company name** | `Alucyon Labs` |
| **Job title** | `Founder` (or `Founder & Rendering Systems Engineer`) |
| **Company size** | `1-50` |
| **Area of focus** | `Animation and Game Development` |

## What is the hardest technical challenge you'd like to partner with OpenAI on solving?

```text
[Pain Point — Multi-step UE 5.8 rendering optimization under strict visual-parity and frame-time constraints]
We are developing Alucyon (an Unreal Engine 5.8.4 first-person train prologue scene, Seat24) with a strict production gate: stable native 1920x1080 at 120 FPS (8.33 ms/frame) at 100% render scale—no dynamic resolution, no frame generation—while maintaining visual parity against reference captures across cooked standalone builds. On our RTX 5080 test rig, baseline cooked runs sit at ~99.45 FPS (10.06 ms/frame; ~1.72 ms/frame short of target, with newer cooked runs averaging ~10.5 ms normal route graphics time). Current frontier models struggle once optimization crosses multiple interdependent UE5 subsystems (Nanite, VSM, TSR, async distance fields, and packed local shadow projection): candidates frequently introduce subtle regressions that only appear in cooked builds—for example, an async distance-field optimization improved average FPS (93.19 -> 96.56 FPS, P99 13.37 -> 12.90 ms) but had to be rejected due to >33 ms frame-time spikes, while native Epic/TSR rendering exhibited component-level Nanite text disappearance, and shader-level local shadow projection work (1.682 ms aisle shadow pass; 12 offline-valid variants vs. 4 rejected) remains bottlenecked on matching live bound shader hashes and inputs for clean A/B validation.

[Automated Verification Testbed]
We operate a multi-GPU local testbed (RTX 5080, RTX 4060, RTX 3070, plus Apple M4 for Blender asset work) with a dedicated cooked benchmark copy, fixed-route/camera paired testing (>=5 paired runs per configuration), automated story-branch interaction checks (68/68 and 60/60 verified in cooked builds), and matched warmed visual captures separated from performance timing runs. Our public methodology and sanitized paired-evaluation harness are hosted at https://github.com/alucyon-labs/alucyon-render-eval (overview: https://alucyon.dev).

[Collaboration & Feedback Value]
We want to evaluate GPT-Ada on long-horizon, closed-loop UE5 performance and visual-regression debugging—where an agent must propose shader/rendering/asset fixes, verify them against deterministic paired frame-time and visual gates, and avoid regressions across iterations. We are ready to share structured failure traces, rejected-candidate postmortems, and tool-use/safety edge cases observed in automated engine and shader-debugging workflows with the OpenAI Voyager team.
```
