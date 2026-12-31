"""Proportional-service reactive rule (Study 9, decisions/study9_plan.md).

The reactive rule of every earlier study serves waiting riders with policies.greedy_match: in each origin, idle cars
go to riders in descending order of fare. Proposition 3 compares look-ahead with *proportional* service instead, where
every trip class is served at the same rate. This arm keeps the reactive rule's rebalancing (ReactiveFluid) and replaces
only the matching: in origin i with a_i idle cars and w_ij waiting riders to j, it serves

    x_ij = w_ij * min(1, a_i / sum_j w_ij),

so every destination from i is served at the same fraction. It uses no fare, so its riders lost cannot depend on the
fare table (a registered gate in Study 9).
"""
import numpy as np

from policies.policies_v3 import ReactiveFluid


def proportional_match(acc, Dnow):
    """Serve each origin's waiting riders at one common fraction, capped by its idle cars."""
    W = np.asarray(Dnow, float)
    tot = W.sum(1)
    frac = np.where(tot > 0, np.minimum(1.0, np.asarray(acc, float) / np.maximum(tot, 1e-12)), 0.0)
    return W * frac[:, None]


class ReactiveProp(ReactiveFluid):
    """ReactiveFluid rebalancing with proportional (fare-blind) matching. Runs through the runner's joint path:
    plan() returns the matching and no rebalancing, so the runner calls rebalance() as for any rule-based arm."""
    joint = True
    name = "reactive_prop"

    def plan(self, env, o):
        return proportional_match(o.acc, o.Dnow), None
