"""Study 6 (decisions/sumo_plan.md): our controllers in RL4AMOD's SUMO (mesoscopic, Luxembourg) simulator.
Every minute RL4AMOD's environment calls its matching step; we hook it so that each controller decides who is served
(planner arms: the planner's passenger flows; ed/reactive: RL4AMOD's fare-maximising matching LP) and then where idle
taxis go. Riders are SUMO reservations that leave after 10 min of waiting.
Study 6 amendment 2 (decisions/sumo_plan_amendment2.md) adds three opt-in options; without them a run is unchanged:
  --reachable-only        keep only taxi-reachable road edges in each region (experiments/sumo_bridge.restrict_to_reachable)
  --rider-world geometric each rider who has waited at least one minute leaves with probability 0.112 per minute
                          (= 0.3 per 3-min step), with a 60-min cap instead of the 10-min deadline
  --arm oracle            the queue-aware LP fed the realised future requests (privileged ceiling, as in Study 7)
usage: run_sumo.py --arm final_qA --regime surge --seed 3300 --out OUT.json"""
import os, sys, json, time, argparse
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..")); sys.path.insert(0, ROOT)
from experiments.sumo_bridge import make_env, sumo_cmd, matching_pulp

SPECS = {
    "final_qA": dict(kind="lbl", est="cusum", cusum_h=5.0, H=60, S=5, sigma=0.1, unc="fixed", p_plan=1 - 0.7 ** (1 / 3),
                     wait_cost=4.0 / 3, prior=0.5, mode="mean"),
    "nowait": dict(kind="lbl", est="cusum", cusum_h=5.0, H=60, S=5, sigma=0.1, unc="fixed", p_plan=1.0, wait_cost=4.0 / 3,
                   prior=0.5, mode="mean"),
    "reactive": dict(kind="reactive_fluid", k=9),
    "ed": dict(kind="ed"),
    "oracle": dict(kind="queue_mpc", est="oracle", cusum_h=5.0, H=60, S=1, sigma=0.1, unc="fixed", p_plan=1 - 0.7 ** (1 / 3),
                   wait_cost=4.0 / 3, oracle_q=True),
}
P_GEOM = 1 - 0.7 ** (1 / 3)


class ArraysSumo:
    """Arrays-like view of the SUMO scenario for the planner (n, Tm, lam, price, dt, rt, reb, beta, zone_lam)."""
    def __init__(self, env, lam_nominal, Tm):
        n = env.nregion; self.n, self.Tm = n, Tm
        self.regions = list(env.region); self.od = [(i, j) for i in range(n) for j in range(n)]
        self.reb = [(i, j) for (i, j) in env.G.edges]
        self.lam = lam_nominal; self.price = np.zeros((Tm, n, n)); self.dt = np.ones((Tm, n, n), int); self.rt = np.ones((Tm, n, n), int)
        self.beta = env.beta; self.zone_lam = self.lam.sum(2)

    def refresh(self, env, t):
        n = self.n
        for i in range(n):
            for j in range(n):
                p = env.price[i, j].get(t, 0.0) if (i, j) in env.price else 0.0
                if p: self.price[t:, i, j] = p
                if i != j:
                    d = env.demand_time[i, j].get(t, 0) or env.demand_time[i, j].get(0, 1)
                    r = env.rebTime[i, j].get(t, 0) or env.rebTime[i, j].get(0, 1)
                    self.dt[t:, i, j] = max(1, int(d)); self.rt[t:, i, j] = max(1, int(r))
                else:
                    self.dt[t:, i, j] = 1; self.rt[t:, i, j] = 1
        self.lam[self.dt == 0] = 0.0


