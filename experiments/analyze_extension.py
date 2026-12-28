"""Regenerates the extension-study statistics (Dec 2026) from raw episode files.
Studies and their pre-registrations:
  waiting models, no-wait arm (Study 1) and Shenzhen fleet x0.6 reverse test (Study 2): decisions/completion_plan.md
  retrained RL4AMOD agents (Study 3): decisions/completion_plan.md (+ amendment 1)
  recorded NYC demand (Study 4): decisions/nyc_plan.md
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


def main():
    RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/completion_plan.sha256", "decisions/completion_plan_amendment1.sha256")
    check_hashes("decisions/nyc_plan.sha256")
    study1(RAW).to_csv(f"{OUT}/waiting_models_nowait_D3.csv", index=False)
    study2(RAW).to_csv(f"{OUT}/shenzhen_fleet06.csv", index=False)
    s3, tl = study3(RAW); s3.to_csv(f"{OUT}/learned_agents.csv", index=False); tl.to_csv(f"{OUT}/learned_agents_testloop.csv", index=False)
    s4, per = study4(RAW); s4.to_csv(f"{OUT}/nyc_recorded.csv", index=False); per.to_csv(f"{OUT}/nyc_recorded_by_evening.csv", index=False)
    print("wrote", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
