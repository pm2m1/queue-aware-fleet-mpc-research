#!/usr/bin/env bash
# Study 9 (decisions/study9_plan.md): proportional-service comparator, 46 commands (23 surge evenings x 2 fare tables),
# each 3 arms x 5 seeds = 690 episodes. Resumable: finished evenings are skipped.
#   REPO=... RL4AMOD_DIR=... OUT=... PY=... JOBS=14 bash experiments/phase1/run_study9.sh
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"
JOBS=${JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu)}
export REPO RL4AMOD_DIR OUT PY
mkdir -p "$OUT"/runs_s9/{flip,original} "$OUT"/queue_logs
HERE="$(cd "$(dirname "$0")" && pwd)"
esc() { printf '%s' "$1" | sed 's/[#&\\]/\\&/g'; }
sed -e "s#\$REPO#$(esc "$REPO")#g" -e "s#\$RL4AMOD_DIR#$(esc "$RL4AMOD_DIR")#g" -e "s#\$OUT#$(esc "$OUT")#g" -e "s#\$PY#$(esc "$PY")#g" \
  "$HERE/s9_cmds.txt" | tr '\n' '\0' | xargs -0 -n 1 -P "$JOBS" bash -c 'eval "$1"' _
c() { ls "$OUT"/runs_s9/$1/*_meta.csv 2>/dev/null | wc -l | tr -d ' '; }
echo "done. Counts: flip $(c flip)/23, original $(c original)/23"
