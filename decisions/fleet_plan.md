# Pre-registered plan: does spare fleet capacity explain the Shenzhen flip? (fleet-size sweep)

Written 2026-12-28, before any episode of this sweep. sha256 in `decisions/fleet_plan.sha256`.

## Hypothesis (from the cohort study, where it was stated as untested)
In the deadline world D3, the cohort-deadline planner lost 2.14% *more* riders than the geometric planner in Brooklyn (11% of
riders lost; supply-tight), but 9.85% *fewer* in Shenzhen (5% lost; spare capacity). If spare capacity is the reason, then
giving Brooklyn more cars should move the cohort-vs-geometric riders-lost ratio downward, and eventually below zero.

## Design (experiments/run_v10.py, arms configs/cohort/arms.json: final_qA, coh_K2)
- Brooklyn, deadline world D = 3, queue p = 0.3, 3-min steps, tf = 50, all 8 regimes.
- Fleet scale 1.5 and 2.0 (`--fleet-scale`), seeds 3000-3004 (5). Total: 2 scales x 8 x 5 x 2 arms = 160 episodes.
- Scale 1.0 is taken from the stored cohort-study episodes on the same seeds 3000-3004, so the demand traces are paired
  across scales.

## Endpoint and rule
- Per scale: lost ratio r(s) = sum(coh_K2 lost) / sum(final_qA lost) - 1, over 8 regimes x 5 seeds, with a 95% seed-clustered
  paired bootstrap CI (10,000 resamples, rng 20261228).
- **Supported** if r(2.0) < r(1.0) with non-overlapping CIs, and the trend from 1.0 to 1.5 to 2.0 is downward.
- **Refuted** if r(2.0) >= r(1.0) or the CIs overlap.
- r < 0 at any scale is reported, but it is not needed for support.
- Also reported: the share of riders lost per scale, and profit ratios.
