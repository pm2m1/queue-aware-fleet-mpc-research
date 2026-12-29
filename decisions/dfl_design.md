# NeurIPS track: design note (working draft, not a pre-registration)

## Sharpened framing (29 Dec 2026)

The planner's patience parameter is *performative*. The data used to fit it (abandonments of riders who were not yet
served) are right-censored by service, and how much is censored depends on the plan the fitted parameter produces.
So refitting by maximum likelihood after each deployment is repeated risk minimisation (Perdomo et al., ICML 2020). It
converges, if at all, to a performatively stable point p_PS, where the fitted value equals the value that generated the
data. The decision-maker wants the performatively optimal point p_PO, which minimises riders lost (or cost) under the
data the plan itself induces.

Claim to test: when the hazard family is misspecified (a deadline world fitted with a geometric hazard, or a mixture),
p_PS != p_PO and the decision gap is material. When the family is well-specified, the two should coincide; this is
consistent with Elmachtoub, Lam, Zhang & Zhao (ETO beats IEO when well-specified) and must be reported as the expected
null.

Identifiability angle: a policy that serves almost everyone within k steps never observes the hazard at ages > k, so the
non-parametric hazard there is not identified from its own logs. Any learner then needs either a parametric assumption
(which is the misspecification risk) or deliberate exploration (delayed service), which costs riders. That trade-off is
the candidate theory contribution.

## Closest prior work to position against (read before writing)
- Perdomo et al. 2020 (performative prediction); Miller et al. 2021 (optimising the performative risk, beyond stability).
- Valdrighi & Valera, "Performative Prediction with Selective Labels" (NeurIPS 2026, arXiv 2610.08272): retraining
  only on observed labels misguides retraining. Closest in spirit. Difference to establish: our censoring is survival
  censoring induced through an LP planner, and the loss is the planner's decision cost.
- arXiv 2606.02671, "Aligning Data-Driven Predictors with Allocation: A Decision-Focused Approach to Survival Analysis":
  DFL for survival models. Difference to establish: static allocation versus sequential queue planning with
  policy-dependent censoring.
- Elmachtoub, Lam, Zhang & Zhao (ETO vs IEO), and Elmachtoub, Lam, Lan & Zhang (AISTATS 2025, misspecification).
- Call-centre patience estimation: Castellanos, Yom-Tov & Goldberg (silent abandonment, EM); Inoue et al.
  (unobserved balking).

## Go/no-go experiment (exploratory, dev seeds 1-3)
`experiments/analyze_dflx.py` on `.cache/runs_dflx/`: for worlds geometric p in {0.1, 0.3, 0.6} and D3, regimes
stationary and surge, planning p in {0.05, 0.1, 0.2, 0.3, 0.45, 0.6, 0.8, 1.0}. Report p_PO, p_PS (from each run's own
censored MLE) and the riders-lost gap.
Decision loss = the planner's own objective realised in the true world, J = profit - 4 x (waiting rider-steps).
Riders-optimal p is a different objective (it always favours small p) and is reported only beside J.
Sanity check passed on world p = 0.1, stationary: J peaks at p_plan = 0.1 = truth = p_PS (gap 0).
Results so far (29 Dec, 3 dev seeds, grid interpolation; shortfall = % of best J lost at the refit fixed point):
- geometric p=0.1 and p=0.6, stationary: fit exact, p_PS = p_PO_J, shortfall 0.
- deadline D3, stationary: p_hat(p_plan) runs 0.114-0.194 (performative); p_PS 0.12, p_PO_J 0.3; shortfall 0.81%
  (every seed > 0.65%). Clean misspecification effect.
- geometric p=0.6, SURGE (control): p_PO_J = 0.3, not the true 0.6; shortfall 0.69%. So under a shock part of the gap
  is planner approximation (forecast lag), not patience misspecification.
- deadline D3, surge: p_PS 0.16, p_PO_J 0.1; shortfall 1.43%, about 0.7 points beyond the geometric control.
- geometric p=0.3: stationary shortfall 0.07% (p_PO_J 0.45, within noise); surge 0.84% (p_PO_J 0.2).
- geometric p=0.1, surge: p_PO_J = 0.1 = truth, shortfall 0.
Pattern: under surge, the J-optimal planning p is about half the true p in 3 of 4 worlds (0.6->0.3, 0.3->0.2,
D3->0.1) but not when riders are patient (p=0.1 stays 0.1). That regime dependence is larger and more consistent than the misspecification effect (~0.8% when
stationary). Possible stronger hook: regime-conditional, decision-focused calibration of planning patience.
Verdict: weak go. The effect exists and has the predicted sign, but it is ~1% of the objective. A NeurIPS paper on this
alone is thin; it needs (a) richer misspecification (mixtures, heterogeneous zones) where the gap may be larger,
(b) the identifiability/exploration theory, and (c) a method that learns p (or a regime-conditional p) from logs and
closes both the misspecification and the approximation gap. Re-assess at the mid-March checkpoint as planned.
- Go: J shortfall at p_PS >= 1% in at least one misspecified world, and ~0 in the geometric worlds.
- No-go: shortfall < 0.5% everywhere. Then the NeurIPS track switches to the AMoD-Shock benchmark, as the plan says.
Any claim for the paper needs a separate pre-registration on fresh seeds.
