"""Train RL4AMOD's own SAC-GNN / A2C-GNN agents with RL4AMOD's own learn() loops and default hyperparameters (src/config/model/*.yaml,
src/config/simulator/macro.yaml: json_tsetp = 3, max_steps = 20, seed 10). Two changes, both forced by this machine, nothing else:
  1. rebalancing: RL4AMOD's solveRebFlow (needs commercial CPLEX) -> its own solveRebFlow_pulp (same LP, free solver);
     passenger matching: cplexpath "None" -> RL4AMOD's matching_pulp (its own switch);
  2. model.wandb = None (RL4AMOD's logging hook; A2C never sets it).
usage: python experiments/rl4amod_train.py --algo sac|a2c --city nyc_brooklyn --episodes 10000 --out DIR [--seed 10]
Checkpoints: DIR/ckpt/<ALGO>_<city>.pth (last) and _best.pth (best training-episode reward, RL4AMOD's own rule).
Progress: DIR/<ALGO>_<city>_log.csv (episode, reward, served-demand profit, rebalancing cost, seconds)."""
import argparse, os, sys, json, time, types, csv
ap = argparse.ArgumentParser()
ap.add_argument("--algo", required=True, choices=["sac", "a2c"]); ap.add_argument("--city", required=True)
ap.add_argument("--episodes", type=int, default=10000); ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=10)
a = ap.parse_args()
RL = os.environ["RL4AMOD_DIR"]; sys.path.insert(0, RL); os.chdir(RL)
import types as _types
sys.modules.setdefault("traci", _types.ModuleType("traci"))   # SUMO's client; imported by sac.py/a2c.py but only used with SUMO
import numpy as np, torch
torch.manual_seed(a.seed); np.random.seed(a.seed)
import random; random.seed(a.seed)
from src.envs.sim.macro_env import Scenario, AMoD, GNNParser
from src.algos.reb_flow_solver import solveRebFlow_pulp
import src.algos.sac as sacmod, src.algos.a2c as a2cmod
_pulp = lambda env, res_path, desiredAcc, cplexpath: solveRebFlow_pulp(env, desiredAcc)
sacmod.solveRebFlow = _pulp; a2cmod.solveRebFlow = _pulp
cp = json.load(open("src/envs/data/macro/calibrated_parameters.json"))[a.city]
sim = types.SimpleNamespace(name="macro", seed=a.seed, demand_ratio=cp["demand_ratio"], json_hr=cp["json_hr"], json_tsetp=3, beta=cp["beta"],
                            city=a.city, max_steps=20, time_horizon=6, cplexpath="None", directory="rl4amod_train")
sc = Scenario(json_file=f"src/envs/data/macro/scenario_{a.city}.json", demand_ratio=cp["demand_ratio"], json_hr=cp["json_hr"], sd=a.seed,
              json_tstep=sim.json_tsetp, tf=sim.max_steps)
env = AMoD(sc, cfg=sim, beta=cp["beta"]); parser = GNNParser(env, T=sim.time_horizon, json_file=f"src/envs/data/macro/scenario_{a.city}.json")
name = f"{a.algo.upper()}_{a.city}"
if a.algo == "sac":   # src/config/model/sac.yaml
    m = types.SimpleNamespace(name="sac", agent_name=name, cplexpath="None", directory="rl4amod_train", max_episodes=a.episodes, no_cuda=True,
        batch_size=100, p_lr=1e-3, q_lr=1e-3, alpha=0.3, auto_entropy=False, hidden_size=256, clip=500, checkpoint_path=name, rew_scale=0.01,
        use_LSTM=False, input_size=13, test_episodes=10, determinisitc_backup=False, pretrained_path=None, only_q_steps=0, wandb=False)
    model = sacmod.SAC(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
else:                 # src/config/model/a2c.yaml
    m = types.SimpleNamespace(name="a2c", agent_name=name, cplexpath="None", directory="rl4amod_train", max_episodes=a.episodes, max_steps=20,
        no_cuda=True, p_lr=1e-3, q_lr=1e-3, hidden_size=32, clip=500, checkpoint_path=name, input_size=13, test_episodes=10, wandb=False)
    model = a2cmod.A2C(env=env, input_size=13, cfg=m, parser=parser, device=torch.device("cpu"))
model.wandb = None
os.makedirs(os.path.join(a.out, "ckpt"), exist_ok=True); os.chdir(a.out)
# ---- resume (amendment 1, 2026-12-28): this machine restarts every hour or so; RL4AMOD's learn() has no resume. ----
# On restart: reload the last per-episode checkpoint (model + optimisers), continue the episode count from the log, and keep
# RL4AMOD's best-episode rule across restarts. SAC's replay buffer is not saved, so each resume begins with RL4AMOD's own
# 10-episode warm-up (no updates) on a fresh buffer. Checkpoints are written atomically (tmp file + rename).
logp = f"{name}_log.csv"; done_eps, best_prev = 0, -float("inf")
if os.path.exists(logp) and os.path.exists(f"ckpt/{name}.pth"):
    rows = [r for r in csv.reader(open(logp))][1:]
    rows = [r for r in rows if len(r) == 5]
    done_eps = len(rows); best_prev = max((float(r[1]) for r in rows), default=-float("inf"))
    ck = torch.load(f"ckpt/{name}.pth", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"])
    for k, opt in model.optimizers.items(): opt.load_state_dict(ck[k])
    print(f"resumed {name} at episode {done_eps}, best training reward so far {best_prev:.1f}", flush=True)
    log = open(logp, "a", newline=""); w = csv.writer(log)
else:
    log = open(logp, "w", newline=""); w = csv.writer(log); w.writerow(["episode", "reward", "served_profit", "reb_cost", "seconds"])
m.max_episodes = max(0, a.episodes - done_eps)
_state = {"last": None, "best": best_prev}
def _save(path, _m=model):
    if path.endswith("_best.pth"):
        if _state["last"] is None or _state["last"] <= _state["best"]: return
        _state["best"] = _state["last"]
    ck = {"model": _m.state_dict(), **{k: v.state_dict() for k, v in _m.optimizers.items()}}
    torch.save(ck, path + ".tmp"); os.replace(path + ".tmp", path)
model.save_checkpoint = _save
import tqdm
_orig = tqdm.trange; t0 = [time.time()]
class _T:                     # wrap RL4AMOD's progress bar to log every episode's numbers it prints
    def __init__(self, n): self.it = iter(range(n)); self.i = done_eps
    def __iter__(self): return self
    def __next__(self): return next(self.it)
    def set_description(self, s):
        try:
            parts = dict(p.split(":") for p in s.split("|")[1:])
            _state["last"] = float(parts[" Reward"])
            w.writerow([self.i, float(parts[" Reward"]), float(parts[" ServedDemand"]), float(parts[" Reb. Cost"]), round(time.time() - t0[0], 1)])
            log.flush()
        except Exception as e:
            print("log parse failed:", e, s)
        self.i += 1
        if self.i % 50 == 0: log.flush(); print(s, flush=True)
    def update(self, k): pass
sacmod.trange = lambda n: _T(n); a2cmod.trange = lambda n: _T(n)
cfg = types.SimpleNamespace(model=m, simulator=sim)
model.learn(cfg)
log.close(); print("done", name, round(time.time() - t0[0]), "s")
