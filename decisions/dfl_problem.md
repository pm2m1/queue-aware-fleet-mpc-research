# Phase 2: the patience-learning problem, frozen (design, 2026-12-31; not a pre-registration)

This file fixes the problem, the learners and the rider worlds before any learner is tuned. The confirmatory test gets
its own hashed pre-registration (`decisions/dfl_plan.md`) on fresh seeds after development on seeds 1-3.

## Problem
The fleet planner is the queue LP of `policies/mpc_lp_queue_v3.py` (H = 20, S = 5, kappa = $4) with planning
abandonment theta = (p_1, ..., p_n), one per origin zone (the LP takes a per-origin vector). A deployed planner logs,
per step, age and origin: riders served, riders at risk of leaving (unserved after service) and riders who left
(`experiments/run_v17.py`: `hz_served`, `hz_risk`, `hz_ab`). Patience is observed only through riders the plan did not
serve, so the data depend on theta: censoring is policy-dependent.

Decision loss: J(theta) = profit - kappa * (waiting rider-steps), realised in the true world (as in `dfl_design.md`).
The learner may deploy theta, observe one episode's logs and J, and update. Budget: the same number of deployments for
every learner.

## Learners (all start from theta_0 = 0.3 everywhere)
1. **Fixed**: theta = 0.3, never updated.
2. **ETO-geom**: one deployment, then the censored geometric MLE per zone, p_z = sum(abandoned) / sum(at risk).
3. **Refit (performative stability)**: repeat deploy-then-ETO-geom; converges, if at all, to p_PS.
4. **ETO-KM**: Kaplan-Meier hazard by age from the logs, mapped to the planner's geometric p by matching the restricted
   mean patience over the ages observed; repeated like Refit.
5. **Oracle-fit**: the geometric p fitted to full, uncensored patience draws of the true world (infinite data, no
   policy dependence). Separates censoring from misspecification.
6. **DFL-PO (ours, primary)**: perturbed-optimiser gradient descent on realised J. Each round deploys theta + sigma*u
   and theta - sigma*u (u Rademacher, common random numbers), g = (J+ - J-) / (2 sigma) * u, theta <- clip(theta + eta*g).
   This is the Gaussian/Rademacher-smoothing gradient of the perturbed planner (Berthet et al. 2020), which is
   differentiable even though the LP's solution is piecewise constant.
7. **DFL-LP (ours, first-order)**: the LP's own sensitivity. By the envelope theorem the planned value's derivative with
   respect to the retention coefficient of each backlog row is -dual * primal (duals already exposed by
   `mpc_lp_queue_v3`, `wait_val`, checked in `tests/test_lp_queue_v3_duals.py`). Used to rescale DFL-PO's step per zone
   (a preconditioner), not as a gradient of realised J.
8. **Residual RL**: a bandit (Thompson sampling over a grid of a global p offset) on realised J, same budget.

## Rider worlds (`FLEET_HAZARD`, run_v17)
geom p in {0.1, 0.3, 0.6}; deadline D = 3; two-stage (0.05 below age 2, 0.6 from age 2); mixture (half 0.05, half 0.6);
zones (p rising linearly from 0.1 to 0.6 with the origin's index). Regimes: stationary and surge (RL4AMOD
Brooklyn, synthetic, as in `dfl_design.md`).

## What counts as a result
Per world and regime: J of each learner's final theta, evaluated on fresh seeds, relative to Fixed and to the best
theta on a grid (the J-optimal benchmark). The well-specified geometric worlds are the expected null.
