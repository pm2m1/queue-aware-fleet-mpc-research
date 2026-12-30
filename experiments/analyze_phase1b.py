"""Regenerates the Study 8 and Study 6-amendment-2 tables from raw episode files.
  Study 8 (decisions/study8_plan.md): (a) fare flip, (b) wait-cost sweep, (c) served-rider bonus baseline.
  Study 6b (decisions/sumo_plan_amendment2.md): SUMO with the crash fix, geometric riders and an oracle arm.
usage: python experiments/analyze_phase1b.py RAW OUT
  RAW holds runs_s8/{a_flip,a_original,b_flip,b_original,c_geo,c_bk}/ and runs_sumo2/ as written by run_phase1b.sh.
Each part is computed only when its raw folder is complete. Intervals: 95% percentile, 10,000 bootstrap resamples of
the stated unit, ratio of summed totals minus 1, in percent."""
import glob, json, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from experiments.analyze_extension import ROOT, check_hashes, episodes, boot_unit

BETA = 0.5


def load_part(RAW, part, n_expected):
    files = sorted(glob.glob(f"{RAW}/runs_s8/{part}/*_meta.csv"))
    if len(files) != n_expected:
        return None
    E = pd.concat([episodes(f[:-9]) for f in files], ignore_index=True)
    r = pd.concat([pd.read_csv(f[:-9] + ".csv") for f in files], ignore_index=True)
    tt = r.groupby(["scenario", "seed", "policy"]).agg(pax_cost=("pax_cost", "sum")).reset_index()
    E = E.merge(tt, on=["scenario", "seed", "policy"])
    E["mean_trip_min"] = E.pax_cost / (BETA * E.served)
    return E


def gates(E, name):
    bad = E[(E.solver_failures > 0) | (E.max_conserv_err > 1e-6) | (E.max_service_excess > 1e-6)]
    return dict(part=name, episodes=len(E), failed=len(bad), solver_failures=int(E.solver_failures.sum()),
                max_conserv_err=float(E.max_conserv_err.max()), max_service_excess=float(E.max_service_excess.max()))


def cmp(E, x, ref, unit, rng, **keys):
    L = boot_unit(E, "lost", x, ref, unit, seed=rng); P = boot_unit(E, "profit", x, ref, unit, seed=rng)
    return dict(**keys, arm=x, ref=ref, lost_pct=L["pct"], lost_lo=L["lo"], lost_hi=L["hi"], profit_pct=P["pct"],
                profit_lo=P["lo"], profit_hi=P["hi"], n_units=L["n_units"], n_pairs=L["n_pairs"])


def part_a(RAW):
    F, O = load_part(RAW, "a_flip", 23), load_part(RAW, "a_original", 23)
    if F is None or O is None:
        return None
    # gate: reactive ignores fares, so its riders lost must not depend on the table
    rf = F[F.policy == "reactive"].set_index(["scenario", "seed"]).lost
    ro = O[O.policy == "reactive"].set_index(["scenario", "seed"]).lost
    inv = float((rf - ro.reindex(rf.index)).abs().max())
    # The pre-registered gate assumed the reactive rule ignores fares. It does not: like every non-planner arm in run_v11,
    # it serves riders by RL4AMOD's fare-maximising matching (policies.greedy_match), so who it serves depends on the
    # fare table; only its rebalancing ignores fares. Explained in decisions/study8_plan_amendment2.md; reported, not asserted.
    react_change = 100 * (rf.sum() / ro.reindex(rf.index).sum() - 1)
    rows = []
    for tab, E in [("flip", F), ("original", O)]:
        for x, ref in [("nowait", "reactive"), ("final_qA", "nowait"), ("final_qA", "reactive")]:
            rows.append(cmp(E, x, ref, "scenario", 20270102, part="a", fares=tab))
    T = pd.DataFrame(rows)
    p = (T.fares == "flip") & (T.arm == "nowait") & (T.ref == "reactive")
    lo, hi = T.loc[p, "lost_lo"].iloc[0], T.loc[p, "lost_hi"].iloc[0]
    T["verdict"] = ""; T.loc[p, "verdict"] = "supported" if lo > 0 else ("refuted" if hi < 0 else "null")
    # S8a1: change of log(lost_nowait / lost_reactive) between tables, the same evening draws for both tables
    def per_ev(E):
        w = E.pivot_table(index="scenario", columns="policy", values="lost", aggfunc="sum"); return w
    wf, wo = per_ev(F), per_ev(O); ev = wf.index.to_numpy()
    idx = np.random.default_rng(20270102).integers(0, len(ev), size=(10000, len(ev)))
    def did(ii):
        f = wf.iloc[ii] if ii is not None else wf; o = wo.loc[f.index]
        return np.log(f.nowait.sum() / f.reactive.sum()) - np.log(o.nowait.sum() / o.reactive.sum())
    est = did(None); bs = np.array([did(ii) for ii in idx]); lo2, hi2 = np.percentile(bs, [2.5, 97.5])
    # S8a3: mean served trip time, nowait minus reactive, per table
    def trip(E, arm): s = E[E.policy == arm]; return float((s.pax_cost.sum()) / (BETA * s.served.sum()))
    extra = pd.DataFrame([dict(part="a", quantity="S8a1 log-ratio change (flip - original), nowait/reactive riders lost",
                               value=est, lo=lo2, hi=hi2),
                          dict(part="a", quantity="S8a3 mean served trip (min), nowait - reactive, flip",
                               value=trip(F, "nowait") - trip(F, "reactive"), lo=np.nan, hi=np.nan),
                          dict(part="a", quantity="S8a3 mean served trip (min), nowait - reactive, original",
                               value=trip(O, "nowait") - trip(O, "reactive"), lo=np.nan, hi=np.nan),
                          dict(part="a", quantity="gate (premise wrong, amendment 2): max |reactive lost(flip) - lost(original)| per evening-seed", value=inv, lo=np.nan, hi=np.nan),
                          dict(part="a", quantity="reactive riders lost, flip vs original (%), descriptive", value=react_change, lo=np.nan, hi=np.nan)])
    return T, extra, [gates(F, "a_flip"), gates(O, "a_original")]


