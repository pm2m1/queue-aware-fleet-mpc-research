"""Regenerates the Study 11 tables (decisions/study11_plan.md) from FleetPy's raw output folders.
usage: python experiments/analyze_study11.py RESULTS_DIR OUT
RESULTS_DIR holds one folder per scenario (FleetPy's studies/queue_nyc/results). Intervals: 95% percentile, 10,000
bootstrap resamples of evenings, ratio of summed totals minus 1, in percent. rng 20270115."""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from experiments.analyze_extension import check_hashes, boot_unit  # noqa: E402

RNG = 20270115
E0, E1 = 61200, 75600            # evaluated evening, 17:00-21:00
S0, S1 = 66600, 71100            # surge window plus 30 minutes, 18:30-19:45


def run_row(d):
    cfg = json.load(open(os.path.join(d, "00_config.json")))["scenario_parameters"]
    name = cfg["scenario_name"]; _, day, smp, kind, *arm = name.split("_")
    u = pd.read_csv(os.path.join(d, "1_user-stats.csv"))
    u = u[(u.rq_time >= E0) & (u.rq_time < E1)]
    served = u.pickup_time.notna()
    w = (u.rq_time >= S0) & (u.rq_time < S1)
    v = pd.read_csv(os.path.join(d, "standard_mod-0.0_veh_eval.csv"))
    row = dict(scenario=name, evening=f"{day}_{smp}", kind=kind, policy="_".join(arm), seed=int(cfg["random_seed"]),
               requests=len(u), served=int(served.sum()), lost=int((~served).sum()),
               lost_window=int((~served & w).sum()), requests_window=int(w.sum()),
               revenue=float(u.loc[served, "fare"].sum()), drive_cost=float(v["total variable costs"].sum()),
               wait_served=float((u.pickup_time - u.rq_time)[served].mean()))
    row["profit"] = row["revenue"] - row["drive_cost"]
    q = os.path.join(d, "4-0_qlp_log.csv")
    row["lp_calls"], row["lp_failures"] = 0, 0
    if os.path.exists(q):
        L = pd.read_csv(q); row["lp_calls"], row["lp_failures"] = len(L), int((L.status != 0).sum())
    return row


def cmp(E, x, ref, col, **keys):
    b = boot_unit(E, col, x, ref, "evening", seed=RNG)
    return dict(**keys, arm=x, ref=ref, metric=col, pct=b["pct"], lo=b["lo"], hi=b["hi"], n_evenings=b["n_units"])


def main():
    R, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    check_hashes("decisions/study11_plan.sha256")
    plan = pd.read_csv(os.path.join(HERE, "..", "fleetpy_ext/studies/queue_nyc/scenarios/runs_s11.csv"))
    dirs = [os.path.join(R, n) for n in plan.scenario_name]
    done = [d for d in dirs if os.path.exists(os.path.join(d, "standard_eval.csv"))]
    E = pd.DataFrame([run_row(d) for d in done])
    E.to_csv(f"{OUT}/study11_runs.csv", index=False)
    G = dict(runs_planned=len(plan), runs_finished=len(done), lp_calls=int(E.lp_calls.sum()),
             lp_failures=int(E.lp_failures.sum()), requests_identical_across_arms=bool(
                 E.groupby(["evening", "kind"]).requests.nunique().eq(1).all()))
    pd.DataFrame([G]).to_csv(f"{OUT}/study11_gates.csv", index=False)
    assert G["runs_finished"] == G["runs_planned"], f"{G['runs_planned'] - G['runs_finished']} runs missing (plan, Gates)"
    assert G["requests_identical_across_arms"], "arms saw different requests on the same evening"
    S, Pn = E[E.kind == "surge"], E[E.kind == "plain"]
    rows = []
    for x, ref in [("ours", "nowait"), ("ours", "reactive"), ("ours_k0", "nowait"), ("nowait", "reactive"),
                   ("nowait", "none"), ("reactive", "none")]:
        for col in ["lost", "profit", "lost_window"]:
            rows.append(cmp(S, x, ref, col, evenings="surge"))
    for col in ["lost", "profit"]:
        rows.append(cmp(Pn, "ours", "nowait", col, evenings="no surge"))
    T = pd.DataFrame(rows); T["verdict"] = ""
    a = (T.evenings == "surge") & (T.arm == "ours") & (T.ref == "nowait") & (T.metric == "lost")
    lo, hi = T.loc[a, "lo"].iloc[0], T.loc[a, "hi"].iloc[0]
    T.loc[a, "verdict"] = "P11a supported" if hi < 0 else ("P11a refuted" if lo > 0 else "P11a null")
    T.to_csv(f"{OUT}/study11_comparisons.csv", index=False)
    print(pd.DataFrame([G]).to_string(index=False)); print(T.round(2).to_string(index=False))
    m = E.groupby(["kind", "policy"])[["requests", "served", "lost", "lost_window", "profit", "wait_served"]].mean()
    m.to_csv(f"{OUT}/study11_means.csv"); print(m.round(1).to_string())


if __name__ == "__main__":
    main()
