"""Served-rider bonus baseline for Study 8 (c) (decisions/study8_plan.md).

A spec with "serve_bonus": b builds the inner policy without that key, and plans with every served rider worth b dollars
more than its fare. Only the planner's objective changes: the runner still books revenue at the true fare, so profit is
measured exactly as for every other arm. With p_plan = 1 (no backlog) this is plain look-ahead told to value riders,
the simplest alternative to modelling the waiting riders."""
import numpy as np


class _PriceBonus:
    """Read-only view of bridge.Arrays whose price carries +b on every OD pair with a trip (dt > 0)."""
    def __init__(self, arr, b):
        self._arr = arr
        self.price = arr.price + b * (arr.dt > 0)

    def __getattr__(self, k):
        return getattr(self._arr, k)


def wrap_bonus(make_inner):
    def make(spec, seed):
        b = float(spec.get("serve_bonus") or 0.0)
        if b == 0.0:
            return make_inner(spec, seed)
        s = dict(spec); s.pop("serve_bonus")
        pol = make_inner(s, seed)
        plan = pol.plan

        def plan_with_bonus(env, o):
            arr = o.arr; o.arr = _PriceBonus(arr, b)
            try:
                return plan(env, o)
            finally:
                o.arr = arr
        pol.plan = plan_with_bonus
        pol.serve_bonus = b
        return pol
    return make
