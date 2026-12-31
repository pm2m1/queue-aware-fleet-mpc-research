"""Make a FleetPy request file with an unannounced surge, for the FleetPy NYC study (decisions/study11_plan.md).

An event lets out around Madison Square Garden: between t0 and t1 the requests that start in the surge zones are
multiplied by `mult`. Each extra request copies a randomly drawn recorded request of the same file that starts in a surge
zone at any time of the evening (so its origin node and destination node are real), with a request time drawn uniformly
in [t0, t1). Extra request ids start at 9_000_000_000 so they never collide with recorded ones. No planner is told about
the surge: the myopic forecast sees it only through the requests that arrive.

usage: python fleetpy_ext/make_surge.py IN.csv OUT.csv NODE_ZONE.csv --zones 42,47,17 --t0 66600 --t1 69300
                                         --mult 4 --evening 61200,75600 --seed 0
"""
import argparse

import numpy as np
import pandas as pd


def make(inp, out, node_zone, zones, t0, t1, mult, evening, seed):
    rq = pd.read_csv(inp)
    nz = pd.read_csv(node_zone).set_index("node_index").zone_id
    rq["zone"] = rq.start.map(nz)
    ev = rq[(rq.rq_time >= evening[0]) & (rq.rq_time < evening[1]) & rq.zone.isin(zones)]
    base = rq[(rq.rq_time >= t0) & (rq.rq_time < t1) & rq.zone.isin(zones)]
    n_extra = int(round((mult - 1) * len(base)))
    rng = np.random.default_rng(seed)
    pick = ev.iloc[rng.integers(0, len(ev), n_extra)].copy()
    pick["rq_time"] = np.sort(rng.integers(t0, t1, n_extra))
    pick["request_id"] = 9_000_000_000 + np.arange(n_extra)
    allrq = pd.concat([rq, pick], ignore_index=True).drop(columns="zone").sort_values(["rq_time", "request_id"])
    allrq.to_csv(out, index=False)
    return len(base), n_extra


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("inp"); a.add_argument("out"); a.add_argument("node_zone")
    a.add_argument("--zones", default="42,47,17"); a.add_argument("--t0", type=int, default=66600)
    a.add_argument("--t1", type=int, default=69300); a.add_argument("--mult", type=float, default=4.0)
    a.add_argument("--evening", default="61200,75600"); a.add_argument("--seed", type=int, default=0)
    x = a.parse_args()
    b, e = make(x.inp, x.out, x.node_zone, [int(z) for z in x.zones.split(",")], x.t0, x.t1, x.mult,
                [int(v) for v in x.evening.split(",")], x.seed)
    print(f"{x.out}: {b} recorded surge-zone requests in the window, {e} added")
