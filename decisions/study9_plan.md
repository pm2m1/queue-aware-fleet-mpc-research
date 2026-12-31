# Study 9: Proposition 3 against its own comparator (pre-registration, 2026-12-31)

Written and hashed before any Study 9 episode with seeds 3540-3544. Only a smoke test on development seed 9990 (one
evening, both fare tables) was run, to check that the code executes and that gate G9 holds; its riders-lost values (one evening, one seed) were seen and are not used.
This file is pushed to GitHub before the runs start.

## Why
Proposition 3 compares profit-optimal look-ahead with *proportional* service, where every trip class is served at the
same rate. Every earlier study's reactive rule serves waiting riders with `policies.greedy_match` (highest fare first
within each origin; `decisions/study8_plan_amendment2.md`), so the proposition was never tested against its own
comparator. Study 8 found that under fares where margin per car-minute rises with trip time, no-wait look-ahead still
lost 9.7% fewer riders than that fare-greedy rule. Study 9 asks the same question against proportional service.

## Arms (`configs/study9/arms.json`, runner `experiments/run_v16.py` = run_v15 + one arm kind)
- `nowait`: look-ahead without a backlog, exactly as in Studies 5 and 8.
- `reactive`: as in Studies 5 and 8 (reactive rebalancing, fare-ordered matching).
- `reactive_prop` (new, `policies/policies_prop.py`): the same reactive rebalancing; matching serves each origin's
  waiting riders at one common fraction, x_ij = w_ij * min(1, a_i / sum_j w_ij). It uses no fare.

## Design
- Geographic Brooklyn, the 23 surge evenings of Study 5 (`configs/geo/selected_evenings.csv`, `surge == True`),
  fresh seeds 3540-3544 (`decisions/fresh_seed_check_study9.txt`), both fare tables of Study 8 (`original`:
  `configs/geo/fare_usd.csv`; `flip`: `configs/geo/fare_flip_usd.csv` via `FLEET_FARES`), geometric world
  `--queue-p 0.3`, tstep 3, tf 50, fleet 1,904. 23 x 5 x 3 arms x 2 tables = 690 episodes
  (`experiments/phase1/s9_cmds.txt`, lane `experiments/phase1/run_study9.sh`).
- Analysis: `experiments/analyze_study9.py`. Ratio of summed totals minus 1, 95% percentile interval from 10,000
  bootstrap resamples of evenings (all seeds of a drawn evening kept), rng 20270107.

## Gates (a failure stops the analysis until explained)
- 0 solver failures; riders and vehicles conserved to 1e-6 in every episode.
- G9: `reactive_prop` uses no fare, so its riders lost must be identical under both fare tables for every evening and
  seed (|difference| < 1e-6).

## Primary test
- **P9a (Proposition 3(a)).** Under `flip` (margin strictly rising with trip time, the proposition's condition met
  exactly), no-wait look-ahead loses **more** riders than proportional service: riders lost of `nowait` vs
  `reactive_prop`. Supported iff the interval lies wholly above 0; refuted iff wholly below 0; otherwise null.

## Secondary (reported whatever the sign)
- **P9b.** Under `original` (Spearman -0.50; margin falls with trip time on average but not monotonically, so
  Proposition 3(c) holds only as a proxy): `nowait` vs `reactive_prop`, "consistent" iff the interval lies wholly below 0.
- **S9c.** Change of log(lost_nowait / lost_reactive_prop) from `original` to `flip`, same evenings and seeds.
  Predicted > 0.
- **S9d.** `reactive` vs `reactive_prop` under each table: how much fare-ordered matching changes riders lost.
- **S9e.** Mean served trip time, `nowait` minus `reactive_prop`, per table. Predicted larger under `flip`.
- Profit for every comparison, beside riders lost.

## Hashed files (`decisions/study9_plan.sha256`)
This file, `configs/study9/arms.json`, `experiments/run_v16.py`, `policies/policies_prop.py`,
`experiments/analyze_study9.py`, `experiments/phase1/s9_cmds.txt`, `experiments/phase1/run_study9.sh`.
