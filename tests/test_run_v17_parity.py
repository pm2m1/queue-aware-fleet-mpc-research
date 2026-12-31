"""run_v17's rider worlds must reproduce the existing worlds exactly where they coincide:
  geom p=0.3            == run_v16 --queue-p 0.3
  deadline D=3          == run_v16 --queue-deadline 3
  mixture of one type   == geom with that p
  zones, all p = 0.3    == geom p=0.3
and the logs must conserve riders: sum(hz_served) + sum(hz_ab) + final backlog == arrivals.
usage: python tests/test_run_v17_parity.py OUTDIR   (RL4AMOD Brooklyn, stationary, seed 1, tf 12, arms reactive + final_qA)"""
import json, os, subprocess, sys
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); OUT = os.path.abspath(sys.argv[1]); os.makedirs(OUT, exist_ok=True)
PY = os.environ.get("PY", sys.executable)
BASE = ["--city", "nyc_brooklyn", "--policies", "configs/study8/arms.json:reactive,final_qA", "--scenarios", "stationary",
        "--seeds", "1", "--tf", "12", "--jobs", "2"]


def run(tag, runner, extra, hz=None):
    env = dict(os.environ); env.pop("FLEET_HAZARD", None)
    if hz is not None: env["FLEET_HAZARD"] = json.dumps(hz)
    out = f"{OUT}/{tag}.csv"
    r = subprocess.run([PY, runner, *BASE, *extra, "--out", out], cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0, f"{tag}: {r.stderr[-800:]}"
    return pd.read_csv(out.replace(".csv", "_meta.csv")).sort_values("policy").reset_index(drop=True)


def same(a, b, tag):
    for c in ["q_abandoned", "q_served", "q_final_backlog"]:
        d = float(np.abs(a[c].to_numpy() - b[c].to_numpy()).max()); assert d < 1e-6, f"{tag}: {c} differs by {d}"
    print(f"OK {tag}")


g16 = run("v16_geom", "experiments/run_v16.py", ["--queue-p", "0.3"])
g17 = run("v17_geom", "experiments/run_v17.py", [], {"type": "geom", "p": 0.3}); same(g16, g17, "geom 0.3")
d16 = run("v16_dl3", "experiments/run_v16.py", ["--queue-p", "0.3", "--queue-deadline", "3"])
d17 = run("v17_dl3", "experiments/run_v17.py", [], {"type": "deadline", "D": 3}); same(d16, d17, "deadline 3")
m17 = run("v17_mix1", "experiments/run_v17.py", [], {"type": "mixture", "w": [1.0], "p": [0.3]}); same(g17, m17, "mixture of one")
z17 = run("v17_zones", "experiments/run_v17.py", [], {"type": "zones", "p": [0.3] * 14}); same(g17, z17, "zones all 0.3")
for _, r in g17.iterrows():
    served, ab = np.sum(json.loads(r.hz_served)), np.sum(json.loads(r.hz_ab))
    err = abs(served + ab + r.q_final_backlog - r.q_arrivals); assert err < 1e-3, f"log conservation {err}"
print("OK log conservation")
