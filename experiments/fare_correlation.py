"""Fare-structure check for Proposition 3 (price of look-ahead for riders).

For each scenario JSON, aggregate the demand records by origin-destination pair, excluding intrazonal pairs and
pairs with zero travel time. Per pair: demand-weighted mean trip time tau and mean fare f. Margin per car-minute
m = f / tau - beta (beta = 0.5, the per-minute driving cost of every scenario here).

Reported:
  spearman_unweighted   Spearman(tau, m) over OD pairs, each pair counted once (the value quoted in the paper)
  spearman_weighted     demand-weighted Spearman (weighted Pearson of the ranks), a robustness check
  share_increasing      demand-weighted share of pair pairs (j, k) with tau_k > tau_j whose margin also rises
                        (1 = margin strictly increasing in trip time: Prop 3(a); 0 = strictly decreasing: Prop 3(c))

Usage: python experiments/fare_correlation.py OUT.csv SCENARIO.json[:FARES.csv] [...]
A FARES.csv (14x14 region matrix with header row and index column, as configs/geo/fare_usd.csv) replaces the
scenario's prices, which is how the flipped fare table of Study 8 is checked.
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BETA = 0.5


def od_table(scenario_path, fares_path=None):
    d = json.load(open(scenario_path))
    F = pd.read_csv(fares_path, index_col=0).values if fares_path else None
    od = {}
    for it in d["demand"]:
        o, t = it["origin"], it["destination"]
        if o == t or it["travel_time"] <= 0:
            continue
        price = F[o, t] if F is not None else it["price"]
        a = od.setdefault((o, t), [0.0, 0.0, 0.0])
        a[0] += it["demand"]; a[1] += it["demand"] * it["travel_time"]; a[2] += it["demand"] * price
    g = pd.DataFrame([(o, t, v[0], v[1] / v[0], v[2] / v[0]) for (o, t), v in od.items() if v[0] > 0],
                     columns=["origin", "destination", "demand", "tau", "fare"])
    g["margin_per_min"] = g.fare / g.tau - BETA
    return g


def weighted_spearman(x, y, w):
    rx, ry = pd.Series(x).rank().values, pd.Series(y).rank().values
    c = np.cov(rx, ry, aweights=w)
    return c[0, 1] / np.sqrt(c[0, 0] * c[1, 1])


def share_increasing(g):
    t, m, w = g.tau.values, g.margin_per_min.values, g.demand.values
    up = (t[:, None] < t[None, :])
    agree = up & (m[:, None] < m[None, :])
    W = w[:, None] * w[None, :]
    return float((W * agree).sum() / (W * up).sum())


def summarise(spec):
    scen, _, fares = spec.partition(":")
    g = od_table(scen, fares or None)
    return dict(scenario=scen.split("/")[-1], fares=(fares.split("/")[-1] if fares else "scenario"), od_pairs=len(g),
                spearman_unweighted=spearmanr(g.tau, g.margin_per_min).correlation,
                spearman_weighted=weighted_spearman(g.tau, g.margin_per_min, g.demand),
                share_increasing=share_increasing(g),
                margin_iqr_lo=np.percentile(g.margin_per_min, 25), margin_iqr_hi=np.percentile(g.margin_per_min, 75),
                mean_fare=float((g.demand * g.fare).sum() / g.demand.sum()))


if __name__ == "__main__":
    rows = [summarise(s) for s in sys.argv[2:]]
    out = pd.DataFrame(rows)
    out.to_csv(sys.argv[1], index=False)
    print(out.round(3).to_string(index=False))
