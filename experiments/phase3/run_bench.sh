#!/usr/bin/env bash
# AMoD-Shock baseline leaderboard on the benchmark's test seeds (benchmark/README.md, Protocol).
# Seven baselines x three macro tracks x rider world geom0.3 x test seeds 5000-5004. Resumable: finished regimes or
# evenings are skipped. SUMO track: printed commands only (run them in the Docker image, decisions/sumo_note_runtime.md).
#   REPO=... RL4AMOD_DIR=... OUT=... PY=... JOBS=14 bash experiments/phase3/run_bench.sh
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"; JOBS=${JOBS:-8}
cd "$REPO"; export RL4AMOD_DIR PYTHONPATH="$REPO"
POL=benchmark/baselines.json:ed,reactive,reactive_prop,nowait,ours,ours_k0,oracle
for tr in brooklyn-synthetic shenzhen-synthetic geo-brooklyn-recorded; do
  echo "== $tr"
  $PY -m benchmark.run --track $tr --world geom0.3 --policies $POL --seeds 5000-5004 --out "$OUT/bench/$tr" --jobs "$JOBS" \
    > "$OUT/bench_$tr.log" 2>&1
  $PY -m benchmark.leaderboard --ref nowait "$OUT/bench/$tr/leaderboard.md" "$OUT/bench/$tr/episodes.csv"
done
$PY -m benchmark.run --track lust-sumo --policies x:ed,reactive,nowait,final_qA --seeds 5000-5004 --out "$OUT/bench/lust-sumo" \
  > "$OUT/bench/lust_sumo_cmds.txt"
echo "done. $(ls "$OUT"/bench/*/leaderboard.md 2>/dev/null | wc -l)/3 leaderboards; SUMO commands in $OUT/bench/lust_sumo_cmds.txt"
