#!/usr/bin/env bash
# Study 12 (decisions/study12_plan.md): confirmatory Phase 2 runs on fresh seeds. fleet = planning-p grid + 8 patience
# learners, 7 rider worlds x 2 regimes x 5 training seeds (4101-4105), evaluated on 4201-4203; cc = the same learners on
# the call centre. Resumable: finished runs are skipped.
#   REPO=... RL4AMOD_DIR=... OUT=... PY=... JOBS=14 bash experiments/phase2/run_study12.sh fleet     (then: ... cc)
set -euo pipefail
: "${REPO:?set REPO}" "${RL4AMOD_DIR:?set RL4AMOD_DIR}" "${OUT:?set OUT}" "${PY:?set PY}"
JOBS=${JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu)}
export REPO RL4AMOD_DIR OUT PY
mkdir -p "$OUT"/{runs_dfl_conf,runs_dfl_cgrid,runs_cc_conf,dfl_tmp,queue_logs}
HERE="$(cd "$(dirname "$0")" && pwd)"
esc() { printf '%s' "$1" | sed 's/[#&\\]/\\&/g'; }
case "${1:-fleet}" in fleet) f=dfl_conf_cmds.txt ;; cc) f=dfl_ccconf_cmds.txt ;; *) echo "lane: fleet or cc"; exit 1 ;; esac
sed -e "s#\$REPO#$(esc "$REPO")#g" -e "s#\$RL4AMOD_DIR#$(esc "$RL4AMOD_DIR")#g" -e "s#\$OUT#$(esc "$OUT")#g" -e "s#\$PY#$(esc "$PY")#g" \
  "$HERE/$f" | tr '\n' '\0' | xargs -0 -n 1 -P "$JOBS" bash -c 'eval "$1"' _
n() { ls $1 2>/dev/null | wc -l | tr -d ' '; }
echo "done. fleet learners $(n "$OUT/runs_dfl_conf/*.json")/560, fleet grid $(n "$OUT/runs_dfl_cgrid/*_meta.csv")/14, call centre $(n "$OUT/runs_cc_conf/*.json")/560"
