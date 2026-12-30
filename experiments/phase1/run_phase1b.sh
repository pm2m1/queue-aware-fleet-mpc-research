#!/usr/bin/env bash
# Finish Phase 1: Study 8 (Proposition 3 controls, wait-cost sweep, served-rider bonus; decisions/study8_plan.md) and
# Study 6 amendment 2 (SUMO crash fix, geometric riders, oracle arm; decisions/sumo_plan_amendment2.md).
# Same conventions as run_phase1.sh: resumable, every command skips work whose output already exists.
#
#   REPO=... RL4AMOD_DIR=... OUT=... PY=... JOBS=14 bash experiments/phase1/run_phase1b.sh [s8flip|s8kappa|s8bonus|study8|sumo2]
#   study8 = s8flip + s8kappa + s8bonus (macro simulator, native Python). sumo2 = 300 SUMO runs: run it inside the
#   linux/amd64 Docker image with SUMO 1.20.0, exactly as Study 6 was run (decisions/sumo_note_runtime.md).
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"
JOBS=${JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu)}
export REPO RL4AMOD_DIR OUT PY
mkdir -p "$OUT"/{runs_s8/a_flip,runs_s8/a_original,runs_s8/b_flip,runs_s8/b_original,runs_s8/c_geo,runs_s8/c_bk,runs_sumo2,queue_logs}
HERE="$(cd "$(dirname "$0")" && pwd)"
esc() { printf '%s' "$1" | sed 's/[#&\\]/\\&/g'; }
run() { echo "== $1 ($2 jobs)"
  sed -e "s#\$REPO#$(esc "$REPO")#g" -e "s#\$RL4AMOD_DIR#$(esc "$RL4AMOD_DIR")#g" -e "s#\$OUT#$(esc "$OUT")#g" -e "s#\$PY#$(esc "$PY")#g" \
    "$HERE/$1_cmds.txt" | tr '\n' '\0' | xargs -0 -n 1 -P "$2" bash -c 'eval "$1"' _; }
case "${1:-study8}" in
  s8flip|s8kappa|s8bonus|sumo2) run "$1" "$JOBS" ;;
  study8) run s8flip "$JOBS"; run s8bonus "$JOBS"; run s8kappa "$JOBS" ;;
  *) echo "unknown lane: $1"; exit 2 ;;
esac
c() { ls "$OUT"/runs_s8/$1/*_meta.csv 2>/dev/null | wc -l | tr -d ' '; }
echo "done. Counts: a_flip $(c a_flip)/23, a_original $(c a_original)/23, b_flip $(c b_flip)/40, b_original $(c b_original)/40, c_geo $(c c_geo)/40, c_bk $(c c_bk)/8, sumo2 $(ls "$OUT"/runs_sumo2/*.json 2>/dev/null | grep -v _tmp | wc -l | tr -d ' ')/300"
