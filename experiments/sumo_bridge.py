"""Bridge to RL4AMOD's SUMO (mesoscopic, LuST Luxembourg) simulator, for the vehicle-level replication.
Only change from upstream: the CPLEX matching LP is replaced by the same LP in PuLP (max fare-weighted flow subject to
demand and idle vehicles per region), as for the macro simulator. Riders wait in SUMO as reservations and leave after
`max_waiting_time` minutes (a deadline world), which is RL4AMOD's own patience model.
usage: python sumo_bridge.py --policy ed --seed 10 --duration 2 --out OUT.json"""
import os, sys, json, types, time, argparse
from collections import defaultdict
RL = os.environ["RL4AMOD_DIR"]; sys.path.insert(0, RL)
import pulp
import numpy as np


def matching_pulp(env, demandAttr=[], CPLEXPATH=None, PATH='', platime_endorm='linux'):
    t, ts = env.time, env.tstep
    acc = {n: env.acc[n][t + ts] for n in env.acc}
    prob = pulp.LpProblem("matching", pulp.LpMaximize)
    x = {(i, j): pulp.LpVariable(f"x_{i}_{j}", 0, v) for (i, j, v, p) in demandAttr}
    prob += pulp.lpSum(p * x[i, j] for (i, j, v, p) in demandAttr)
    for n in acc:
        out = [x[i, j] for (i, j, v, p) in demandAttr if i == n]
        if out: prob += pulp.lpSum(out) <= acc[n]
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    flow = defaultdict(float, {k: max(0.0, v.value() or 0.0) for k, v in x.items()})
    return [flow[i, j] for i, j in env.edges]


MIN_STOP_EDGE_M = 50.0     # centre edges where riders appear and taxis park must hold a few stopped taxis


def restrict_to_reachable(sc):
    """Study 6 amendment 2: keep only road edges in the largest strongly connected component of the taxi-usable network.
    In RL4AMOD's LuST regions, region 4's centre node has an in-edge ('--32698#0') and an out-edge ('-32698#0') that taxis
    cannot route to or from; riders and rebalancing stops placed there make SUMO 1.20 segfault. Each region's lists keep
    their order, so the random draws of every other region are unchanged. Returns {region: [removed edge ids]}."""
    import networkx as nx
    net = sc.sumo_net; G = nx.DiGraph()
    for e in net.getEdges():
        if e.allows("taxi"):
            G.add_node(e.getID())
            for t in e.getOutgoing():
                if t.allows("taxi"): G.add_edge(e.getID(), t.getID())
    S = max(nx.strongly_connected_components(G), key=len); removed = {}
    for k, r in enumerate(sc.regions_sumo):
        for key in ("in_edges", "out_edges", "edges"):
            ok = (lambda e: e.getID() in S) if key == "edges" else (lambda e: e.getID() in S and e.getLength() >= MIN_STOP_EDGE_M)
            keep = [e for e in r[key] if ok(e)]
            if keep and len(keep) < len(r[key]):
                removed.setdefault(k, []).extend(e.getID() for e in r[key] if e.getID() not in S); r[key] = keep
    return removed


def make_env(seed, duration=2, demand_ratio=0.8, acc_init=90, max_wait=10, num_regions=8, reachable_only=False):
    os.chdir(RL)
    from src.envs.sim import sumo_env
    sumo_env.AMoD.matching = matching_pulp
    cfg = types.SimpleNamespace(name="sumo", city="lux", sumocfg_file="src/envs/data/lux/dua_meso.static.sumocfg",
                                net_file="src/envs/data/lux/input/lust_meso.net.xml", seed=seed, demand_ratio=demand_ratio,
                                time_start=7, duration=duration, time_horizon=10, matching_tstep=1, reb_tstep=3, sumo_tstep=1,
                                max_waiting_time=max_wait, beta=1.0, num_regions=num_regions, random_od=False, acc_init=acc_init,
                                cplexpath="None", directory="sumo_bridge")
    demand_file = f"src/envs/data/scenario_lux{num_regions}.json"
    sc = sumo_env.Scenario(num_cluster=num_regions, json_file=demand_file, aggregated_demand=True, sumo_net_file=cfg.net_file,
                           acc_init=acc_init, sd=seed, demand_ratio=demand_ratio, time_start=7, time_horizon=10,
                           duration=duration, tstep=1, max_waiting_time=max_wait)
    env = sumo_env.AMoD(sc, cfg=cfg, beta=cfg.beta)
    env.removed_edges = restrict_to_reachable(sc) if reachable_only else {}
    return env, cfg


def sumo_cmd(cfg):
    import sumo
    os.makedirs("saved_files/sumo_output/lux", exist_ok=True)
    return [os.path.join(sumo.SUMO_HOME, "bin", "sumo"), "--no-internal-links", "-c", cfg.sumocfg_file, "--step-length", "1",
            "--device.taxi.dispatch-algorithm", "traci", "--device.rerouting.threads", "1",
            "-b", str(cfg.time_start * 3600), "--seed", str(cfg.seed), "-W", "true", "-v", "false", "--no-step-log", "true"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--policy", default="ed"); ap.add_argument("--seed", type=int, default=10)
    ap.add_argument("--duration", type=int, default=2); ap.add_argument("--out", required=True)
    a = ap.parse_args(); a.out = os.path.abspath(a.out)
    import traci
    from src.algos.reb_flow_solver import solveRebFlow_pulp
    np.random.seed(a.seed)
    t0 = time.time(); env, cfg = make_env(a.seed, duration=a.duration)
    traci.start(sumo_cmd(cfg)); obs, rew = env.reset(); tot = rew; served = env.info["served_demand"]; steps = 0; done = False
    t1 = time.time()
    while not done:
        n = env.nregion; idle = sum(env.acc[i][env.time + 1] for i in range(n))
        act = solveRebFlow_pulp(env, {env.region[i]: int(idle / n) for i in range(n)})
        obs, r, done, info = env.step(reb_action=act); tot += r; steps += 1
        if not done: served += info["served_demand"]
    res = dict(policy=a.policy, seed=a.seed, steps=steps, reward=tot, served=served, build_s=t1 - t0, run_s=time.time() - t1)
    json.dump(res, open(a.out, "w")); print(res)
