"""run_v15 (Dec 2026) = run_v14 + two Study 8 tools (decisions/study8_plan.md):
  * FLEET_FARES=<csv>  (environment variable) replaces every price of the geographic Brooklyn (--city nyc_brooklyn_geo)
    by the 14x14 region fare matrix in that file, e.g. configs/geo/fare_flip_usd.csv. Demand, travel times, fleet and
    multipliers are unchanged. An environment variable, not a flag, so that spawned worker processes see it too.
  * specs with "serve_bonus": b plan with b dollars added to every served rider (policies/policies_bonus.py).
Every other city, kind and spec runs exactly as in run_v14."""
import hashlib, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import experiments.run_v13 as v13
import experiments.run_v14 as v14          # installs the oracle arm on run_v11
import experiments.run_v11 as base
import simulator_patches.bridge as bridge
import numpy as np
import pandas as pd
from policies.policies_bonus import wrap_bonus

import experiments.run_v12 as v12
FARES = os.environ.get("FLEET_FARES") or None
# Module level, not under __main__: macOS starts Pool workers by "spawn", which re-imports this file without running
# the __main__ block, so anything set only there is lost in the workers (amendment 1 of decisions/study8_plan.md).
v12.NPZ = os.environ.get("FLEET_MULT") or os.path.join(v13.GEO, "multipliers.npz")
_geo_build = v13.build_env


def _scenario_with_fares(fares_csv):
    src = os.path.join(v13.GEO, "scenario_nyc_brooklyn_geo.json")
    raw = open(fares_csv, "rb").read()
    tag = hashlib.sha256(raw + open(src, "rb").read()).hexdigest()[:16]
    path = os.path.join(tempfile.gettempdir(), f"scenario_nyc_brooklyn_geo_fares_{tag}.json")
    if not os.path.exists(path):
        F = pd.read_csv(fares_csv, index_col=0).values
        d = json.load(open(src))
        for it in d["demand"]:
            it["price"] = float(F[it["origin"], it["destination"]])
        tmp = path + f".{os.getpid()}.tmp"
        json.dump(d, open(tmp, "w")); os.replace(tmp, path)
    return path


def build_env(city="nyc_brooklyn", tstep=3, tf=50, demand_ratio=None, beta=None):
    if city != "nyc_brooklyn_geo" or not FARES:
        return _geo_build(city, tstep, tf, demand_ratio, beta)
    from src.envs.sim.macro_env import Scenario, AMoD
    cp = json.load(open(os.path.join(v13.GEO, "params.json")))
    js = _scenario_with_fares(os.path.abspath(os.path.join(ROOT, FARES)) if not os.path.isabs(FARES) else FARES)
    cwd = os.getcwd(); os.chdir(bridge.RL4AMOD)
    try:
        scen = Scenario(json_file=js, demand_ratio=demand_ratio if demand_ratio is not None else cp["demand_ratio"],
                        json_hr=cp["json_hr"], sd=0, json_tstep=tstep, tf=tf)
        env = AMoD(scen, cfg=bridge.Cfg(cplexpath="None", directory="p7", name="macro"),
                   beta=beta if beta is not None else cp["beta"])
    finally:
        os.chdir(cwd)
    return env


bridge.build_env = build_env
base.build_env = build_env
base.make_v3 = wrap_bonus(base.make_v3)    # base.make_v3 is run_v14's oracle-aware factory at this point

if __name__ == "__main__":
    if "--mult" in sys.argv:                                  # passed on to spawned workers through the environment
        i = sys.argv.index("--mult"); os.environ["FLEET_MULT"] = v12.NPZ = os.path.abspath(sys.argv[i + 1]); del sys.argv[i:i + 2]
    base.main()
