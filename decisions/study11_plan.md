# Study 11: our planner in a vehicle-level NYC simulator, FleetPy Manhattan (pre-registration, 2026-12-31)

Written and hashed before any run on the test evenings (13-16 November 2018). Pushed to GitHub before the runs start.
Development used only Monday 12 November 2018 (samples 10_1 and 10_2, FleetPy seeds 1 and 2); its results, listed in
Section 4, were seen and chose the fleet size and the wait cost. The test evenings' surge files and run table were
generated (seeded, below) but nothing was simulated on them.

## 1. Question
Does the abandonment-aware planner (fluid backlog + wait cost) lose fewer riders than the same planner without the
backlog (no-wait look-ahead) when vehicles, roads and matching are simulated one by one, in a simulator we did not
write, on recorded Manhattan demand with an unannounced surge?

## 2. Testbed
- **Simulator:** FleetPy (TUM-VT), commit `8e9ab333c45000e39834814b4e1246d855cb1702`, unchanged. Manhattan network
  (`Manhattan_2019_corrected`, travel-time tables scaled by each day's recorded mean factor), the 63 Manhattan taxi zones,
  and the November 2018 TLC demand that ships with it (Zenodo 10.5281/zenodo.15187906, CC-BY-4.0), 10% rider samples.
- **Service:** hailing, one rider per car, 300 cars placed at random at 16:00; batch assignment every 60 s with FleetPy's
  insertion heuristic (no Gurobi). An assigned car must reach the rider within 480 s of the batch. Fares: $2.50 +
  $1.75/km, minimum $3; driving cost FleetPy's default (25 cents/km).
- **Riders (our addition, `fleetpy_ext/dev/fleetctrl/PatientBatchFleetcontrol.py`):** FleetPy rejects a rider that
  cannot be matched at the first batch. Our riders instead stay in a queue and retry every batch until an exponential
  patience runs out (mean 300 s), drawn from a generator seeded by (FleetPy seed, request id), so every arm sees the same
  patience for the same rider. This is the rider model of the macro studies; it is the only change to FleetPy's
  behaviour, and it applies to every arm.
- **Evening:** simulated 16:00-21:00; the first hour is warm-up; riders requesting 17:00-21:00 are evaluated.
- **Surge (`fleetpy_ext/make_surge.py`):** from 18:30 to 19:15 the requests starting in Penn Station/Madison Sq West,
  Times Sq/Theatre District and Garment District are multiplied by 4. Each extra request copies a recorded request of
  the same file that starts in those zones (real origin and destination nodes), at a uniform time in the window. No
  planner is told.

## 3. Arms
All arms share the simulator, riders, matching and fleet; only repositioning differs (every 180 s).

| Arm | Repositioning |
|---|---|
| `none` | none |
| `reactive` | FleetPy's Alonso-Mora et al. (2016) rule: idle cars go to where riders were rejected since the last step (assignment solved with scipy instead of Gurobi; same problem, `AlonsoMoraScipy.py`) |
| `nowait` | no-wait look-ahead: `policies/mpc_lp_queue_v3.py` with p = 1 (no backlog), 8 steps of 180 s, FleetPy's myopic OD forecast (last 15 minutes projected forward) |
| `ours` | the same LP with the riders now waiting in the first step, per-step abandonment p = 1 - exp(-180/300) = 0.451 (the true patience) and wait cost kappa = 300 cents per waiting rider per step |
| `ours_k0` | `ours` with kappa = 0: the backlog alone |

The LP's first-step rebalancing flows are rounded to whole cars (largest remainders, never more than are idle in a zone)
and each move goes to the zone's representative node (the node nearest the mean position of its nodes), nearest idle car
first (`fleetpy_ext/dev/fleetctrl/QueueLPRepositioning.py`).

## 4. Development (seen; Monday 12 November 2018, surge as above)

| Comparison (riders lost 17:00-21:00) | Result |
|---|---|
| sample 10_1, seed 1: `nowait` / `reactive` / `none` | 848 / 994 / 1,879 |
| sample 10_1, seed 1: `ours` with kappa = 0, 100, 300, 600 vs `nowait` | -1.8%, -2.0%, -4.7%, -5.8% (profit +0.3% to +0.9%) |
| sample 10_1, seed 2: kappa = 300 vs `nowait` | -5.4% |
| sample 10_2, seed 1: kappa = 300, 600 vs `nowait` | -5.4%, -6.4% |
| `nowait`, seed 2 vs seed 1, same evening | -2.0% (run-to-run noise) |
| check that a run's own traffic file reaches FleetPy (`ours`, hourly factors, not used in the test) | 1,058 lost (808 with the daily mean factor) |

Kappa = 300 is frozen: the gain flattens beyond it and it is the smaller of the two values that reached about -5%. Fleet
300 was fixed before any comparison (with `nowait` it served 86% of riders on the development surge evening). **Expected
outcome, stated in advance:** about 5% fewer riders lost than `nowait`, at slightly more profit.

## 5. Test design
- 16 surge evenings: Tuesday-Friday 13-16 November 2018 x samples 10_1 to 10_4, all five arms (80 runs). Surge drawn
  with seed 100 x day + sample. FleetPy seed 11 (not used in development).
- 4 evenings without a surge (sample 10_1 of each day), `nowait` and `ours` only (8 runs).
- 88 runs in all (`fleetpy_ext/studies/queue_nyc/scenarios/runs_s11.csv`, made by `fleetpy_ext/make_study11.py`).
- Note: 15 November 2018 is the evening of New York's first snowstorm of that winter; recorded demand and speeds are low.
  It stays in, as recorded.

## 6. Endpoint and decision rule
Riders lost = requests made 17:00-21:00 that were never picked up. Comparisons are ratios of totals over evenings minus
1, with 95% percentile intervals from 10,000 bootstrap resamples of evenings (rng 20270115).

- **P11a (primary):** surge evenings, `ours` vs `nowait`, riders lost. Supported iff the interval lies wholly below 0;
  refuted iff wholly above 0; otherwise null.

## 7. Secondary (reported whatever the sign)
- S11b: profit (fares of served riders minus FleetPy's driving cost), `ours` vs `nowait`.
- S11c: `ours` vs `reactive`; `nowait` vs `reactive`; each LP arm and `reactive` vs `none` (riders lost and profit).
- S11d: `ours_k0` vs `nowait` (the backlog alone).
- S11e: riders lost among requests in the surge window plus 30 minutes (18:30-19:45).
- S11f: `ours` vs `nowait` on the 4 evenings without a surge.
- Mean wait of served riders per arm.

## 8. Gates
All 88 runs finish; every arm sees the same requests on the same evening; LP solver failures are counted and reported
(a failed step moves no car). A run that crashes is rerun once unchanged; if it crashes again, the study is reported with
that evening dropped from every arm and the crash stated.

## 9. Where it runs
On the cloud machine used for development (Python 3.11, FleetPy's requirements, scipy HiGHS), or any machine set up with
`fleetpy_ext/setup_fleetpy.sh`. Results are recomputed with `experiments/analyze_study11.py RESULTS OUT`, which checks the
hashes first.

## Hashed files (`decisions/study11_plan.sha256`)
This file; `fleetpy_ext/dev/fleetctrl/PatientBatchFleetcontrol.py`, `QueueLPRepositioning.py`, `AlonsoMoraScipy.py`;
`fleetpy_ext/dev/misc/init_modules.py`; `fleetpy_ext/make_surge.py`, `make_study11.py`, `run_fleetpy.py`,
`run_study11.sh`; `fleetpy_ext/studies/queue_nyc/scenarios/const_cfg_s11.yaml`, `runs_s11.csv`;
`policies/mpc_lp_queue_v3.py`; `experiments/analyze_study11.py`.
