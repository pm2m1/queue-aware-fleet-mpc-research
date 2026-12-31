"""AMoD-Shock: the scenario registry. Every scenario is a (network, shock source, rider world) triple run by an existing,
tested runner of this repository; the benchmark adds no simulator code of its own.

Networks
  rl4amod_brooklyn   RL4AMOD macro Brooklyn (14 regions, 1,498 cars), runner experiments/run_v17.py, city nyc_brooklyn
  rl4amod_shenzhen   RL4AMOD macro Shenzhen downtown-west (17 regions), city shenzhen_downtown_west
  geo_brooklyn       geographic Brooklyn from 2024 TLC trips (14 regions, 1,904 cars), city nyc_brooklyn_geo
  lust_sumo          RL4AMOD's mesoscopic SUMO Luxembourg (8 regions), runner experiments/run_sumo.py (Docker, SUMO 1.20)
Shock sources
  synthetic          the 8 unannounced regimes (stationary, surge, collapse, drift, shock_drift, false_spike,
                     wrong_forecast, correlated) on the macro networks; stationary, surge, collapse in SUMO
  recorded           the 40 recorded NYC evenings (configs/geo/selected_evenings.csv) on geo_brooklyn
Rider worlds (experiments/run_v17.py FLEET_HAZARD): geom p, deadline D, twostage, mixture, zones; SUMO: deadline, geometric.
"""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SYNTHETIC = ["stationary", "surge", "collapse", "drift", "shock_drift", "false_spike", "wrong_forecast", "correlated"]
WORLDS = {
    "geom0.3": {"type": "geom", "p": 0.3},
    "geom0.1": {"type": "geom", "p": 0.1},
    "geom0.6": {"type": "geom", "p": 0.6},
    "deadline3": {"type": "deadline", "D": 3},
    "twostage": {"type": "twostage", "p1": 0.05, "p2": 0.6, "a": 2},
    "mixture": {"type": "mixture", "w": [0.5, 0.5], "p": [0.05, 0.6]},
}


def recorded_evenings():
    import pandas as pd
    ev = pd.read_csv(os.path.join(ROOT, "configs/geo/selected_evenings.csv"))
    return ["nyc_" + d for d in ev.date]


TRACKS = {
    "brooklyn-synthetic": dict(network="rl4amod_brooklyn", city="nyc_brooklyn", scenarios=SYNTHETIC, runner="macro"),
    "shenzhen-synthetic": dict(network="rl4amod_shenzhen", city="shenzhen_downtown_west", scenarios=SYNTHETIC, runner="macro"),
    "geo-brooklyn-recorded": dict(network="geo_brooklyn", city="nyc_brooklyn_geo", scenarios="recorded", runner="macro"),
    "lust-sumo": dict(network="lust_sumo", scenarios=["stationary", "surge", "collapse"], runner="sumo", fleet=50),
}
TEST_SEEDS = "5000-5004"     # benchmark test seeds: unused by every study in this repository (decisions/fresh_seed_check_*.txt)
DEV_SEEDS = "1-3"


def scenarios_of(track):
    s = TRACKS[track]["scenarios"]
    return recorded_evenings() if s == "recorded" else list(s)


def describe():
    return json.dumps({k: dict(v, scenarios=len(scenarios_of(k))) for k, v in TRACKS.items()}, indent=1)