def zones_for(arr, T):
    r = list(np.argsort(-arr.zone_lam[:T].sum(0)))
    return {"surge": [int(r[3]), int(r[1])], "collapse": [int(r[0])]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--arm", required=True); ap.add_argument("--regime", required=True)
    ap.add_argument("--seed", type=int, required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=int, default=2); ap.add_argument("--t-shock", type=int, default=30); ap.add_argument("--acc-init", type=int, default=90)
    ap.add_argument("--reachable-only", action="store_true"); ap.add_argument("--rider-world", default="deadline", choices=["deadline", "geometric"])
    a = ap.parse_args(); a.out = os.path.abspath(a.out)
    import traci
    from policies.policies import Obs, greedy_match
    from policies.policies_rl4amod import make_rl4amod
    from src.algos.reb_flow_solver import solveRebFlow_pulp
    from src.envs.sim import sumo_env
    spec = SPECS[a.arm]
    np.random.seed(a.seed)
    env, cfg = make_env(a.seed, duration=a.duration, acc_init=a.acc_init, max_wait=60 if a.rider_world == "geometric" else 10,
                        reachable_only=a.reachable_only)
    sc = env.scenario; n = env.nregion; T = a.duration * 60; Tm = T + sc.thorizon + 70
    lam = np.zeros((Tm, n, n))
    for (i, j), d in sc.demand_input.items():
        for t, v in d.items():
            if 0 <= t < Tm and i != j: lam[t, i, j] = v
    arr = ArraysSumo(env, lam.copy(), Tm); Z = zones_for(arr, T)
    m = np.ones((Tm, n))
    if a.regime == "surge": m[a.t_shock:, Z["surge"]] = 3.0
    elif a.regime == "collapse": m[a.t_shock:, Z["collapse"]] = 0.25
    elif a.regime != "stationary": raise ValueError(a.regime)
    for (i, j), d in sc.demand_input.items():                 # realised demand only; the planner keeps the nominal table
        for t in list(d.keys()):
            if 0 <= t < Tm: d[t] = d[t] * m[t, i]
    prof = lam.copy()
    if a.arm == "oracle":
        from policies.policies_oracle import make_oracle
        pol = make_oracle(spec, seed=1_000_000 + a.seed)
    else:
        pol = None if a.arm == "ed" else make_rl4amod(spec, seed=1_000_000 + a.seed)
    rng_ab = np.random.default_rng(20270105 + a.seed)          # abandonment draws, the same stream for every arm
    counts = dict(removed_wait=0, removed_route=0)
    _remove = traci.person.remove

    def counting_remove(personID, reason=None, *args):
        if reason == 3: counts["removed_route"] += 1
        else: counts["removed_wait"] += 1
        return _remove(personID, reason, *args) if reason is not None else _remove(personID)
    sumo_env.traci.person.remove = counting_remove
    if a.rider_world == "geometric":
        _get_demand = sumo_env.AMoD.get_demand_attr

        def geometric_get_demand(env_):
            for trip in traci.person.getTaxiReservations(3):
                if trip.state >= 4 or not trip.persons: continue
                p = trip.persons[0]
                if traci.person.getWaitingTime(p) >= 60 and rng_ab.random() < P_GEOM:
                    counting_remove(p)
            return _get_demand(env_)
        sumo_env.AMoD.get_demand_attr = geometric_get_demand
    Y = np.zeros((Tm, n)); seen = set(); state = dict(reb=None); lat = []

    def hook(env_, demandAttr=[], CPLEXPATH=None, PATH='', platime_endorm='linux'):
        t = env_.time
        Dnow = np.zeros((n, n))
        for (i, j, v, p) in demandAttr: Dnow[i, j] += v
        for r in env_.reservations:
            if r.id not in seen:
                seen.add(r.id); p = r.persons[0]; o = int(p[p.find('o') + 1:p.find('d')]); Y[min(t, Tm - 1), o] += 1
        if a.arm in ("ed", "reactive"):
            pax_list = matching_pulp(env_, demandAttr); state["obs"] = None
            if a.arm == "reactive":
                state["obs"] = Obs(t, None, None, Dnow, Y[:t + 1], prof, arr)
            return pax_list
        arr.refresh(env_, t)
        acc = np.array([float(env_.acc[i][t + env_.tstep]) for i in range(n)])
        H = int(spec["H"]); dacc = np.zeros((max(H, 31) + 1, n))
        for k in range(1, dacc.shape[0]):
            for i in range(n): dacc[k, i] = env_.dacc[i].get(t + env_.tstep + k, 0.0)
        fut = None
        if a.arm == "oracle":                                     # realised requests of the next H minutes
            fut = np.zeros((H, n, n))
            for (i, j), d in env_.demand.items():
                if i != j:
                    for k in range(H): fut[k, i, j] = d.get(t + k, 0.0)
        o = Obs(t, acc, dacc, Dnow, Y[:t + 1], prof, arr, future=fut); o.Qage = None; o.Dnew = None
        s0 = time.perf_counter(); pax, reb = pol.plan(env_, o); lat.append(time.perf_counter() - s0)
        pax = np.minimum(np.floor(pax + 1e-6), Dnow)
        out = pax.sum(1); over = out > acc + 1e-9
        for i in np.where(over)[0]: pax[i] = np.floor(pax[i] * acc[i] / out[i])
        state["reb"] = reb
        return [float(pax[i, j]) for (i, j) in env_.edges]
    sumo_env.AMoD.matching = hook
    traci.start(sumo_cmd(cfg))
    t0 = time.time(); obs, rew = env.reset(); profit = rew; served = env.info["served_demand"]; done = False; steps = 0
    while not done:
        t = env.time
        if a.arm == "ed":
            idle = sum(env.acc[i][t + 1] for i in range(n)); act = solveRebFlow_pulp(env, {env.region[i]: int(idle / n) for i in range(n)})
        elif a.arm == "reactive":
            act = pol.rebalance(env, state["obs"])
        else:
            R = state["reb"]; act = []
            left = {i: int(np.floor(env.acc[i][t + 1])) for i in range(n)}
            for (i, j) in env.edges:
                v = 0
                if i != j and R is not None:
                    v = int(min(np.floor(R[i, j] + 1e-6), left[i])); left[i] -= v
                act.append(float(v))
        if act is None: act = [0.0] * len(env.edges)
        obs, r, done, info = env.step(reb_action=act); profit += r; steps += 1
        if not done: served += info["served_demand"]
    requests = int(sum(v for (i, j), d in env.demand.items() if i != j for t, v in d.items() if t < T))
    res = dict(arm=a.arm, regime=a.regime, seed=a.seed, steps=steps, requests=requests, served=int(served),
               removed_wait=counts["removed_wait"], removed_route=counts["removed_route"],
               lost=int(requests - served), profit=float(profit), run_s=time.time() - t0,
               latency_mean_s=float(np.mean(lat)) if lat else None, zones=Z,
               solver_failures=int(getattr(pol, "fail", 0)) if pol is not None else 0, acc_init=a.acc_init,
               rider_world=a.rider_world, reachable_only=a.reachable_only, removed_edges=getattr(env, "removed_edges", {}))
    json.dump(res, open(a.out, "w")); print(res)


if __name__ == "__main__":
    main()
