"""One row per FleetPy scenario of the NYC study (decisions/study11_plan.md), read from FleetPy's own output files.

  requests     requests with rq_time in [eval_start, eval_end)
  served       of those, picked up (pickup_time present)
  lost         requests - served (rejected after their patience ran out, or never offered)
  revenue      sum of fares of the served requests, cents
  drive_cost   FleetPy's variable vehicle cost over the whole run, cents (standard_mod-0.0_veh_eval.csv)
  profit       revenue - drive_cost
  wait_served  mean seconds from request to pickup, served requests
  qlp_*        LP diagnostics where the arm used QueueLP (calls, solver failures, mean solve seconds, cars moved)

usage: python fleetpy_ext/summarize.py RESULTS_DIR OUT.csv [eval_start eval_end]
"""
import glob
import json
import os
import sys

import pandas as pd


def one(d, e0=None, e1=None):
    cfg = json.load(open(os.path.join(d, "00_config.json")))["scenario_parameters"]
    u = pd.read_csv(os.path.join(d, "1_user-stats.csv"))
    e0 = cfg["start_time"] if e0 is None else e0
    e1 = cfg["end_time"] if e1 is None else e1
    u = u[(u.rq_time >= e0) & (u.rq_time < e1)]
    served = u.pickup_time.notna()
    v = pd.read_csv(os.path.join(d, "standard_mod-0.0_veh_eval.csv"))
    row = dict(scenario=cfg["scenario_name"], rq_file=cfg.get("rq_file"), seed=cfg.get("random_seed"),
               repo=cfg.get("op_repo_method"), mode=cfg.get("op_qlp_mode"), kappa=cfg.get("op_qlp_kappa"),
               requests=len(u), served=int(served.sum()), lost=int((~served).sum()),
               revenue=float(u.loc[served, "fare"].sum()), drive_cost=float(v["total variable costs"].sum()),
               wait_served=float((u.pickup_time - u.rq_time)[served].mean()))
    row["profit"] = row["revenue"] - row["drive_cost"]
    q = os.path.join(d, "4-0_qlp_log.csv")
    if os.path.exists(q):
        L = pd.read_csv(q)
        row.update(qlp_calls=len(L), qlp_fail=int((L.status != 0).sum()), qlp_solve_s=float(L.solve_s.mean()),
                   qlp_moved=int(L.moved.sum()), qlp_wait_mean=float(L.waiting.mean()))
    return row


if __name__ == "__main__":
    R, out = sys.argv[1], sys.argv[2]
    e = [int(x) for x in sys.argv[3:5]] if len(sys.argv) > 4 else [None, None]
    rows = [one(d, *e) for d in sorted(glob.glob(os.path.join(R, "*"))) if os.path.exists(os.path.join(d, "1_user-stats.csv"))]
    pd.DataFrame(rows).to_csv(out, index=False)
    print(pd.DataFrame(rows).to_string())
