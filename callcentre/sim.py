"""Multi-class call centre with abandonment: the second domain for the patience learners (Phase 2).

Discrete time, step DT minutes. K customer classes arrive as Poisson(lam_k(t)) with an unannounced shock (surge: one
class x3 from step T_SHOCK). Waiting callers form a fluid queue by class and age, exactly like the fleet's rider queue
(experiments/run_v11.py): each step the controller serves x_k callers of class k (oldest first), then each caller still
waiting at age a leaves with the world's hazard h_k(a) (callcentre uses the same worlds as run_v17: geom, deadline,
twostage, mixture, and "zones" read as one p per class). Agents: N_t agents on shift; one agent serves mu_k callers of
class k per step (any class; a pooled skill set). Staffing changes cost nothing but are capped at +-DN per step.

Per step reward: sum_k r_k x_k - c_agent N_t; decision loss J = sum of rewards - kappa * waiting caller-steps.

The controller (callcentre/lp.py) is the analogue of the fleet's queue LP: a horizon-H LP over staffing and service with
the backlog recursion q_{k,t+1} = (1 - p_k)(q_{k,t} + a_{k,t} - x_{k,t}) and a per-class planning abandonment p_k.
"""
import numpy as np

AMAX = 40


def hazard(world, amax, K):
    a = np.arange(amax + 1, dtype=float); t = world["type"]
    if t == "geom": h = np.full(amax + 1, float(world["p"]))
    elif t == "deadline": h = (a >= world["D"] - 1).astype(float)
    elif t == "twostage": h = np.where(a < world["a"], world["p1"], world["p2"])
    elif t == "mixture":
        w, p = np.asarray(world["w"], float), np.asarray(world["p"], float); s = w[:, None] * (1 - p[:, None]) ** a[None]
        h = (p[:, None] * s).sum(0) / s.sum(0)
    elif t == "zones":
        p = np.asarray(world["p"], float)[:K]; return np.broadcast_to(p[None, :], (amax + 1, K)).copy()
    else: raise ValueError(t)
    return np.broadcast_to(h[:, None], (amax + 1, K)).copy()


class CallCentre:
    def __init__(self, K=6, T=60, dt=1.0, seed=0, regime="stationary", t_shock=20, n0=150, dn=4, n_max=180):
        rng = np.random.default_rng(seed)
        self.K, self.T, self.dt, self.dn, self.n_max = K, T, dt, dn, n_max
        base = np.linspace(4.0, 14.0, K)                     # mean arrivals per step by class
        self.lam_prof = np.tile(base, (T + 60, 1))           # forecast profile (no shock)
        self.lam = self.lam_prof.copy()
        if regime == "surge": self.lam[t_shock:t_shock + 25, K - 1] *= 3.0
        elif regime == "collapse": self.lam[t_shock:t_shock + 25, K - 1] *= 0.25
        self.arr = rng.poisson(self.lam[:T]).astype(float)   # realised arrivals (common random numbers by seed)
        self.mu = np.linspace(0.50, 0.25, K)                  # callers per agent-step (short calls first)
        # Calibration: stationary load sum_k lam_k / mu_k = 166 agents (K = 6) against n0 = 150 on shift and a cap of 180,
        # so capacity binds a little in steady state and hard in a surge, where staffing can only ramp by dn per step.
        self.rev = np.linspace(4.0, 9.0, K)                   # value of serving a caller
        self.c_agent = 1.0                                     # cost per agent-step
        self.N = float(n0)

    def run(self, controller, world, kappa=4.0):
        K, T = self.K, self.T
        h = hazard(world, AMAX, K); h[AMAX] = 1.0
        Q = np.zeros((AMAX + 1, K))                          # Q[a, k], a = 1..AMAX waiting callers of age a
        J = 0.0; wait_steps = 0.0; lost = 0.0; served_tot = 0.0; arrivals = 0.0
        ab = np.zeros((AMAX + 1, K)); risk = np.zeros((AMAX + 1, K)); served_age = np.zeros(AMAX + 1); fails = 0
        max_err = 0.0; sens = np.zeros(K)
        for t in range(T):
            a_t = self.arr[t]; arrivals += a_t.sum()
            waiting = Q.sum(0) + a_t
            N_next, x, info = controller.plan(self, t, Q.sum(0), a_t)
            if info.get("failed"): fails += 1
            if info.get("sens") is not None: sens += info["sens"]
            N_next = float(np.clip(N_next, max(0.0, self.N - self.dn), min(self.n_max, self.N + self.dn)))
            self.N = N_next
            cap = self.N                                         # agent-steps available this step
            x = np.minimum(np.maximum(x, 0.0), waiting)
            use = (x / self.mu).sum()
            if use > cap + 1e-9: x = x * cap / use              # enforce capacity
            coh = np.concatenate([Q[1:][::-1], a_t[None]], 0)     # ages AMAX..1, then 0
            ages = np.concatenate([np.arange(AMAX, 0, -1), [0]]); left = x.copy()
            for c in range(len(coh)):
                take = np.minimum(coh[c], left); coh[c] -= take; left -= take; served_age[ages[c]] += take.sum()
            rem = coh[::-1]                                       # rem[a, k]
            d = h * rem; ab += d; risk += rem; lost += d.sum()
            newQ = np.zeros_like(Q); newQ[1:] = (1 - h[:AMAX]) * rem[:AMAX]; Q = newQ
            served_tot += x.sum()
            J += float((self.rev * x).sum() - self.c_agent * self.N - kappa * Q.sum()); wait_steps += Q.sum()
            max_err = max(max_err, abs(arrivals - served_tot - lost - Q.sum()))
        return dict(J=J, wait_steps=wait_steps, lost=lost, served=served_tot, arrivals=arrivals, final_backlog=float(Q.sum()),
                    conservation_err=max_err, ab=ab, risk=risk, served_age=served_age, solver_failures=fails, sens=sens)
