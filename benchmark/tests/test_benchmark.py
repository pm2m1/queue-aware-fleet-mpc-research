"""AMoD-Shock smoke test: 12-step episodes of three baselines on brooklyn-synthetic (stationary, surge), dev seed 1; checks
episodes.csv and the leaderboard; checks that the test seeds 5000-5004 appear in no stored result of this repository.
usage: RL4AMOD_DIR=... python -m benchmark.tests.test_benchmark OUTDIR [RAW_RESULTS_DIR ...]"""
import glob, os, subprocess, sys
import pandas as pd

from benchmark.scenarios import ROOT, TRACKS, scenarios_of


def main():
    out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in [ROOT, os.environ.get("PYTHONPATH", "")] if p))
    assert len(scenarios_of("geo-brooklyn-recorded")) == 40 and len(scenarios_of("brooklyn-synthetic")) == 8
    r = subprocess.run([sys.executable, "-m", "benchmark.run", "--track", "brooklyn-synthetic", "--world", "geom0.3",
                        "--policies", "benchmark/baselines.json:nowait,ours,reactive", "--seeds", "1", "--scenarios",
                        "stationary,surge", "--tf", "12", "--jobs", "3", "--out", out], cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-1500:]
    E = pd.read_csv(os.path.join(out, "episodes.csv")); assert len(E) == 6, len(E)
    assert set(E.policy) == {"nowait", "ours", "reactive"} and E.solver_failures.sum() == 0
    r = subprocess.run([sys.executable, "-m", "benchmark.leaderboard", "--ref", "nowait", os.path.join(out, "lb.md"),
                        os.path.join(out, "episodes.csv")], cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-1500:]
    used = set()
    for d in sys.argv[2:]:
        for f in glob.glob(os.path.join(d, "**", "*_meta.csv"), recursive=True):
            try: used |= set(pd.read_csv(f, usecols=["seed"]).seed.astype(int))
            except Exception: pass
    assert not used & set(range(5000, 5005)), "a test seed is already used"
    print(E.round(2).to_string(index=False)); print(open(os.path.join(out, "lb.md")).read()); print("OK benchmark")


if __name__ == "__main__":
    main()
