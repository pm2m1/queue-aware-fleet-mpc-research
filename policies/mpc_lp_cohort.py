"""Cohort-deadline queue MPC LP (ablation arm, Dec 2026). New file; mpc_lp_queue_v3.py is not edited.

Same vehicle model, horizon, scenario tree (shared first step), objective and solver as mpc_lp_queue_v3.solve_mpc_queue.
Only the WAITING MODEL differs. Instead of one fluid backlog per OD with geometric retention (1-p) per step, waiting riders
are tracked by AGE a = 0..K (a = steps already waited; age 0 = arrived this step), in the spirit of the arrival-cohort
model of Zhang, Huang, Liu & Geroliminis (arXiv:2611.22330): a rider can be served at ages 0..K and abandons for sure if
still unserved at age K (deadline). Riders do not abandon before the deadline.

Per scenario s, step tau, OD (i,j), age a:
  y[s,tau,a]  served from cohort a                       x[s,tau] = sum_a y[s,tau,a]   (x enters the vehicle model as in v3)
  c[s,tau,a]  riders of age a waiting at tau, a >= 1, tau >= 1  (age-0 riders at tau are the forecast D[s,tau])
  y[s,tau,0] <= D[s,tau];   y[s,tau,a] <= c[s,tau,a]  (a >= 1)
  c[s,tau+1,1] = D[s,tau] - y[s,tau,0];   c[s,tau+1,a] = c[s,tau,a-1] - y[s,tau,a-1]  (2 <= a <= K)
  leftovers of age K at tau abandon (no c[.,.,K+1]).
At tau = 0 the cohorts are the observed ones, B0[a] (B0[0] new requests, B0[a] riders that have waited a steps; any older
riders are lumped into age K by the caller). Objective: v3 profit - wait_cost * sum_{s,tau>=1,a>=1} w_s c[s,tau,a]
(per rider-step of waiting, the same charge as v3's sum of backlog q at tau >= 1).
The LP need not be told to serve oldest first: with equal prices across cohorts of one OD, serving an older rider instead
of a younger one never lowers the objective (the younger one keeps more future chances), so an optimum exists that is FIFO.
With K = 0 nobody waits and the LP equals mpc_lp_queue_v3 with p = 1, i.e. the no-queue LP (tests/test_lp_cohort.py)."""
import time
import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog


