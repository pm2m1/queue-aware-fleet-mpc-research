"""Train RL4AMOD's offline agents (IQL, CQL) on RL4AMOD's own Brooklyn replay memory (data/Replaymemory_nyc_brooklyn.pkl),
with RL4AMOD's learn() loops and default hyperparameters (src/config/model/iql.yaml, cql.yaml; macro simulator,
json_tsetp 3, max_steps 20, seed 10). Changes, forced by this machine, nothing else:
  1. CPLEX -> RL4AMOD's own PuLP LPs (solveRebFlow_pulp; matching via cplexpath "None");
  2. model.wandb = None;
  3. resume: the machine restarts often. A checkpoint (model, optimisers, step) is written atomically every 1,000 updates
     instead of after every update; on restart training continues from the saved step.
usage: python experiments/rl4amod_offline.py --algo iql|cql --out DIR [--episodes 10000]
Output: DIR/ckpt/<ALGO>_nyc_brooklyn.pth (final), DIR/<ALGO>_nyc_brooklyn_log.csv (step, test reward every 1,000 updates)."""
import argparse, os, sys, json, time, types, csv
ap = argparse.ArgumentParser(); ap.add_argument("--algo", required=True, choices=["iql", "cql"])
ap.add_argument("--out", required=True); ap.add_argument("--episodes", type=int, default=10000); ap.add_argument("--seed", type=int, default=10)
a = ap.parse_args(); a.out = os.path.abspath(a.out)
RL = os.environ["RL4AMOD_DIR"]; sys.path.insert(0, RL); os.chdir(RL)
sys.modules.setdefault("traci", types.ModuleType("traci"))
import numpy as np, torch
from src.envs.sim.macro_env import Scenario, AMoD, GNNParser
from src.algos.reb_flow_solver import solveRebFlow_pulp
import src.algos.sac as sacmod, src.algos.iql as iqlmod
_pulp = lambda env, res_path, desiredAcc, cplexpath: solveRebFlow_pulp(env, desiredAcc)
sacmod.solveRebFlow = _pulp; iqlmod.solveRebFlow = _pulp
city = "nyc_brooklyn"; cp = json.load(open("src/envs/data/macro/calibrated_parameters.json"))[city]
sim = types.SimpleNamespace(name="macro", seed=a.seed, demand_ratio=cp["demand_ratio"], json_hr=cp["json_hr"], json_tsetp=3, beta=cp["beta"],
                            city=city, max_steps=20, time_horizon=6, cplexpath="None", directory="rl4amod_offline")
sc = Scenario(json_file=f"src/envs/data/macro/scenario_{city}.json", demand_ratio=cp["demand_ratio"], json_hr=cp["json_hr"], sd=a.seed,
              json_tstep=3, tf=20)
env = AMoD(sc, cfg=sim, beta=cp["beta"]); parser = GNNParser(env, T=6, json_file=f"src/envs/data/macro/scenario_{city}.json")
name = f"{a.algo.upper()}_{city}"
common = dict(agent_name=name, cplexpath="None", directory="rl4amod_offline", max_episodes=a.episodes, no_cuda=True, batch_size=100,
              p_lr=1e-3, q_lr=1e-3, hidden_size=256, clip=500, checkpoint_path=name, rew_scale=0.01, input_size=13, test_episodes=10,
              data_path="Replaymemory_nyc_brooklyn", samples_buffer=60000, wandb=False)
if a.algo == "iql":
    m = types.SimpleNamespace(name="iql", quantile=0.7, temperature=1.0, clip_score=100, **common)
    model = iqlmod.IQL(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
else:
    m = types.SimpleNamespace(name="cql", alpha=0.3, auto_entropy=False, use_LSTM=False, min_q_weight=1, determinisitc_backup=True,
                              num_random=10, temp=1.0, pretrained_path=None, only_q_steps=0, **common)
    model = sacmod.SAC(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
model.wandb = None
from src.algos.sac import ReplayData
d = json.load(open(f"src/envs/data/macro/scenario_{city}.json"))
edge_index = torch.vstack((torch.tensor([e["i"] for e in d["topology_graph"]]).view(1, -1), torch.tensor([e["j"] for e in d["topology_graph"]]).view(1, -1))).long()
Dataset = ReplayData(device=torch.device("cpu")); Dataset.create_dataset(edge_index=edge_index, memory_path=m.data_path, rew_scale=m.rew_scale, size=m.samples_buffer)
os.makedirs(os.path.join(a.out, "ckpt"), exist_ok=True)
ckp = os.path.join(a.out, "ckpt", f"{name}.pth"); logp = os.path.join(a.out, f"{name}_log.csv"); start = 0
if os.path.exists(ckp):
    ck = torch.load(ckp, map_location="cpu", weights_only=False); model.load_state_dict(ck["model"])
    for k, opt in model.optimizers.items(): opt.load_state_dict(ck[k])
    start = int(ck["step"]); print(f"resumed {name} at update {start}", flush=True)
log = open(logp, "a", newline=""); w = csv.writer(log)
if start == 0: w.writerow(["step", "test_reward", "served_profit", "reb_cost", "seconds"])
state = {"step": start}; t0 = time.time()
def _save(path, _m=model):
    s = state["step"]
    if s % 1000 != 0 and s != a.episodes * 20 - 1: return
    ck = {"model": _m.state_dict(), "step": s, **{k: v.state_dict() for k, v in _m.optimizers.items()}}
    torch.save(ck, ckp + ".tmp"); os.replace(ckp + ".tmp", ckp)
model.save_checkpoint = _save
class _T:
    def __init__(self, n): self.n = n; self.i = start
    def __iter__(self): return self
    def __next__(self):
        if self.i >= self.n: raise StopIteration
        state["step"] = self.i; self.i += 1; return self.i - 1
    def set_description(self, s):
        try:
            parts = dict(p.split(":") for p in s.split("|")[1:])
            w.writerow([state["step"], float(parts[" Reward"]), float(parts[" ServedDemand"]), float(parts[" Reb. Cost"]), round(time.time() - t0, 1)]); log.flush()
            print(s, flush=True)
        except Exception as e: print("log parse failed:", e, s)
    def update(self, k): pass
iqlmod.trange = lambda n: _T(n); sacmod.trange = lambda n: _T(n)
cfg = types.SimpleNamespace(model=m, simulator=sim)
model.learn(cfg, Dataset)
state["step"] = a.episodes * 20 - 1; _save(ckp)
open(ckp + ".done", "w").write("done\n"); log.close(); print("done", name, round(time.time() - t0), "s")
