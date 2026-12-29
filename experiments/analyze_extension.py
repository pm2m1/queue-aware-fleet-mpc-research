"""Regenerates the extension-study statistics (Dec 2026) from raw episode files.
Studies and their pre-registrations:
  waiting models, no-wait arm (Study 1) and Shenzhen fleet x0.6 reverse test (Study 2): decisions/completion_plan.md
  retrained RL4AMOD agents (Study 3): decisions/completion_plan.md (+ amendment 1)
  recorded NYC demand (Study 4): decisions/nyc_plan.md
  recorded NYC demand on the geographic Brooklyn (Study 5): decisions/geo_plan.md (+ amendment 1); evening-level bootstrap
usage: python experiments/analyze_extension.py RAW OUT
  RAW holds runs/ (cohort study), runs_sac/, runs_nowait/, runs_fleet/, rleval/, runs_nyc/ as written by the drivers.
  OUT receives the CSV tables. Every interval: 95% percentile, 10,000 bootstrap resamples of seeds, all regimes of a
  drawn seed kept together; ratio of summed totals minus 1."""
import os, sys, glob, json, hashlib
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def check_hashes(*recs):
    want = {}
    for f in recs:
        for line in open(os.path.join(ROOT, f)):
            h, p = line.split(); want[p] = h
    for p, h in want.items():
        base = ROOT if os.path.exists(os.path.join(ROOT, p)) else os.path.join(ROOT, "decisions")
        assert hashlib.sha256(open(os.path.join(base, p), "rb").read()).hexdigest() == h, f"{p} changed since pre-registration"


def episodes(base, world="Q"):
    m = pd.read_csv(base + "_meta.csv"); r = pd.read_csv(base + ".csv")
    g = r.groupby(["seed", "policy"]).agg(profit=("profit", "sum"), served=("served", "sum"), requests=("requests", "sum")).reset_index()
    m = m.merge(g, on=["seed", "policy"])
    m["lost"] = m["q_abandoned"] if world == "Q" else m["requests"] - m["served"]
    m["world"] = world
    return m


def boot(df, col, x, ref, unit=("seed", "scenario"), B=10000, seed=20261228):
    w = df.pivot_table(index=list(unit), columns="policy", values=col).dropna(subset=[x, ref])
    ps = w.groupby(level="seed")[[x, ref]].sum(); a, b = ps[x].to_numpy(), ps[ref].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(a), size=(B, len(a)))
    bs = a[idx].sum(1) / b[idx].sum(1) - 1
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(pct=100 * (a.sum() / b.sum() - 1), lo=100 * lo, hi=100 * hi, n_pairs=len(w))


def row(d, x, ref, **keys):
    L, P = boot(d, "lost", x, ref), boot(d, "profit", x, ref)
    return dict(**keys, arm=x, ref=ref, lost_pct=L["pct"], lost_lo=L["lo"], lost_hi=L["hi"],
                profit_pct=P["pct"], profit_lo=P["lo"], profit_hi=P["hi"], n_pairs=L["n_pairs"])


def study1(RAW):
    eps = []
    for city in ["nyc_brooklyn", "shenzhen_downtown_west"]:
        for mf in glob.glob(f"{RAW}/runs_nowait/{city}_D3_*_meta.csv"):
            reg = os.path.basename(mf)[len(city) + 4:-9]
            d = pd.concat([episodes(mf[:-9]), episodes(f"{RAW}/runs/{city}_D3_{reg}")]); d["city"] = city; eps.append(d)
    E = pd.concat(eps, ignore_index=True)
    return pd.DataFrame([row(d, x, ref, city=c, world="D3") for c, d in E.groupby("city")
                         for x, ref in [("nowait", "final_qA"), ("nowait", "coh_K2"), ("coh_K2", "final_qA")]])


