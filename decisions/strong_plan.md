# Study 7: stronger learned baselines and a hindsight ceiling (pre-registration, 2026-12-29)

Written before any IQL/CQL training and before any fresh-seed run. Replaces the A2C agents as the second tier of learned
baselines; A2C results stay reported in Study 3.

## Arms (RL4AMOD Brooklyn, SAC's native setting: 4-min steps, 20 steps, shocks at step 6)
- `final_qA` (ours), `reactive`, `ed_fluid` (RL4AMOD equal distribution), `sac_gnn` (RL4AMOD's published checkpoint).
- `iql_bk`, `cql_bk`: RL4AMOD's offline IQL and CQL agents trained here on RL4AMOD's own Brooklyn replay memory
  (`data/Replaymemory_nyc_brooklyn.pkl`) with RL4AMOD's learn() loops and default hyperparameters (iql.yaml, cql.yaml:
  10,000 x 20 updates, batch 100, hidden 256). The final checkpoint is used, as in RL4AMOD's code. Changes forced by this
  machine only: CPLEX -> RL4AMOD's PuLP LPs; checkpoint every 1,000 updates with resume (`experiments/rl4amod_offline.py`).
  Each agent is also checked in RL4AMOD's own test loop against equal distribution (10 episodes, seeds 10-19).
- `oracle_q`: the same queue-aware LP as `final_qA` given the realised demand of the next H steps (perfect information).
  It is a privileged ceiling, reported as "share of the gap to hindsight closed", not as a competitor.

## Worlds, regimes, seeds
- Queue world (p = 0.3) and no-queue world; 8 regimes; seeds 3400-3409 (fresh: `decisions/fresh_seed_check_strong.txt`).
- 7 arms x 2 worlds x 8 regimes x 10 seeds = 1,120 episodes.

## Endpoints and rules
- Ratio of totals, 95% percentile interval, 10,000 bootstrap resamples of seeds (all regimes of a seed kept), rng 20270101.
- For each learned agent X in {iql_bk, cql_bk, sac_gnn} and each world: "ours beats X" iff the riders-lost interval of
  `final_qA` vs X lies wholly below 0 and the profit interval wholly above 0. "X beats ours" iff the reverse. Otherwise
  "no clear winner".
- Hindsight gap: (lost(final_qA) - lost(oracle_q)) / (lost(reactive) - lost(oracle_q)), the share of the reactive rule's
  gap to perfect information that our planner leaves open; reported with its bootstrap interval.
- Every result is reported whatever its sign.
