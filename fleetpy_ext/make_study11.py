"""Make the Study 11 surge request files and run table (decisions/study11_plan.md).

16 test evenings: Tuesday to Friday 13-16 November 2018 x the four 10% rider samples FleetPy's Manhattan data ships
(sample_10_1 .. sample_10_4). Each gets the same unannounced surge (make_surge.py defaults: Penn Station/Madison Sq West,
Times Sq/Theatre District and Garment District, x4 from 18:30 to 19:15), drawn with seed 100*day + sample.
Five arms on every surge evening; on the four sample_10_1 evenings without a surge, the two LP arms only.

usage: python fleetpy_ext/make_study11.py FLEETPY_DIR
"""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from make_surge import make  # noqa: E402

DAYS = [13, 14, 15, 16]
SAMPLES = [1, 2, 3, 4]
FLEET = "default_vehtype_hailing:300"
SEED = "11"                       # FleetPy random_seed (patience draws); development used 1 and 2
P, KAPPA = "0.451", "300"         # 1 - exp(-180/300); kappa frozen on development evenings (plan, Section 4)
ARMS = {
    "none": {},
    "reactive": {"op_repo_method": "AlonsoMoraScipy"},
    "nowait": {"op_repo_method": "QueueLP", "op_qlp_mode": "nowait"},
    "ours": {"op_repo_method": "QueueLP", "op_qlp_mode": "queue", "op_qlp_p": P, "op_qlp_kappa": KAPPA},
    "ours_k0": {"op_repo_method": "QueueLP", "op_qlp_mode": "queue", "op_qlp_p": P, "op_qlp_kappa": "0"},
}


def main(fp):
    dem = os.path.join(fp, "data/demand/Manhattan_2018/matched/Manhattan_2019_corrected")
    nz = os.path.join(fp, "data/zones/Manhattan_Taxi_Zones/Manhattan_2019_corrected/node_zone_info.csv")
    rows = []
    for day in DAYS:
        for smp in SAMPLES:
            base = f"2018-11-{day}_sample_10_{smp}.csv"
            surge = f"surge_{base}"
            b, e = make(os.path.join(dem, base), os.path.join(dem, surge), nz, [42, 47, 17], 66600, 69300, 4.0,
                        [61200, 75600], 100 * day + smp)
            print(f"{surge}: {b} recorded surge-zone requests in the window, {e} added")
            for arm, kw in ARMS.items():
                rows.append(dict(scenario_name=f"s11_{day}_{smp}_surge_{arm}", rq_file=surge,
                                 nw_dynamic_f=f"2018-11-{day}_mean_tt_factor_hourly.csv", op_fleet_composition=FLEET,
                                 random_seed=SEED, **kw))
            if smp == 1:
                for arm in ["nowait", "ours"]:
                    rows.append(dict(scenario_name=f"s11_{day}_{smp}_plain_{arm}", rq_file=base,
                                     nw_dynamic_f=f"2018-11-{day}_mean_tt_factor_hourly.csv",
                                     op_fleet_composition=FLEET, random_seed=SEED, **ARMS[arm]))
    out = os.path.join(HERE, "studies/queue_nyc/scenarios/runs_s11.csv")
    pd.DataFrame(rows).fillna("").to_csv(out, index=False)
    print(out, len(rows), "runs")


if __name__ == "__main__":
    main(sys.argv[1])