def study2(RAW):
    out = []
    for scale, pat in [(1.0, f"{RAW}/runs/shenzhen_downtown_west_D3_*_meta.csv"), (0.6, f"{RAW}/runs_fleet/shenzhen_D3_f0.6_*_meta.csv")]:
        E = pd.concat([episodes(mf[:-9]) for mf in glob.glob(pat)], ignore_index=True)
        E = E[E.policy.isin(["final_qA", "coh_K2"])]
        r = row(E, "coh_K2", "final_qA", city="shenzhen", world="D3", fleet_scale=scale)
        r["lost_share_geometric_pct"] = 100 * E[E.policy == "final_qA"].lost.sum() / E[E.policy == "final_qA"].requests.sum()
        out.append(r)
    T = pd.DataFrame(out); r1, r6 = T.iloc[0], T.iloc[1]
    T["verdict"] = "supported" if (r6.lost_pct > r1.lost_pct and r6.lost_lo > r1.lost_hi) else "refuted"
    return T


def study3(RAW):
    rows = []
    bk = pd.concat([episodes(mf[:-9], w) for w in "QN" for pat in (f"{RAW}/runs_sac/native_{w}_*_meta.csv", f"{RAW}/rleval/bk_{w}_*_meta.csv")
                    for mf in glob.glob(pat)], ignore_index=True)
    sz = pd.concat([episodes(mf[:-9], w) for w in "QN" for mf in glob.glob(f"{RAW}/rleval/sz_{w}_*_meta.csv")], ignore_index=True)
    for w in "QN":
        d = bk[bk.world == w]
        for ref in ["sac_gnn", "a2c_bk"]:
            rows += [row(d, x, ref, city="brooklyn", world=w) for x in ["final_qA", "reactive", "ed_fluid"]]
        d = sz[sz.world == w]
        for ref in ["sac_sz", "a2c_sz"]:
            rows += [row(d, x, ref, city="shenzhen", world=w) for x in ["final_qA", "reactive", "ed_fluid"]]
    tl = []
    for f in sorted(glob.glob(f"{RAW}/rleval/testloop_*.json")) + glob.glob(f"{RAW}/rleval/check_pretrained_sac_bk.json"):
        j = json.load(open(f)); tl.append(dict(file=os.path.basename(f), algo=j["algo"], city=j["city"], agent_mean=j["agent_mean"], ed_mean=j["ed_mean"], agent_wins_of_10=j["agent_wins"]))
    return pd.DataFrame(rows), pd.DataFrame(tl)


def study4(RAW):
    E = pd.concat([episodes(mf[:-9]) for mf in sorted(glob.glob(f"{RAW}/runs_nyc/nyc_*_meta.csv"))], ignore_index=True)
    T = pd.DataFrame([row(E, x, ref, study="nyc_recorded") for x, ref in [("final_qA", "nowait"), ("final_qA", "reactive"), ("nowait", "reactive")]])
    T["lost_pct"] = T["lost_pct"]
    T.loc[0, "verdict"] = "supported" if T.loc[0, "lost_hi"] < 0 else "not supported"
    T.loc[0, "profit_noninferior"] = bool(T.loc[0, "profit_lo"] > -0.5)
    # boot() above uses rng 20261228; the NYC plan names 20261229, so recompute its rows with that seed
    for i, (x, ref) in enumerate([("final_qA", "nowait"), ("final_qA", "reactive"), ("nowait", "reactive")]):
        L, P = boot(E, "lost", x, ref, seed=20261229), boot(E, "profit", x, ref, seed=20261229)
        T.loc[i, ["lost_pct", "lost_lo", "lost_hi", "profit_pct", "profit_lo", "profit_hi"]] = [L["pct"], L["lo"], L["hi"], P["pct"], P["lo"], P["hi"]]
    per = []
    for sc, d in E.groupby("scenario"):
        L = boot(d, "lost", "final_qA", "nowait", seed=20261229); N = boot(d, "lost", "nowait", "reactive", seed=20261229)
        s = d.groupby("policy")[["lost", "profit", "requests"]].sum()
        per.append(dict(evening=sc[4:], lost_share_ours_pct=100 * s.lost["final_qA"] / s.requests["final_qA"],
                        ours_vs_nowait_lost=L["pct"], ours_vs_nowait_lo=L["lo"], ours_vs_nowait_hi=L["hi"],
                        ours_vs_nowait_profit=100 * (s.profit["final_qA"] / s.profit["nowait"] - 1),
                        nowait_vs_reactive_lost=N["pct"], nowait_vs_reactive_lo=N["lo"], nowait_vs_reactive_hi=N["hi"],
                        nowait_vs_reactive_profit=100 * (s.profit["nowait"] / s.profit["reactive"] - 1)))
    return T, pd.DataFrame(per)