def solve_mpc_cohort(arr, t, acc, dacc, D_scen, H, K, B0, wait_cost=0.0, time_limit=60.0, method="highs-ipm", return_x=False):
    n = arr.n; S = D_scen.shape[0]; H = int(H); K = int(K); w = np.full(S, 1.0 / S)
    B0 = np.asarray(B0, float); assert B0.shape == (K + 1, n, n), B0.shape
    odi = np.repeat(np.arange(n), n); odj = np.tile(np.arange(n), n); nod = n * n
    rbi = np.array([e[0] for e in arr.reb]); rbj = np.array([e[1] for e in arr.reb]); nrb = len(rbi)
    rt = arr.rt[t][rbi, rbj]
    nb = 1 + S * (H - 1); blk = lambda s, tau: 0 if tau == 0 else 1 + s * (H - 1) + (tau - 1)
    W = nod + nrb; acc0 = nb * W; aidx = lambda s, tau: acc0 + (s * (H + 1) + tau) * n
    y0 = acc0 + S * (H + 1) * n; yidx = lambda b, a: y0 + (b * (K + 1) + a) * nod
    c0 = y0 + nb * (K + 1) * nod; cidx = lambda s, tau, a: c0 + ((s * (H - 1) + (tau - 1)) * K + (a - 1)) * nod
    V = c0 + S * (H - 1) * K * nod
    c = np.zeros(V); lb = np.zeros(V); ub = np.full(V, np.inf)
    for s in range(S):
        for tau in range(H):
            b = blk(s, tau) * W; tt = t + tau; dt = arr.dt[tt][odi, odj]
            ub[b:b + nod] = np.where(dt > 0, np.inf, 0.0)
            if tau == 0: ub[b:b + nod] = np.where(dt > 0, D_scen[s, 0][odi, odj], 0.0)
            if tau == 0 and s > 0: continue
            wt = 1.0 if tau == 0 else w[s]
            c[b:b + nod] -= wt * (arr.price[tt][odi, odj] - arr.beta * dt)
            c[b + nod:b + W] += wt * arr.beta * rt
            bb = blk(s, tau)
            if tau == 0:
                for a in range(K + 1): ub[yidx(bb, a):yidx(bb, a) + nod] = B0[a][odi, odj]
            else:
                ub[yidx(bb, 0):yidx(bb, 0) + nod] = D_scen[s, tau][odi, odj]
        a_ = aidx(s, 0); lb[a_:a_ + n] = acc; ub[a_:a_ + n] = acc
        for tau in range(1, H):
            for a in range(1, K + 1): c[cidx(s, tau, a):cidx(s, tau, a) + nod] += w[s] * wait_cost
    # ---- vehicle model: identical to mpc_lp_queue_v3 ----
    R, Cc, Vv = [], [], []; RU, CU, VU = [], [], []
    row = lambda s, tau: (s * H + tau) * n; ar = np.arange(n)
    for s in range(S):
        for tau in range(H):
            r0 = row(s, tau); b = blk(s, tau) * W
            R += [r0 + ar, r0 + ar]; Cc += [aidx(s, tau + 1) + ar, aidx(s, tau) + ar]; Vv += [np.ones(n), -np.ones(n)]
            R += [r0 + odi, r0 + rbi]; Cc += [b + np.arange(nod), b + nod + np.arange(nrb)]; Vv += [np.ones(nod), np.ones(nrb)]
            RU += [r0 + odi, r0 + rbi, r0 + ar]; CU += [b + np.arange(nod), b + nod + np.arange(nrb), aidx(s, tau) + ar]
            VU += [np.ones(nod), np.ones(nrb), -np.ones(n)]
        for tp in range(H):
            b = blk(s, tp) * W; dt = arr.dt[t + tp][odi, odj]; ta = tp + dt; m = (dt > 0) & (ta < H)
            R.append(row(s, 0) + ta[m] * n + odj[m]); Cc.append(b + np.where(m)[0]); Vv.append(-np.ones(m.sum()))
            ty = tp + rt; my = ty < H
            R.append(row(s, 0) + ty[my] * n + rbj[my]); Cc.append(b + nod + np.where(my)[0]); Vv.append(-np.ones(my.sum()))
    beq = [np.concatenate([dacc[tau] for s in range(S) for tau in range(H)])]
    k = S * H * n; nub = S * H * n
    # ---- cohort model ----
    er, ec, ev = [], [], []; I = np.arange(nod)
    for b_ in range(nb):                                   # link: x - sum_a y_a = 0 (one block = one decision step)
        rows = k + I; k += nod
        er.append(rows); ec.append(b_ * W + I); ev.append(np.ones(nod))
        for a in range(K + 1): er.append(rows); ec.append(yidx(b_, a) + I); ev.append(-np.ones(nod))
        beq.append(np.zeros(nod))
    if K >= 1:
        for s in range(S):
            for tau in range(H - 1):                       # c[tau+1, a] = avail(tau, a-1) - y[tau, a-1]
                bb = blk(s, tau)
                for a in range(1, K + 1):
                    rows = k + I; k += nod
                    er.append(rows); ec.append(cidx(s, tau + 1, a) + I); ev.append(np.ones(nod))
                    er.append(rows); ec.append(yidx(bb, a - 1) + I); ev.append(np.ones(nod))
                    if tau == 0:
                        beq.append(B0[a - 1][odi, odj])
                    elif a == 1:
                        beq.append(D_scen[s, tau][odi, odj])
                    else:
                        er.append(rows); ec.append(cidx(s, tau, a - 1) + I); ev.append(-np.ones(nod)); beq.append(np.zeros(nod))
    neq = k
    ur, uc, uv, ubb = [], [], [], []; kk = nub              # y[s,tau,a] - c[s,tau,a] <= 0 for tau >= 1, a >= 1
    for s in range(S):
        for tau in range(1, H):
            for a in range(1, K + 1):
                rows = kk + I; kk += nod
                ur += [rows, rows]; uc += [yidx(blk(s, tau), a) + I, cidx(s, tau, a) + I]; uv += [np.ones(nod), -np.ones(nod)]
                ubb.append(np.zeros(nod))
    Aeq = sp.csr_matrix((np.concatenate(Vv + ev), (np.concatenate(R + er), np.concatenate(Cc + ec))), shape=(neq, V))
    beq = np.concatenate(beq)
    Aub = sp.csr_matrix((np.concatenate(VU + uv), (np.concatenate(RU + ur), np.concatenate(CU + uc))), shape=(kk, V))
    bub = np.concatenate([np.zeros(nub)] + ubb)
    t0 = time.perf_counter()
    res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=np.column_stack([lb, ub]), method=method, options={"time_limit": time_limit})
    info = {"status": res.status, "solve_s": time.perf_counter() - t0, "nvars": V, "obj": -res.fun if res.status == 0 else np.nan}
    if res.status != 0: return None, None, info
    pax = np.zeros((n, n)); reb = np.zeros((n, n)); pax[odi, odj] = res.x[0:nod]; reb[rbi, rbj] = res.x[nod:W]
    if return_x:
        info["x"] = res.x; info["layout"] = dict(W=W, nb=nb, nod=nod, y0=y0, c0=c0, K=K, S=S, H=H)
        info["y0_by_age"] = np.stack([res.x[yidx(0, a):yidx(0, a) + nod].reshape(n, n) for a in range(K + 1)])
    return pax, reb, info
