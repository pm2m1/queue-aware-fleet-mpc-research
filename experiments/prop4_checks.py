"""Numerical checks of Proposition 4 (identifiability of rider patience under policy-dependent censoring).
Individual-rider Monte Carlo, discrete ages. Each step: Poisson(LAM) new riders join; the rule serves up to Poisson(CAP)
waiting riders, choosing by FIFO (oldest first), LIFO (youngest first) or at random; each rider still unserved at age a
then leaves with probability h(a). Logged per age: at risk r_a (unserved after service) and abandoned d_a.
Checks:
  (b) geometric world: the censored MLE sum(d)/sum(r) recovers p under every rule;
  (c) misspecified worlds: the MLE equals sum_a h(a) r_a / sum_a r_a and moves with the rule;
  (d) deadline worlds: with enough capacity every rider is served before age D-1 and the logs of D and D+1 coincide;
  (d') exploration cost: Monte Carlo minimax error of telling h from h + 2 eps from m at-risk riders, against Le Cam.
usage: python experiments/prop4_checks.py OUT_PREFIX"""
import sys
import numpy as np, pandas as pd

AMAX, T, BURN, RUNS = 40, 60, 10, 400


def hz(world):
    a = np.arange(AMAX + 1, dtype=float); t = world["type"]
    if t == "geom": h = np.full(AMAX + 1, world["p"])
    elif t == "deadline": h = (a >= world["D"] - 1).astype(float)
    elif t == "twostage": h = np.where(a < world["a"], world["p1"], world["p2"])
    elif t == "mixture":
        w, p = np.array(world["w"]), np.array(world["p"]); s = w[:, None] * (1 - p[:, None]) ** a[None]
        h = (p[:, None] * s).sum(0) / s.sum(0)
    h = h.copy(); h[AMAX] = 1.0; return h


def simulate(world, rule, lam, cap, rng):
    """Riders are individual; a mixture world draws each rider's type at arrival (so its hazard by age is exact)."""
    r = np.zeros(AMAX + 1); d = np.zeros(AMAX + 1)
    for _ in range(RUNS):
        ages = np.zeros(0, int); typ = np.zeros(0, int)
        for t in range(T):
            k = rng.poisson(lam); ages = np.concatenate([ages, np.zeros(k, int)])
            if world["type"] == "mixture": typ = np.concatenate([typ, rng.choice(len(world["w"]), size=k, p=world["w"])])
            c = min(rng.poisson(cap), len(ages))
            if rule == "FIFO": order = np.argsort(-ages, kind="stable")
            elif rule == "LIFO": order = np.argsort(ages, kind="stable")
            else: order = rng.permutation(len(ages))
            keep = np.ones(len(ages), bool); keep[order[:c]] = False
            ages, typ = ages[keep], (typ[keep] if world["type"] == "mixture" else typ)
            if world["type"] == "mixture":
                hh = np.array(world["p"])[typ]; hh = np.where(ages >= AMAX, 1.0, hh)
            else:
                hh = hz(world)[np.minimum(ages, AMAX)]
            leave = rng.random(len(ages)) < hh
            if t >= BURN:
                np.add.at(r, np.minimum(ages, AMAX), 1); np.add.at(d, np.minimum(ages[leave], AMAX), 1)
            ages, typ = ages[~leave] + 1, (typ[~leave] if world["type"] == "mixture" else typ)
    return r, d


def main(out):
    rng = np.random.default_rng(20270108)
    worlds = {"geom 0.3": {"type": "geom", "p": 0.3}, "deadline 3": {"type": "deadline", "D": 3},
              "two-stage 0.05/0.6 at age 2": {"type": "twostage", "p1": 0.05, "p2": 0.6, "a": 2},
              "mixture 0.05/0.6": {"type": "mixture", "w": [0.5, 0.5], "p": [0.05, 0.6]}}
    rows = []
    for wn, w in worlds.items():
        for rule in ["FIFO", "LIFO", "random"]:
            r, d = simulate(w, rule, 40, 30, rng)
            mle = d.sum() / r.sum()
            if w["type"] == "mixture":
                pred = np.nan      # the mixture's age hazard depends on who was served, not only on age: reported only
            else:
                pred = float((hz(w) * r).sum() / r.sum())
            se = np.sqrt(mle * (1 - mle) / r.sum())
            rows.append(dict(check="b/c", world=wn, rule=rule, at_risk=r.sum(), mle=mle, predicted=pred,
                             z=(mle - pred) / se if np.isfinite(pred) and se > 0 else np.nan,
                             truth=w.get("p", np.nan), ages_observed=int((r > 0).sum())))
    B = pd.DataFrame(rows); B.to_csv(out + "_bc.csv", index=False); print(B.round(4).to_string(index=False))
    # (d) deadline D vs D+1 under ample capacity (every rider served within D-2 steps) vs tight capacity
    rows = []
    for cap in [60, 30]:
        logs = {}
        for D in [3, 4]:
            rr = np.random.default_rng(7)              # common random numbers: same arrivals and capacities
            logs[D] = simulate({"type": "deadline", "D": D}, "FIFO", 40, cap, rr)
        same = bool(np.array_equal(logs[3][0], logs[4][0]) and np.array_equal(logs[3][1], logs[4][1]))
        rows.append(dict(check="d", capacity=cap, logs_identical_D3_D4=same, abandoned_D3=logs[3][1].sum(),
                         abandoned_D4=logs[4][1].sum(), oldest_age_at_risk_D3=int(np.max(np.nonzero(logs[3][0])[0])) if logs[3][0].sum() else -1))
    Dd = pd.DataFrame(rows); Dd.to_csv(out + "_d.csv", index=False); print(Dd.to_string(index=False))
    # (d') two-point test h vs h + 2 eps from m Bernoulli observations; optimal (likelihood-ratio) test error, Monte Carlo
    rows = []
    for h, eps in [(0.3, 0.05), (0.1, 0.02)]:
        h1 = h + 2 * eps
        for m in [25, 50, 100, 200, 400, 800]:
            x0 = rng.binomial(m, h, 200000); x1 = rng.binomial(m, h1, 200000)
            thr = m * np.log((1 - h) / (1 - h1)) / np.log(h1 * (1 - h) / (h * (1 - h1)))   # LR test threshold
            err = 0.5 * ((x0 > thr).mean() + (x1 <= thr).mean())
            kl = h * np.log(h / h1) + (1 - h) * np.log((1 - h) / (1 - h1))
            rows.append(dict(check="d'", h=h, eps=eps, m=m, test_error=err, lecam_lower=0.25 * np.exp(-m * kl),
                             riders_lost=h * m))
    L = pd.DataFrame(rows); L.to_csv(out + "_lecam.csv", index=False); print(L.round(4).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1])