def boot_unit(df, col, x, ref, unit, B=10000, seed=0):
    """Ratio of totals minus 1; resample whole units (every seed of a drawn unit kept)."""
    w = df.pivot_table(index=[unit, "seed"], columns="policy", values=col, aggfunc="sum").dropna(subset=[x, ref])
    pu = w.groupby(level=unit)[[x, ref]].sum(); a, b = pu[x].to_numpy(), pu[ref].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(a), size=(B, len(a)))
    bs = a[idx].sum(1) / b[idx].sum(1) - 1
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(pct=100 * (a.sum() / b.sum() - 1), lo=100 * lo, hi=100 * hi, n_units=len(a), n_pairs=len(w))


def study5(RAW):
    check_hashes("decisions/geo_plan.sha256", "decisions/geo_plan_amendment1.sha256")
    for line in open(os.path.join(ROOT, "decisions/geo_scenario.sha256")):
        h, p = line.split()
        assert hashlib.sha256(open(os.path.join(ROOT, "configs/geo", p), "rb").read()).hexdigest() == h, f"configs/geo/{p} changed"
    ev = pd.read_csv(os.path.join(ROOT, "configs/geo/selected_evenings.csv"))
    files = sorted(glob.glob(f"{RAW}/runs_geo/nyc_*_meta.csv"))
    assert len(files) == len(ev) == 40, f"expected 40 evenings, found {len(files)}"
    E = pd.concat([episodes(mf[:-9]) for mf in files], ignore_index=True)
    assert E.groupby("scenario").seed.nunique().eq(5).all() and E.solver_failures.sum() == 0
    surge = set("nyc_" + ev.loc[ev.surge, "date"])
    rows = []
    for subset, d in [("all", E), ("surge", E[E.scenario.isin(surge)])]:
        for x, ref in [("final_qA", "nowait"), ("final_qA", "reactive"), ("nowait", "reactive")]:
            L = boot_unit(d, "lost", x, ref, "scenario", seed=20261230); P = boot_unit(d, "profit", x, ref, "scenario", seed=20261230)
            rows.append(dict(study="geo_recorded", evenings=subset, arm=x, ref=ref, lost_pct=L["pct"], lost_lo=L["lo"], lost_hi=L["hi"],
                             profit_pct=P["pct"], profit_lo=P["lo"], profit_hi=P["hi"], n_evenings=L["n_units"], n_pairs=L["n_pairs"]))
    T = pd.DataFrame(rows)
    p = (T.evenings == "all") & (T.arm == "final_qA") & (T.ref == "nowait")
    T.loc[p, "verdict"] = "supported" if T.loc[p, "lost_hi"].iloc[0] < 0 else "not supported"
    T.loc[p, "profit_noninferior"] = bool(T.loc[p, "profit_lo"].iloc[0] > -0.5)
    la = (T.evenings == "surge") & (T.arm == "nowait") & (T.ref == "reactive")
    lo, hi = T.loc[la, "lost_lo"].iloc[0], T.loc[la, "lost_hi"].iloc[0]
    T.loc[la, "verdict"] = "supported" if lo > 0 else ("refuted" if hi < 0 else "null")
    T.loc[la, "prop3_prediction_holds"] = bool(not lo > 0)     # amendment 1: not supported (below 0 or spanning 0)
    per = []
    for sc, d in E.groupby("scenario"):
        s = d.groupby("policy")[["lost", "profit", "requests"]].sum()
        per.append(dict(evening=sc[4:], surge=sc in surge, lost_share_ours_pct=100 * s.lost["final_qA"] / s.requests["final_qA"],
                        ours_vs_nowait_lost=100 * (s.lost["final_qA"] / s.lost["nowait"] - 1),
                        ours_vs_nowait_profit=100 * (s.profit["final_qA"] / s.profit["nowait"] - 1),
                        nowait_vs_reactive_lost=100 * (s.lost["nowait"] / s.lost["reactive"] - 1),
                        nowait_vs_reactive_profit=100 * (s.profit["nowait"] / s.profit["reactive"] - 1)))
    return T, pd.DataFrame(per)


