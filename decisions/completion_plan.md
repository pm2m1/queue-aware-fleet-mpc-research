# Pre-registered plan: completing the extension studies (three-way waiting model, reverse fleet test, trained RL baselines)

Written 2026-12-28, before any episode of these studies. sha256 in `decisions/completion_plan.sha256`.

## Study 1: a third waiting model, "nobody waits" (RL4AMOD's tau_max / no-queue planning assumption)
- New arm `nowait`: the full system `final_qA` with p_plan = 1.0, i.e. the planner assumes every unserved rider leaves at once.
  This is RL4AMOD's macroscopic planning assumption. With p = 1 the LP equals the no-queue LP (tests/test_lp_cohort.py (a);
  mpc_lp_queue_v3 docstring). Everything else is identical: detector, forecast, horizon, scenarios, wait cost.
- It is run in the deadline world D3 of the cohort study (`decisions/cohort_plan.md`): Brooklyn seeds 3000-3009, Shenzhen
  seeds 3000-3004, 8 regimes. It is paired with the stored final_qA and coh_K2 episodes: 80 + 40 = 120 new episodes.
  The geometric world is left out (set before any run, for compute): there, "nobody waits" is the main study's strong
  baseline, already measured (-16.5% riders lost for final_qA's queue model).
- Endpoint: riders lost and profit, nowait vs final_qA (geometric), per city x world, with a 95% seed-clustered paired
  bootstrap (10,000 resamples, rng 20261228).
- Rule: report the CI. "Planning for waiting riders matters" in a cell iff the riders-lost CI lies wholly above 0
  (nowait loses more).

## Study 2: reverse fleet test in Shenzhen
- Shenzhen, deadline world D3, fleet scale 0.6 (`--fleet-scale 0.6`), arms final_qA and coh_K2, seeds 3000-3004,
  8 regimes: 80 new episodes. Paired with the stored scale-1.0 episodes (cohort study).
- Hypothesis (from the Brooklyn fleet sweep): removing spare capacity moves the cohort-vs-geometric riders-lost ratio
  upward, from -9.85% at scale 1.0 toward or above 0.
- **Supported** iff r(0.6) > r(1.0) with non-overlapping 95% CIs. **Refuted** otherwise. The sign at 0.6 is reported,
  but it is not needed for support.

## Study 3: trained RL4AMOD baselines (A2C-GNN Brooklyn, SAC-GNN Shenzhen, A2C-GNN Shenzhen)
- Trained with RL4AMOD's own learn() loops and default hyperparameters (experiments/rl4amod_train.py). The only changes
  are PuLP in place of CPLEX, and a fixed seed of 10.
- The checkpoint used is RL4AMOD's own rule, `_best.pth`: best training-episode reward. The episode budget is fixed in
  `decisions/completion_plan_budget.txt` from measured episode time, before training starts.
- Evaluation is identical to `decisions/sac_plan.md`: native setting (Brooklyn 4-min, Shenzhen 3-min = RL4AMOD
  test_tstep), 20 steps, shock at step 6, queue world Q and no-queue world N, 8 regimes. Brooklyn uses seeds 3010-3019 and
  the stored final_qA/reactive/ed_fluid episodes of the SAC study. Shenzhen uses seeds 3020-3024, with final_qA and
  reactive run new.
- Endpoint: final_qA vs each agent, riders lost and profit, with the same bootstrap. "Better" is claimed only where the CI
  excludes 0.
- Every agent is also reported against RL4AMOD's equal distribution in RL4AMOD's own test loop (10 episodes, seeds 10-19),
  as a sanity check of training quality.

## Amendment 1 (2026-12-28 ~09:05 UTC, before any trained agent was evaluated)
The machine restarted twice in the first hour, which restarts the job queue. RL4AMOD's learn() cannot resume, so a
~4 h SAC run would never finish. `experiments/rl4amod_train.py` now resumes from its last per-episode checkpoint (model and
optimisers), continues the episode count from its log, and keeps RL4AMOD's best-training-episode rule across restarts.
Two side effects, reported with the results:
- SAC's replay buffer is not saved, so each resume begins with RL4AMOD's 10-episode warm-up on an empty buffer.
- Up to about 49 episodes may be re-run at a resume, because the first launch flushed its log every 50 episodes.
Budget, hyperparameters, checkpoint rule and evaluation are unchanged.
