"""Cohort-deadline LP (policies/mpc_lp_cohort.py), checked on real Brooklyn states over several steps:
 (a) K = 0 (nobody waits) equals the queue LP v3 with p = 1, i.e. the no-queue LP: same objective.
 (b) K >= H-1 with every current rider in age 0 (so nobody can reach the deadline inside the horizon) equals the queue LP
     v3 with p = 0 (backlog kept forever): same objective, wait cost included. (a) and (b) pin both ends of the model.
 (c) With wait cost 0 the optimum is non-decreasing in K (more patience only adds options).
 (d) The K = 2 solution is self-consistent: cohorts rebuilt forward from the served amounts equal the LP's cohort
     variables, service never exceeds what is waiting, x = sum of served by age, and riders are conserved per scenario."""
import os, sys, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, ROOT)
from simulator_patches.bridge import build_env, Arrays, multiplier, draw_demand, install_demand, RL4AMOD
from policies.mpc_lp_queue_v3 import solve_mpc_queue as v3
from policies.mpc_lp_cohort import solve_mpc_cohort as coh
os.chdir(RL4AMOD)
env = build_env(tf=50); arr = Arrays(env)
m, _ = multiplier("surge", arr.n, arr.Tm, {"surge": [11, 6], "collapse": [5], "corr": [5]})
D = draw_demand(arr, m, 3); env.reset_old(); install_demand(env, arr, D)
rng = np.random.default_rng(0); H = 8; S = 3; n = arr.n; nod = n * n
worst = dict(a=0.0, b=0.0, c=0.0, d=0.0); steps = 0
for step in range(5):
    t = env.time; acc = np.array([env.acc[i][t] for i in range(n)], float)
    dacc = np.array([[env.dacc[i][t + k] for i in range(n)] for k in range(H + 1)])
    Ds = np.stack([np.concatenate([D[t][None] * 1.5, rng.poisson(arr.lam[t + 1:t + H] * rng.uniform(.8, 1.6))], 0) for _ in range(S)])
    Dnow = Ds[0, 0]
    # (a)
    _, _, r1 = v3(arr, t, acc, dacc, Ds, H, 1.0, 4.0); _, _, c0 = coh(arr, t, acc, dacc, Ds, H, 0, Dnow[None], 4.0)
    worst["a"] = max(worst["a"], abs(r1["obj"] - c0["obj"]) / abs(r1["obj"]))
    # (b)
    Kb = H - 1; B = np.zeros((Kb + 1, n, n)); B[0] = Dnow
    _, _, r0 = v3(arr, t, acc, dacc, Ds, H, 0.0, 4.0); _, _, cb = coh(arr, t, acc, dacc, Ds, H, Kb, B, 4.0)
    worst["b"] = max(worst["b"], abs(r0["obj"] - cb["obj"]) / abs(r0["obj"]))
    # (c) split today's requests into ages so that older riders exist
    objs = []
    for K in range(4):
        B = np.zeros((K + 1, n, n)); fr = np.array([0.6, 0.25, 0.1, 0.05][:K + 1]); fr = fr / fr.sum()
        for a in range(K + 1): B[a] = Dnow * fr[a]
        objs.append(coh(arr, t, acc, dacc, Ds, H, K, B, 0.0)[2]["obj"])
    worst["c"] = max(worst["c"], max(0.0, max(objs[k] - objs[k + 1] for k in range(3)) / abs(objs[0])))
    # (d)
    K = 2; B = np.zeros((K + 1, n, n)); B[0] = Dnow * 0.6; B[1] = Dnow * 0.3; B[2] = Dnow * 0.1
    pax, reb, info = coh(arr, t, acc, dacc, Ds, H, K, B, 4.0, return_x=True)
    x = info["x"]; L = info["layout"]; W = L["W"]; y0 = L["y0"]; c0i = L["c0"]
    blk = lambda s, tau: 0 if tau == 0 else 1 + s * (H - 1) + (tau - 1)
    Y = lambda s, tau, a: x[y0 + (blk(s, tau) * (K + 1) + a) * nod: y0 + (blk(s, tau) * (K + 1) + a + 1) * nod]
    C = lambda s, tau, a: x[c0i + ((s * (H - 1) + (tau - 1)) * K + (a - 1)) * nod: c0i + ((s * (H - 1) + (tau - 1)) * K + a) * nod]
    err = 0.0
    for s in range(S):
        avail = [B[a].ravel().copy() for a in range(K + 1)]; arrivals = B.sum(); served = 0.0; aband = 0.0
        for tau in range(H):
            if tau > 0:
                for a in range(1, K + 1): err = max(err, np.abs(C(s, tau, a) - avail[a]).max())
                avail[0] = Ds[s, tau].ravel().copy(); arrivals += avail[0].sum()
            ys = [Y(s, tau, a) for a in range(K + 1)]
            xs = x[blk(s, tau) * W: blk(s, tau) * W + nod]
            err = max(err, np.abs(xs - sum(ys)).max(), max(float((ys[a] - avail[a]).max()) for a in range(K + 1)), float(-min(y.min() for y in ys)))
            served += sum(y.sum() for y in ys); aband += (avail[K] - ys[K]).sum()
            avail = [None] + [avail[a] - ys[a] for a in range(K)]
        left = sum(v.sum() for v in avail[1:])
        err = max(err, abs(arrivals - served - aband - left) / arrivals)
    worst["d"] = max(worst["d"], err); steps += 1
    print(f"t={t}: obj no-queue {r1['obj']:.2f} vs K=0 {c0['obj']:.2f} | p=0 {r0['obj']:.2f} vs K={Kb} {cb['obj']:.2f} | "
          f"K=0..3 (wc=0) {[round(v, 2) for v in objs]} | K=2 consistency err {err:.2e} | vars {info['nvars']}")
    env.pax_step(paxAction=[float(pax[i_, j_]) for (i_, j_) in env.edges], CPLEXPATH="None")
    env.reb_step([float(reb[i_, j_]) if i_ != j_ else 0.0 for (i_, j_) in env.edges])
print(worst, "steps", steps)
assert worst["a"] < 1e-7 and worst["b"] < 1e-7, worst
assert worst["c"] < 1e-7, worst
assert worst["d"] < 1e-6, worst
print("COHORT LP: PASS (K=0 == no-queue LP; K>=H-1 == geometric p=0; monotone in K; K=2 solution consistent and conserving)")
