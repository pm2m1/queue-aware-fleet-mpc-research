"""LBL planner that also records the LP's sensitivity to each origin's retention coefficient (Phase 2, DFL-LP).

By the envelope theorem, the derivative of the LP's optimal value with respect to the retention coefficient keep_z of
the backlog rows of origin z is sum over those rows of (dual x carried-over riders). mpc_lp_queue_v3 returns the duals
of the backlog rows as `wait_val` (checked against finite differences in tests/test_lp_queue_v3_duals.py) and the planned
service `pax_plan`; this class sums |dual| x (planned unserved new demand) per origin over the episode, an approximation
of |dual x carry| that ignores the carried backlog. It changes no decision: the plan is the one
LBL would make.
"""
import numpy as np

from policies.policies_v4 import LBL
from policies.mpc_lp_queue_v3 import solve_mpc_queue
from policies.policies import greedy_match


class LBLSens(LBL):
    name = "lbl_sens"

    def __init__(self, **kw):
        super().__init__(**kw); self.sens = None

    def solve(self, o, return_plan=False):
        import time
        H, S = self.H, self.S
        D = self.forecast(o, H, S)
        t0 = time.perf_counter()
        pax, reb, info = solve_mpc_queue(o.arr, o.t, o.acc, o.dacc[:H + 1], D, H, self.p_vec(o), self.wc,
                                         return_plan=return_plan, return_state=True)
        self.solve_times.append(time.perf_counter() - t0)
        if pax is None:
            self.fail += 1; pax = greedy_match(o.acc, o.Dnow, o.arr.price[o.t]); reb = np.zeros_like(pax)
            return pax, reb, info
        n = o.arr.n
        if self.sens is None: self.sens = np.zeros(n)
        wv, xp = np.abs(info["wait_val"]), info["pax_plan"]            # (H-1, n, n), (H, n, n)
        Dm = np.asarray(D, float).mean(0)[:wv.shape[0]]                # scenario-mean demand, (H-1, n, n)
        carry = np.maximum(Dm - xp[:wv.shape[0]], 0.0)                  # riders the plan leaves unserved (backlog ignored)
        self.sens += (wv * carry).sum((0, 2))
        return pax, reb, info


def make_dfl(spec, seed):
    kw = {k: v for k, v in spec.items() if k not in ("kind",)}
    return LBLSens(seed=seed, **kw)
