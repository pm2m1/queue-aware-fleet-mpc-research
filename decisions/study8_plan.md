# Study 8: controls for Proposition 3, the wait-cost trade-off and a served-rider bonus baseline (pre-registration, 2026-12-30)

Written and hashed before any Study 8 episode with seeds 3500-3539. Only a smoke test on development seed 9990 (8 steps,
one evening) was run, to check that the code executes; its numbers are not used. This file is pushed to GitHub before
the runs start, so the push log timestamps it.

## Why
Proposition 3 (`statistics/extension/PROPOSITION3.md`) says that when capacity binds, profit-optimal look-ahead serves
fewer riders than proportional service if margin per car-minute rises with trip time, and does not if it falls. Its
support so far compares two different networks (RL4AMOD Brooklyn, margin rising; geographic Brooklyn, margin falling).
Study 8 changes the fares alone on one network.

## Fare tables (geographic Brooklyn; demand, travel times, multipliers and the 1,904-car fleet unchanged)
- `original`: `configs/geo/fare_usd.csv`, the HVFHV 2024 medians used in Study 5. Spearman(trip time, margin per
  car-minute) over off-diagonal OD pairs = -0.495 (`experiments/fare_correlation.py`, `statistics/extension/fare_correlation.csv`).
- `flip`: `configs/geo/fare_flip_usd.csv`, fare = a * tau^1.2 per region pair with a = 0.6556, chosen so that the
  demand-weighted mean fare is unchanged ($14.73). Margin per car-minute a * tau^0.2 - 0.5 rises strictly with trip time:
  Spearman = +1.00. This meets the condition of Proposition 3(a) exactly.
- Runner: `experiments/run_v15.py` (run_v14 + `FLEET_FARES=<csv>`), tstep 3, tf 50, geometric world `--queue-p 0.3`.

## Arms (`configs/study8/arms.json`)
- `final_qA` (ours, wait cost kappa = $4), `nowait` (look-ahead without a backlog), `reactive`: as in Study 5.
- `final_qA_k0`, `_k1`, `_k2`, `_k8`, `_k16`: ours with kappa = 0, 1, 2, 8, 16 (everything else equal).
- `nowait_bonus4`: `nowait` planning with $4 added to every served rider (`policies/policies_bonus.py`); revenue is
  still booked at the true fare.

## Seeds (fresh: `decisions/fresh_seed_check_study8.txt`)
- (a) 3500-3504, (b) 3510-3511, (c) geographic 3520-3524, (c) RL4AMOD Brooklyn 3530-3539.

## (a) Fare flip: the primary test
- 23 surge evenings of Study 5 (`configs/geo/selected_evenings.csv`, `surge == True`) x seeds 3500-3504 x
  {`nowait`, `reactive`, `final_qA`} x {`original`, `flip`} = 690 episodes.
- **Primary endpoint P8a**: riders lost, `nowait` vs `reactive`, `flip` table, 23 surges. Ratio of totals; 95%
  percentile interval from 10,000 bootstrap resamples of evenings (all seeds of a drawn evening kept), rng 20270102.
- **Decision rule**: Proposition 3(a)'s prediction "look-ahead without a backlog loses more riders than the reactive
  rule when margin rises with trip time" is **supported** iff the interval lies wholly above 0, **refuted** iff wholly
  below 0, otherwise **null**. It is reported as such in the paper whichever way it goes.
- Secondary, same bootstrap draws:
  - S8a1, the controlled change: log of (lost_nowait / lost_reactive) under `flip` minus the same under `original`.
    Prediction > 0 (the flip makes look-ahead lose relatively more riders).
  - S8a2: `final_qA` vs `nowait` under `flip`: riders lost and profit.
  - S8a3, mechanism: mean trip time of served riders, pax_cost / (0.5 x served), `nowait` minus `reactive`, per table.
    Prediction: larger under `flip`.
- Gate (code check, not a hypothesis): `reactive` ignores fares, so its riders lost must be identical under both tables
  for every evening and seed (to 1e-6). A failure stops the analysis until explained.

## (b) Wait-cost sweep: descriptive
- 40 evenings of Study 5 x seeds 3510-3511 x {`final_qA_k0`, `k1`, `k2`, `final_qA` (k4), `k8`, `k16`, `nowait`,
  `reactive`} x {`original`, `flip`} = 1,280 episodes.
- Reported per table: riders lost (% of requests) and profit, each arm vs `nowait`, ratio of totals with
  evening-bootstrap intervals (rng 20270103), drawn as a profit-vs-riders-lost curve. No decision rides on it.
- One pre-stated summary per table: the smallest kappa, if any, whose riders-lost interval vs `nowait` lies below 0 and
  whose profit lower bound vs `nowait` is above -0.5%.

## (c) Served-rider bonus baseline
- Geographic Brooklyn, `original` table: 40 evenings x seeds 3520-3524 x {`final_qA`, `nowait_bonus4`, `nowait`} = 600.
- RL4AMOD Brooklyn, the primary synthetic setting (`--city nyc_brooklyn --tstep 3 --tf 50 --t-shock 15 --queue-p 0.3`),
  8 regimes x seeds 3530-3539 x the same 3 arms = 240.
- Ratio of totals, 10,000 bootstrap resamples (geographic: evenings; RL4AMOD: seeds, all regimes of a seed kept),
  rng 20270104.
- **Rule**, per network: "ours beats the bonus baseline" iff the riders-lost interval of `final_qA` vs `nowait_bonus4`
  lies wholly below 0 and the profit lower bound is above -0.5%. "The bonus baseline beats ours" iff the same holds with
  the arms swapped. Otherwise "no clear winner". `nowait_bonus4` vs `nowait` is reported too.

## Integrity gates for every part
- 0 solver failures, vehicle conservation < 1e-6, passenger conservation < 1e-6, else the episode is reported as failed
  and the part is analysed on complete evening-seed cells only, with the count stated.

## Not changed
Studies 1-7 and their rules are untouched. Every result is reported whatever its sign.
