"""Phase 2 patience learners (decisions/dfl_problem.md). One call = one learner on one world, regime and training seed:
it deploys the queue planner with parameters theta, reads the episode's logs and realised J, updates theta, and repeats
for a budget of K deployments. Then it evaluates the final theta on the evaluation seeds.

theta = per-origin planning abandonment p (14 values) and the forecast-trust prior of the LBL planner.
J = profit - kappa * waiting rider-steps, kappa = $4, realised in the true world.

Learners
  fixed       p = 0.3 everywhere, prior 0.5; no update (K deployments are spent only for a matched count).
  eto_geom    deploy theta_0 once; p_z = censored geometric MLE of origin z (pooled ages); then fixed.
  refit       repeat deploy -> per-origin MLE (performative stability).
  eto_km      repeat deploy -> pooled Kaplan-Meier hazard by age -> geometric p with the same restricted mean patience.
  oracle_fit  geometric p fitted to the true world's full, uncensored patience (1 / (1 + mean leaving age)); no data.
  dfl_po      start from theta_0; paired perturbations (common random numbers) of a global logit shift u and the
              logit prior, theta +- c*Delta, gradient (J+ - J-)/(2c) * Delta (Spall 1992 SPSA; the smoothed planner of
              Berthet et al. 2020), ascent with step a_k = a / (k+1)^0.602, c_k = c / (k+1)^0.101.
  dfl_lp      dfl_po, but the per-origin shift is u * w_z with w_z the LP's normalised retention sensitivity from the
              first deployment (policies/policies_dfl.py): perturbation goes where the plan is sensitive.
  bandit      Thompson sampling (Gaussian, known-variance) over a grid of global logit shifts of theta_0's p.

usage: python experiments/dfl_learn.py --learner L --world JSON --regime R --train-seed S --eval-seeds A-B --K K --out OUT.json
Environment: RL4AMOD_DIR, PY (Python that runs run_v17), DFL_TMP (scratch folder).
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
KAPPA, N, AMAX = 4.0, 14, 40
BASE = {"kind": "lbl_sens", "est": "cusum", "cusum_h": 5.0, "H": 20, "S": 5, "sigma": 0.1, "unc": "fixed",
        "p_plan": 0.3, "wait_cost": KAPPA, "prior": 0.5, "mode": "mean"}
logit = lambda p: np.log(p / (1 - p)); expit = lambda x: 1 / (1 + np.exp(-x))
CLIP = (0.02, 0.95)
WORLDS = {"geom0.1": {"type": "geom", "p": 0.1}, "geom0.3": {"type": "geom", "p": 0.3}, "geom0.6": {"type": "geom", "p": 0.6},
          "deadline3": {"type": "deadline", "D": 3}, "twostage": {"type": "twostage", "p1": 0.05, "p2": 0.6, "a": 2},
          "mixture": {"type": "mixture", "w": [0.5, 0.5], "p": [0.05, 0.6]},
          "zones": {"type": "zones", "p": [round(0.1 + 0.5 * i / (N - 1), 4) for i in range(N)]}}   # p rises with origin index


def deploy(theta, world, regime, seed, tf, tag):
    """One episode of the planner with theta in the true world; returns J and the logs."""
    tmp = os.environ.get("DFL_TMP") or tempfile.gettempdir(); os.makedirs(tmp, exist_ok=True)
    spec = dict(BASE, p_plan=[float(x) for x in np.clip(theta["p"], *CLIP)], prior=float(np.clip(theta["prior"], 0.01, 0.99)))
    pf = os.path.join(tmp, f"{tag}.json"); json.dump({"arm": spec}, open(pf, "w"))
    out = os.path.join(tmp, f"{tag}.csv")
    env = dict(os.environ, FLEET_HAZARD=json.dumps(world), OMP_NUM_THREADS="1")
    r = subprocess.run([os.environ.get("PY", sys.executable), os.path.join(ROOT, "experiments/run_v17.py"), "--city", "nyc_brooklyn",
                        "--policies", f"{pf}:arm", "--scenarios", regime, "--seeds", str(seed), "--tf", str(tf), "--jobs", "1",
                        "--out", out], cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode != 0: raise RuntimeError(r.stderr[-1500:])
    rows = pd.read_csv(out); m = pd.read_csv(out.replace(".csv", "_meta.csv")).iloc[0]
    J = float(rows.profit.sum() - KAPPA * rows.backlog.sum())
    res = dict(J=J, profit=float(rows.profit.sum()), wait_steps=float(rows.backlog.sum()), lost=float(m.q_abandoned),
               arrivals=float(m.q_arrivals), solver_failures=int(m.solver_failures),
               ab=np.array(json.loads(m.hz_ab)), risk=np.array(json.loads(m.hz_risk)),
               sens=None if pd.isna(m.lp_sens) or m.lp_sens == "null" else np.array(json.loads(m.lp_sens)))
    for f in [pf, out, out.replace(".csv", "_meta.csv"), out.replace(".csv", "_manifest.json")]:
        if os.path.exists(f): os.remove(f)
    return res


def mle_geom(res):
    ab, risk = res["ab"].sum(0), res["risk"].sum(0)            # per origin, pooled over ages
    pooled = res["ab"].sum() / max(res["risk"].sum(), 1e-9)
    return np.where(risk > 1e-6, ab / np.maximum(risk, 1e-9), pooled)


def km_to_geom(res):
    """Pooled KM hazard by age over observed ages; geometric p with the same restricted mean patience over those ages."""
    ab, risk = res["ab"].sum(1), res["risk"].sum(1)
    obs = np.where(risk > 1e-6)[0]
    if len(obs) == 0: return None
    A = obs.max(); h = np.where(risk[:A + 1] > 1e-6, ab[:A + 1] / np.maximum(risk[:A + 1], 1e-9), 0.0)
    S = np.cumprod(1 - h)                                         # survival past age a, a = 0..A
    mu = S.sum()                                                  # restricted mean leaving age, ages 0..A
    lo, hi = 1e-4, 0.9999                                         # geometric: sum_{a=0}^{A} (1-p)^(a+1) = mu
    f = lambda p: sum((1 - p) ** (a + 1) for a in range(A + 1)) - mu
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > 0: lo = mid
        else: hi = mid
    return float((lo + hi) / 2)


def oracle_fit(world, n=N):
    a = np.arange(AMAX + 1, dtype=float); t = world["type"]
    if t == "zones": return np.asarray(world["p"], float)
    if t == "geom": return np.full(n, world["p"])
    if t == "deadline": h = (a >= world["D"] - 1).astype(float)
    elif t == "twostage": h = np.where(a < world["a"], world["p1"], world["p2"])
    elif t == "mixture":
        w, p = np.array(world["w"]), np.array(world["p"]); s = w[:, None] * (1 - p[:, None]) ** a[None]; h = (p[:, None] * s).sum(0) / s.sum(0)
    h = h.copy(); h[AMAX] = 1.0
    S = np.concatenate([[1.0], np.cumprod(1 - h)[:-1]])          # P(still waiting at age a)
    mean_T = float((a * h * S).sum())
    return np.full(n, 1.0 / (1.0 + mean_T))


def learn(L, world, deploy_fn, seed, K, tag, n=N):
    """deploy_fn(theta, seed, tag) -> dict(J, ab, risk, sens, solver_failures, ...); theta = {"p": (n,), "prior": float}.
    Domain-agnostic: the fleet (run_v17) and the call centre (callcentre/) both use it."""
    th = {"p": np.full(n, 0.3), "prior": 0.5}; hist = []
    def go(theta, k, note=""):
        r = deploy_fn(theta, seed, f"{tag}_{k}{note}")
        hist.append(dict(k=k, note=note, J=r["J"], p_mean=float(np.mean(theta["p"])), prior=float(theta["prior"]),
                         solver_failures=r["solver_failures"])); return r
    if L == "fixed":
        return th, hist
    if L == "oracle_fit":
        return {"p": oracle_fit(world, n), "prior": 0.5}, hist
    r0 = go(th, 0)
    if L == "eto_geom":
        return {"p": mle_geom(r0), "prior": 0.5}, hist
    if L in ("refit", "eto_km"):
        r = r0
        for k in range(1, K):
            if L == "refit": th = {"p": mle_geom(r), "prior": 0.5}
            else:
                q = km_to_geom(r); th = {"p": np.full(n, q if q is not None else 0.3), "prior": 0.5}
            r = go(th, k)
        return ({"p": mle_geom(r), "prior": 0.5} if L == "refit" else {"p": np.full(n, km_to_geom(r) or 0.3), "prior": 0.5}), hist
    p0 = np.full(n, 0.3)                                          # perturbation learners start from theta_0, as all do
    w = np.ones(n)
    if L == "dfl_lp" and r0["sens"] is not None and np.sum(r0["sens"]) > 0:
        w = r0["sens"] / np.mean(r0["sens"])
    def theta_of(x):                                              # x = (global logit shift u, logit prior)
        return {"p": expit(logit(np.clip(p0, *CLIP)) + x[0] * w), "prior": float(expit(x[1]))}
    if L in ("dfl_po", "dfl_lp"):
        x = np.array([0.0, 0.0]); a0, c0 = 0.4, 0.3
        rng = np.random.default_rng(seed * 7919 + 17); k = 1
        while k + 1 < K:
            ak, ck = a0 / (k + 1) ** 0.602, c0 / (k + 1) ** 0.101
            D = rng.choice([-1.0, 1.0], size=2)
            Jp = go(theta_of(x + ck * D), k, "p")["J"]; Jm = go(theta_of(x - ck * D), k + 1, "m")["J"]; k += 2
            g = (Jp - Jm) / (2 * ck) * D / max(abs(hist[0]["J"]), 1.0)          # normalised by |J| of the first run
            x = np.clip(x + ak * g, [-3.0, -4.0], [3.0, 4.0])
        return theta_of(x), hist
    if L == "bandit":
        grid = np.linspace(-1.5, 1.5, 7); mu = np.zeros(len(grid)); n_ = np.zeros(len(grid)); s2 = []
        rng = np.random.default_rng(seed * 104729 + 3)
        for k in range(1, K):
            sd = np.std(s2) if len(s2) > 2 else max(abs(hist[0]["J"]) * 0.01, 1.0)
            draw = rng.normal(mu, sd / np.sqrt(n_ + 1)); i = int(np.argmax(draw))
            J = go(theta_of(np.array([grid[i], 0.0])), k)["J"]; s2.append(J)
            mu[i] = (mu[i] * n_[i] + J) / (n_[i] + 1); n_[i] += 1
        best = int(np.argmax(np.where(n_ > 0, mu, -np.inf)))
        return theta_of(np.array([grid[best], 0.0])), hist
    raise ValueError(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--learner", required=True); ap.add_argument("--world", required=True); ap.add_argument("--regime", required=True)
    ap.add_argument("--train-seed", type=int, required=True); ap.add_argument("--eval-seeds", required=True)
    ap.add_argument("--K", type=int, default=16); ap.add_argument("--tf", type=int, default=50); ap.add_argument("--out", required=True)
    a = ap.parse_args(); world = WORLDS[a.world] if a.world in WORLDS else json.loads(a.world)
    tag = f"{a.learner}_{abs(hash(a.world)) % 10**8}_{a.regime}_{a.train_seed}_{os.getpid()}"
    th, hist = learn(a.learner, world, lambda theta, s, tg: deploy(theta, world, a.regime, s, a.tf, tg), a.train_seed, a.K, tag)
    lo, hi = map(int, a.eval_seeds.split("-"))
    ev = []
    for s in range(lo, hi + 1):
        r = deploy(th, world, a.regime, s, a.tf, f"{tag}_eval{s}")
        ev.append(dict(seed=s, J=r["J"], profit=r["profit"], wait_steps=r["wait_steps"], lost=r["lost"], arrivals=r["arrivals"],
                       solver_failures=r["solver_failures"]))
    out = dict(learner=a.learner, world=world, regime=a.regime, train_seed=a.train_seed, K=a.K, tf=a.tf,
               theta={"p": [float(x) for x in th["p"]], "prior": float(th["prior"])}, train=hist, eval=ev)
    tmp = a.out + ".tmp"; json.dump(out, open(tmp, "w"), indent=1); os.replace(tmp, a.out)
    print(json.dumps({k: out[k] for k in ["learner", "regime", "theta"]}), "eval J mean", np.mean([e["J"] for e in ev]))


if __name__ == "__main__":
    main()
