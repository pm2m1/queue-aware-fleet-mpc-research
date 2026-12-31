# Study 10: a certified error-budget trigger for the zone agents (pre-registration, 2026-12-31)

Written and hashed before any Study 10 episode with seeds 3700-3719 (`decisions/fresh_seed_check_study10.txt`).
Development runs on seeds 20-21 (the earlier trigger study's development seeds) were used to calibrate one parameter, tau;
their outcomes were seen and are stated below. Nothing here was changed after any fresh-seed episode.

## Why
The zone agents serve their own queues and follow the last fleet plan; the coordinator re-plans on a trigger. The earlier
trigger study (`decisions/trigger_plan.md`, `statistics/trigger.json`) found that calling on detector alarms loses 4.8%
fewer riders than a timer at the same call budget, but loses more in quiet regimes. Proposition 2 bounds the value a stale
plan can lose by (dual change) x (right-hand-side change). Study 10 asks whether calling when a certified version of that
bound passes a budget beats the alarm trigger and the timer at the same call budget.

## Arms (`configs/study10/arms.json`, runner `experiments/run_v17.py`)
- `final_qA`: central planner, re-plans every step (always-call; reference).
- `ma_event`: zone agents, re-plan on any detector alarm or every 5 steps (the stored event-triggered hybrid).
- `ma_timer`: zone agents, re-plan at evenly spaced steps with rate 0.616 (`policies/policies_trigger.py`).
- `ma_bound`: zone agents, re-plan when B = 2 Y sum_steps ||demand arrived - demand the last plan forecast||_1 passes
  tau x |last plan value|, Y = max fare + kappa x H (`policies/policies_bound.py`), or when the plan runs out; tau = 0.35.
Everything except when the coordinator is called is the same code (MultiAgent).

## Call budget (frozen from development runs, seeds 20-21, all 8 regimes, 16 episodes per arm)
- `ma_event` called on 0.616 of steps. tau was chosen from {0.05, 0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.8} as the value whose
  call rate came closest to that: tau = 0.35 gave 0.616. The timer rate is set to the same 0.616.
- Development outcomes seen (riders lost per episode): `ma_event` 1,174.7; `ma_bound` (tau 0.35) 1,207.5; at tau 0.2-0.25
  (call rates 0.83-0.96) about 1,155-1,162. **Expectation stated in advance: the certified trigger loses to the alarm
  trigger at the same budget.** It is tested anyway, and reported whatever comes out.

## Design
RL4AMOD Brooklyn, geometric world p = 0.3, 50 steps of 3 min, all 8 regimes, fresh seeds 3700-3719 (n = 20), 4 arms:
640 episodes (`experiments/phase3/s10_cmds.txt`, lane `experiments/phase3/run_study10.sh`), one machine.

## Statistics (`experiments/analyze_study10.py`)
Unit = seed (sum over regimes); ratio of summed totals minus 1, 95% percentile interval from 10,000 bootstrap resamples of
seeds, rng 20270111.

## Pre-stated rules
- B10a (primary): `ma_bound` vs `ma_event`, all regimes. "Certified trigger wins" iff (riders lost interval wholly below 0
  or profit interval wholly above 0) and neither shows significant harm; "loses" iff significant harm and no win;
  "mixed" if both; otherwise "no clear difference".
- B10b: the same against `ma_timer`.
- Reported without rules: shift regimes vs quiet regimes; both hybrids vs `final_qA`; call rates; solver failures.
- Gates: 640 episodes, conservation < 1e-6, call rates reported for every arm.

## Hashed files (`decisions/study10_plan.sha256`)
This file, `configs/study10/arms.json`, `policies/policies_bound.py`, `policies/policies_trigger.py`, `experiments/run_v17.py`,
`experiments/analyze_study10.py`, `experiments/phase3/s10_cmds.txt`, `experiments/phase3/run_study10.sh`,
`decisions/fresh_seed_check_study10.txt`.
