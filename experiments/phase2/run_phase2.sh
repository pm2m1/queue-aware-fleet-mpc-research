#!/usr/bin/env bash
# Phase 2 lanes. dev = patience learners on development seeds (train 1-3, evaluate 11-13), 7 rider worlds x 2 regimes,
# plus the planning-p grid each world is judged against. Resumable: finished runs are skipped.
# ccdev = the same learners on the call centre (callcentre/).
#   REPO=... RL4AMOD_DIR=... OUT=... PY=... JOBS=14 bash experiments/phase2/run_phase2.sh dev      (then: ... ccdev)
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"
JOBS=${JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu)}
export REPO RL4AMOD_DIR OUT PY
mkdir -p "$OUT"/{runs_dfl_dev,runs_dfl_grid,runs_cc_dev,dfl_tmp,queue_logs}
HERE="$(cd "$(dirname "$0")" && pwd)"
esc() { printf '%s' "$1" | sed 's/[#&\\]/\\&/g'; }
lane="${1:-dev}"
sed -e "s#\$REPO#$(esc "$REPO")#g" -e "s#\$RL4AMOD_DIR#$(esc "$RL4AMOD_DIR")#g" -e "s#\$OUT#$(esc "$OUT")#g" -e "s#\$PY#$(esc "$PY")#g" \
  "$HERE/dfl_${lane}_cmds.txt" | tr '\n' '\0' | xargs -0 -n 1 -P "$JOBS" bash -c 'eval "$1"' _
n() { ls $1 2>/dev/null | wc -l | tr -d ' '; }
echo "done. fleet learners $(n "$OUT/runs_dfl_dev/*.json")/336, fleet grid $(n "$OUT/runs_dfl_grid/*_meta.csv")/14, call centre $(n "$OUT/runs_cc_dev/*.json")/336"
