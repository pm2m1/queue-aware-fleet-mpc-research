"""Cohort-deadline ablation arm (Dec 2026). New file; frozen policy code is imported, never edited.
  lbl_cohort : the full system final_qA (LBL detector + confidence-weighted forecast, H, S, wait_cost, solver all unchanged)
               with ONLY the waiting model inside the LP swapped: geometric (1-p) backlog -> age cohorts with a hard
               deadline of K steps (policies/mpc_lp_cohort.py). The forecast draws the same random numbers as final_qA,
               so the two arms see identical scenario trees whenever they face the same state.
The planner needs the current backlog BY AGE; the runner (experiments/run_v10.py) attaches it to the observation as
o.Qage (Q[a] = riders who have waited a steps, a = 1..AMAX) and o.Dnew (this step's new requests). Riders older than K
(possible only in the geometric world) are lumped into age K: the planner believes they leave after this step."""
import time
import numpy as np
from policies.policies import greedy_match
from policies.policies_v4 import LBL
from policies.mpc_lp_cohort import solve_mpc_cohort


def cohorts_now(o, K):
    n = o.arr.n; B0 = np.zeros((K + 1, n, n))
    if K == 0:
        B0[0] = o.Dnow; return B0
    B0[0] = o.Dnew
    for a in range(1, K): B0[a] = o.Qage[a]
    B0[K] = o.Qage[K:].sum(0)
    return B0


class CohortLBL(LBL):
    def __init__(self, K=2, **kw):
        kw.pop("p_plan", None); super().__init__(p_plan=1.0, **kw); self.K = int(K)

    def solve(self, o, return_plan=False):
        H, S = self.H, self.S
        D = self.forecast(o, H, S)
        B0 = cohorts_now(o, self.K)
        assert np.allclose(B0.sum(0), o.Dnow, atol=1e-6), "cohorts must add up to the current requests"
        t0 = time.perf_counter()
        pax, reb, info = solve_mpc_cohort(o.arr, o.t, o.acc, o.dacc[:H + 1], D, H, self.K, B0, self.wc)
        self.solve_times.append(time.perf_counter() - t0)
        if pax is None:
            self.fail += 1; pax = greedy_match(o.acc, o.Dnow, o.arr.price[o.t]); reb = np.zeros_like(pax)
        return pax, reb, info


def make_cohort(spec, seed):
    from policies.policies_v8 import make_v8
    if spec.get("kind") == "lbl_cohort":
        s = dict(spec); s.pop("kind"); return CohortLBL(seed=seed, **s)
    return make_v8(spec, seed)
