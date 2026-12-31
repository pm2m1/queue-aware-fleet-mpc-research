"""Certified error-budget trigger for the zone agents (Phase 3, decisions/trigger2_plan.md).

MultiAgent (policies_v4.py) = zone agents serve their own queues and follow the last fleet plan; the coordinator re-plans on
a detector alarm or every K steps. TimerMA (policies_trigger.py) re-plans on a timer. BoundMA re-plans when a certified
bound on the value the stale plan can lose passes a budget:

Proposition 2 (statistics/extension/PROPOSITIONS.md): pricing with the duals y0 of the last plan after the right-hand side
moves by db loses at most (y0 - y1)'db <= ||y0 - y1||_inf ||db||_1 <= 2 Y ||db||_1, where Y bounds every dual. For this LP
the value of one more rider or vehicle in any row is at most the largest fare plus the wait cost over the horizon,
Y = max fare + kappa * H. Its checks showed the loss comes from demand rows, not vehicle rows (vehicle changes misvalued at
most 0.04% of plan value), so db is the demand that arrived since the last plan minus the demand that plan forecast for
the same steps (scenario mean). The agent keeps B = 2 Y sum_steps ||db||_1 and calls the coordinator when B > tau * |V0|,
V0 being the last plan's value, or when the plan runs out (H steps). So between calls the stale-price value loss is
certified to be at most tau * |V0|. tau is the only parameter.
Everything else (detectors, plan, local service, plan-following) is MultiAgent's code, called unchanged.
"""
import numpy as np

from policies.policies import greedy_match
from policies.policies_v4 import MultiAgent


class BoundMA(MultiAgent):
    def __init__(self, tau=0.01, **kw):
        kw.pop("K", None); kw.pop("event", None)
        super().__init__(K=10**9, event=False, **kw); self.tau = float(tau)
        self.Dfc = None; self.V0 = None; self.B = 0.0; self.bound_log = []

    def solve(self, o, return_plan=False):
        orig = self.forecast
        def fc(o_, H_, S_):
            D = orig(o_, H_, S_); self.Dfc = np.asarray(D, float).mean(0); return D
        self.forecast = fc
        try:
            pax, reb, info = super().solve(o, return_plan=return_plan)
        finally:
            self.forecast = orig
        self.V0 = abs(float(info.get("obj", 0.0))) if isinstance(info, dict) else None
        return pax, reb, info

    def plan(self, env, o):
        self.update(o); n = o.arr.n
        call = self.t_sync is None or (o.t - self.t_sync) >= self.H
        if not call:
            k = o.t - self.t_sync
            if self.Dfc is not None and k < len(self.Dfc):
                Y = float(np.max(o.arr.price[o.t])) + self.wc * self.H
                self.B += 2.0 * Y * float(np.abs(o.Dnew - self.Dfc[k]).sum())
            call = self.V0 is not None and self.B > self.tau * self.V0
        self.bound_log.append(self.B)
        if call:
            pax, reb, info = self.solve(o, return_plan=True)
            self.planR = info.get("reb_plan"); self.t_sync = o.t; self.stats["syncs"] += 1; self.B = 0.0
            self.msgs += 2 * n; self.rounds.append(1)
            return pax, reb
        self.rounds.append(0)                                          # below: verbatim MultiAgent local step
        pax = greedy_match(o.acc, o.Dnow, o.arr.price[o.t])
        idle = o.acc - pax.sum(1); k = o.t - self.t_sync
        R = self.planR[k] if self.planR is not None and k < len(self.planR) else np.zeros((n, n))
        out = R.sum(1); scale = np.where(out > idle, idle / np.maximum(out, 1e-9), 1.0)
        reb = R * np.maximum(scale, 0.0)[:, None]
        return pax, reb
