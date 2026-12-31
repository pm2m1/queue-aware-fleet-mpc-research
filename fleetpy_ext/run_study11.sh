#!/usr/bin/env bash
# Study 11 (decisions/study11_plan.md): FleetPy Manhattan, 88 runs. Resumable: finished runs are skipped.
#   FLEETPY=~/FleetPy PY=python JOBS=2 bash fleetpy_ext/run_study11.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; : "${FLEETPY:?set FLEETPY}"; PY=${PY:-python}; JOBS=${JOBS:-2}
cd "$REPO"
$PY fleetpy_ext/make_study11.py "$FLEETPY"
QUEUE_REPO="$REPO" $PY fleetpy_ext/run_fleetpy.py "$FLEETPY" fleetpy_ext/studies/queue_nyc/scenarios/const_cfg_s11.yaml \
  fleetpy_ext/studies/queue_nyc/scenarios/runs_s11.csv "$JOBS"
echo "done: $(ls fleetpy_ext/studies/queue_nyc/results/s11_*/standard_eval.csv 2>/dev/null | wc -l)/88"
