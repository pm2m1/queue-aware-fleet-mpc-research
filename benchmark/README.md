# AMoD-Shock: a benchmark for fleet control under unannounced demand shocks, with riders who wait

AMoD-Shock packages the simulators, shocks, rider worlds, metrics and baselines of this repository as one benchmark.
It adds no simulator code: every track runs an existing, tested runner (`experiments/run_v17.py` for the macro
networks, `experiments/run_sumo.py` for SUMO). What it fixes is the protocol, so that results are comparable.

## Tracks

| Track | Network | Shocks | Runner |
|---|---|---|---|
| `brooklyn-synthetic` | RL4AMOD macro Brooklyn, 14 regions, 1,498 cars | 8 unannounced regimes | `run_v17.py`, city `nyc_brooklyn` |
| `shenzhen-synthetic` | RL4AMOD macro Shenzhen downtown-west, 17 regions | 8 unannounced regimes | `run_v17.py`, city `shenzhen_downtown_west` |
| `geo-brooklyn-recorded` | Brooklyn from 2.69 M 2024 TLC trips, 14 regions, 1,904 cars | 40 recorded NYC evenings (2024–2025) | `run_v17.py`, city `nyc_brooklyn_geo` |
| `lust-sumo` | RL4AMOD mesoscopic SUMO Luxembourg, 8 regions, 50 cars per region | stationary, surge, collapse | `run_sumo.py` in Docker, SUMO 1.20 |

Rider worlds (`--world`): `geom0.1`, `geom0.3` (default), `geom0.6`, `deadline3`, `twostage`, `mixture`
(`benchmark/scenarios.py`). Riders who are not served wait and may leave; every runner conserves riders and vehicles
to 1e-6, and the metrics refuse an episode that does not.

## Protocol
- Test seeds `5000-5004`, unused by every study in this repository. Development seeds `1-3`. Tune only on development seeds.
- Report every metric below for every policy, with the paired bootstrap of `benchmark/leaderboard.py` against `nowait`.
- Report solver failures; never drop an episode silently.

## Metrics (`benchmark/metrics.py`)
Riders lost (count and % of requests), profit, J = profit − $4 × waiting rider-steps, P95 wait of served riders,
request-weighted Gini of per-origin loss rates, worst origin's loss rate, solver failures, conservation error.

## Baselines (`benchmark/baselines.json`)
`ed` (RL4AMOD equal distribution), `reactive` (fare-ordered matching, reactive rebalancing), `reactive_prop`
(proportional matching, Proposition 3's comparator), `nowait` (look-ahead stochastic MPC without a backlog), `ours`
(abandonment-aware MPC, κ = $4), `ours_k0` (κ = 0), `oracle` (our LP on the realised future demand: a ceiling, not a
controller).

## Run
```bash
export RL4AMOD_DIR=$HOME/RL4AMOD
python -m benchmark.run --track brooklyn-synthetic --world geom0.3 --policies benchmark/baselines.json:nowait,ours,reactive \
    --seeds 5000-5004 --out results/bench/brooklyn_geom03 --jobs 8
python -m benchmark.leaderboard --ref nowait results/bench/brooklyn_geom03/leaderboard.md results/bench/brooklyn_geom03/episodes.csv
```
Add your own policy by writing a spec and, for a new kind, one branch in `experiments/run_v17.py`'s `make_v3`.

## Tests
`python -m benchmark.tests.test_benchmark` runs a 12-step smoke episode of three baselines on one track and checks the
metrics and the leaderboard end to end.
