"""Reporting additions for Study 6b, written after the results (no decision rule changes; the hashed
analyze_phase1b.py is untouched). Writes, from the raw SUMO runs and their logs:
  sumo_lust_amend2_surge_completeness.csv  surge seeds where all 5 arms finished, per world x fleet cell
  sumo_lust_amend2_crashes.csv             runs whose log ends in a Python traceback (SUMO closed the TraCI connection)
  sumo_lust_amend2_rates_all_runs.csv      pooled riders lost / requests over all finished runs (descriptive)
usage: python experiments/sumo2_crash_report.py RAW OUT   (RAW holds runs_sumo2/ and queue_logs/)"""
import glob, json, os, sys
import pandas as pd

RAW, OUT = sys.argv[1], sys.argv[2]
rows = []
for fn in sorted(glob.glob(f"{RAW}/runs_sumo2/*.json")):
    if fn.endswith("_tmp.json"):
        continue
    d = json.load(open(fn))
    rows.append(dict(world=d["rider_world"], fleet=d["acc_init"], regime=d["regime"], arm=d["arm"], seed=d["seed"],
                     requests=d["requests"], lost=d["lost"]))
D = pd.DataFrame(rows)
surge = (D[D.regime == "surge"].groupby(["world", "fleet", "seed"]).arm.nunique().eq(5)
         .groupby(level=[0, 1]).sum().rename("surge_seeds_complete").reset_index())
surge.to_csv(f"{OUT}/sumo_lust_amend2_surge_completeness.csv", index=False)
crash = []
for f in sorted(glob.glob(f"{RAW}/queue_logs/sumo2_*.log")):
    if "Traceback" in open(f, errors="ignore").read():
        p = os.path.basename(f)[6:-4].split("_")
        crash.append(dict(world="deadline" if p[0][0] == "d" else "geometric", fleet=int(p[0][1:]), regime=p[1],
                          arm="_".join(p[2:-1]), seed=int(p[-1]), error="traci FatalTraCIError: Connection closed by SUMO"))
pd.DataFrame(crash).to_csv(f"{OUT}/sumo_lust_amend2_crashes.csv", index=False)
rate = D.groupby(["world", "fleet", "arm"])[["lost", "requests"]].sum().reset_index()
rate["lost_pct"] = 100 * rate.lost / rate.requests
rate.to_csv(f"{OUT}/sumo_lust_amend2_rates_all_runs.csv", index=False)
print(surge.to_string(index=False)); print(len(crash), "crashed runs")
