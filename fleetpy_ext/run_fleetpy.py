"""Run FleetPy scenarios of the NYC study (decisions/study11_plan.md), one OS process per scenario.

FleetPy's own pool forks workers; with the HiGHS LP inside a forked worker the runs hung in testing, so each scenario
gets a fresh `python -c` process instead. Finished scenarios (standard_eval.csv present) are skipped, so a stopped lane
can be restarted.

usage: python fleetpy_ext/run_fleetpy.py FLEETPY_DIR CONST.yaml RUNS.csv JOBS
RUNS.csv columns: scenario_name, rq_file, op_fleet_composition, random_seed and any of op_repo_method, op_qlp_mode,
op_qlp_p, op_qlp_kappa (blank = not set).
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

CODE = """
import sys; sys.path.insert(0, '.')
from run_scenarios import run_scenarios
run_scenarios({const!r}, {scen!r}, n_parallel_sim=1, evaluate=1, log_level='warning')
"""


def run_one(fp, const, row, study_dir, env):
    name = row["scenario_name"]
    out = os.path.join(study_dir, "results", name)
    if os.path.exists(os.path.join(out, "standard_eval.csv")):
        return name, "skipped"
    d = os.path.join(study_dir, "scenarios", "gen"); os.makedirs(d, exist_ok=True)
    scen = os.path.join(d, f"{name}.csv")
    pd.DataFrame([{k: v for k, v in row.items() if pd.notna(v) and v != ""}]).to_csv(scen, index=False)
    log = os.path.join(d, f"{name}.stdout")
    with open(log, "w") as f:
        r = subprocess.run([sys.executable, "-c", CODE.format(const=const, scen=scen)], cwd=fp, stdout=f,
                           stderr=subprocess.STDOUT, env=env)
    return name, "ok" if r.returncode == 0 else f"FAILED ({r.returncode}), see {log}"


def main(fp, const, runs_csv, jobs):
    fp = os.path.abspath(fp); const = os.path.abspath(const)
    study_dir = os.path.dirname(os.path.dirname(const))
    runs = pd.read_csv(runs_csv, dtype=str, keep_default_na=False)
    env = {**os.environ, "OMP_NUM_THREADS": "1"}
    env.setdefault("QUEUE_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    with ThreadPoolExecutor(int(jobs)) as ex:
        for name, status in ex.map(lambda r: run_one(fp, const, r, study_dir, env), runs.to_dict("records")):
            print(name, status, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
