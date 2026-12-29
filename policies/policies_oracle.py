"""Hindsight (perfect-information) reference for Study 7: the queue-aware LP fed the true future demand.
Same LP, horizon, abandonment and wait cost as final_qA; the forecast is replaced by the realised arrivals of the next
H steps, and the first planning step carries the current waiting riders (Dnow) as in every other arm.
It is a privileged ceiling, not a deployable controller."""
import numpy as np
from policies.policies_v4 import Q2


class OracleQ(Q2):
    def forecast(self, o, H, S):
        F = o._future[:H].copy()
        if len(F) < H: F = np.concatenate([F, np.zeros((H - len(F),) + F.shape[1:])], 0)
        F[0] = o.Dnow
        return F[None]


def make_oracle(spec, seed):
    from policies.policies_rl4amod import make_rl4amod
    if spec.get("oracle_q"):           # kind "queue_mpc" makes the runner pass H steps of future demand
        s = dict(spec); s.pop("kind"); s.pop("oracle_q"); s["est"] = "oracle"; s["S"] = 1
        return OracleQ(seed=seed, **s)
    return make_rl4amod(spec, seed)
