# Proposition 3: the price of look-ahead for riders

**Setting (one planning period, fluid).** Classes k = 1..K of trips. Class k has arrival rate λ_k, trip time τ_k (car-minutes
per rider) and fare f_k. Per-minute driving cost is β. Capacity is C car-minutes, and capacity binds: C < Σ_k λ_k τ_k.

- A *profit-optimal planner without a backlog* solves max Σ_k (f_k − β τ_k) x_k subject to Σ_k τ_k x_k ≤ C, 0 ≤ x_k ≤ λ_k.
  This is the planning problem of a look-ahead MPC that treats unserved riders as gone.
- *Proportional (reactive) service* serves every class at the same rate: x_k = φ λ_k, with φ = C / Σ λ_k τ_k.
- Let m_k = f_k / τ_k − β be the net margin per car-minute.

**Proposition 3.**
(a) If m_k is non-decreasing in τ_k, the profit-optimal plan serves the fewest riders among all plans that use the full
capacity. In particular it serves no more riders than proportional service. With two classes (τ_A < τ_B, m_A < m_B) and
C ≥ τ_B λ_B, the gap is exactly

  riders(proportional) − riders(profit-optimal) = (1 − φ) λ_B (τ_B / τ_A − 1) > 0.

(b) Add a waiting backlog with retention 1 − p per period and a wait cost κ per waiting rider and period. A rider left
unserved now then costs w = κ(1 − p)/p in expectation, so the planner values serving a class-k rider at f_k − β τ_k + w.
The plan's priority order becomes rider-optimal (shortest trip first) for every pair of classes if and only if

  w ≥ max over τ_k > τ_j of (f_k τ_j − f_j τ_k) / (τ_k − τ_j).

β cancels from this condition.

(c) If m_k is non-increasing in τ_k, the profit-optimal plan already serves short trips first, so look-ahead does not
cost riders, and the backlog changes little.

**Proof.**
(a) The LP is a fractional knapsack, so it fills classes in decreasing m_k, here longest trips first. Moving δ car-minutes
from class j to a longer class k changes riders served by δ(1/τ_k − 1/τ_j) < 0. Every capacity-saturating plan can
therefore be reached from the longest-first plan by moves that add riders. Proportional service saturates capacity, which
gives the first claim. The two-class gap follows by substituting x_B = λ_B and x_A = (C − τ_B λ_B)/τ_A.
(b) The ordering argument of (a) applies with value f_k − β τ_k + w. Shortest-first holds for a pair (j, k) with τ_j < τ_k
iff (f_j + w)/τ_j ≥ (f_k + w)/τ_k, which rearranges to the condition stated.
(c) The same exchange argument with the order reversed.

**Numerical checks** (run on 2026-12-29):
- 5,000 random instances with 2–5 classes: (a) never violated. A threshold 0.1% above the bound always turned the LP
  shortest-first.
- The two-class gap formula matches the LP to 1.4e-14 in all 837 binding instances.

**What it says about the data.** Spearman correlation between trip time and margin per minute over demand-weighted OD
pairs (β = 0.5):

| Scenario | Correlation |
| --- | --- |
| RL4AMOD Brooklyn (2013 taxi fares) | +0.19 |
| RL4AMOD Shenzhen | +0.14 |
| Geographic Brooklyn (HVFHV 2024 fares) | −0.50 |

RL4AMOD's scenarios satisfy (a), which explains the synthetic finding that look-ahead without a backlog loses riders in
surges. HVFHV fares, with a base fare and a falling per-minute rate, satisfy (c), so the prediction is that look-ahead
does not lose riders there. This prediction was registered in `decisions/geo_plan_amendment1.md` before Study 5 ran.

On the 8 recorded NYC evenings (RL4AMOD prices), the mean trip time of served riders follows (a) and (b) on every
evening with a demand rise:
- the strong baseline (no backlog) serves longer trips than the reactive rule, by 0.34–0.51 min;
- the queue-aware planner serves shorter trips than the strong baseline, by 0.64–0.96 min.

On 14 February, for example, the strong baseline serves trips of 17.36 min on average, the reactive rule 16.94 min and
our planner 16.46 min.
