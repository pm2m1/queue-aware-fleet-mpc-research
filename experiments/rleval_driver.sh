#!/bin/bash
# Study 3 evaluation (decisions/completion_plan.md). usage: rleval_driver.sh OUTDIR  (resumable: skips files that exist)
# Needs PYT (fleettorch env), RL4AMOD_DIR; no torch stub on PYTHONPATH.
set -u
cd "$(dirname "$0")/.."
OUT=$1; mkdir -p "$OUT"; CK=$OUT/../rltrain/ckpt
REG="stationary surge collapse drift shock_drift false_spike wrong_forecast correlated"
run() {
  base="$OUT/$1"; shift
  [ -f "${base}.csv" ] && return
  $PYT -W ignore experiments/run_v11.py "$@" --jobs 1 --out "${base}_tmp.csv" \
    && mv "${base}_tmp_meta.csv" "${base}_meta.csv" && mv "${base}_tmp_manifest.json" "${base}_manifest.json" && mv "${base}_tmp.csv" "${base}.csv"
  echo "$(date -u +%H:%M:%S) done $base"
}
tl() {  # algo city name
  [ -f "$OUT/testloop_$3.json" ] || $PYT -W ignore experiments/rl4amod_testloop.py --algo $1 --city $2 --ckpt $CK/$3_best.pth --out "$OUT/testloop_$3.json" > /dev/null 2>&1
}
[ -f $CK/A2C_nyc_brooklyn_best.pth.done ] && tl a2c nyc_brooklyn A2C_nyc_brooklyn
[ -f $CK/SAC_shenzhen_downtown_west_best.pth.done ] && tl sac shenzhen_downtown_west SAC_shenzhen_downtown_west
[ -f $CK/A2C_shenzhen_downtown_west_best.pth.done ] && tl a2c shenzhen_downtown_west A2C_shenzhen_downtown_west
if [ -f $CK/A2C_nyc_brooklyn_best.pth.done ]; then
  for w in Q N; do for sc in $REG; do
    qa=""; [ $w = Q ] && qa="--queue-p 0.3"
    run "bk_${w}_${sc}" --city nyc_brooklyn --policies configs/rl4amod/trained.json:a2c_bk --scenarios $sc --seeds 3010-3019 --tstep 4 --tf 20 --t-shock 6 $qa
  done; done
fi
if [ -f $CK/SAC_shenzhen_downtown_west_best.pth.done ] && [ -f $CK/A2C_shenzhen_downtown_west_best.pth.done ]; then
  for w in Q N; do for sc in $REG; do
    qa=""; [ $w = Q ] && qa="--queue-p 0.3"
    run "sz_${w}_${sc}" --city shenzhen_downtown_west --policies configs/rl4amod/trained.json:final_qA,reactive,ed_fluid,sac_sz,a2c_sz --scenarios $sc --seeds 3020-3024 --tstep 3 --tf 20 --t-shock 6 $qa
  done; done
fi
echo ALLDONE
