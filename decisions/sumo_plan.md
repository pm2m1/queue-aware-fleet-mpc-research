# Study 6: vehicle-level replication in RL4AMOD's SUMO simulator (pre-registration, 2026-12-29)

Written before the planner adapter was finished and before any fresh-seed run. Development seeds 1-2 may be used to debug
the adapter; their results are not reported.

## Simulator
- RL4AMOD's mesoscopic SUMO environment (`src/envs/sim/sumo_env.py`), Luxembourg LuST network, 8 regions, 90 taxis per
  region (720), demand file `scenario_lux8.json`, demand ratio 0.8, 07:00-09:00 (120 one-minute steps), RL4AMOD defaults.
- Riders are SUMO taxi reservations. They wait and are removed after 10 min (RL4AMOD's `max_waiting_time`), so this is a
  deadline-patience world with vehicle-level routing, pickups and travel times from the road network.
- Only change from upstream: the CPLEX matching and rebalancing LPs are solved in PuLP (`experiments/sumo_bridge.py`).

## Controllers (all decide matching and rebalancing every minute through the same hook)
- `ed`: RL4AMOD equal distribution, RL4AMOD's fare-maximising matching.
- `reactive`: our reactive rule (rebalance in proportion to requests over the last 9 minutes), fare-maximising matching.
- `nowait`: our planner with p = 1 (no backlog): the strong baseline.
- `final_qA`: our planner with per-minute abandonment p = 1 - 0.7^(1/3) = 0.112 (the same retention per 3 min as
  elsewhere) and wait cost $4/3 per rider-minute. Both planner arms: CUSUM detector, H = 60 minutes, S = 5 scenarios,
  forecast from the scenario's nominal rates.
- Planner inputs come only from what the platform observes: idle vehicles per region, vehicles arriving in future
  minutes, waiting reservations by origin-destination, new requests per region, the nominal demand table, and the
  current road travel times.

## Regimes and seeds
- `stationary`; `surge` (x3 demand in the 2nd and 4th busiest regions from minute 30); `collapse` (x0.25 in the
  busiest region from minute 30). The forecaster's table is never shifted.
- Seeds 3300-3304 (fresh: `decisions/fresh_seed_check_sumo.txt`). 4 arms x 3 regimes x 5 seeds = 60 episodes.

## Endpoints and rules
- Riders lost = reservations removed after 10 min of waiting plus reservations still unserved at the end.
- Primary: riders lost, `final_qA` vs `nowait`, ratio of totals over all 15 (regime, seed) pairs; 95% percentile interval,
  10,000 bootstrap resamples of seeds (all regimes of a seed kept), rng 20261231. The rider gain replicates at vehicle
  level iff the interval lies wholly below 0.
- Secondary: profit (fares minus SUMO travel-time cost, RL4AMOD's reward); `final_qA` vs `ed` and vs `reactive`;
  per-regime ratios. Every result is reported whatever its sign. With 5 seeds the intervals are indicative.
