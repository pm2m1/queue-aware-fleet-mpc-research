"""AMoD-Shock metrics, per episode, from the runners' standard files (one definition for every track):
  riders_lost        riders who left unserved (fluid count)
  lost_pct           riders_lost / requests
  profit             fares - trip costs - rebalancing costs
  J                  profit - kappa * waiting rider-steps (kappa = $4): the planner-agnostic objective of Phase 2
  wait_p95_min       95th percentile wait of served riders
  zone_loss_gini     request-weighted Gini of per-origin loss rates
  zone_loss_worst    worst origin's loss rate
  solver_failures    planner steps that fell back (any count > 0 is reported, never hidden)
  max_conserv_err    riders and vehicles must be conserved to 1e-6
"""
import glob
import numpy as np, pandas as pd

from experiments.rider_metrics import load

KAPPA = 4.0


def episodes_table(meta_glob):
    files = sorted(glob.glob(meta_glob)); rows = []
    for mf in files:
        m = pd.read_csv(mf); r = pd.read_csv(mf[:-9] + ".csv")
        g = r.groupby(["scenario", "seed", "policy"]).agg(requests=("requests", "sum"), profit=("profit", "sum"),
                                                          wait_steps=("backlog", "sum")).reset_index()
        rows.append(m.merge(g, on=["scenario", "seed", "policy"]))
    E = pd.concat(rows, ignore_index=True)
    R = load(meta_glob)[["scenario", "seed", "policy", "zone_loss_gini", "zone_loss_worst"]]
    E = E.merge(R, on=["scenario", "seed", "policy"], how="left")
    out = pd.DataFrame(dict(scenario=E.scenario, seed=E.seed, policy=E.policy, requests=E.requests, riders_lost=E.q_abandoned,
                            lost_pct=100 * E.q_abandoned / E.requests, profit=E.profit, J=E.profit - KAPPA * E.wait_steps,
                            wait_p95_min=E.wait_p95_min, zone_loss_gini=E.zone_loss_gini, zone_loss_worst=E.zone_loss_worst,
                            solver_failures=E.solver_failures, max_conserv_err=E.max_conserv_err))
    assert (out.max_conserv_err < 1e-6).all(), "conservation failed in some episode"
    return out
