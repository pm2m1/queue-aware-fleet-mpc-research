#!/usr/bin/env bash
# Run the Phase-1 studies (5: geographic Brooklyn recorded evenings, 6: SUMO, 7: stronger baselines) and the
# exploratory patience sweep, resumably: every command skips work whose output already exists.
#
#   REPO=/path/to/queue-aware-fleet-mpc-research  RL4AMOD_DIR=/path/to/RL4AMOD (commit 76bea1b)
#   OUT=/path/for/outputs  PY=/path/to/python  JOBS=8  bash experiments/phase1/run_phase1.sh [geo|dflx|sumo|iql|cql|eval|evalcql|all]
#   CQL_THREADS=8 sets torch threads for CQL training only (default 4; RL4AMOD defaults need ~65 single-core hours).
#
# PY needs: numpy scipy pandas networkx highspy pulp torch torch_geometric eclipse-sumo traci sumolib lxml.
# Paths must not contain spaces. Copy finished outputs from an earlier machine into $OUT to resume.
# Study 7 (see decisions/strong_plan_amendment1.md): iql = train IQL + test loop; cql = train CQL + test loop (needs a GPU
# or ~65 CPU-hours); eval = evaluation pass A (all arms but CQL); evalcql = pass B (CQL arm only, after cql).
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"
JOBS=${JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu)}
export REPO RL4AMOD_DIR OUT PY
mkdir -p "$OUT"/{runs_geo,runs_sumo,runs_strong,runs_strong_cql,runs_dflx,offline/ckpt,rleval,queue_logs} "$RL4AMOD_DIR/ckpt"
HERE="$(cd "$(dirname "$0")" && pwd)"
esc() { printf '%s' "$1" | sed 's/[#&\\]/\\&/g'; }
run() { echo "== $1 ($2 jobs)"
  sed -e "s#\$REPO#$(esc "$REPO")#g" -e "s#\$RL4AMOD_DIR#$(esc "$RL4AMOD_DIR")#g" -e "s#\$OUT#$(esc "$OUT")#g" -e "s#\$PY#$(esc "$PY")#g" \
    "$HERE/$1_cmds.txt" | tr '\n' '\0' | xargs -0 -n 1 -P "$2" bash -c 'eval "$1"' _; }   # works with BSD/macOS and GNU xargs
case "${1:-all}" in
  geo) run geo "$JOBS" ;;  sumo) run sumo "$JOBS" ;;  dflx) run dflx "$JOBS" ;;
  iql) run strongA 1 ;;  cql) run strongB 1 ;;  eval) run strongEvalA "$JOBS" ;;  evalcql) run strongEvalB "$JOBS" ;;
  all) run geo "$JOBS"; run dflx "$JOBS"; run sumo "$JOBS"; run strongA 1; run strongB 1; run strongEvalA "$JOBS"; run strongEvalB "$JOBS" ;;
  *) echo "unknown study: $1"; exit 2 ;;
esac
echo "done. Counts: geo $(ls "$OUT"/runs_geo/*_meta.csv 2>/dev/null | wc -l)/40, sumo $(ls "$OUT"/runs_sumo/*.json 2>/dev/null | wc -l)/120, strong $(ls "$OUT"/runs_strong/*_meta.csv 2>/dev/null | wc -l)/16, strong-cql $(ls "$OUT"/runs_strong_cql/*_meta.csv 2>/dev/null | wc -l)/16, dflx $(ls "$OUT"/runs_dflx/*_meta.csv 2>/dev/null | wc -l)/8"
