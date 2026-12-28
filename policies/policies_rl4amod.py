"""RL4AMOD's own learned and rule baselines, wrapped for the project runner (Dec 2026). New file.
  sac_gnn  : RL4AMOD's pretrained SAC-GNN actor (ckpt/SAC_nyc_brooklyn_best.pth; trained by RL4AMOD on Brooklyn, 4-min steps,
             20-step episodes). Deterministic action = Dirichlet mean; desired idle vehicles per zone = floor(a_i * total);
             rebalancing flows from RL4AMOD's solveRebFlow_pulp, exactly as in RL4AMOD's SAC.test(). The observation is
             RL4AMOD's GNNParser (T = 6): idle vehicles, idle + arriving vehicles over 6 steps, and the HISTORICAL demand profile
             times price over 6 steps. SAC therefore never sees realised demand or the waiting backlog (RL4AMOD's design).
  ed_fluid : RL4AMOD's EqualDistribution with the total taken as sum_i floor(acc_i), so the integer rebalancing LP stays feasible
             when fluid service leaves fractional idle counts (the same fix as policies_v3.ReactiveFluid). With integer counts it is
             identical to policies.ED.
Passengers for both are matched by the project's exact matching LP (greedy_match), as for every non-joint baseline.
Needs real torch and torch_geometric (environment fleettorch); everything else in the project runs without them."""
import os
import numpy as np


def _floor_total(env, t):
    return int(sum(np.floor(env.acc[i][t + 1] + 1e-9) for i in range(env.nregion)))


class EDFluid:
    joint = False; name = "ed_fluid"
    def __init__(self, **k): pass
    def rebalance(self, env, o):
        from src.algos.reb_flow_solver import solveRebFlow_pulp
        n = env.nregion; tot = _floor_total(env, o.t)
        return solveRebFlow_pulp(env, {i: int(tot / n) for i in range(n)})


class SACGNN:
    joint = False; name = "sac_gnn"
    def __init__(self, ckpt="ckpt/SAC_nyc_brooklyn_best.pth", hidden=256, T=6, city="nyc_brooklyn", **kw):
        import torch
        from src.nets.actor import GNNActor
        self.torch = torch; self.T = T; self.city = city; self.hidden = hidden
        rl = os.environ["RL4AMOD_DIR"]
        sd = torch.load(os.path.join(rl, ckpt), map_location="cpu", weights_only=False)["model"]
        self.state = {k[6:]: v for k, v in sd.items() if k.startswith("actor.")}
        self.actor = None; self.parser = None; self.actions = []

    def _setup(self, env):
        from src.nets.actor import GNNActor
        from src.envs.sim.macro_env import GNNParser
        self.actor = GNNActor(13, self.hidden, act_dim=env.nregion)
        self.actor.load_state_dict(self.state, strict=True); self.actor.eval()
        rl = os.environ["RL4AMOD_DIR"]
        self.parser = GNNParser(env, T=self.T, json_file=os.path.join(rl, f"src/envs/data/macro/scenario_{self.city}.json"))

    def rebalance(self, env, o):
        from src.algos.reb_flow_solver import solveRebFlow_pulp
        if self.actor is None: self._setup(env)
        d = self.parser.parse_obs((env.acc, env.time, env.dacc, env.demand))
        with self.torch.no_grad():
            a, _ = self.actor(d.x, d.edge_index, deterministic=True)
        a = a.squeeze(-1).numpy()[0]; self.actions.append(a)
        tot = _floor_total(env, o.t)
        return solveRebFlow_pulp(env, {i: int(a[i] * tot) for i in range(env.nregion)})


def make_rl4amod(spec, seed):
    from policies.policies_cohort import make_cohort
    k = spec.get("kind"); s = dict(spec); s.pop("kind", None)
    if k == "sac_gnn": return SACGNN(**s)
    if k == "ed_fluid": return EDFluid(**s)
    return make_cohort(spec, seed)
