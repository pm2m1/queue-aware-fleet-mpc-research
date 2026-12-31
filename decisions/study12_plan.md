# Study 12: is refitting enough? Confirmatory test of the Phase 2 null on fresh seeds (pre-registration, 2027-01-01)

Written and hashed before any run on the seeds below; pushed to GitHub before the runs start. Development results on
training seeds 1-3 / evaluation seeds 11-13 were seen (`decisions/phase2_go_nogo.md`); this study does not tune anything
on them. Problem, learners and worlds: `decisions/dfl_problem.md`, unchanged.

## 1. Claims under test
Under policy-dependent censoring, a planner that simply refits its patience parameter to its own logs (Refit: the
performatively stable point) gets the decision objective J within 1% of the best planning patience, so
decision-focused learning has little room to help (P12a). And learning patience at all beats a fixed guess when demand
shocks hit (P12b).

## 2. Design
- **Fleet:** RL4AMOD Brooklyn (synthetic), stationary and surge regimes, rider worlds geom p in {0.1, 0.3, 0.6},
  deadline D = 3, two-stage, mixture, zones (`experiments/run_v17.py`, `FLEET_HAZARD`). The queue LP planner with
  H = 20, S = 5, kappa = $4.
- **Learners (8, unchanged):** fixed, ETO-geom, Refit, ETO-KM, oracle-fit, DFL-PO, DFL-LP, bandit; all start at
  theta = 0.3 and get K = 16 deployments (`experiments/dfl_learn.py`).
- **Seeds (fresh, `decisions/fresh_seed_check_study12.txt`):** training 4101-4105 (5 learning runs per learner and
  cell), evaluation 4201-4203.
- **Grid:** planning p in {0.05, 0.1, 0.2, 0.3, 0.45, 0.6, 0.8, 1.0} on the evaluation seeds, every cell
  (`configs/dfl/sweep.json`). The grid best of a cell is the largest mean J over the grid; it is the decision-optimal
  global planning patience, and is biased upward by taking a maximum, which makes P12a harder to pass.
- **Call centre:** the same learners, worlds, regimes and seeds on `callcentre/` (secondary).
- Runs: fleet 14 grid cells + 560 learning runs; call centre 560 learning runs
  (`experiments/phase2/dfl_conf_cmds.txt`, `dfl_ccconf_cmds.txt`, `run_study12.sh`).

## 3. Measures and statistics
J = profit - $4 x waiting rider-steps in the true world, mean over the 3 evaluation seeds, per learning run.
Comparisons: ratio of summed J minus 1, in percent; 95% percentile intervals from 10,000 bootstrap resamples of
learning runs, stratified by cell (rng 20270120). Grid bests are held fixed in the bootstrap.

## 4. Primary hypotheses and decision rules
- **P12a (refit is near-optimal).** Fleet, misspecified worlds (deadline, two-stage, mixture, zones) x both regimes,
  pooled: Refit vs grid best. Supported iff the lower bound > -1%; refuted iff the upper bound < -1%; else inconclusive.
- **P12b (learning patience pays under shocks).** Fleet, surge regime, all 7 worlds pooled: Refit vs fixed. Supported
  iff the lower bound > 0; refuted iff the upper bound < 0; else null.

## 5. Secondary (reported whatever the sign)
- S12c: every other learner (DFL-PO, DFL-LP, bandit, ETO-KM, ETO-geom, oracle-fit, fixed) vs Refit, misspecified pooled.
- S12d: Refit vs fixed, stationary, all worlds pooled.
- S12e: call centre: Refit vs fixed (surge pooled); DFL-PO, DFL-LP, bandit vs Refit (misspecified pooled).
- S12f: per-cell table of every learner vs the grid best (fleet).

## 6. Expected outcome, stated in advance (from development)
P12a supported (development: -0.08% pooled, worst cell -0.57%); P12b supported (development: +2.0%). The
decision-focused learners expected to trail Refit (development: DFL-PO -1.0%, DFL-LP -0.4%, bandit -1.7%), because in
16 deployments they barely move from 0.3; S12c reports this as it comes out. Call centre expected null.

## 7. Gates
All 560 + 560 learning runs and 14 grid cells finish; every run uses only the seeds above. Solver failures are counted
and reported (development: 7 among the fleet learners' training deployments, 0 in evaluation, 10 in the grid); a failed
LP step falls back as in every earlier study. A run that crashes is rerun once unchanged; if it crashes again, its
cell is reported without it and the crash stated.

## 8. Where it runs
On the Mac (`run_study12.sh fleet`, then `cc`). Recomputed by `experiments/analyze_study12.py RAW OUT`, which checks the
hashes first.

## Hashed files (`decisions/study12_plan.sha256`)
This file; `decisions/fresh_seed_check_study12.txt`; `experiments/phase2/dfl_conf_cmds.txt`, `dfl_ccconf_cmds.txt`,
`run_study12.sh`; `experiments/analyze_study12.py`; `experiments/dfl_learn.py`; `experiments/run_v17.py`;
`policies/policies_dfl.py`; `policies/mpc_lp_queue_v3.py`; `configs/dfl/sweep.json`; `callcentre/sim.py`, `lp.py`,
`learn.py`.
