# Study 6, amendment 2: crash fix, a geometric rider world and an oracle arm (sensitivity analysis, 2026-12-30)

Written and hashed before any run with seeds 3600-3604. Study 6's primary result (50 taxis per region, seeds 3300-3304,
`statistics/extension/sumo_lust.csv`) is not changed by anything here. This file is pushed to GitHub before the runs.

## Why
- At 90 taxis per region, 21 of 60 Study 6 runs crashed, unevenly by arm (ours 5, all in the surge; no-wait 1; equal
  distribution 5; reactive 10). Diagnosis (`decisions/sumo_note_runtime.md`, rechecked on 2026-12-30 with sumolib):
  region 4's centre node in RL4AMOD's LuST clustering has an in-edge `--32698#0` and an out-edge `-32698#0` that lie
  outside the largest strongly connected component of the taxi-usable road network (5,169 of 5,779 edges). Riders and
  rebalancing stops are placed on a region's centre in/out edges, so some become unroutable and SUMO 1.20 segfaults.
- Study 6 tested only RL4AMOD's 10-minute deadline, where our planner's geometric abandonment model is misspecified.
- RL4AMOD's own MPC needs CPLEX; our hindsight oracle (as in Study 7) gives the same kind of ceiling without it.

## Changes (all opt-in flags of `experiments/run_sumo.py`; without them a run follows the Study 6 code path exactly)
- `--reachable-only` (`experiments/sumo_bridge.restrict_to_reachable`), two filters found by rerunning crashed Study 6
  cells on development checks (seeds 3300-3303, not counted as results):
  1. every region edge list keeps only edges in the largest strongly connected component of the taxi network. This
     removes `--32698#0` and `-32698#0` from region 4's centre lists, and 20 edges in all from regions 1, 4 and 6;
  2. the centre in/out edges, where riders appear and rebalancing taxis park, keep only edges of at least 50 m (each
     list keeps at least one edge). With filter 1 alone, three of four formerly crashed cells still crashed: taxis jam
     behind the 40 m single-lane stop edge `-31236` (region 5), SUMO teleports one beyond its arrival edge, removes it
     with its rebalancing passenger and segfaults. Disabling teleports instead (`--time-to-teleport -1`) removed the
     crash but caused gridlock (23% of riders lost in a cell where Study 6 runs lose under 1%), so it was rejected.
  With both filters the four checked cells finish, with losses in the range of Study 6's finished cells
  (reactive stationary 3300: 1 of 4,234 lost; reactive collapse 3303: 4 of 3,682). List order is kept, so regions whose
  lists are unchanged keep their random draws; other regions' rider positions change, so this is a new design, not a
  repair of Study 6's runs.
- `--rider-world geometric`: every rider who has waited at least one minute leaves with probability 0.112 per minute
  (= 0.3 per 3-min step, as in the macro worlds and in the planner), drawn from one random stream per seed
  (rng 20270105 + seed); the hard cap is raised to 60 min. `--rider-world deadline` is Study 6's 10-minute world.
- `--arm oracle`: the queue-aware LP of `final_qA` fed the realised requests of the next 60 minutes (S = 1).

## Development checks seen before hashing
The filter checks above (Study 6 seeds 3300-3303 at 90 taxis per region) and a 1-hour smoke test of the oracle arm and
the geometric world on development seed 9991 (50 per region, surge) were run and looked at. None of them is a result.

## Design
- Arms: `final_qA`, `nowait`, `reactive`, `ed`, `oracle`. Regimes: stationary, surge, collapse (as Study 6).
- Worlds: deadline, geometric. Fleets: 50 and 90 taxis per region. All runs with `--reachable-only`.
- Fresh seeds 3600-3604 (`decisions/fresh_seed_check_study8.txt`).
- 5 arms x 3 regimes x 5 seeds x 2 worlds x 2 fleets = 300 runs, SUMO 1.20.0 in the linux/amd64 Docker image.

## Endpoints and rules (per world x fleet cell)
- Riders lost, profit: as Study 6. Ratio of totals over the 15 (regime, seed) pairs; 95% percentile interval from
  10,000 bootstrap resamples of seeds (all regimes of a seed kept), rng 20270106.
- S6b1 (crash fix): every run finishes. Any crash is reported by arm and regime, and that cell is analysed on complete
  (regime, seed) pairs only.
- S6b2: `final_qA` vs `nowait`, riders lost. "The rider gain holds" in a cell iff the interval lies wholly below 0.
  Reported for all four cells, with profit beside it.
- S6b3: `final_qA` vs `ed` and vs `reactive`; oracle gap (lost(final_qA) - lost(oracle)) / (lost(reactive) - lost(oracle)).
- With 5 seeds the intervals are indicative. Every result is reported whatever its sign.
