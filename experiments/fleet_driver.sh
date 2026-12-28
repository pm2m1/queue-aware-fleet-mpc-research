#!/bin/bash
# Fleet-size sweep (decisions/fleet_plan.md). usage: fleet_driver.sh OUTDIR   (resumable)
# Needs PY (fleet311 env), RL4AMOD_DIR and PYTHONPATH (torch stub) set.
set -u
cd "$(dirname "$0")/.."
OUT=$1; mkdir -p "$OUT"
for fs in 1.5 2.0; do
  for sc in stationary surge collapse drift shock_drift false_spike wrong_forecast correlated; do
    base="$OUT/brooklyn_D3_f${fs}_${sc}"
    [ -f "${base}.csv" ] && continue
    $PY -W ignore experiments/run_v10.py --city nyc_brooklyn --policies configs/cohort/arms.json:final_qA,coh_K2 --scenarios $sc \
        --seeds 3000-3004 --queue-p 0.3 --queue-deadline 3 --fleet-scale $fs --jobs 2 --out "${base}_tmp.csv" \
      && mv "${base}_tmp_meta.csv" "${base}_meta.csv" && mv "${base}_tmp_manifest.json" "${base}_manifest.json" && mv "${base}_tmp.csv" "${base}.csv"
    echo "$(date -u +%H:%M:%S) done f=$fs $sc"
  done
done
echo ALLDONE
