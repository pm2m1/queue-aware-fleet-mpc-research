"""Regenerates the Study 9 tables (decisions/study9_plan.md) from raw episode files.
usage: python experiments/analyze_study9.py RAW OUT      RAW holds runs_s9/{flip,original}/ as written by run_study9.sh.
Intervals: 95% percentile, 10,000 bootstrap resamples of evenings (all seeds of a drawn evening kept), ratio of summed
totals minus 1, in percent. rng 20270107."""
import glob, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from experiments.analyze_extension import check_hashes, episodes, boot_unit

BETA, RNG = 0.5, 20270107


def load(RAW, tab):
    files = sorted(glob.glob(f"{RAW}/runs_s9/{tab}/*_meta.csv"))
    assert len(files) == 23, f"{tab}: expected 23 evenings, found {len(files)}"
    E = pd.concat([episodes(f[:-9]) for f in files], ignore_index=True)
    r = pd.concat([pd.read_csv(f[:-9] + ".csv") for f in files], ignore_index=True)
    tt = r.groupby(["scenario", "seed", "policy"]).agg(pax_cost=("pax_cost", "sum")).reset_index()
    return E.merge(tt, on=["scenario", "seed", "policy"])


def gates(E, name):
    return dict(part=name, episodes=len(E), solver_failures=int(E.solver_failures.sum()),
                max_conserv_err=float(E.max_conserv_err.max()), max_service_excess=float(E.max_service_excess.max()))


def cmp(E, x, ref, **keys):
    L = boot_unit(E, "lost", x, ref, "scenario", seed=RNG); P = boot_unit(E, "profit", x, ref, "scenario", seed=RNG)
    return dict(**keys, arm=x, ref=ref, lost_pct=L["pct"], lost_lo=L["lo"], lost_hi=L["hi"], profit_pct=P["pct"],
                profit_lo=P["lo"], profit_hi=P["hi"], n_evenings=L["n_units"], n_pairs=L["n_pairs"])


def trip(E, arm):
    s = E[E.policy == arm]; return float(s.pax_cost.sum() / (BETA * s.served.sum()))


def main():
    RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/study9_plan.sha256")
    F, O = load(RAW, "flip"), load(RAW, "original")
    G = [gates(F, "flip"), gates(O, "original")]
    # Gate G9 (registered): proportional matching and reactive rebalancing use no fare, so riders lost by
    # reactive_prop must be identical under both fare tables, evening by evening and seed by seed.
    pf = F[F.policy == "reactive_prop"].set_index(["scenario", "seed"]).lost
    po = O[O.policy == "reactive_prop"].set_index(["scenario", "seed"]).lost
    inv = float((pf - po.reindex(pf.index)).abs().max())
    G.append(dict(part="G9 reactive_prop invariance", max_abs_diff_lost=inv))
    pd.DataFrame(G).to_csv(f"{OUT}/study9_gates.csv", index=False)
    assert all(g.get("solver_failures", 0) == 0 for g in G[:2]), "solver failure: stop and explain (plan, Gates)"
    assert max(g["max_conserv_err"] for g in G[:2]) < 1e-6, "conservation gate failed"
    assert inv < 1e-6, f"G9 failed: reactive_prop riders lost differ between fare tables by {inv}"
    rows = []
    for tab, E in [("flip", F), ("original", O)]:
        for x, ref in [("nowait", "reactive_prop"), ("reactive", "reactive_prop"), ("nowait", "reactive")]:
            rows.append(cmp(E, x, ref, fares=tab))
    T = pd.DataFrame(rows); T["verdict"] = ""
    a = (T.fares == "flip") & (T.arm == "nowait") & (T.ref == "reactive_prop")
    lo, hi = T.loc[a, "lost_lo"].iloc[0], T.loc[a, "lost_hi"].iloc[0]
    T.loc[a, "verdict"] = "P9a supported" if lo > 0 else ("P9a refuted" if hi < 0 else "P9a null")
    b = (T.fares == "original") & (T.arm == "nowait") & (T.ref == "reactive_prop")
    T.loc[b, "verdict"] = "P9b consistent" if T.loc[b, "lost_hi"].iloc[0] < 0 else (
        "P9b inconsistent" if T.loc[b, "lost_lo"].iloc[0] > 0 else "P9b null")
    T.to_csv(f"{OUT}/study9_comparator.csv", index=False)
    # S9c: change of log(lost_nowait / lost_reactive_prop) between tables, same evening draws for both
    def per_ev(E): return E.pivot_table(index="scenario", columns="policy", values="lost", aggfunc="sum")
    wf, wo = per_ev(F), per_ev(O)
    def did(f):
        o = wo.loc[f.index]
        return np.log(f.nowait.sum() / f.reactive_prop.sum()) - np.log(o.nowait.sum() / o.reactive_prop.sum())
    idx = np.random.default_rng(RNG).integers(0, len(wf), size=(10000, len(wf)))
    bs = np.array([did(wf.iloc[ii]) for ii in idx]); lo2, hi2 = np.percentile(bs, [2.5, 97.5])
    extra = [dict(quantity="S9c log-ratio change (flip - original), nowait/reactive_prop riders lost", value=did(wf), lo=lo2, hi=hi2)]
    for tab, E in [("flip", F), ("original", O)]:
        extra.append(dict(quantity=f"S9e mean served trip (min), nowait - reactive_prop, {tab}",
                          value=trip(E, "nowait") - trip(E, "reactive_prop"), lo=np.nan, hi=np.nan))
        extra.append(dict(quantity=f"S9e mean served trip (min), reactive - reactive_prop, {tab}",
                          value=trip(E, "reactive") - trip(E, "reactive_prop"), lo=np.nan, hi=np.nan))
        for arm in ["nowait", "reactive", "reactive_prop"]:
            s = E[E.policy == arm]
            extra.append(dict(quantity=f"riders lost share (%), {arm}, {tab}", value=100 * s.lost.sum() / s.requests.sum(), lo=np.nan, hi=np.nan))
    pd.DataFrame(extra).to_csv(f"{OUT}/study9_extra.csv", index=False)
    print(T.round(2).to_string(index=False)); print(pd.DataFrame(extra).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