def part_b(RAW):
    out, G = [], []
    for tab in ["flip", "original"]:
        E = load_part(RAW, f"b_{tab}", 40)
        if E is None:
            return None
        G.append(gates(E, f"b_{tab}"))
        for arm, k in [("final_qA_k0", 0), ("final_qA_k1", 1), ("final_qA_k2", 2), ("final_qA", 4), ("final_qA_k8", 8),
                       ("final_qA_k16", 16), ("reactive", np.nan), ("nowait", np.nan)]:
            s = E[E.policy == arm]
            row = dict(part="b", fares=tab, arm=arm, kappa=k, lost_share_pct=100 * s.lost.sum() / s.requests.sum(),
                       profit_total=s.profit.sum())
            if arm != "nowait":
                row.update({kk: v for kk, v in cmp(E, arm, "nowait", "scenario", 20270103).items() if kk not in ("arm", "ref")})
            out.append(row)
    T = pd.DataFrame(out)
    summ = []
    for tab, d in T[T.kappa.notna()].groupby("fares"):
        ok = d[(d.lost_hi < 0) & (d.profit_lo > -0.5)].sort_values("kappa")
        summ.append(dict(part="b", fares=tab, smallest_kappa_meeting_rule=(ok.kappa.iloc[0] if len(ok) else np.nan)))
    return T, pd.DataFrame(summ), G


def part_c(RAW):
    Eg = load_part(RAW, "c_geo", 40)
    files = sorted(glob.glob(f"{RAW}/runs_s8/c_bk/*_meta.csv"))
    if Eg is None or len(files) != 8:
        return None
    Eb = pd.concat([episodes(f[:-9]) for f in files], ignore_index=True)
    rows = []
    for net, E, unit in [("geographic Brooklyn", Eg, "scenario"), ("RL4AMOD Brooklyn", Eb, None)]:
        for x, ref in [("final_qA", "nowait_bonus4"), ("nowait_bonus4", "final_qA"), ("nowait_bonus4", "nowait"), ("final_qA", "nowait")]:
            if unit is None:      # seeds are the unit: all regimes of a drawn seed kept
                E2 = E.copy(); E2["unit"] = E2.seed; E2["seed"] = E2.scenario
                r = cmp(E2, x, ref, "unit", 20270104, part="c", network=net)
            else:
                r = cmp(E, x, ref, unit, 20270104, part="c", network=net)
            rows.append(r)
    T = pd.DataFrame(rows); T["verdict"] = ""
    for net in T.network.unique():
        a = (T.network == net) & (T.arm == "final_qA") & (T.ref == "nowait_bonus4")
        b = (T.network == net) & (T.arm == "nowait_bonus4") & (T.ref == "final_qA")
        if T.loc[a, "lost_hi"].iloc[0] < 0 and T.loc[a, "profit_lo"].iloc[0] > -0.5: v = "ours beats the bonus baseline"
        elif T.loc[b, "lost_hi"].iloc[0] < 0 and T.loc[b, "profit_lo"].iloc[0] > -0.5: v = "the bonus baseline beats ours"
        else: v = "no clear winner"
        T.loc[a, "verdict"] = v
    return T, [gates(Eg, "c_geo"), gates(Eb, "c_bk")]


