"""run_v12 (Dec 2026) = run_v11 + recorded NYC demand shocks (decisions/nyc_plan.md).
Scenario kind `nyc_<YYYY-MM-DD>` takes the realised-demand multiplier m[t, z] (50 steps x 14 zones) from
configs/nyc/multipliers.npz, built from TLC HVFHV Brooklyn pickups 19:00-21:30 on that date divided by the same-weekday
median (rank-matched zones, see configs/nyc/zone_mapping.csv). The forecaster's profile is left unshifted. Every other
kind, and everything else, is run_v11 unchanged.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import experiments.run_v11 as base

NPZ = os.path.abspath(os.path.join(HERE, "..", "configs", "nyc", "multipliers.npz"))
_orig_mult, _orig_aff = base.multiplier, base.affected


def multiplier(kind, n, T, Z, mag=1.0, t_s=15):
    if not kind.startswith("nyc_"): return _orig_mult(kind, n, T, Z, mag, t_s)
    m = np.load(NPZ)[kind]
    assert m.shape == (50, n), (m.shape, n)
    if T > 50: m = np.vstack([m, np.repeat(m[-1:], T - 50, 0)])   # steps past the episode end (planning pad): hold last bin
    return m[:T].copy(), np.ones((T, n))


def affected(kind, Z):
    return Z["corr"] if kind.startswith("nyc_") else _orig_aff(kind, Z)


base.multiplier, base.affected = multiplier, affected

if __name__ == "__main__":
    base.main()
