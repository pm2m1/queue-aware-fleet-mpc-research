"""Horizon-H LP staffing controller for the call centre (the analogue of the fleet's queue LP).

Variables per plan step tau = 0..H-1: agents N_tau, service x_{k,tau}, backlog q_{k,tau+1}.
  max  sum_tau [ sum_k r_k x_{k,tau} - c N_tau - kappa sum_k q_{k,tau+1} ]
  s.t. sum_k x_{k,tau} / mu_k <= N_tau                     (capacity)
       x_{k,tau} <= q_{k,tau} + ahat_{k,tau}                (serve only who is waiting)
       q_{k,tau+1} = (1 - p_k)(q_{k,tau} + ahat_{k,tau} - x_{k,tau})   (backlog; q_{k,0} observed)
       |N_tau - N_{tau-1}| <= dn,  0 <= N_tau <= n_max     (N_{-1} = agents now)
Forecast: ahat = prior * profile + (1 - prior) * (mean of the last 3 observed arrivals), so `prior` is the trust in the
pre-shock profile. Returns N_0 and x_0 (receding horizon) and the per-class retention sensitivity
sum_tau |dual of the backlog row| x (q + ahat - x), by the envelope theorem the size of dV / d keep_k.
"""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix


class LPController:
    def __init__(self, p, prior=0.5, H=12, kappa=4.0):
        self.p, self.prior, self.H, self.kappa = np.asarray(p, float), float(prior), H, kappa
        self.hist = []

    def plan(self, cc, t, q0, a_t):
        K, H = cc.K, self.H
        self.hist.append(a_t.copy()); recent = np.mean(self.hist[-3:], 0)
        ahat = self.prior * cc.lam_prof[t:t + H] + (1 - self.prior) * recent[None]
        ahat[0] = a_t                                           # this step's arrivals are seen
        keep = 1 - np.broadcast_to(self.p, (K,))
        nN, nx = H, H * K; nv = nN + 2 * nx
        iN = lambda tau: tau; ix = lambda tau, k: nN + tau * K + k; iq = lambda tau, k: nN + nx + tau * K + k
        c = np.zeros(nv)
        for tau in range(H):
            c[iN(tau)] = cc.c_agent
            for k in range(K): c[ix(tau, k)] = -cc.rev[k]; c[iq(tau, k)] = self.kappa
        A = lil_matrix((H + H * K + 2 * H, nv)); b = []; r = 0
        for tau in range(H):                                     # capacity
            for k in range(K): A[r, ix(tau, k)] = 1.0 / cc.mu[k]
            A[r, iN(tau)] = -1.0; b.append(0.0); r += 1
        for tau in range(H):                                     # x <= q + ahat
            for k in range(K):
                A[r, ix(tau, k)] = 1.0
                if tau > 0: A[r, iq(tau - 1, k)] = -1.0
                b.append(ahat[tau, k] + (q0[k] if tau == 0 else 0.0)); r += 1
        for tau in range(H):                                     # ramp limits
            A[r, iN(tau)] = 1.0
            if tau > 0: A[r, iN(tau - 1)] = -1.0
            b.append(cc.dn + (cc.N if tau == 0 else 0.0)); r += 1
            A[r, iN(tau)] = -1.0
            if tau > 0: A[r, iN(tau - 1)] = 1.0
            b.append(cc.dn - (cc.N if tau == 0 else 0.0)); r += 1
        Aeq = lil_matrix((H * K, nv)); beq = []; e = 0
        for tau in range(H):                                     # q_{tau+1} - keep*(q_tau - x_tau) = keep*ahat
            for k in range(K):
                Aeq[e, iq(tau, k)] = 1.0; Aeq[e, ix(tau, k)] = keep[k]
                if tau > 0: Aeq[e, iq(tau - 1, k)] = -keep[k]
                beq.append(keep[k] * (ahat[tau, k] + (q0[k] if tau == 0 else 0.0))); e += 1
        bounds = [(0, cc.n_max)] * nN + [(0, None)] * (2 * nx)
        res = linprog(c, A_ub=A.tocsr(), b_ub=np.array(b), A_eq=Aeq.tocsr(), b_eq=np.array(beq), bounds=bounds, method="highs")
        if res.status != 0:
            x0 = np.minimum(q0 + a_t, cc.N * cc.mu / cc.K)
            return cc.N, x0, {"failed": True, "sens": None}
        z = res.x; dual = np.asarray(res.eqlin.marginals).reshape(H, K)
        xs = z[nN:nN + nx].reshape(H, K); qs = z[nN + nx:].reshape(H, K)
        qprev = np.vstack([q0[None], qs[:-1]])
        carry = np.maximum(qprev + ahat - xs, 0.0)
        return float(z[iN(0)]), xs[0], {"failed": False, "sens": (np.abs(dual) * carry).sum(0)}
