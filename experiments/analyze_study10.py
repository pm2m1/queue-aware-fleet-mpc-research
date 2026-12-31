"""Study 10 analysis (decisions/study10_plan.md): certified error-budget trigger vs alarm trigger, timer and always-call.
Unit = seed (sum over the 8 regimes). Ratio of summed totals minus 1, 95% percentile interval from 10,000 bootstrap
resamples of seeds, rng 20270111.
usage: python experiments/analyze_study10.py RAW OUT      (RAW holds runs_s10/)"""
import glob, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from experiments.analyze_extension import check_hashes, episodes

RNG = 20270111
SHIFT = ["surge", "collapse", "drift", "shock_drift", "correlated", "wrong_forecast"]


def boot(E, col, x, ref):
    w = E.pivot_table(index=["seed", "scenario"], columns="policy", values=col, aggfunc="sum")[[x, ref]].dropna()
    ps = w.groupby(level="seed").sum(); a, b = ps[x].to_numpy(), ps[ref].to_numpy()
    idx = np.random.default_rng(RNG).integers(0, len(a), size=(10000, len(a)))
    bs = a[idx].sum(1) / b[idx].sum(1) - 1; lo, hi = np.percentile(bs, [2.5, 97.5])
    return 100 * (a.sum() / b.sum() - 1), 100 * lo, 100 * hi, len(w)


def main():
    RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/study10_plan.sha256")
    files = sorted(glob.glob(f"{RAW}/runs_s10/*_meta.csv")); assert len(files) == 8, f"expected 8 regimes, found {len(files)}"
    E = pd.concat([episodes(f[:-9]) for f in files], ignore_index=True)
    assert len(E) == 640, len(E)
    G = pd.DataFrame([dict(episodes=len(E), solver_failures=int(E.solver_failures.sum()), max_conserv_err=float(E.max_conserv_err.max()),
                           **{f"call_rate_{p}": float(E[E.policy == p].rounds_mean.mean()) for p in ["ma_event", "ma_timer", "ma_bound"]})])
    G.to_csv(f"{OUT}/study10_gates.csv", index=False)
    assert G.max_conserv_err.iloc[0] < 1e-6, "conservation gate failed"
    rows = []
    for subset, d in [("all", E), ("shift", E[E.scenario.isin(SHIFT)]), ("quiet", E[~E.scenario.isin(SHIFT)])]:
        for x, ref in [("ma_bound", "ma_event"), ("ma_bound", "ma_timer"), ("ma_event", "ma_timer"), ("ma_bound", "final_qA"),
                       ("ma_event", "final_qA")]:
            L = boot(d, "lost", x, ref); P = boot(d, "profit", x, ref)
            rows.append(dict(regimes=subset, arm=x, ref=ref, lost_pct=L[0], lost_lo=L[1], lost_hi=L[2], profit_pct=P[0],
                             profit_lo=P[1], profit_hi=P[2], n_pairs=L[3]))
    T = pd.DataFrame(rows); T["verdict"] = ""
    for ref, name in [("ma_event", "B10a"), ("ma_timer", "B10b")]:
        m = (T.regimes == "all") & (T.arm == "ma_bound") & (T.ref == ref); r = T[m].iloc[0]
        win = (r.lost_hi < 0) or (r.profit_lo > 0); harm = (r.lost_lo > 0) or (r.profit_hi < 0)
        T.loc[m, "verdict"] = f"{name}: " + ("certified trigger wins" if win and not harm else
                                             "certified trigger loses" if harm and not win else
                                             "mixed" if win and harm else "no clear difference")
    T.to_csv(f"{OUT}/study10_trigger.csv", index=False); print(G.to_string(index=False)); print(T.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
