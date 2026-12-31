"""Regenerates the Study 12 tables (decisions/study12_plan.md) from the raw learner and grid outputs.
usage: python experiments/analyze_study12.py RAW OUT      (RAW holds runs_dfl_conf/, runs_dfl_cgrid/, runs_cc_conf/)
A learning run = one learner on one (world, regime) cell with one training seed; its J is the mean over the evaluation
seeds 4201-4203. Comparisons are ratios of summed J minus 1, in percent, with 95% percentile intervals from 10,000
bootstrap resamples of learning runs, stratified by cell (rng 20270120). The grid best of a cell is the largest mean J
over the planning-p grid on the same evaluation seeds; it is held fixed in the bootstrap."""
import ast
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from experiments.analyze_extension import check_hashes  # noqa: E402

RNG, B, KAPPA = 20270120, 10000, 4.0
MISSPEC = ["deadline3", "twostage", "mixture", "zones"]
WORLDS = ["geom0.1", "geom0.3", "geom0.6"] + MISSPEC
TRAIN, EVAL = [4101, 4102, 4103, 4104, 4105], [4201, 4202, 4203]


def _lit(v):
    return v if isinstance(v, (list, dict)) else ast.literal_eval(v)


def learners(d, domain):
    rows = []
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        r = json.load(open(f)); n = os.path.basename(f)[:-5].split("_")
        ev = _lit(r["eval"]); th = _lit(r["theta"])
        rows.append(dict(domain=domain, world=n[0], regime=n[1], learner="_".join(n[2:-1]), train_seed=int(r["train_seed"]),
                         J=float(np.mean([e["J"] for e in ev])), lost=float(np.mean([e["lost"] for e in ev])),
                         eval_seeds=tuple(sorted(e["seed"] for e in ev)), p_mean=float(np.mean(th["p"])),
                         solver_failures=int(sum(e["solver_failures"] for e in ev)
                                             + sum(t.get("solver_failures", 0) for t in _lit(r.get("train", "[]"))))))
    return pd.DataFrame(rows)


def grid_best(d):
    out = []
    for f in sorted(glob.glob(os.path.join(d, "*_meta.csv"))):
        w, reg = os.path.basename(f).replace("_meta.csv", "").split("_")
        s = pd.read_csv(f.replace("_meta.csv", ".csv"))
        j = s.groupby(["seed", "policy"]).apply(lambda r: r.profit.sum() - KAPPA * r.backlog.sum(), include_groups=False)
        m = j.groupby(level="policy").mean()
        out.append(dict(world=w, regime=reg, pp_best=float(m.idxmax()[2:]), J_best=float(m.max()),
                        seeds=tuple(sorted(s.seed.unique())), solver_failures=int(pd.read_csv(f).solver_failures.sum())))
    return pd.DataFrame(out)


def boot(pairs, rng):
    """pairs: DataFrame with columns cell, a, b (one row per learning run). Ratio sum(a)/sum(b) - 1, stratified by cell."""
    groups = [g[["a", "b"]].to_numpy() for _, g in pairs.groupby("cell")]
    point = 100 * (pairs.a.sum() / pairs.b.sum() - 1)
    bs = np.empty(B)
    for i in range(B):
        sa = sb = 0.0
        for g in groups:
            k = g[rng.integers(0, len(g), len(g))]; sa += k[:, 0].sum(); sb += k[:, 1].sum()
        bs[i] = sa / sb - 1
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(pct=point, lo=100 * lo, hi=100 * hi, n_runs=len(pairs), n_cells=len(groups))


def paired(L, x, ref, cells):
    w = L[L.learner.isin([x, ref])].pivot_table(index=["world", "regime", "train_seed"], columns="learner", values="J")
    w = w.dropna().reset_index(); w = w[w.apply(lambda r: (r.world, r.regime) in cells, axis=1)]
    return pd.DataFrame(dict(cell=w.world + "_" + w.regime, a=w[x], b=w[ref]))


