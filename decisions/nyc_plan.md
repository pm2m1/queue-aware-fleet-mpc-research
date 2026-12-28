# Study 4: recorded NYC demand shocks (pre-registration, 2026-12-28)

Written and hashed after the three HVFHV files were downloaded and before any count was computed from them.

## Data
- NYC TLC High Volume FHV trip records, 2024-01, 2024-02, 2024-03 (`fhvhv_tripdata_2024-0{1,2,3}.parquet`), and
  `taxi_zone_lookup.csv`, from d37ci6vzurychx.cloudfront.net. Files hashed in `decisions/nyc_data.sha256`.
- Pickups (`pickup_datetime`, local NYC time; `PULocationID`) in TLC zones whose Borough is Brooklyn.
- Window 19:00-21:30 each date (RL4AMOD Brooklyn is a 7 pm profile; tf = 50 steps of 3 min = 150 min), in ten 15-min bins.

## Multipliers
- Baseline b(z, w, k) for TLC zone z, weekday w, bin k: median count over all *other* dates of the same weekday in the 3 months.
- Zone mapping (location is rank-matched, not geographic: RL4AMOD's 14 regions have no published TLC mapping):
  RL4AMOD zones ranked by nominal departures over the episode (same rule as `zones_for`); Brooklyn TLC zones ranked by
  mean evening (19:00-21:30) pickups over all dates; RL4AMOD rank k <- TLC rank k, k = 0..13.
- m(t, z) = (count + 1) / (b + 1) for the bin holding step t (5 steps per bin), clipped to [0.05, 6].
- The forecaster's historical profile is unchanged (all ones): recorded deviations are unannounced.

## Event selection (fixed rule, no other choice)
- Score each date d: S(d) = mean over 10 bins and 14 matched zones of |ln m|.
- The 8 dates with the highest S are the 8 "real-shock" regimes. All S values are reported.

## Experiment
- Runner `experiments/run_v12.py` = run_v11 + scenario kind `nyc_<YYYY-MM-DD>` read from `configs/nyc/multipliers.npz`.
- City nyc_brooklyn, tstep 3, tf 50, geometric queue world `--queue-p 0.3`, calibrated fleet.
- Arms: `final_qA` (ours), `nowait` (same planner, p_plan = 1.0: the strong baseline), `reactive` (k = 3).
- Seeds 3100-3109 (fresh: no stored result uses them; scan in `decisions/fresh_seed_check_nyc.txt`). 8 x 10 x 3 = 240 episodes.

## Endpoints and decision rules
- Primary: riders lost, final_qA vs nowait, ratio of totals summed over all 80 (event, seed) pairs; 95% percentile interval,
  10,000 bootstrap resamples of seeds (all events of a drawn seed kept together), rng 20261229.
  "The backlog model's rider gain carries over to recorded shocks" iff the interval lies wholly below 0.
- Secondary: profit final_qA vs nowait (non-inferior iff interval lower bound > -0.5%); final_qA vs reactive on both
  metrics; nowait vs reactive riders lost, overall and per event (does look-ahead without a backlog lose riders against the
  reactive rule on recorded shocks?). Per-event ratios are descriptive.
- Every result is reported whatever its sign.
