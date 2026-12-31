"""Call-centre testbed with abandonment and an LP staffing controller (Phase 2, second domain for the patience learners)."""
from .sim import CallCentre, hazard
from .lp import LPController


def deploy(theta, world, regime, seed, K=6, T=60, kappa=4.0):
    """One episode with planning abandonment theta["p"] (per class) and forecast trust theta["prior"]; same result keys as
    the fleet's experiments.dfl_learn.deploy, so the learners run unchanged."""
    cc = CallCentre(K=K, T=T, seed=seed, regime=regime)
    return cc.run(LPController(theta["p"], theta["prior"], kappa=kappa), world, kappa=kappa)
