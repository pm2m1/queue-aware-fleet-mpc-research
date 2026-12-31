"""Patience learners on the call centre: the same learners as experiments/dfl_learn.py, with the call centre's deploy.
usage: python -m callcentre.learn --learner L --world JSON --regime R --train-seed S --eval-seeds A-B --K K --out OUT.json"""
import argparse, json, os
import numpy as np

from experiments.dfl_learn import learn
from callcentre import deploy

KC = 6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--learner", required=True); ap.add_argument("--world", required=True); ap.add_argument("--regime", required=True)
    ap.add_argument("--train-seed", type=int, required=True); ap.add_argument("--eval-seeds", required=True)
    ap.add_argument("--K", type=int, default=16); ap.add_argument("--out", required=True)
    a = ap.parse_args(); world = json.loads(a.world)
    dep = lambda theta, s, tag: deploy(theta, world, a.regime, s, K=KC)
    th, hist = learn(a.learner, world, dep, a.train_seed, a.K, "cc", n=KC)
    lo, hi = map(int, a.eval_seeds.split("-"))
    ev = []
    for s in range(lo, hi + 1):
        r = dep(th, s, "eval")
        ev.append(dict(seed=s, J=r["J"], wait_steps=r["wait_steps"], lost=r["lost"], arrivals=r["arrivals"],
                       solver_failures=r["solver_failures"], conservation_err=r["conservation_err"]))
    out = dict(domain="callcentre", learner=a.learner, world=world, regime=a.regime, train_seed=a.train_seed, K=a.K,
               theta={"p": [float(x) for x in th["p"]], "prior": float(th["prior"])}, train=hist, eval=ev)
    tmp = a.out + ".tmp"; json.dump(out, open(tmp, "w"), indent=1); os.replace(tmp, a.out)
    print(a.learner, a.regime, "eval J mean", np.mean([e["J"] for e in ev]))


if __name__ == "__main__":
    main()
