"""run_v17 (Phase 2, patience learning) = run_v16 + general rider-patience worlds and age-resolved abandonment logs.

Rider world, from the environment variable FLEET_HAZARD (JSON; environment, so spawned macOS workers see it):
  {"type": "geom", "p": 0.3}                              leave with probability p per step, any age
  {"type": "deadline", "D": 3}                            leave for sure at age D-1 (run_v9's --queue-deadline D)
  {"type": "twostage", "p1": 0.05, "p2": 0.6, "a": 2}     hazard p1 below age a, p2 from age a on
  {"type": "mixture", "w": [0.5, 0.5], "p": [0.05, 0.6]}  a population of geometric types; the fluid cohort's hazard
                                                          at age a is sum_k w_k p_k (1-p_k)^a / sum_k w_k (1-p_k)^a
  {"type": "zones", "p": [p_1, ..., p_n]}                 geometric, with its own p for each origin zone
Without FLEET_HAZARD the run is exactly run_v16 (the --queue-p / --queue-deadline worlds).
Age AMAX = 40 always leaves, as in run_v11. Every world is applied to the fluid queue exactly in conditional mean.

Extra meta columns (for the patience learners): hz_ab, hz_risk = JSON arrays [age][origin] of riders who abandoned at
that age, and riders at risk of abandoning at that age (unserved after service in that step); hz_served = served by age;
lp_sens = per-origin LP retention sensitivity, for the arm kind "lbl_sens" (policies/policies_dfl.py), else null.
"""
import inspect, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import numpy as np
import experiments.run_v16 as v16          # applies run_v13..v16 (geo city, oracle, fares, bonus, reactive_prop)
import experiments.run_v11 as base
import experiments.run_v12 as v12
from policies.policies_dfl import make_dfl
from policies.policies_bound import BoundMA
from policies.policies_trigger import TimerMA

_inner_make = base.make_v3


def make_v3(spec, seed):
    if spec.get("kind") == "lbl_sens":         # LBL plus the LP's per-origin retention sensitivity (DFL-LP)
        return make_dfl(spec, seed)
    if spec.get("kind") in ("ma_bound", "ma_timer"):   # certified error-budget trigger; timer trigger (zone agents)
        s = dict(spec); s.pop("kind")
        return (BoundMA if spec["kind"] == "ma_bound" else TimerMA)(seed=seed, **s)
    return _inner_make(spec, seed)


base.make_v3 = make_v3


def hazard(spec, amax, n):
    """(amax+1, n, n) per-age, per-origin hazard for a fluid cohort; row amax is forced to 1 by the runner."""
    a = np.arange(amax + 1, dtype=float)
    t = spec["type"]
    if t == "geom":
        h = np.full(amax + 1, float(spec["p"]))
    elif t == "deadline":
        h = (a >= spec["D"] - 1).astype(float)
    elif t == "twostage":
        h = np.where(a < spec["a"], float(spec["p1"]), float(spec["p2"]))
    elif t == "mixture":
        w, p = np.asarray(spec["w"], float), np.asarray(spec["p"], float)
        surv = w[:, None] * (1 - p[:, None]) ** a[None]
        h = (p[:, None] * surv).sum(0) / surv.sum(0)
    elif t == "zones":
        p = np.asarray(spec["p"], float); assert p.shape == (n,), "zones: one p per origin"
        return np.broadcast_to(p[None, :, None], (amax + 1, n, n)).copy()
    else:
        raise ValueError(f"unknown hazard type {t}")
    return np.broadcast_to(h[:, None, None], (amax + 1, n, n)).copy()


HZ = json.loads(os.environ["FLEET_HAZARD"]) if os.environ.get("FLEET_HAZARD") else None

if HZ is not None:
    src = inspect.getsource(base.run_episode)
    OLD = '''            if cfg.get("queue_deadline"):
                h = (np.arange(AMAX + 1) >= cfg["queue_deadline"] - 1).astype(float)   # deadline hazard by age
            else:
                h = np.full(AMAX + 1, qp)
            h[AMAX] = 1.0
            aband_t = float((h[:, None, None] * rem).sum())
            newQ = np.zeros((AMAX + 1, n, n)); newQ[1:] = (1 - h[:AMAX])[:, None, None] * rem[:AMAX]; Q = newQ'''
    NEW = '''            h = _HZF(_HZ, AMAX, n)
            h[AMAX] = 1.0
            aband_t = float((h * rem).sum())
            hz_ab += (h * rem).sum(2); hz_risk += rem.sum(2)
            newQ = np.zeros((AMAX + 1, n, n)); newQ[1:] = (1 - h[:AMAX]) * rem[:AMAX]; Q = newQ'''
    assert src.count(OLD) == 1, "run_v11 hazard block not found: run_v17 must be updated"
    src = src.replace(OLD, NEW)
    OLD2 = "    wait_hist = np.zeros(AMAX + 1); abandoned = 0.0; arrivals = 0.0\n"
    assert src.count(OLD2) == 1
    src = src.replace(OLD2, OLD2 + "    hz_ab = np.zeros((AMAX + 1, n)); hz_risk = np.zeros((AMAX + 1, n))\n")
    OLD3 = "    return rows, meta"
    assert src.count(OLD3) == 1
    src = src.replace(OLD3, "    meta.update(hz_world=json.dumps(_HZ), hz_ab=json.dumps(hz_ab.round(4).tolist()), "
                            "hz_risk=json.dumps(hz_risk.round(4).tolist()), hz_served=json.dumps(wait_hist.round(4).tolist()), "
                            "lp_sens=json.dumps(None if getattr(pol, 'sens', None) is None else np.asarray(pol.sens).round(6).tolist()))\n" + OLD3)
    base.__dict__["_HZ"], base.__dict__["_HZF"] = HZ, hazard
    exec(compile(src, base.__file__ + " [run_v17 hazard patch]", "exec"), base.__dict__)

if __name__ == "__main__":
    if HZ is not None and "--queue-p" not in sys.argv:
        sys.argv += ["--queue-p", "0.3"]     # turns the queue world on; the hazard itself comes from FLEET_HAZARD
    if "--mult" in sys.argv:
        i = sys.argv.index("--mult"); os.environ["FLEET_MULT"] = v12.NPZ = os.path.abspath(sys.argv[i + 1]); del sys.argv[i:i + 2]
    base.main()