def study7(RAW):
    """Stronger learned baselines and hindsight ceiling: decisions/strong_plan.md + amendment 1 (CQL in a second pass)."""
    check_hashes("decisions/strong_plan.sha256", "decisions/strong_plan_amendment1.sha256")
    E = []
    for w in "QN":
        for mf in sorted(glob.glob(f"{RAW}/runs_strong/{w}_*_meta.csv")) + sorted(glob.glob(f"{RAW}/runs_strong_cql/{w}_*_meta.csv")):
            E.append(episodes(mf[:-9], w))
    E = pd.concat(E, ignore_index=True)
    rows = []
    for w, d in E.groupby("world"):
        for X in ["iql_bk", "cql_bk", "sac_gnn", "reactive", "ed_fluid"]:
            if X not in set(d.policy): rows.append(dict(world=w, arm="final_qA", ref=X, verdict="not run")); continue
            L, P = boot(d, "lost", "final_qA", X, seed=20270101), boot(d, "profit", "final_qA", X, seed=20270101)
            v = ("ours beats X" if L["hi"] < 0 and P["lo"] > 0 else "X beats ours" if L["lo"] > 0 and P["hi"] < 0 else "no clear winner")
            rows.append(dict(world=w, arm="final_qA", ref=X, lost_pct=L["pct"], lost_lo=L["lo"], lost_hi=L["hi"], profit_pct=P["pct"],
                             profit_lo=P["lo"], profit_hi=P["hi"], n_pairs=L["n_pairs"], verdict=v if X in ("iql_bk", "cql_bk", "sac_gnn") else ""))
        # hindsight gap, seeds resampled with all regimes kept
        tot = d.pivot_table(index="seed", columns="policy", values="lost", aggfunc="sum")
        o, q, r = tot["oracle_q"].to_numpy(), tot["final_qA"].to_numpy(), tot["reactive"].to_numpy()
        idx = np.random.default_rng(20270101).integers(0, len(o), size=(10000, len(o)))
        g = (q[idx].sum(1) - o[idx].sum(1)) / (r[idx].sum(1) - o[idx].sum(1)); lo, hi = np.percentile(g, [2.5, 97.5])
        rows.append(dict(world=w, arm="hindsight_gap", ref="(ours-oracle)/(reactive-oracle)", lost_pct=100 * (q.sum() - o.sum()) / (r.sum() - o.sum()),
                         lost_lo=100 * lo, lost_hi=100 * hi, n_pairs=len(o)))
    return pd.DataFrame(rows), E


