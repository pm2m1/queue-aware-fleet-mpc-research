# Pre-registered plan: geometric vs cohort-deadline waiting model inside the planner

Written 2026-12-27 before any experiment episode of this study ran. Only a 4-episode timing pilot on surge seed 1400
(a seed used in earlier studies, not in this one) has been run. The sha256 of this file is stored in
`decisions/cohort_plan.sha256`, and the analysis reads this file and checks that hash first.

## Question
The full system (`final_qA`) plans with a geometric backlog: each waiting rider leaves with probability p = 0.3 per
3-minute step. Zhang, Huang, Liu & Geroliminis (arXiv:2611.22330) model waiting riders as arrival cohorts with a hard
patience deadline instead. Does a planner that uses the cohort-deadline model do better than the geometric one?
In particular, does it do better in a world where riders really do leave at a deadline, which is the cohort model's home ground?

## Arms (configs/cohort/arms.json)
- `final_qA`: as in the main study (LBL detector, H = 20, S = 5, wait cost $4 per rider-step, HiGHS IPM, 60 s).
- `coh_K2`: identical, except that the LP's waiting model is age cohorts with deadline K = 2 steps
  (policies/mpc_lp_cohort.py, policies/policies_cohort.py). It sees the current backlog by age. Its forecasts draw the
  same random numbers.

## Worlds (experiments/run_v10.py, --queue-p 0.3)
- G: geometric abandonment, p = 0.3 per step (the main study's world).
- D3: deadline abandonment, D = 3 (`--queue-deadline 3`). A rider can be served at ages 0, 1 and 2 and leaves for sure
  if still unserved at age 2 (at most 6 minutes of waiting). This is also RL4AMOD's tau_max-style "leave for sure".
  Here K = 2 is the cohort planner's *correct* model.

## Cities, regimes, seeds
- Brooklyn (nyc_brooklyn) and Shenzhen (shenzhen_downtown_west).
- All 8 regimes: stationary, surge, collapse, drift, shock_drift, false_spike, wrong_forecast, correlated.
- Seeds: Brooklyn 3000-3009 (10 seeds); Shenzhen 3000-3004 (5 seeds). 2000-2009 were found already used in stored
  results, so they were not taken. The Shenzhen cut follows a cost rule that was fixed before the pilot ("if over 4 h, cut
  Shenzhen to 5 seeds"). The pilot showed the cohort planner at about 144 s per episode vs 45 s for final_qA
  (LP solve p50 2.7 s vs 0.93 s), so the full grid would take more than 4 h on 2 cores. The cut was decided on timing alone,
  before any study episode. Every (city, world, regime, seed) is run for both arms, giving paired episodes.
  The seed check is in `decisions/fresh_seed_check_cohort.txt`.
- Total: 2 worlds x 8 regimes x 2 arms x (10 Brooklyn + 5 Shenzhen seeds) = 480 episodes.
- Run order: Brooklyn D3, Brooklyn G, Shenzhen D3, Shenzhen G.

## Endpoints
- Primary: riders lost (`q_abandoned`). Per (city, world), the relative difference is
  (sum over episodes of lost for coh_K2) / (sum for final_qA) - 1, pooled over 8 regimes x 10 seeds.
- 95% CI: paired bootstrap, resampling the seeds (clusters: 10 for Brooklyn, 5 for Shenzhen) with replacement and keeping all 8 regimes of each
  drawn seed, 10,000 resamples, percentile interval, numpy default_rng(20261227).
- Secondary: profit (same ratio and CI); mean wait; LP solve time p50/p95 per arm; per-regime relative differences
  (descriptive only, no CI-based claims).

## Decision rule (primary cell: Brooklyn, world D3)
- Margin: plus or minus 3% riders lost.
- If the 95% CI lies inside [-3%, +3%], the result is "geometric is enough". The paper keeps the geometric model and
  reports the cohort model as equivalent within 3%.
- If the CI lies wholly below -3%, the cohort model is better: the paper must report it, and adopt it or justify not doing so.
- If the CI lies wholly above +3%, the cohort model is worse even on its home ground.
- Otherwise the result is inconclusive at this sample size, and it is reported as such. No extra seeds are added after looking.
- The other three cells (Brooklyn G, Shenzhen G, Shenzhen D3) are reported by the same rule, but they are secondary.

## Validity checks (any failure means the episode is reported and excluded, never silently dropped)
- Rider conservation |q_conservation_err| < 1e-6 in every episode.
- Count of LP solver failures (greedy fallback) per arm, which is reported.
- Re-run 3 randomly chosen episodes (rng 20261227) and require bit-identical totals.
