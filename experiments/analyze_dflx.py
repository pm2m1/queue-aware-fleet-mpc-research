"""Exploratory (dev seeds 1-3, NOT pre-registered): is there room for decision-focused patience learning?

For each true rider world (geometric p in {0.1, 0.3, 0.6} per 3-min step, or deadline D3) and regime, the sweep runs the
queue-LP planner with a range of planning abandonment rates p_plan. From each run's own logged steps we compute the
censored geometric MLE  p_hat = sum(abandoned) / sum(at risk),  at risk = abandoned + backlog left after abandonment.

  * p_PO  (decision-optimal, "performatively optimal"): argmin over p_plan of riders lost (profit reported beside it).
  * p_PS  (estimate-then-optimise fixed point, "performatively stable"): p_plan where p_hat(p_plan) = p_plan, found by
          linear interpolation of p_hat(p) - p on the grid. Repeated refitting converges here when the map is a contraction.
  * J     realised planner objective = profit - 4 * sum(backlog rider-steps); p_PO_J maximises it, gapJ_pct is
          the % shortfall of J at p_PS.  (Primary for go/no-go: riders-optimal p is a different objective.)
  * gap   riders lost at p_PS minus at p_PO (percentage points), by interpolation on the grid.

Usage: analyze_dflx.py RUNS_DIR OUT_CSV
"""
import glob, os, sys
import numpy as np, pandas as pd

WAIT_COST = 4.0   # $ per waiting rider-step, as in final_qA


def summarise(path):
    rows = pd.read_csv(path); meta = pd.read_csv(path.replace(".csv", "_meta.csv"))
    world, regime = os.path.basename(path)[:-4].split("_", 1)
    g = rows.groupby(["policy", "seed"]).agg(ab=("abandoned", "sum"), bl=("backlog", "sum"), profit=("profit", "sum")).reset_index()
    m = meta[["policy", "seed", "q_arrivals", "q_served", "wait_mean_min", "wait_p95_min"]]
    g = g.merge(m, on=["policy", "seed"])
    g["lost_pct"] = 100 * (g.q_arrivals - g.q_served) / g.q_arrivals
    g["p_hat"] = g.ab / (g.ab + g.bl).clip(lower=1e-9)
    g["J"] = g.profit - WAIT_COST * g.bl          # the planner's own objective, realised
    g["p_plan"] = g.policy.str.replace("pp", "").astype(float)
    summarise.per_seed = getattr(summarise, "per_seed", []) + [g.assign(world=world, regime=regime)]
    s = g.groupby("policy").agg(lost_pct=("lost_pct", "mean"), lost_sd=("lost_pct", "std"), profit=("profit", "mean"), J=("J", "mean"),
                                p_hat=("p_hat", "mean"), wait_p95=("wait_p95_min", "mean"), n=("seed", "nunique")).reset_index()
    s["p_plan"] = s.policy.str.replace("pp", "").astype(float)
    s = s.sort_values("p_plan"); s.insert(0, "regime", regime); s.insert(0, "world", world)
    return s


def fixed_points(s):
    x, d = s.p_plan.values, (s.p_hat - s.p_plan).values
    out = []
    for i in range(len(x) - 1):
        if d[i] == 0: out.append(x[i])
        elif d[i] * d[i + 1] < 0: out.append(x[i] + (x[i + 1] - x[i]) * d[i] / (d[i] - d[i + 1]))
    if d[-1] == 0: out.append(x[-1])
    return out


if __name__ == "__main__":
    runs, out = sys.argv[1], sys.argv[2]
    S = pd.concat([summarise(p) for p in sorted(glob.glob(os.path.join(runs, "*.csv"))) if not p.endswith("_meta.csv")])
    S.to_csv(out.replace(".csv", "_grid.csv"), index=False)
    res = []
    for (w, r), s in S.groupby(["world", "regime"]):
        po = s.loc[s.lost_pct.idxmin()]; fps = fixed_points(s)
        lost_at = lambda p: float(np.interp(p, s.p_plan, s.lost_pct))
        pj = s.loc[s.J.idxmax()]; J_at = lambda p: float(np.interp(p, s.p_plan, s.J))
        res.append(dict(world=w, regime=r, p_PO_J=pj.p_plan,
                        gapJ_pct=max((100 * (pj.J - J_at(p)) / abs(pj.J) for p in fps), default=np.nan), p_PO=po.p_plan, lost_PO=po.lost_pct, profit_PO=po.profit,
                        p_PS=";".join(f"{p:.3f}" for p in fps) or "none",
                        lost_PS=";".join(f"{lost_at(p):.2f}" for p in fps) or "",
                        gap_pp=max((lost_at(p) - po.lost_pct for p in fps), default=np.nan),
                        lost_nowait=float(s.loc[s.p_plan == 1.0, "lost_pct"].iloc[0]) if (s.p_plan == 1.0).any() else np.nan,
                        p_hat_range=f"{s.p_hat.min():.3f}-{s.p_hat.max():.3f}", seeds=int(s.n.min())))
    P = pd.concat(summarise.per_seed)
    for row in res:                                        # per-seed paired shortfall at the pooled fixed point(s)
        ps = [float(x) for x in row["p_PS"].split(";")] if row["p_PS"] != "none" else []
        d = []
        for sd, q in P[(P.world == row["world"]) & (P.regime == row["regime"])].groupby("seed"):
            q = q.sort_values("p_plan")
            d += [max(100 * (q.loc[q.p_plan == row["p_PO_J"], "J"].iloc[0] - np.interp(p, q.p_plan, q.J)) / abs(q.J.max()) for p in ps)] if ps else []
        row["gapJ_seed_mean"], row["gapJ_seed_min"] = (np.mean(d), np.min(d)) if d else (np.nan, np.nan)
    R = pd.DataFrame(res); R.to_csv(out, index=False); print(R.to_string(index=False))
