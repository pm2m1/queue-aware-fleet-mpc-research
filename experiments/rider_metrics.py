"""Rider-centric metrics from stored episode files (macro-simulator studies): riders lost, mean and P95 wait,
zone equity of riders lost (Gini of per-origin-zone loss rates, worst zone) and post-shock recovery time.
Recovery time: steps after the shock until the backlog first falls back to within 10% of the same arm's backlog
in the stationary regime of the same seed (both averaged over a 3-step window); censored at episode end.
usage: python experiments/rider_metrics.py OUT.csv STUDY=GLOB [STUDY=GLOB ...]   (GLOB matches *_meta.csv files)"""
import sys, glob, json, ast
import numpy as np, pandas as pd


def gini(x, w=None):
    x = np.asarray(x, float); w = np.ones_like(x) if w is None else np.asarray(w, float)
    o = np.argsort(x); x, w = x[o], w[o]; cw = np.cumsum(w); cxw = np.cumsum(x * w)
    if cxw[-1] <= 0: return 0.0
    return float(1 - 2 * np.sum((cxw - x * w / 2) * w) / (cw[-1] * cxw[-1]))


def load(meta_glob):
    out = []
    for mf in sorted(glob.glob(meta_glob)):
        m = pd.read_csv(mf); r = pd.read_csv(mf[:-9] + ".csv")
        for _, row in m.iterrows():
            e = r[(r.seed == row.seed) & (r.policy == row.policy) & (r.scenario == row.scenario)].sort_values("t")
            req = np.array(ast.literal_eval(row.req_by_zone) if isinstance(row.req_by_zone, str) else row.req_by_zone, float)
            srv = np.array(ast.literal_eval(row.srv_by_zone) if isinstance(row.srv_by_zone, str) else row.srv_by_zone, float)
            loss = np.clip(1 - srv / np.maximum(req, 1e-9), 0, 1)
            out.append(dict(scenario=row.scenario, seed=row.seed, policy=row.policy, requests=e.requests.sum(),
                            lost=row.q_abandoned, wait_mean_min=row.wait_mean_min, wait_p95_min=row.wait_p95_min,
                            zone_loss_gini=gini(loss, req), zone_loss_worst=float(loss[req > 0].max()),
                            backlog=e.backlog.to_numpy()))
    return pd.DataFrame(out)


def recovery(E, t_shock):
    st = {(r.seed, r.policy): r.backlog for r in E[E.scenario == "stationary"].itertuples()}
    rec = []
    for r in E.itertuples():
        b0 = st.get((r.seed, r.policy))
        if b0 is None or r.scenario == "stationary": rec.append(np.nan); continue
        T = min(len(b0), len(r.backlog)); sm = lambda v: np.convolve(v[:T], np.ones(3) / 3, "same")
        b, s = sm(r.backlog), sm(b0); ok = np.where((np.arange(T) > t_shock) & (b <= 1.1 * s + 1.0))[0]
        rec.append(float(ok[0] - t_shock) if len(ok) else float(T - t_shock))
    E["recovery_steps"] = rec
    return E


def summarise(E, study):
    g = E.groupby("policy")
    res = pd.DataFrame({"riders_lost_pct": 100 * g.lost.sum() / g.requests.sum(), "wait_mean_min": g.wait_mean_min.mean(),
                        "wait_p95_min": g.wait_p95_min.mean(), "zone_loss_gini": g.zone_loss_gini.mean(),
                        "zone_loss_worst_pct": 100 * g.zone_loss_worst.mean(), "recovery_steps_mean": g.recovery_steps.mean(),
                        "episodes": g.size()}).reset_index()
    res.insert(0, "study", study); return res


if __name__ == "__main__":
    out = sys.argv[1]; parts = []
    for a in sys.argv[2:]:
        study, pat = a.split("=", 1); tshock = 6 if "sac" in study or "native" in study else 15
        E = load(pat)
        if len(E): parts.append(summarise(recovery(E, tshock), study))
    T = pd.concat(parts, ignore_index=True); T.to_csv(out, index=False); print(T.round(3).to_string(index=False))
