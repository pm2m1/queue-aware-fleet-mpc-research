#!/bin/bash
# SAC-GNN comparison (decisions/sac_plan.md). usage: sac_driver.sh OUTDIR   (resumable: skips files that exist)
# Needs PY (fleettorch env with real torch) and RL4AMOD_DIR set; no torch stub on PYTHONPATH.
set -u
cd "$(dirname "$0")/.."
OUT=$1; mkdir -p "$OUT"
REG="stationary surge collapse drift shock_drift false_spike wrong_forecast correlated"
run() {  # name, extra args...
  base="$OUT/$1"; shift
  [ -f "${base}.csv" ] && return
  $PY -W ignore experiments/run_v11.py --city nyc_brooklyn "$@" --jobs 2 --out "${base}_tmp.csv" \
    && mv "${base}_tmp_meta.csv" "${base}_meta.csv" && mv "${base}_tmp_manifest.json" "${base}_manifest.json" && mv "${base}_tmp.csv" "${base}.csv"
  echo "$(date -u +%H:%M:%S) done $base"
}
for sc in $REG; do
  run "native_Q_${sc}" --policies configs/rl4amod/arms.json:final_qA,reactive,sac_gnn,ed_fluid --scenarios $sc --seeds 3010-3019 --tstep 4 --tf 20 --t-shock 6 --queue-p 0.3
done
for sc in $REG; do
  run "native_N_${sc}" --policies configs/rl4amod/arms.json:final_qA,reactive,sac_gnn,ed_fluid --scenarios $sc --seeds 3010-3019 --tstep 4 --tf 20 --t-shock 6
done
for sc in $REG; do
  run "ours_Q_${sc}" --policies configs/rl4amod/arms.json:sac_gnn,reactive --scenarios $sc --seeds 3000-3009 --queue-p 0.3
done
echo ALLDONE
