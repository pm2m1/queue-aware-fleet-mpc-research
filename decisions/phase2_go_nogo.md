# Phase 2 go/no-go on development seeds (2027-01-01)

Development runs: 8 patience learners x 7 rider worlds x 2 regimes x training seeds 1-3, each evaluated on seeds 11-13
(336 fleet runs, 336 call-centre runs), plus the planning-p grid (14 cells). Tables:
`statistics/extension/phase2_dev_*.csv`. Exploratory; nothing here is a confirmatory claim.

## The rule (decisions/dfl_design.md)
Go: J shortfall at the refit fixed point p_PS >= 1% in at least one misspecified world and ~0 in the geometric worlds.
No-go: shortfall < 0.5% everywhere; the NeurIPS track then becomes a careful null plus theory, with the AMoD-Shock
benchmark as fallback (plan Doc decision).

## What the development runs show
- **Refit is at the grid optimum.** J of the refit learner's final theta vs the best planning p, per cell: within
  +0.15% to -0.57% in all 14 cells; the largest shortfall is the mixture world under surge (-0.57%). Pooled over the
  misspecified worlds: -0.08%.
- **So the decision-focused gap is at most about 0.6%,** less than the 1% the rule asks for; every cell but one is under
  0.5%. Verdict: **no-go** for a "decision-focused learning beats refitting" paper (one cell marginally above 0.5%).
- **The decision-focused learners do worse than refit**, because in 16 deployments they barely leave the starting
  value 0.3: pooled over misspecified worlds, DFL-PO -1.0%, DFL-LP -0.4%, bandit -1.7% vs refit.
- **Learning patience at all is worth it under shocks.** Refit vs fixed p = 0.3, surge, all worlds pooled: +2.0%; up to
  +5.4% in a single cell (deadline world).
- **Call centre: null.** Every learner within ±0.2% of fixed, except DFL-LP (-0.8% to +1.0%, unstable).

## Decision
The NeurIPS paper becomes the planned null-plus-theory paper: under policy-dependent censoring, plain refitting
(performative stability) is within about half a percent of the decision-optimal planning patience in every world we
tried, so decision-focused learning has little to add; Proposition 4 explains when patience is identifiable and what
exploration costs. Study 12 (`decisions/study12_plan.md`) tests the two load-bearing claims on fresh seeds.
