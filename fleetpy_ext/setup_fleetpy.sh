#!/usr/bin/env bash
# Set up FleetPy for the NYC study (decisions/study11_plan.md). Downloads 409 MB once.
#   FLEETPY=~/FleetPy bash fleetpy_ext/setup_fleetpy.sh
# Needs Python 3.11 with FleetPy's requirements (FleetPy's environment.yml), plus scipy >= 1.9 for HiGHS.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
FLEETPY=${FLEETPY:-$HOME/FleetPy}
[ -d "$FLEETPY/.git" ] || git clone https://github.com/TUM-VT/FleetPy.git "$FLEETPY"
git -C "$FLEETPY" checkout -q 8e9ab333c45000e39834814b4e1246d855cb1702
DATA=${FLEETPY_DATA:-$HOME/fleetpy_data}
if [ ! -d "$DATA/FleetPy_Manhattan" ]; then
  mkdir -p "$DATA" && cd "$DATA"
  # Zenodo record 15187906 (CC-BY-4.0): FleetPy Manhattan network, zones and 2018 TLC demand
  curl -L -o manhattan.zip "https://zenodo.org/records/15187906/files/FleetPy_Manhattan.zip?download=1"
  unzip -q manhattan.zip && rm manhattan.zip
fi
M="$DATA/FleetPy_Manhattan"; [ -d "$M" ] || M=$(dirname "$(find "$DATA" -maxdepth 3 -name README_Manhattan.md | head -1)")
ln -sfn "$M/demand/Manhattan_2018" "$FLEETPY/data/demand/Manhattan_2018"
ln -sfn "$M/networks/Manhattan_2019_corrected" "$FLEETPY/data/networks/Manhattan_2019_corrected"
ln -sfn "$M/zones/Manhattan_Taxi_Zones" "$FLEETPY/data/zones/Manhattan_Taxi_Zones"
ln -sfn "$REPO/fleetpy_ext/dev" "$FLEETPY/dev"
ln -sfn "$REPO/fleetpy_ext/studies/queue_nyc" "$FLEETPY/studies/queue_nyc"
echo "FleetPy ready at $FLEETPY (commit 8e9ab33), data at $M"
