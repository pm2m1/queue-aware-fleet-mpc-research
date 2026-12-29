"""Sanity check of a trained RL4AMOD agent in RL4AMOD's own test loop (decisions/completion_plan.md, Study 3):
the agent's test() and RL4AMOD's EqualDistribution test(), 10 episodes each, seeds 10-19, city test_tstep, 20 steps.
Only change from upstream: PuLP in place of CPLEX for the rebalancing LP (and matching via cplexpath "None").
usage: rl4amod_testloop.py --algo sac|a2c --city C --ckpt PATH --out JSON"""
import argparse, os, sys, json, types
ap = argparse.ArgumentParser()
ap.add_argument("--algo", required=True, choices=["sac", "a2c", "iql"]); ap.add_argument("--city", required=True)
ap.add_argument("--ckpt", required=True); ap.add_argument("--out", required=True); ap.add_argument("--episodes", type=int, default=10)
a = ap.parse_args(); a.ckpt = os.path.abspath(a.ckpt); a.out = os.path.abspath(a.out)
RL = os.environ["RL4AMOD_DIR"]; sys.path.insert(0, RL); os.chdir(RL)
sys.modules.setdefault("traci", types.ModuleType("traci"))
import numpy as np, torch
from src.envs.sim.macro_env import Scenario, AMoD, GNNParser
from src.algos.reb_flow_solver import solveRebFlow_pulp
import src.algos.sac as sacmod, src.algos.a2c as a2cmod, src.algos.ed as edmod
_pulp = lambda env, res_path, desiredAcc, cplexpath: solveRebFlow_pulp(env, desiredAcc)
sacmod.solveRebFlow = _pulp; a2cmod.solveRebFlow = _pulp; edmod.solveRebFlow = _pulp
cp = json.load(open("src/envs/data/macro/calibrated_parameters.json"))[a.city]
SEED = 10


def make_env():
    sim = types.SimpleNamespace(name="macro", seed=SEED, demand_ratio=cp["demand_ratio"], json_hr=cp["json_hr"], json_tsetp=cp["test_tstep"],
                                beta=cp["beta"], city=a.city, max_steps=20, time_horizon=6, cplexpath="None", directory="rl4amod_test")
    sc = Scenario(json_file=f"src/envs/data/macro/scenario_{a.city}.json", demand_ratio=cp["demand_ratio"], json_hr=cp["json_hr"], sd=SEED,
                  json_tstep=sim.json_tsetp, tf=sim.max_steps)
    env = AMoD(sc, cfg=sim, beta=cp["beta"])
    return env, GNNParser(env, T=6, json_file=f"src/envs/data/macro/scenario_{a.city}.json")


env, parser = make_env()
if a.algo == "sac":
    m = types.SimpleNamespace(name="sac", agent_name="test", cplexpath="None", directory="rl4amod_test", max_episodes=0, no_cuda=True,
        batch_size=100, p_lr=1e-3, q_lr=1e-3, alpha=0.3, auto_entropy=False, hidden_size=256, clip=500, checkpoint_path="test", rew_scale=0.01,
        use_LSTM=False, input_size=13, test_episodes=a.episodes, determinisitc_backup=False, pretrained_path=None, only_q_steps=0, wandb=False)
    model = sacmod.SAC(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
elif a.algo == "iql":
    import src.algos.iql as iqlmod
    iqlmod.solveRebFlow = _pulp
    m = types.SimpleNamespace(name="iql", agent_name="test", cplexpath="None", directory="rl4amod_test", max_episodes=0, no_cuda=True,
        batch_size=100, p_lr=1e-3, q_lr=1e-3, hidden_size=256, clip=500, checkpoint_path="test", rew_scale=0.01, input_size=13,
        test_episodes=a.episodes, quantile=0.7, temperature=1.0, clip_score=100, wandb=False)
    model = iqlmod.IQL(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
else:
    m = types.SimpleNamespace(name="a2c", agent_name="test", cplexpath="None", directory="rl4amod_test", max_episodes=0, max_steps=20,
        no_cuda=True, p_lr=1e-3, q_lr=1e-3, hidden_size=32, clip=500, checkpoint_path="test", input_size=13, test_episodes=a.episodes, wandb=False)
    model = a2cmod.A2C(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
model.wandb = None
ck = torch.load(a.ckpt, map_location="cpu", weights_only=False); model.load_state_dict(ck["model"])
model.eval() if hasattr(model, "eval") else None
r_agent = model.test(a.episodes, env, verbose=False)[0]
env2, _ = make_env()
ed = edmod.EqualDistribution(cplexpath="None", directory="rl4amod_test", policy_name="ed")
r_ed = ed.test(a.episodes, env2)[0]
r_agent, r_ed = [float(x) for x in r_agent], [float(x) for x in r_ed]
res = dict(algo=a.algo, city=a.city, ckpt=a.ckpt, test_tstep=cp["test_tstep"], seeds=list(range(SEED, SEED + a.episodes)),
           agent_reward=r_agent, ed_reward=r_ed, agent_mean=float(np.mean(r_agent)), ed_mean=float(np.mean(r_ed)),
           agent_wins=int(sum(x > y for x, y in zip(r_agent, r_ed))))
json.dump(res, open(a.out, "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ("agent_reward", "ed_reward")}))