def study6b(RAW):
    files = [f for f in sorted(glob.glob(f"{RAW}/runs_sumo2/*.json")) if not f.endswith("_tmp.json")]
    if not files:
        return None
    rows = []
    for fn in files:
        d = json.load(open(fn)); b = os.path.basename(fn)[:-5]
        rows.append(dict(world=d["rider_world"], fleet=d["acc_init"], regime=d["regime"], arm=d["arm"], seed=d["seed"],
                         requests=d["requests"], served=d["served"], lost=d["lost"], profit=d["profit"], fails=d["solver_failures"]))
    D = pd.DataFrame(rows)
    def boot_seed(d, col, x, ref, rng=20270106, B=10000):
        w = d.pivot_table(index=["seed", "regime"], columns="arm", values=col, aggfunc="sum")[[x, ref]].dropna()
        ps = w.groupby(level="seed").sum(); a, b = ps[x].to_numpy(), ps[ref].to_numpy()
        idx = np.random.default_rng(rng).integers(0, len(a), size=(B, len(a)))
        bs = a[idx].sum(1) / b[idx].sum(1) - 1; lo, hi = np.percentile(bs, [2.5, 97.5])
        return 100 * (a.sum() / b.sum() - 1), 100 * lo, 100 * hi, len(w)
    out, cells = [], []
    for (world, fleet), dF in D.groupby(["world", "fleet"]):
        complete = dF.groupby(["regime", "seed"]).arm.nunique().eq(5); keep = complete[complete].index
        dC = dF.set_index(["regime", "seed"]).loc[keep].reset_index()
        cells.append(dict(world=world, fleet=fleet, runs=len(dF), runs_expected=75, cells_complete=len(keep),
                          missing_by_arm=str((15 - dF.groupby("arm").size()).to_dict()), solver_failures=int(dF.fails.sum())))
        for ref in ["nowait", "ed", "reactive"]:
            L = boot_seed(dC, "lost", "final_qA", ref); P = boot_seed(dC, "profit", "final_qA", ref)
            out.append(dict(world=world, fleet=fleet, arm="final_qA", ref=ref, lost_pct=L[0], lost_lo=L[1], lost_hi=L[2],
                            profit_pct=P[0], profit_lo=P[1], profit_hi=P[2], n_pairs=L[3],
                            verdict=("rider gain holds" if (ref == "nowait" and L[2] < 0) else ("rider gain does not hold" if ref == "nowait" else ""))))
        s = dC.groupby("arm").lost.sum()
        if {"oracle", "reactive"} <= set(s.index):
            out.append(dict(world=world, fleet=fleet, arm="final_qA", ref="oracle gap",
                            lost_pct=100 * (s["final_qA"] - s["oracle"]) / (s["reactive"] - s["oracle"])))
    return pd.DataFrame(out), pd.DataFrame(cells), D


def main():
    RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/study8_plan.sha256", "decisions/sumo_plan_amendment2.sha256", "decisions/study8_plan_amendment1.sha256", "decisions/study8_plan_amendment2.sha256")   # later files override earlier hashes
    G = []
    a = part_a(RAW)
    if a: a[0].to_csv(f"{OUT}/study8_fareflip.csv", index=False); a[1].to_csv(f"{OUT}/study8_fareflip_extra.csv", index=False); G += a[2]
    b = part_b(RAW)
    if b: b[0].to_csv(f"{OUT}/study8_kappa.csv", index=False); b[1].to_csv(f"{OUT}/study8_kappa_summary.csv", index=False); G += b[2]
    c = part_c(RAW)
    if c: c[0].to_csv(f"{OUT}/study8_bonus.csv", index=False); G += c[1]
    if G: pd.DataFrame(G).to_csv(f"{OUT}/study8_gates.csv", index=False)
    s = study6b(RAW)
    if s: s[0].to_csv(f"{OUT}/sumo_lust_amend2.csv", index=False); s[1].to_csv(f"{OUT}/sumo_lust_amend2_completeness.csv", index=False)
    print("wrote", sorted(f for f in os.listdir(OUT) if f.startswith(("study8", "sumo_lust_amend2"))))


if __name__ == "__main__":
    main()