def study6(RAW):
    """SUMO LuST replication: decisions/sumo_plan.md + amendment 1 (+ decisions/sumo_note_runtime.md for execution)."""
    check_hashes("decisions/sumo_plan.sha256", "decisions/sumo_plan_amendment1.sha256")
    rows = []
    for fn in sorted(glob.glob(f"{RAW}/runs_sumo/a*_*.json")):
        d = json.load(open(fn)); b = os.path.basename(fn)[:-5]
        fleet = int(b.split("_")[0][1:])
        rows.append(dict(fleet=fleet, regime=d["regime"], arm=d["arm"], seed=d["seed"], requests=d["requests"],
                         served=d["served"], lost=d["lost"], profit=d["profit"], fails=d["solver_failures"]))
    D = pd.DataFrame(rows)
    assert (D.lost == D.requests - D.served).all() and D.fails.sum() == 0
    out, cells = [], []
    def boot_seed(d, col, x, ref, seed=20261231, B=10000):
        w = d.pivot_table(index=["seed", "regime"], columns="arm", values=col, aggfunc="sum")[[x, ref]].dropna()
        ps = w.groupby(level="seed").sum(); a, b = ps[x].to_numpy(), ps[ref].to_numpy()
        idx = np.random.default_rng(seed).integers(0, len(a), size=(B, len(a)))
        bs = a[idx].sum(1) / b[idx].sum(1) - 1; lo, hi = np.percentile(bs, [2.5, 97.5])
        return 100 * (a.sum() / b.sum() - 1), 100 * lo, 100 * hi, len(w)
    for fleet, dF in D.groupby("fleet"):
        complete = dF.groupby(["regime", "seed"]).arm.nunique().eq(4)
        keep = complete[complete].index
        dC = dF.set_index(["regime", "seed"]).loc[keep].reset_index()
        cells.append(dict(fleet=fleet, cells_complete=len(keep), cells_total=15,
                          crashed_runs=60 - len(dF), crashed_by_arm=str((60 // 4 - dF.groupby("arm").size()).to_dict())))
        for ref in ["nowait", "ed", "reactive"]:
            for subset in ["all"] + sorted(dC.regime.unique()):
                d = dC if subset == "all" else dC[dC.regime == subset]
                if d.empty: continue
                L = boot_seed(d, "lost", "final_qA", ref); P = boot_seed(d, "profit", "final_qA", ref)
                out.append(dict(fleet=fleet, regimes=subset, arm="final_qA", ref=ref, lost_pct=L[0], lost_lo=L[1], lost_hi=L[2],
                                profit_pct=P[0], profit_lo=P[1], profit_hi=P[2], n_pairs=L[3],
                                lost_share_ours=100 * d[d.arm == "final_qA"].lost.sum() / d[d.arm == "final_qA"].requests.sum(),
                                lost_share_ref=100 * d[d.arm == ref].lost.sum() / d[d.arm == ref].requests.sum()))
    T = pd.DataFrame(out)
    p = (T.fleet == 50) & (T.regimes == "all") & (T.ref == "nowait")
    T["verdict"] = ""
    T.loc[p, "verdict"] = "replicates" if T.loc[p, "lost_hi"].iloc[0] < 0 else "does not replicate"
    return T, pd.DataFrame(cells), D


def main():
    RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/completion_plan.sha256", "decisions/completion_plan_amendment1.sha256")
    check_hashes("decisions/nyc_plan.sha256")
    study1(RAW).to_csv(f"{OUT}/waiting_models_nowait_D3.csv", index=False)
    study2(RAW).to_csv(f"{OUT}/shenzhen_fleet06.csv", index=False)
    s3, tl = study3(RAW); s3.to_csv(f"{OUT}/learned_agents.csv", index=False); tl.to_csv(f"{OUT}/learned_agents_testloop.csv", index=False)
    s4, per = study4(RAW); s4.to_csv(f"{OUT}/nyc_recorded.csv", index=False); per.to_csv(f"{OUT}/nyc_recorded_by_evening.csv", index=False)
    if len(glob.glob(f"{RAW}/runs_geo/nyc_*_meta.csv")) == 40:
        s5, per5 = study5(RAW); s5.to_csv(f"{OUT}/geo_recorded.csv", index=False); per5.to_csv(f"{OUT}/geo_recorded_by_evening.csv", index=False)
    if glob.glob(f"{RAW}/runs_sumo/a50_*.json"):
        s6, c6, _ = study6(RAW); s6.to_csv(f"{OUT}/sumo_lust.csv", index=False); c6.to_csv(f"{OUT}/sumo_lust_completeness.csv", index=False)
    if len(glob.glob(f"{RAW}/runs_strong/*_meta.csv")) == 16:
        s7, _ = study7(RAW); s7.to_csv(f"{OUT}/strong_baselines.csv", index=False)
    print("wrote", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
