#!/usr/bin/env bash
# Study 10 (decisions/study10_plan.md): certified error-budget trigger vs alarm, timer and always-call. 8 commands (one
# per regime), each 4 arms x 20 seeds = 640 episodes. Each command runs its 80 episodes on two cores, so up to 16 processes are
# used. Resumable.   REPO=... RL4AMOD_DIR=... OUT=... PY=... bash experiments/phase3/run_study10.sh
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"
export REPO RL4AMOD_DIR OUT PY
mkdir -p "$OUT"/runs_s10 "$OUT"/queue_logs
HERE="$(cd "$(dirname "$0")" && pwd)"
esc() { printf '%s' "$1" | sed 's/[#&\\]/\\&/g'; }
sed -e "s#\$REPO#$(esc "$REPO")#g" -e "s#\$RL4AMOD_DIR#$(esc "$RL4AMOD_DIR")#g" -e "s#\$OUT#$(esc "$OUT")#g" -e "s#\$PY#$(esc "$PY")#g" \
  "$HERE/s10_cmds.txt" | tr '\n' '\0' | xargs -0 -n 1 -P 8 bash -c 'eval "$1"' _
echo "done. regimes $(ls $OUT/runs_s10/*_meta.csv 2>/dev/null | wc -l | tr -d ' ')/8"
