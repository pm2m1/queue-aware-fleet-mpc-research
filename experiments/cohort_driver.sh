#!/bin/bash
# usage: cohort_driver.sh OUTDIR CITY WORLD [REGIMES...]   (resumable: skips (city, world, regime) whose csv exists)
# Cohort-deadline ablation (decisions/cohort_plan.md): arms final_qA and coh_K2 on seeds 3000-3009, queue p = 0.3.
# WORLD: G (geometric abandonment) or D3 (deadline: --queue-deadline 3). Needs PY, RL4AMOD_DIR, PYTHONPATH (torch stub) set.
set -u
cd "$(dirname "$0")/.."
OUT=$1; CITY=$2; WORLD=$3; shift 3
REG="$*"; [ -z "$REG" ] && REG="stationary surge collapse drift shock_drift false_spike wrong_forecast correlated"
DL=0; [ "$WORLD" = "D3" ] && DL=3
mkdir -p "$OUT"
for sc in $REG; do
  base="$OUT/${CITY}_${WORLD}_${sc}"
  [ -f "${base}.csv" ] && continue
  $PY -W ignore experiments/run_v10.py --city "$CITY" --policies configs/cohort/arms.json:final_qA,coh_K2 --scenarios $sc \
      --seeds ${SEEDS:-3000-3009} --queue-p 0.3 --queue-deadline $DL --jobs 2 --out "${base}_tmp.csv" \
    && mv "${base}_tmp_meta.csv" "${base}_meta.csv" && mv "${base}_tmp_manifest.json" "${base}_manifest.json" && mv "${base}_tmp.csv" "${base}.csv"
  echo "$(date -u +%H:%M:%S) done $CITY $WORLD $sc"
done
echo "ALLDONE $CITY $WORLD"
