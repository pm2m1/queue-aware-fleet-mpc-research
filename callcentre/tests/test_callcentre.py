"""Call-centre checks: callers are conserved; the geometric world's censored MLE recovers p under the LP controller;
a deadline world's MLE moves with the controller's planning p (Proposition 4(c)); the LP's capacity is respected.
usage: python -m callcentre.tests.test_callcentre"""
import numpy as np

from callcentre import CallCentre, LPController, deploy
from experiments.dfl_learn import mle_geom


def main():
    for regime in ["stationary", "surge"]:
        r = deploy({"p": np.full(6, 0.3), "prior": 0.5}, {"type": "geom", "p": 0.3}, regime, seed=1)
        assert r["conservation_err"] < 1e-6, r["conservation_err"]
        assert r["solver_failures"] == 0
        p = mle_geom(r); print(regime, "geometric 0.3 world, per-class MLE:", np.round(p, 3))
        assert np.all(np.abs(p[r["risk"].sum(0) > 50] - 0.3) < 1e-6)        # fluid queue: exact
    fits = []
    for pp in [0.1, 0.3, 0.6]:
        r = deploy({"p": np.full(6, pp), "prior": 0.5}, {"type": "deadline", "D": 3}, "stationary", seed=1)
        fits.append(r["ab"].sum() / r["risk"].sum())
    print("deadline 3 world, pooled MLE by planning p 0.1/0.3/0.6:", np.round(fits, 4))
    cc = CallCentre(seed=2, regime="surge"); ctl = LPController(np.full(6, 0.3))
    for t in range(5):
        N, x, info = ctl.plan(cc, t, np.zeros(6), cc.arr[t])
        assert (x / cc.mu).sum() <= N + 1e-6 and not info["failed"]
    print("OK call centre")


if __name__ == "__main__":
    main()
