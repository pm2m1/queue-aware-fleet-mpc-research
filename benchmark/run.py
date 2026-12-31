"""Run a policy on an AMoD-Shock track and write standard result files.

usage:
  python -m benchmark.run --track brooklyn-synthetic --world geom0.3 --policies benchmark/baselines.json:reactive,ours \
      --seeds 5000-5004 --out results/bench/brooklyn_geom03 [--jobs 8]
Writes <out>/<scenario>.csv (per step), <scenario>_meta.csv (per episode), as the repository's runners do, then
<out>/episodes.csv with the benchmark's metrics per episode (benchmark/metrics.py).
A policy is a JSON spec as in benchmark/baselines.json; any kind the runner knows can be used, including your own via
experiments/run_v17.py's make_v3 hook. The SUMO track is run with experiments/run_sumo.py inside the Docker image
(decisions/sumo_note_runtime.md); this script prints the commands for it.
"""
import argparse, json, os, subprocess, sys

from benchmark.scenarios import ROOT, TRACKS, WORLDS, scenarios_of
from benchmark.metrics import episodes_table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True, choices=sorted(TRACKS)); ap.add_argument("--world", default="geom0.3")
    ap.add_argument("--policies", required=True); ap.add_argument("--seeds", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=2); ap.add_argument("--scenarios", default=None, help="comma list; default: whole track")
    ap.add_argument("--tf", type=int, default=50)
    a = ap.parse_args(); tr = TRACKS[a.track]; os.makedirs(a.out, exist_ok=True)
    scen = a.scenarios.split(",") if a.scenarios else scenarios_of(a.track)
    if tr["runner"] == "sumo":
        specs, names = a.policies.split(":")
        for s in scen:
            for arm in names.split(","):
                for seed in range(*[int(x) + i for i, x in enumerate(a.seeds.split("-"))]):
                    print(f"python -W ignore experiments/run_sumo.py --arm {arm} --regime {s} --seed {seed} --duration 2 "
                          f"--acc-init {tr['fleet']} --reachable-only --rider-world {'geometric' if a.world.startswith('geom') else 'deadline'} "
                          f"--out {a.out}/{s}_{arm}_{seed}.json")
        return
    env = dict(os.environ, FLEET_HAZARD=json.dumps(WORLDS[a.world]), OMP_NUM_THREADS="1")
    for s in scen:
        out = os.path.join(a.out, f"{s}.csv")
        if os.path.exists(out.replace(".csv", "_meta.csv")):
            continue
        cmd = [sys.executable, os.path.join(ROOT, "experiments/run_v17.py"), "--city", tr["city"], "--policies", a.policies,
               "--scenarios", s, "--seeds", a.seeds, "--tf", str(a.tf), "--jobs", str(a.jobs), "--out", out]
        r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{s}: {r.stderr[-1500:]}")
        print("done", s, flush=True)
    E = episodes_table(os.path.join(a.out, "*_meta.csv"))
    E.to_csv(os.path.join(a.out, "episodes.csv"), index=False); print(f"{len(E)} episodes -> {a.out}/episodes.csv")


if __name__ == "__main__":
    main()
