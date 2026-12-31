# Propositions for the paper, with numerical checks

Both results are textbook-level facts, applied here to this planner. Neither is new mathematics.
- **Proposition 1** is the memoryless property of exponential reneging, as in Erlang-A / M/M/n+M models (Garnett, Mandelbaum
  & Reiman, *MSOM* 2002).
- **Proposition 2** is standard LP sensitivity analysis (Bertsimas & Tsitsiklis, *Introduction to Linear Optimization*,
  1997, ch. 5).

What the paper can claim is the *connection*:
- Proposition 1 says exactly when the planner's backlog equation is right, and why it fails under deadlines. That explains
  the cohort-study crossover.
- Proposition 2 gives a computable reason for event-triggered (rather than every-step) price updates in the zone agents.

---

## Proposition 1 (geometric retention is exact for exponential patience)

**Setting.** Decisions are made at epochs t = 0, 1, 2, … spaced Δ minutes apart. Rider i arrives at epoch a_i with patience
τ_i ~ Exp(θ), drawn independently of everything else. At each epoch the platform serves S_t of the riders waiting (Q_t old
plus A_t new). It chooses whom by **any non-anticipating rule**: it may use ages, origins or the whole history, but not the
unrevealed patience values. A rider still unserved after epoch t is present at t+1 iff τ_i > (t+1−a_i)Δ.

**Claim.** Let U_t = Q_t + A_t − S_t be the riders left unserved at t. Then, conditional on everything up to the service
decision at t, Q_{t+1} ~ Binomial(U_t, e^(−θΔ)). Hence

  E[Q_{t+1} | history] = (1 − p) (Q_t + A_t − S_t),  with p = 1 − e^(−θΔ),

which is the planner's backlog equation, exact in conditional mean for every serving rule.

**Proof.** A rider in U_t has revealed only that τ_i > (t−a_i)Δ. By memorylessness,
P(τ_i > (t+1−a_i)Δ | τ_i > (t−a_i)Δ) = e^(−θΔ), whatever her age t−a_i. Patience values are independent across riders and
unseen by the rule, so the survival events are independent Bernoulli(e^(−θΔ)) given the history: binomial. Taking
expectations gives the recursion. ∎

**Remarks.**
- p = 0.3 at Δ = 3 min means θ = 0.1189/min, a mean patience of 8.41 min. Zhang et al.'s 7.5 min mean corresponds to
  p = 0.330.
- For any non-exponential patience, the hazard depends on age. The survival probability then depends on the *age mix* of the
  unserved riders, which the serving rule controls (first-come-first-served leaves the youngest). The age-free recursion is
  then not exact.
- For a deterministic deadline of D steps, the age-cohort model is the exact one. This is why the cohort planner can win
  when riders really leave at a deadline, as it did in Shenzhen.
- The planner still uses the *mean* (fluid) recursion. The binomial variance around it is not modelled.

**Numerical check (individual-rider Monte Carlo).** Settings: Poisson arrivals (40 per step); service capacity Poisson(30)
per step; 400 runs × 60 steps (first 10 dropped); three serving rules. z is the gap divided by the binomial standard error
√(0.7·0.3/n).

| Patience | Service rule | Unserved rider-steps | Survival per step | Geometric prediction | z |
|---|---|---|---|---|---|
| exponential (mean 8.41 min) | FIFO | 651,561 | 0.6996 | 0.7000 | -0.7 |
| exponential (mean 8.41 min) | LIFO | 647,910 | 0.6998 | 0.7000 | -0.3 |
| exponential (mean 8.41 min) | random | 652,711 | 0.7005 | 0.7000 | +0.9 |
| deadline 6 min | FIFO | 1,753,820 | 0.8879 | 0.7000 | +543.1 |
| deadline 6 min | LIFO | 595,879 | 0.6722 | 0.7000 | -46.9 |
| deadline 6 min | random | 994,352 | 0.8030 | 0.7000 | +224.1 |

With exponential patience, survival is 0.700 under all three rules (|z| < 0.9). With a 6-minute deadline, it ranges from
0.672 to 0.888 depending on the rule (|z| ≥ 46.9), so no single p describes it. Data: `prop1_montecarlo.csv`.

---

## Proposition 2 (stale prices: the error bound behind event-triggered coordination)

**Setting.** The planning LP is V(b) = max { cᵀx : A x = b, G x ≤ h, x ≥ 0 }. Here b is the right-hand side that the world
changes: vehicle-balance rows (cars arriving) and backlog rows (demand). Let y(b) be an optimal dual vector for the equality
rows. These are the prices (`car_val`, `wait_val`) that the price-guided zone agents use.

