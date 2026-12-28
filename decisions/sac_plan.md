# Pre-registered plan: RL4AMOD's pretrained SAC-GNN against the project's planner (Brooklyn)

Written 2026-12-28, before any study episode. Already run:
- a checkpoint check in RL4AMOD's own environment (10 tutorial episodes);
- one smoke episode per arm on surge seed 1400, which is not a study seed.

The sha256 of this file and of the code it names are in `decisions/sac_plan.sha256`.

## Question
How does the project's full system (`final_qA`) compare with RL4AMOD's published learned agent, SAC-GNN, under unanticipated
demand shocks? We look at riders lost and profit. We also compare against two rule baselines: reactive, and RL4AMOD's
equal distribution.

## Arms (configs/rl4amod/arms.json; policies/policies_rl4amod.py)
- `sac_gnn`: RL4AMOD's checkpoint `ckpt/SAC_nyc_brooklyn_best.pth`, deterministic action, RL4AMOD's GNNParser (T = 6) and
  solveRebFlow_pulp, as in RL4AMOD's SAC.test(). No retraining.
- `final_qA`: the main study's full system, unchanged spec.
- `reactive`: reactive_fluid k = 3.
- `ed_fluid`: RL4AMOD's equal distribution, with the total taken as floor-summed idle vehicles so the integer LP stays feasible.
- Every arm's passengers are matched by the project's exact matching LP. RL4AMOD uses CPLEX for that same LP.

## Settings and worlds (experiments/run_v11.py)
- Primary, RL4AMOD's native SAC setting: `--tstep 4 --tf 20 --t-shock 6`. That is 4-minute steps and 19 decision steps, with
  shocks starting at step 6 (the same 30% point as step 15 of 50).
  - Worlds: Q = queue, `--queue-p 0.3` (the main study's world); N = no queue, where unserved requests are lost at once
    (RL4AMOD's own world, the one SAC was trained in).
  - Seeds 3010-3019 (10), all 8 regimes, all 4 arms: 2 x 8 x 10 x 4 = 640 episodes.
- Secondary, the project's setting: 3-minute steps, tf = 50, shock at step 15, queue p = 0.3. Here SAC is outside its training
  distribution (step length and episode length).
  - Seeds 3000-3009, 8 regimes. Only `sac_gnn` and `reactive` are run (160 episodes).
  - They are paired with the `final_qA` episodes stored from the cohort study (`.cache/runs/nyc_brooklyn_G_*`). Those used the
    same settings, and final_qA reproduces bit-for-bit across run_v10 and run_v11 and across both environments (checked on
    surge seed 1400).

## Endpoints
- Riders lost: q_abandoned in the queue world; sum of (requests - served) in the no-queue world. Also profit.
- For each pair (X vs sac_gnn) and each setting x world: (sum over episodes for X) / (sum for sac_gnn) - 1, pooled over
  8 regimes x 10 seeds.
- 95% CI: paired bootstrap over seeds (clusters, all regimes of a drawn seed kept), 10,000 resamples, percentile, rng 20261228.
- Primary: final_qA vs sac_gnn, native setting, queue world, riders lost and profit. "Better" or "worse" is claimed only where
  the CI excludes 0; otherwise "no detectable difference". There is no equivalence margin (the question is ranking).
- Secondary: everything else, and the per-regime table (descriptive).

## Validity
- Solver failures are counted per arm.
- Rider conservation |q_conservation_err| < 1e-6 in the queue world.
- 3 random episodes (rng 20261228) are re-run, with totals required to match to within 1e-9 relative.
- Headline numbers are recomputed by independent code.
