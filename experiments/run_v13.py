"""run_v13 (Dec 2026) = run_v12 + the geographic Brooklyn scenario (decisions/geo_plan.md).
--city nyc_brooklyn_geo loads configs/geo/scenario_nyc_brooklyn_geo.json (14 regions built from public TLC taxi zones,
calibrated on HVFHV Jan-Mar 2024) with configs/geo/params.json. Scenario kind nyc_<YYYY-MM-DD> reads its multipliers
from --mult (default configs/geo/multipliers.npz). Every other city and kind is run_v12 unchanged."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import experiments.run_v12 as v12          # installs the nyc_ multiplier kind on run_v11
import experiments.run_v11 as base
import simulator_patches.bridge as bridge

GEO = os.path.join(ROOT, "configs", "geo")
_orig_build = bridge.build_env


def build_env(city="nyc_brooklyn", tstep=3, tf=50, demand_ratio=None, beta=None):
    if city != "nyc_brooklyn_geo":
        return _orig_build(city, tstep, tf, demand_ratio, beta)
    from src.envs.sim.macro_env import Scenario, AMoD
    cp = json.load(open(os.path.join(GEO, "params.json")))
    cwd = os.getcwd(); os.chdir(bridge.RL4AMOD)
    try:
        scen = Scenario(json_file=os.path.join(GEO, "scenario_nyc_brooklyn_geo.json"),
                        demand_ratio=demand_ratio if demand_ratio is not None else cp["demand_ratio"],
                        json_hr=cp["json_hr"], sd=0, json_tstep=tstep, tf=tf)
        env = AMoD(scen, cfg=bridge.Cfg(cplexpath="None", directory="p7", name="macro"),
                   beta=beta if beta is not None else cp["beta"])
    finally:
        os.chdir(cwd)
    return env


bridge.build_env = build_env
base.build_env = build_env

if __name__ == "__main__":
    if "--mult" in sys.argv:
        i = sys.argv.index("--mult"); v12.NPZ = os.path.abspath(sys.argv[i + 1]); del sys.argv[i:i + 2]
    else:
        v12.NPZ = os.path.join(GEO, "multipliers.npz")
    base.main()