**Claim.** For any b₀, b₁ where the LP is feasible, with Δb = b₁ − b₀, y₀ = y(b₀), y₁ = y(b₁):

  0 ≤ V(b₀) + y₀ᵀΔb − V(b₁) ≤ (y₀ − y₁)ᵀΔb ≤ ‖y₀ − y₁‖∞ ‖Δb‖₁.

If the optimal basis at b₀ stays primal-feasible at b₁, then y₀ is also optimal at b₁ and the error is exactly 0.

**Proof.** Let (y, w) be optimal duals at some b. Weak duality gives V(b') ≤ yᵀb' + wᵀh for every feasible b', and strong
duality gives V(b) = yᵀb + wᵀh. Subtracting: V(b') ≤ V(b) + yᵀ(b' − b), so y is a supergradient of the concave function V.
- At b₀ with b' = b₁, this gives the left inequality.
- At b₁ with b' = b₀: V(b₀) ≤ V(b₁) − y₁ᵀΔb, which rearranges to the middle inequality.
- The last step is Hölder's inequality.
- If the basis B stays primal-feasible at b₁, the same basic solution is optimal there. Its duals, which do not depend on b,
  are unchanged, so V is linear between b₀ and b₁ and the error is zero. ∎

**Meaning for the zone agents.** An agent pricing with prices from the last sync makes an error that is *bilinear*: it needs
both a price change and a resource change. It is exactly zero until the plan's structure (basis) changes. So re-syncing is
only needed when something large enough to change the basis happens. The numbers below show that demand changes do this far
more than vehicle changes. That is the case for syncing on demand-detector alarms (plus a slow periodic sync), which is what
the `ma_event` design does.

**Numerical check on the real queue LP.** Settings: Brooklyn, surge trace (seed 77, not a study seed), H = 8, S = 3, 12
decision steps; 166 random perturbations of vehicle or demand rows at four sizes.
- All three inequalities held in every case. The smallest left-side value was −1.8e-11 and the largest excess over the middle
  bound was 7.5e-11, both rounding.
- With 71 single-row shifts of size 1e-4, 1e-2 or 1 (dual simplex), the prices were unchanged in 15 cases. In those, the error was at
  most 3.6e-12, confirming the zero-error clause.
- The LP is degenerate: even a 1e-4 shift changed the reported prices in 74% of cases (non-unique optimal prices). The bound
  still holds then, and the error stays proportional to the shift.

| Perturbed rows | Shift size (s.d. per touched entry) | LPs | Median stale-price error (% of plan value) | Max |
|---|---|---|---|---|
| demand | 0.5 | 36 | 1.261% | 2.194% |
| demand | 2 | 41 | 4.653% | 8.409% |
| demand | 8 | 35 | 19.740% | 44.968% |
| demand | 32 | 34 | 93.574% | 136.087% |
| vehicles | 0.5 | 8 | 0.002% | 0.017% |
| vehicles | 2 | 6 | 0.010% | 0.045% |
| vehicles | 8 | 3 | 0.037% | 0.190% |
| vehicles | 32 | 3 | 1.015% | 2.335% |

Stale prices mis-value **demand** changes heavily: a median of 4.7% of the plan's value at shift size 2 and 20% at size 8.
They mis-value **vehicle** changes hardly at all: ≤0.04% median up to size 8, 1.0% at size 32. Many large vehicle shifts made
the LP infeasible (negative cars), so that row has fewer LPs. Data: `.cache/prop2_instances.csv`, `.cache/prop2_small.csv`.

## Proposition 4 (what a fleet's own logs can tell it about rider patience)

**Setting.** As in Proposition 1, with discrete ages a = 0, 1, …, A and a hazard h(a) = P(a rider unserved at age a leaves
before the next epoch | she has waited a steps). A serving rule π (any non-anticipating rule) leaves r_a(π) riders unserved
at age a per period, in expectation; the platform logs, per age, riders at risk r_a and riders who left d_a, or only the
aggregates Q_t, A_t, S_t. A_π = {a : r_a(π) > 0} is the set of ages the rule ever leaves riders unserved at.

**Claim.**
- (a) *What the logs reveal.* E[d_a] = h(a) r_a(π). So h(a) is identified for every a ∈ A_π, and for a ∉ A_π the logs have
  the same law whatever h(a) is: not identified.
- (b) *Exponential patience is identified under every rule, from aggregates alone.* If h ≡ p, then p = 1 − E[Q_{t+1}] / U_t
  with U_t = Q_t + A_t − S_t (Proposition 1), whatever the rule, as soon as some U_t > 0. The censored geometric MLE
  p̂ = Σd/Σr is consistent and does not depend on π, so repeated refitting has the truth as its only fixed point.
- (c) *A misspecified geometric fit is performative.* For any h with deterministic per-age hazards, the geometric MLE
  converges to p̂(π) = Σ_a h(a) r_a(π) / Σ_a r_a(π): the hazard averaged with the rule's own unserved mass by age as
  weights. It moves with π whenever h is not constant on A_π, and refitting converges, if at all, to a solution of
  p = p̂(π_p), not to a decision-optimal p.
- (d) *Deadlines need exploration, and exploration costs riders.* For a deadline D (h(a) = 0 for a < D − 1, h(D − 1) = 1), a
  rule with A_π ⊆ {0, …, D − 2} sees no rider leave, and its logs are the same for deadlines D, D + 1, … and for infinite
  patience. Telling them apart requires leaving riders unserved to age D − 1, and every one of them is lost. More
  generally, to tell h(a) = h from h(a) = h + 2ε with error at most δ, any learner must leave
  m ≥ log(1 / (4δ)) / KL(Bern(h) ‖ Bern(h + 2ε)) riders at risk at age a, of whom it expects to lose h·m. Since
  KL ≤ 4ε² / ((h + 2ε)(1 − h − 2ε)), that is at least h (h + 2ε)(1 − h − 2ε) log(1 / (4δ)) / (4ε²) riders lost.

**Proof.** (a) Given the history, each of the r_a riders leaves independently with probability h(a), so d_a | r_a is
Binomial(r_a, h(a)); if r_a = 0 there is no observation involving h(a). (b) is Proposition 1, and p̂ = Σd/Σr is the MLE of a
common Bernoulli parameter whose observations are all valid whatever the rule chose, since the rule cannot see patience.
(c) The geometric log-likelihood Σ_a [d_a log p + (r_a − d_a) log(1 − p)] is maximised at Σd/Σr, and by the law of large
numbers Σ_a d_a / Σ_a r_a → Σ_a h(a) r_a / Σ_a r_a. (d) The first part is (a) with h(a) = 0 on A_π for both D and D + 1.
For the bound, the m at-risk observations at age a are Bernoulli; by Le Cam's two-point method the minimax error of any
test between h and h + 2ε is at least ¼ exp(−m KL), which is ≤ δ only if m ≥ log(1/(4δ)) / KL; the χ² bound on KL gives the
closed form. Each observation is a rider left unserved, lost with probability h. ∎

**Numerical check (individual-rider Monte Carlo, `experiments/prop4_checks.py`).** Poisson(40) arrivals and Poisson(30)
service per step, 400 runs × 60 steps (first 10 dropped).

| Patience | Rule | Geometric MLE | (c) prediction Σh(a)r_a/Σr_a | z |
|---|---|---|---|---|
| geometric 0.3 | FIFO / LIFO / random | 0.3002 / 0.3003 / 0.2997 | 0.3000 | +0.4 / +0.5 / −0.5 |
| deadline 3 | FIFO / LIFO / random | 0.1110 / 0.3279 / 0.1970 | 0.1110 / 0.3279 / 0.1970 | exact |
| two-stage 0.05 → 0.6 at age 2 | FIFO / LIFO / random | 0.1128 / 0.2854 / 0.1824 | 0.1125 / 0.2853 / 0.1827 | +1.0 / +0.2 / −0.7 |
| mixture of 0.05 and 0.6 | FIFO / LIFO / random | 0.3208 / 0.1091 / 0.2530 | (depends on who is served) | |

(b) holds: the geometric world is recovered under every rule. (c) holds: in misspecified worlds the fitted p ranges from
0.11 to 0.33 with the serving rule alone. For (d), with service capacity 60 every rider is served at age 0, no rider is
seen to leave and the logs of deadlines 3 and 4 are identical; with capacity 30 they differ. Telling h = 0.3 from 0.4
with error ≤ 0.05 took m ≈ 200–400 at-risk riders in the Monte Carlo (60–120 riders lost), and Le Cam's bound lay below
the Monte Carlo error at every m. Data: `prop4_bc.csv`, `prop4_d.csv`, `prop4_lecam.csv`.

---

## Limits
- Proposition 1 is about the conditional *mean*. The planner ignores the binomial variance and the integrality of riders.
- Proposition 2 bounds the value error of linearising with stale prices. It does not bound the end-to-end profit loss of the
  zone agents' decisions. That was measured empirically earlier (the price of decentralisation: 99.1% of central profit in
  Brooklyn).
- Both checks are on simulated or perturbed instances, not real data.
