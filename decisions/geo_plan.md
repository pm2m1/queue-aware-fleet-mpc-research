# Study 5: geographic Brooklyn and recorded shock evenings, 2024-2025 (pre-registration, 2026-12-29)

Written and hashed after the HVFHV files for 2024-04 to 2025-12 were downloaded, and before any count was computed from
them. The 2024-01 to 2024-03 files were already used in Study 4 (`nyc_plan.md`); here they serve only as the calibration
window for building the scenario. The test window (2024-04 to 2025-12) is used only for selecting and replaying evenings.

## A. Geographic Brooklyn scenario (calibration window 2024-01 to 2024-03)
- Trips: HVFHV records with pickup and drop-off TLC zone both in Brooklyn (`taxi_zone_lookup.csv`).
  Demand timing uses `request_datetime` (local NYC time). Window 19:00-23:00.
- Regions: 14, from connectivity-constrained Ward clustering of Brooklyn zone centroids (shapefile `taxi_zones.zip`,
  EPSG:2263). Two zones are connected if their polygons touch. Zones without evening requests stay in the clustering.
- Demand: per-minute OD rate = mean count over the 91 calibration evenings per 15-min bin, divided by 15, written for
  every minute 19:00-22:59 in RL4AMOD's scenario format (`demand_ratio` 1, `json_hr` 19, `beta` 0.5).
- Fares: median `base_passenger_fare` per region pair. Travel times: median `trip_time` in minutes per region pair
  (minimum 1). Rebalancing times: the same medians. Pairs with fewer than 20 trips take the all-pair fare-per-minute
  median times their travel time, and travel time from centroid distance at the all-pair median speed.
- Fleet: the smallest multiple of 100 vehicles for which the strong baseline (`nowait`) loses at most 11% of riders
  (RL4AMOD Brooklyn's level, `paper/main.tex`) in the stationary regime, geometric world, development seeds 1-3.
- The resulting files are hashed in `decisions/geo_scenario.sha256` before Part B is run.

## B. Recorded shock evenings (test window 2024-04 to 2025-12)
- Counts: requests per geographic region and 15-min bin, 19:00-21:30 (10 bins), on every date.
- Baseline b(region, date, bin): median count on the same weekday over the 8 preceding weeks (calibration-window
  dates may serve as history for April 2024).
- Multiplier m = (count + 1) / (b + 1), clipped to [0.05, 6], applied to realised demand; held at its last bin after
  21:30. The forecaster's profile is the calibration mean, unshifted.
- Score S(d) = mean over 10 bins and 14 regions of |ln m|. The 40 dates with the highest S are the test evenings.
- Surge evenings: those of the 40 whose demand-weighted mean multiplier exceeds 1.2.

## C. Experiment
- Runner `experiments/run_v13.py` (run_v12 + a scenario-file option for the geographic Brooklyn and its multipliers).
- tstep 3, tf 50, geometric world `--queue-p 0.3`. Arms: `final_qA` (ours), `nowait` (strong baseline), `reactive`.
- Seeds 3200-3204 per evening (fresh: scan in `decisions/fresh_seed_check_geo.txt`). 40 x 5 x 3 = 600 episodes.

## D. Endpoints and rules
- Bootstrap unit: the evening (all seeds of a drawn evening kept), 10,000 resamples, rng 20261230; ratio of totals.
- Primary: riders lost, `final_qA` vs `nowait`, all 40 evenings. Carries over to recorded shocks on geographic zones
  iff the 95% interval lies wholly below 0. Profit non-inferior iff the lower bound > -0.5%.
- Look-ahead claim: riders lost, `nowait` vs `reactive`, surge evenings only. "Look-ahead without a backlog loses more
  riders on recorded surges" is supported iff the interval lies wholly above 0; wholly below 0 refutes it; otherwise null.
- Secondary: `final_qA` vs `reactive`; per-evening ratios; P95 wait and zone equity (Gini of per-region abandonment rate).
- Every result is reported whatever its sign.