def main():
    RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/study12_plan.sha256")
    F = learners(os.path.join(RAW, "runs_dfl_conf"), "fleet"); C = learners(os.path.join(RAW, "runs_cc_conf"), "callcentre")
    G = grid_best(os.path.join(RAW, "runs_dfl_cgrid"))
    gates = dict(fleet_runs=len(F), fleet_runs_planned=560, cc_runs=len(C), cc_runs_planned=560, grid_cells=len(G),
                 grid_cells_planned=14, fleet_solver_failures=int(F.solver_failures.sum()),
                 cc_solver_failures=int(C.solver_failures.sum()), grid_solver_failures=int(G.solver_failures.sum()),
                 seeds_ok=bool(set(F.train_seed) <= set(TRAIN) and set(C.train_seed) <= set(TRAIN)
                               and all(s == tuple(EVAL) for s in F.eval_seeds) and all(s == tuple(EVAL) for s in G.seeds)))
    pd.DataFrame([gates]).to_csv(f"{OUT}/study12_gates.csv", index=False); print(pd.DataFrame([gates]).T.to_string())
    for k in ["fleet", "cc", "grid"]:
        p = "grid_cells" if k == "grid" else f"{k}_runs"
        assert gates[p] == gates[p + "_planned"], f"{k}: {gates[p]} of {gates[p + '_planned']} (plan, Gates)"
    assert gates["seeds_ok"], "a run used seeds outside the plan"
    F.drop(columns="eval_seeds").to_csv(f"{OUT}/study12_runs_fleet.csv", index=False)
    C.drop(columns="eval_seeds").to_csv(f"{OUT}/study12_runs_callcentre.csv", index=False)
    G.drop(columns="seeds").to_csv(f"{OUT}/study12_grid_best.csv", index=False)
    rng = np.random.default_rng(RNG)
    mis = {(w, r) for w in MISSPEC for r in ["stationary", "surge"]}
    surge = {(w, "surge") for w in WORLDS}
    rows = []
    # P12a: refit vs the grid best, misspecified worlds pooled
    R = F[F.learner == "refit"].merge(G[["world", "regime", "J_best"]], on=["world", "regime"])
    R = R[R.apply(lambda r: (r.world, r.regime) in mis, axis=1)]
    b = boot(pd.DataFrame(dict(cell=R.world + "_" + R.regime, a=R.J, b=R.J_best)), rng)
    v = "P12a supported" if b["lo"] > -1 else ("P12a refuted" if b["hi"] < -1 else "P12a inconclusive")
    rows.append(dict(test="P12a", domain="fleet", cells="misspecified", arm="refit", ref="grid best", **b, verdict=v))
    # P12b: refit vs fixed, surge, all worlds pooled
    b = boot(paired(F, "refit", "fixed", surge), rng)
    v = "P12b supported" if b["lo"] > 0 else ("P12b refuted" if b["hi"] < 0 else "P12b null")
    rows.append(dict(test="P12b", domain="fleet", cells="surge, all worlds", arm="refit", ref="fixed", **b, verdict=v))
    # secondary: every other learner vs refit, misspecified pooled; refit vs fixed stationary; call centre
    for x in ["dfl_po", "dfl_lp", "bandit", "eto_km", "eto_geom", "oracle_fit", "fixed"]:
        rows.append(dict(test="S12c", domain="fleet", cells="misspecified", arm=x, ref="refit",
                         **boot(paired(F, x, "refit", mis), rng), verdict=""))
    rows.append(dict(test="S12d", domain="fleet", cells="stationary, all worlds", arm="refit", ref="fixed",
                     **boot(paired(F, "refit", "fixed", {(w, "stationary") for w in WORLDS}), rng), verdict=""))
    rows.append(dict(test="S12e", domain="callcentre", cells="surge, all worlds", arm="refit", ref="fixed",
                     **boot(paired(C, "refit", "fixed", surge), rng), verdict=""))
    for x in ["dfl_po", "dfl_lp", "bandit"]:
        rows.append(dict(test="S12e", domain="callcentre", cells="misspecified", arm=x, ref="refit",
                         **boot(paired(C, x, "refit", mis), rng), verdict=""))
    T = pd.DataFrame(rows); T.to_csv(f"{OUT}/study12_tests.csv", index=False); print(T.round(3).to_string(index=False))
    # per-cell table (S12f): every learner vs the grid best, fleet
    m = F.groupby(["world", "regime", "learner"]).agg(J=("J", "mean"), p_mean=("p_mean", "mean")).reset_index()
    m = m.merge(G[["world", "regime", "J_best", "pp_best"]], on=["world", "regime"])
    m["vs_grid_best_pct"] = 100 * (m.J / m.J_best - 1)
    m.to_csv(f"{OUT}/study12_cells_fleet.csv", index=False)
    print(m.pivot_table(index=["world", "regime"], columns="learner", values="vs_grid_best_pct").round(2).to_string())


if __name__ == "__main__":
    main()
