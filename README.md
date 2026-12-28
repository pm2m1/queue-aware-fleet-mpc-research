# Queue-Aware Fleet MPC

**Keeping a ride-hailing fleet in the right places when demand shifts without warning, and counting the riders who give up waiting.**

> **Research version.** This repository extends the hackathon project [pm2m1/queue-aware-fleet-mpc](https://github.com/pm2m1/queue-aware-fleet-mpc)
> into a research paper ([`paper/main.pdf`](paper/main.pdf)). The hackathon material below is unchanged; the new studies, figures and
> code are in [Research extension (December 2026)](#research-extension-december-2026).

![Python 3.11](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![Simulator: RL4AMOD](https://img.shields.io/badge/simulator-RL4AMOD-555)
![Solver: HiGHS](https://img.shields.io/badge/LP%20solver-HiGHS-555)
![Tests](https://img.shields.io/badge/tests-7%20passing-2E7D32)
![License: MIT](https://img.shields.io/badge/license-MIT-555)
[![Live demo](https://img.shields.io/badge/live%20demo-open%20in%20browser-008A7F)](https://pm2m1.github.io/queue-aware-fleet-mpc/)
![Finalist](https://img.shields.io/badge/Optiver%20Perceptron%20Hackathon%202026-finalist-A8711F)

<p align="center">
  <img src="docs/images/demo.gif" alt="Demo: the reactive rule (left) and the queue-aware planner (right) running the same Brooklyn episode. At minute 45 demand in two zones triples; red discs are riders waiting, arrows are empty cars being repositioned." width="100%">
</p>

A fleet of 1,500 to 1,800 cars serves a city split into zones. Every three minutes the operator decides which waiting
riders to serve and where to send the idle cars. Demand does not follow the forecast: a concert ends, a station closes,
a forecast surge never arrives. Riders who wait too long give up, and most dispatch methods never see them, because
they plan as if unserved demand simply vanishes.

This project builds a controller that **models the queue of waiting riders explicitly**, detects demand shifts zone by
zone, and plans 60 minutes ahead across several demand scenarios. It then splits that controller into
**zone agents that mostly decide on their own** and call a central coordinator only when it pays. Everything runs on
the RL4AMOD simulator with real trip data from Brooklyn and Shenzhen, and every claim below comes from a pre-specified
test on seeds that were never used during development.

**Try it in your browser:** [pm2m1.github.io/queue-aware-fleet-mpc](https://pm2m1.github.io/queue-aware-fleet-mpc/), no install needed.

## Watch: the idea in 90 seconds



https://github.com/user-attachments/assets/9c7cb79e-3073-464d-abbb-5910bb9daa6a



## Highlights

| Result | Riders lost | Profit | Test |
|---|---:|---:|---|
| Queue-aware planner vs the strongest baseline, Brooklyn | **−16.5%** [−16.8, −16.1] | **+0.30%** (+$372 per episode) | 50 fresh seeds × 8 demand regimes |
| Full system vs the strongest baseline, Brooklyn | −16.9% | +0.45% | 10 seeds × 8 regimes |
| Full system vs the strongest baseline, Shenzhen | −8.6% | +1.32% | 20 seeds × 8 regimes |
| Full system vs a hand-written reactive rule, Brooklyn | −20.5% | +19.0% | 20 seeds × 8 regimes |
| Price-guided zone agents, coordinator on 34% of steps | +2.3% vs central | 99.10% of central | 20 seeds × 8 regimes |
| Decision time per 3-minute step, Brooklyn | | | mean 550 ms, p95 741 ms (laptop CPU) |

Brackets are 97.5% confidence intervals over seeds. Against the strongest baseline, riders lost fall in all 16
city-regime combinations but one (Shenzhen, demand collapse: +0.2%), while average profit is held or raised.
Full tables, including the checks that failed, are in [docs/results.md](docs/results.md).

## Contents
- [How it works](#how-it-works)
- [Results](#results)
- [Research extension (December 2026)](#research-extension-december-2026): pre-registered studies, recorded NYC shocks, learned baselines, paper
- [Live demo](#live-demo)
- [Quick start](#quick-start)
- [Repository layout](#repository-layout)
- [How the results were tested](#how-the-results-were-tested)
- [Limitations](#limitations)
- Deeper docs: [architecture](docs/architecture.md), [method and maths](docs/method.md), [all results](docs/results.md), [reproducing everything](docs/reproduce.md)

## How it works

```mermaid
flowchart TB
    data[("Real trip data<br/>Brooklyn: 14 zones, 1,498 cars<br/>Shenzhen: 17 zones, 1,819 cars")]
    shifts["Demand-shift generator<br/>8 regimes: surge, collapse,<br/>drift, false spike, ..."]
    sim["RL4AMOD macroscopic simulator<br/>3-minute steps, 49 per episode<br/>+ rider queue with abandonment"]

    data --> sim
    shifts --> sim

    subgraph zones["Zone agents (one per zone)"]
        direction LR
        det["CUSUM shift detector<br/>Poisson, two-sided"]
        conf["Confidence weight<br/>likelihood ratio, prior 0.5"]
        fc["Blended forecast<br/>w·new + (1−w)·old"]
        det --> conf --> fc
    end

    subgraph coord["Coordinator"]
        direction LR
        lp["Queue-aware stochastic MPC<br/>time-expanded LP<br/>60 min ahead, 5 scenarios"]
        highs["HiGHS interior point<br/>greedy fallback on failure"]
        duals["Prices from the LP<br/>V: value of a car in a zone<br/>W: value of a waiting rider"]
        lp --> highs --> duals
    end

    sim -- "observed requests,<br/>idle cars, queues" --> zones
    zones -- "forecasts, alarms" --> coord
    coord -- "plan or prices<br/>(central, price-guided,<br/>event-triggered)" --> zones
    zones -- "serve riders,<br/>reposition empty cars" --> sim
    sim --> metrics["Profit, riders lost,<br/>wait times, coordinator calls"]
```

<details>
<summary><b>Show the detailed architecture</b> (the three layers and what passes between them)</summary>

```mermaid
flowchart TB
    subgraph env["Environment"]
        direction LR
        trips[("RL4AMOD city files<br/>zones, travel times, fares,<br/>historical demand profile")]
        gen["Demand generator<br/>Poisson draws × regime multiplier<br/>seed-controlled: rng(10000 + seed)"]
        sim["Macroscopic simulator<br/>vehicle balance per zone,<br/>trips and empty moves"]
        queue["Rider queue<br/>FIFO by age, oldest served first<br/>abandon with prob. p per step"]
        trips --> gen --> queue
        queue <--> sim
    end

    subgraph agents["Zone agents (one per zone)"]
        direction LR
        cusum["Poisson CUSUM<br/>up and down alarms"]
        lbl["Shift confidence<br/>log-odds from likelihood ratio"]
        blend["Forecast multiplier<br/>w·new + (1−w)·old"]
        serve["Local service<br/>serve own queue by price score"]
        cusum --> lbl --> blend
        blend ~~~ serve
    end

    subgraph coordinator["Coordinator"]
        direction LR
        scen["Scenario sampler<br/>5 demand paths, 20 steps"]
        qlp["Queue-aware LP<br/>cars, trips, backlog per scenario<br/>first step shared"]
        solver["HiGHS interior point<br/>60 s limit, greedy fallback"]
        dual["Dual prices<br/>V(zone), W(waiting rider)"]
        scen --> qlp --> solver --> dual
    end

    env -- "requests seen this step,<br/>idle and arriving cars" --> agents
    agents -- "zone forecasts,<br/>alarm flags" --> coordinator
    coordinator -- "serve and reposition plan,<br/>prices between calls" --> agents
    agents -- "serve riders,<br/>send empty cars" --> env
    env --> log[("Per-step log<br/>profit, served, lost,<br/>waits, decision time")]
```

More diagrams (one 3-minute step, a rider's life, when the coordinator is called, the demo, the experiment pipeline) are in [docs/architecture.md](docs/architecture.md).

</details>

**1. Waiting riders are part of the state.** Unserved riders do not vanish: each step a fraction `p` of everyone still
waiting gives up (`p = 0.3`, a mean patience of 10 minutes). The planner models that backlog directly,
`q(t+1) = (1 − p) · (q(t) + arrivals − served)`, and pays a cost for every rider-step of waiting. This single change
is where most of the drop in lost riders comes from (see [what we learned](#what-we-learned)).

**2. Each zone watches its own demand.** A two-sided Poisson CUSUM detector compares observed requests with the
historical profile and raises an alarm when the level has moved. Because alarms can be false, each zone keeps a
likelihood-ratio confidence `w` that the shift is real and reports `w · new level + (1 − w) · old level`.

**3. The coordinator plans an hour ahead.** A time-expanded linear program routes cars and serves riders over the next
20 steps across 5 sampled demand scenarios, with only the first step committed. HiGHS solves it in about half a second.

**4. Zones decide alone when they can.** The same LP produces prices: `V`, what an extra car is worth in each zone,
and `W`, what serving a waiting rider is worth. Between coordinator calls a zone scores every possible trip as
`fare − cost + V(destination) − V(own) + W(own)` and acts on its own.

### Four ways to run the coordinator

```mermaid
flowchart LR
    C["Central<br/>coordinator plans<br/>every step"]
    P["Price-guided agents<br/>coordinator every 3rd step,<br/>zones act on LP prices"]
    E["Event-triggered agents<br/>coordinator on any alarm<br/>or every 5th step"]
    L["Learned zone agents<br/>no coordinator at run time,<br/>imitation of the central planner"]
    C -- "fewer calls" --> P -- "calls only when needed" --> E -. "no calls" .-> L
```

| Mode | Coordinator calls | Profit vs central | Riders lost vs central |
|---|---:|---:|---:|
| Central | 100% of steps | 100% | reference |
| Event-triggered agents (Brooklyn) | 59.7% | 99.06% | +2.1% |
| Price-guided agents (Brooklyn) | 34% | 99.10% | +2.3% |
| Price-guided agents (Shenzhen) | 34% | 98.18% | −7.7% |
| Learned zone agents (Brooklyn) | none | 97.75% | +23.4% |

The per-step control loop, the LP, the demo server and the experiment pipeline are diagrammed in
[docs/architecture.md](docs/architecture.md).

## Results

### Every demand regime, two cities
![Change in riders lost versus the strongest baseline in each of the eight demand regimes, for Brooklyn and Shenzhen](docs/images/results_by_regime.png)

The strongest baseline uses the same detector and the same stochastic planner; it only leaves out the rider queue.
So this chart isolates what modelling the queue is worth. In Brooklyn every regime improves by 11% to 22%; in Shenzhen
seven of eight improve, and profit rises in all eight.

### Against the rule a dispatcher would write by hand
![Profit and riders-lost change versus the reactive rule, per regime and city](docs/images/vs_reactive.png)

The reactive rule sends idle cars toward where requests came from in the last nine minutes. Against it, the full
system earns 19.0% more and loses 20.5% fewer riders in Brooklyn, and earns 14.8% more and loses 41.6% fewer in Shenzhen.

### The price of autonomy
![Profit kept by each decentralised mode against how often it calls the coordinator](docs/images/autonomy.png)

### Robust to rider patience
![Riders lost and profit versus the strongest baseline as mean patience varies from 3 to 60 minutes](docs/images/patience.png)

The planner always assumes `p = 0.3`. When real riders are more or less patient, it still loses 13% to 21% fewer riders.
Profit dips slightly only when riders give up within about 4 minutes.

### One episode, minute by minute
![Riders lost over one Brooklyn surge episode for the five controllers](docs/images/surge_episode.png)

### What we learned
- **Look-ahead alone chases profit, not riders.** Planning ahead without the queue model raises profit by 19.7% over the
  reactive rule in a surge, yet loses 10.1% *more* riders. Look-ahead explains 98% of our profit gain but only 17% of
  the gain on riders lost; the queue model supplies the rest.
- **Stale service hurts more than stale repositioning.** Between coordinator calls, refreshing who gets served closes
  80% of the gap to central planning; refreshing where empty cars go closes 22%. That is why the zone agents keep
  serving decisions local.
- **Alarms beat timers, except when nothing happens.** At the same call budget, calling the coordinator on detector
  alarms loses 4.8% fewer riders than calling it on a fixed timer. In quiet regimes, where alarms are rare, the
  event-triggered mode calls too seldom and loses 19.8% more riders.

## Research extension (December 2026)

> This repository continues the hackathon project
> [pm2m1/queue-aware-fleet-mpc](https://github.com/pm2m1/queue-aware-fleet-mpc) as a single-author research paper. Everything above this section
> is the hackathon version, kept unchanged. This section covers what the research phase added: nine pre-registered studies,
> two propositions, a 6-page IEEE draft ([`paper/main.pdf`](paper/main.pdf)) and the code and data behind every number.
> Target venue: IEEE ITSC 2027.

### The research question

The hackathon showed that planning for the riders who are *already waiting* cuts riders lost by about 16% at no profit cost.
The research phase asked whether that result survives harder tests:

- **Stronger baselines.** Does it beat published learned agents in their own setting, and agents trained from scratch?
- **Recorded data.** Does it hold on recorded demand shocks, not only on synthetic ones?
- **Which waiting model.** When does the simple memoryless (geometric) waiting model suffice, and when does a deadline-aware cohort model win?
- **Theory.** Can the waiting model, and the decision of when zone agents should call the coordinator, be justified on paper?

### Hackathon version vs research version

| | Hackathon version (team of 3) | Research version (this extension) |
|---|---|---|
| Authors | Parth Mishra, Nirdesh Bhandari, Bibek Chaudhary | Parth Mishra; teammates acknowledged |
| Main claim | Queue-aware MPC loses fewer riders at no profit cost | Same, tested against published and retrained learned agents and on recorded NYC demand, with a regime map of waiting models |
| Waiting models planned for | Geometric backlog (p = 0.3) | + cohort-deadline planner (riders tracked by age), + "nobody waits" planner |
| Rider worlds in reported results | Geometric queue (main), deadline queue (robustness) | + no-queue world (RL4AMOD's own training world), deadline world crossed with every planner |
| Baselines | Reactive rule, equal distribution, stochastic MPC without backlog, own learned zone agents | + RL4AMOD's published SAC-GNN, + retrained A2C-GNN (Brooklyn), SAC-GNN and A2C-GNN (Shenzhen) |
| Demand shocks | 8 synthetic regimes | + 8 recorded Brooklyn evenings from NYC TLC trip records (Jan–Mar 2024) |
| Fleet-size studies | — (calibrated fleet) | Brooklyn ×1, ×1.5, ×2 and Shenzhen ×0.6, using the existing `--fleet-scale` option |
| Theory | — | Proposition 1 (waiting model), Proposition 2 (stale prices), both checked numerically |
| Evidence rules | Pre-specified tests on fresh seeds | Hashed pre-registration for every study, fresh seeds, seed-clustered bootstrap, fixed decision rule |
| Outputs | Code, live demo, video, deck | + 6-page IEEE draft, 3 trained checkpoints, statistics tables, a script that regenerates every number, raw episode files as a release |

### What changed in the architecture

New parts are drawn in blue; the rider worlds and fleet scaling existed in the hackathon simulator patches and are now used in new studies. Every hackathon component is reused unchanged: the new runners subclass or wrap the old
ones, and a `make_*` factory falls back to the hackathon policy factory for every controller it does not know.

```mermaid
flowchart TB
    subgraph DATA["Demand"]
        direction LR
        RL["RL4AMOD calibrated demand<br/>Brooklyn 14 zones, Shenzhen 17"]
        SYN["8 synthetic shock regimes"]
        TLC["NYC TLC HVFHV trips<br/>Jan-Mar 2024"] --> MULT["Recorded per-zone multipliers<br/>configs/nyc/"]
    end
    subgraph SIM["Simulator: RL4AMOD + simulator_patches"]
        direction LR
        G["Geometric rider queue<br/>p = 0.3"]
        D["Deadline rider queue<br/>6 min"]
        N["No-queue world"]
        FS["Fleet scaling<br/>x0.6 to x2"]
    end
    subgraph CTRL["Controllers"]
        direction LR
        R["Reactive rule"]
        S["MPC without backlog<br/>(strong baseline)"]
        Q["Queue-aware MPC<br/>+ CUSUM (ours)"]
        C["Cohort-deadline MPC<br/>mpc_lp_cohort.py"]
        NW["'Nobody waits' MPC<br/>p = 1"]
        Z["Dual-price<br/>zone agents"]
    end
    subgraph LEARN["Learned agents"]
        direction LR
        TRAIN["rl4amod_train.py<br/>SAC / A2C-GNN"] --> CK["checkpoints/"] --> AG["policies_rl4amod.py<br/>agent wrapper"]
        CK --> TL["rl4amod_testloop.py<br/>check vs equal distribution"]
    end
    subgraph RUN["Runners"]
        direction LR
        V9["run_v9<br/>(hackathon)"] --> V10["run_v10<br/>cohort arm"] --> V11["run_v11<br/>RL4AMOD agents"] --> V12["run_v12<br/>recorded NYC"]
    end
    subgraph OUT["Analysis"]
        direction LR
        AN["analyze_extension.py<br/>seed-clustered bootstrap"] --> ST["statistics/extension/<br/>paper/"]
    end
    DATA --> SIM --> RUN
    CTRL --> RUN
    LEARN --> RUN
    RUN --> OUT

    classDef new fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    class TLC,MULT,C,NW,TRAIN,CK,AG,TL,V10,V11,V12,AN,ST new
```

### How every study was run

```mermaid
flowchart TD
    P["Write the plan: arms, endpoint, decision rule, seeds<br/>decisions/*_plan.md"] --> H["Hash the plan and the code it depends on<br/>decisions/*.sha256"]
    H --> F["Check the seeds are fresh<br/>decisions/fresh_seed_check_*.txt"]
    F --> R["Run every arm on the same demand trace<br/>experiments/*_driver.sh"]
    R --> C["Check riders and vehicles are conserved<br/>and the LP never failed"]
    C --> A["Verify the hashes, then compute ratios of totals<br/>with 10,000 seed-clustered bootstrap resamples"]
    A --> V["Apply the pre-registered rule and report the result,<br/>whatever its sign"]
```

### Results

Plans and hashes: cohort study `decisions/cohort_plan.md`, SAC-GNN comparison `decisions/sac_plan.md`, fleet sweep
`decisions/fleet_plan.md`, retrained agents / "nobody waits" / Shenzhen ×0.6 `decisions/completion_plan.md`, recorded NYC
`decisions/nyc_plan.md`. All intervals are 95% percentile intervals from 10,000 bootstrap resamples of seeds (all regimes of a drawn seed kept
together). "Riders lost" is relative to the comparison arm; negative is better for the first-named arm.

| Study | What it tested | Result |
|---|---|---|
| Cohort-deadline planner (after Zhang et al. 2026), crossed with rider world and city | Does a deadline-aware waiting model beat the geometric one? | **Brooklyn, deadline world (primary):** cohort +2.14% [+1.80, +2.54] riders lost, equivalent within ±3%: geometric is enough. **Shenzhen, deadline world:** cohort −9.85% [−11.45, −8.18], better. Geometric world: cohort worse in both cities (+2.87%, +3.87%) |
| Fleet-size sweep, Brooklyn deadline world | Why the cohort model wins only sometimes | Cohort vs geometric, riders lost: +2.10% at ×1, −4.29% at ×1.5, −34.6% at ×2. It wins only with spare cars |
| Reverse test, Shenzhen ×0.6 | Same mechanism in a second city | Cohort advantage −9.85% at ×1 turns into a +2.51% [+2.33, +2.67] deficit at ×0.6. Pre-registered rule supported |
| "Nobody waits" planner (p = 1), deadline world | Cost of planning as if unserved riders vanish (RL4AMOD's τmax-style assumption) | +25.1% [+23.4, +26.8] more riders lost in Brooklyn, +24.9% [+23.2, +26.6] in Shenzhen, at −0.9% and −2.5% profit |
| RL4AMOD's published SAC-GNN, in its own setting (4-min steps, 20 steps) | Beat a published learned agent where it was trained | Ours vs SAC: −20.7% [−21.6, −19.8] riders lost, +7.7% [+7.3, +8.1] profit (queue world); −19.6%, +7.3% (no-queue world) |
| Retrained agents: A2C-GNN Brooklyn, SAC-GNN and A2C-GNN Shenzhen (10,000 episodes each) | Stronger and more learned baselines | Ours beats every agent in both worlds. vs SAC-GNN Shenzhen: −35.2% [−37.4, −33.5] riders lost, +10.0% [+9.6, +10.4] profit. Both A2C agents are no better than equal distribution |
| Recorded NYC demand: 8 Brooklyn evenings, TLC trips Jan–Mar 2024 | Does the gain hold on real shocks? | Ours vs strong baseline: −16.1% [−16.5, −15.7] riders lost, +0.13% [+0.06, +0.19] profit, holding on all 8 evenings. On the two real surges, look-ahead without the backlog is no worse than the reactive rule (+0.2%, +0.7%; both intervals span 0) |
| Proposition 1 | Theory for the geometric waiting model | Exact in conditional mean for exponential patience under any serving rule; fails for deadline patience (Monte Carlo: survival 0.700 under first-come, last-come and random service for exponential; 0.67–0.89 by rule for deadlines) |
| Proposition 2 | Theory for stale prices in the zone agents | Loss from stale duals arises only through a joint change of prices and resources: 0 violations in 166 perturbed LPs; demand changes misvalue a median 4.7–20% of plan value, vehicle changes at most 0.04%. This supports calling the coordinator on demand alarms |

#### Against learned agents

![Our planner against RL4AMOD's learned agents in each agent's native setting: (a) riders lost, (b) profit.](paper/fig_learned.png)

*Our planner against RL4AMOD's learned agents, in each agent's native setting: (a) riders lost, (b) profit. Brooklyn
SAC-GNN is RL4AMOD's published checkpoint; the other three were trained here with RL4AMOD's own loops and defaults.
Filled: queue world. Open: no-queue world, the agents' training world. Bars: 95% seed-clustered bootstrap intervals
(Brooklyn 10 seeds, Shenzhen 5, × 8 regimes).*

#### Recorded NYC evenings

<p align="center"><img src="paper/fig_nyc.png" alt="Change in riders lost on 8 recorded Brooklyn evenings: our planner vs the strong baseline, and the strong baseline vs the reactive rule." width="60%"></p>

*Recorded NYC evenings (Brooklyn, 19:00–21:30): change in riders lost for our planner vs the strong baseline (filled), and
for the strong baseline vs the reactive rule (open). Labels give the share of riders our planner loses. Bars: 95%
intervals over 10 seeds. Zones are rank-matched: the k-th busiest RL4AMOD region gets the k-th busiest TLC zone.*

#### Which waiting model, and when

![Cohort-deadline vs geometric planner by city and rider world: (a) riders lost, (b) profit.](paper/fig_cohort.png)

*Cohort-deadline vs geometric planner: (a) riders lost, (b) profit, per city and rider world. Grey band: the
pre-registered ±3% equivalence margin. Bars: 95% intervals (Brooklyn 10 seeds, Shenzhen 5, × 8 regimes).*

![Brooklyn deadline world as the fleet grows: cohort vs geometric planner.](paper/fig_fleet.png)

*Brooklyn deadline world as the fleet grows: cohort vs geometric planner in (a) riders lost and (b) profit. The share
of riders the geometric planner loses is under each fleet size. Bars: 95% intervals, 5 seeds × 8 regimes per point.*

### The two propositions, in plain words

- **Proposition 1 (when the waiting model is exact).** If each rider's patience is exponential and the platform picks
  whom to serve without knowing anyone's patience, then the expected number still waiting next step is exactly
  (1 − p) × (those left unserved now), whoever was served. That is the planner's backlog equation. With a hard deadline
  it breaks, because who is left waiting depends on their ages. This explains the cohort study's crossover.
- **Proposition 2 (when stale prices hurt).** A zone agent using the coordinator's last prices loses value only when
  prices and resources change together; for a fixed optimal basis the loss is zero. Demand shifts change prices,
  while vehicle drift barely does. So zone agents should call the coordinator when demand alarms fire, not on a clock.

Both are standard results (memoryless reneging; LP sensitivity). The contribution is what they imply for this planner.
Statements, proofs and checks: [`statistics/extension/PROPOSITIONS.md`](statistics/extension/PROPOSITIONS.md).

### New files in this extension

```text
policies/
├── mpc_lp_cohort.py          cohort-deadline LP: riders tracked by age, abandon at the deadline (K = 0 gives the no-queue LP)
├── policies_cohort.py        cohort planner wrapped like the hackathon planner (same detector, scenarios, solver)
└── policies_rl4amod.py       RL4AMOD SAC/A2C-GNN checkpoints as controllers; equal-distribution baseline
experiments/
├── run_v10.py                + cohort arm, backlog by age in the observation, LP solve-time stats
├── run_v11.py                + RL4AMOD agents, their native setting (--tstep 4 --tf 20 --t-shock 6)
├── run_v12.py                + recorded NYC evenings (scenario kind nyc_<date>)
├── rl4amod_train.py          trains SAC/A2C-GNN with RL4AMOD's own loops (PuLP for CPLEX), resumable
├── rl4amod_testloop.py       sanity check of an agent in RL4AMOD's own test loop against equal distribution
├── cohort_driver.sh, sac_driver.sh, fleet_driver.sh, rleval_driver.sh   resumable study drivers
└── analyze_extension.py      regenerates every table in statistics/extension/ from raw episode files
configs/
├── cohort/                   arms of the cohort, fleet and "nobody waits" studies
├── rl4amod/                  arms of the learned-agent studies (trained.json points at checkpoints/)
└── nyc/                      recorded multipliers, zone mapping, scores of every evening
decisions/                    every plan, its SHA-256 record and fresh-seed check (cohort, sac, fleet, completion, nyc)
statistics/extension/         result tables, training logs, propositions
checkpoints/                  A2C-GNN Brooklyn, SAC-GNN and A2C-GNN Shenzhen (best training episode)
paper/                        6-page IEEE draft: main.tex, refs.bib, figures, main.pdf
tests/test_lp_cohort.py       cohort LP checks, including equality with the no-queue LP at K = 0
```

### Reproducing the extension

Set up the hackathon environment first ([Quick start](#quick-start)). The learned-agent studies also need a
PyTorch environment with `torch_geometric`.

```bash
# Regenerate every table from the raw episode files (release v2.0-research)
gh release download v2.0-research --pattern raw_results_extension.zip
unzip raw_results_extension.zip -d RAW
python experiments/analyze_extension.py RAW statistics/extension

# Or rerun a study from scratch. The drivers read PY (planner environment), PYT (PyTorch environment)
# and RL4AMOD_DIR from the shell; each is resumable and writes one CSV per regime.
bash experiments/cohort_driver.sh OUT nyc_brooklyn D3      # cohort vs geometric, Brooklyn, deadline world
bash experiments/fleet_driver.sh OUT                       # fleet-size sweep
bash experiments/sac_driver.sh OUT                         # published SAC-GNN comparison
python experiments/rl4amod_train.py --algo sac --city shenzhen_downtown_west --episodes 10000 --out rltrain
touch rltrain/ckpt/SAC_shenzhen_downtown_west_best.pth.done   # marker the evaluation driver waits for
bash experiments/rleval_driver.sh rleval                   # evaluate retrained agents (reads ../rltrain/ckpt)
python experiments/run_v12.py --policies configs/nyc/arms.json --scenarios nyc_2024-02-14 \
  --seeds 3100-3109 --queue-p 0.3 --out OUT/nyc_2024-02-14.csv   # one recorded NYC evening
```

To use the retrained agents, copy `checkpoints/*.pth` into `$RL4AMOD_DIR/ckpt/`. The raw TLC trip files are not included
(about 1.4 GB). Their hashes are in `decisions/nyc_data.sha256`, and the derived multipliers are in `configs/nyc/`.

### Honest status

What holds:
- **Fewer riders lost at no profit cost.** Planning for waiting riders cuts riders lost by 8.6–16.5% against the same planner without a backlog, in two cities and on recorded NYC demand.
- **Learned baselines.** It beats every learned baseline tried, in their own setting.

What does not, or not yet:
- **"Look-ahead hurts riders" is synthetic-only.** It holds in synthetic surges. On the two real NYC surges it is a null.
- **NYC locations are rank-matched, not geographic.** RL4AMOD's regions have no published mapping to TLC zones.
- **Two of the learned baselines are weak.** Both A2C agents are no better than equal distribution, and A2C Brooklyn's training reward collapsed after about episode 6,000. Only the two SAC agents are serious baselines.
- **One simulator.** All results come from RL4AMOD's macroscopic model, with no congestion and no vehicle-level dispatch.
- **Small profit gains.** The gain over the strong baseline is +0.13% to +1.32%. The story is riders served, not profit.
- **No new method.** The method combines known parts: queue-aware MPC, CUSUM, LP duals. The novelty lies in the attribution, the crossed tests and the regime map.

### Paper and acknowledgements

The 6-page draft is [`paper/main.pdf`](paper/main.pdf) (source: [`paper/main.tex`](paper/main.tex),
[`paper/refs.bib`](paper/refs.bib)), written for IEEE ITSC 2027. The controller began as a team entry with Nirdesh
Bhandari and Bibek Chaudhary at the Optiver Perceptron Hackathon (IIT Bombay Techfest), and the research extension
builds on that shared code base. Simulator, city data and the published SAC-GNN agent:
[RL4AMOD](https://github.com/StanfordASL/RL4AMOD). Trip records: [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

## Live demo

<table>
  <tr>
    <td width="50%"><img src="docs/images/demo_light.png" alt="Demo board in the light theme: two maps, the riders-lost race and the over-time chart"></td>
    <td width="50%"><img src="docs/images/demo_dark_shenzhen.png" alt="Demo board in the dark theme on Shenzhen"></td>
  </tr>
  <tr>
    <td><img src="docs/images/demo_tour.png" alt="Guided tour, step 1, showing the result of the Brooklyn surge"></td>
    <td><img src="docs/images/demo_results.png" alt="End-of-episode results table for all five controllers"></td>
  </tr>
</table>

**[Open the demo in your browser](https://pm2m1.github.io/queue-aware-fleet-mpc/)**: it replays recorded simulator episodes for both cities, all eight
demand shifts and all five controllers, with the guided tour and the results table.

### Run it live on your own computer

The online demo replays recorded episodes. To simulate a **brand-new episode** yourself, on any seed, with all five
controllers streaming step by step (**Run live**), run the demo locally. Works on macOS and Linux; on Windows use WSL.

**1. Get the code and set it up** (once, a few minutes):

```bash
git clone https://github.com/pm2m1/queue-aware-fleet-mpc.git
cd queue-aware-fleet-mpc
bash setup.sh          # Python 3.11, the pinned packages and the simulator; ends with "SETUP OK"
```

**2. Start the demo:**

```bash
source env.sh
python -W ignore demo/server.py
```

**3. Open http://localhost:8007**, click **Run live**, type any seed and click **Run now**. Brooklyn takes about
30–60 seconds, Shenzhen several minutes. Press Ctrl+C in the terminal to stop the server.

Next time, only step 2 is needed, run from the `queue-aware-fleet-mpc` folder.

Pick any controller on each side, scrub through the episode, press **T** for a three-minute guided tour, **R** for the
results table, **C** to switch city and **D** for the dark theme. Details in [demo/README.md](demo/README.md).

## Quick start

Works on macOS (Intel or Apple Silicon) and Linux; on Windows use WSL.

```bash
git clone https://github.com/pm2m1/queue-aware-fleet-mpc.git
cd queue-aware-fleet-mpc
bash setup.sh          # Python 3.11 venv, pinned packages, RL4AMOD at commit 76bea1b, then a self-check
source env.sh          # in every new terminal
```

`setup.sh` ends with `SETUP OK: this machine reproduces the stored results.` after re-running two stored episodes.

Run a small experiment of your own:

```bash
python -W ignore experiments/run_v8.py \
  --policies configs/fix1r/fresh.json:reactive,final_qA \
  --scenarios surge --seeds 1400-1401 --queue-p 0.3 --jobs 2 --out my_runs/surge.csv
```

Run the tests:

```bash
for t in tests/test_*.py; do python -W ignore "$t" || echo "FAILED: $t"; done
```

## Repository layout

```text
queue-aware-fleet-mpc/
├── policies/            controllers: reactive rule, stochastic MPC, queue-aware MPC, zone agents
│   ├── mpc_lp_queue_v3.py    queue-aware time-expanded LP (HiGHS) with dual prices
│   ├── policies_v4.py        confidence-weighted planner (LBL) and event-triggered zone agents
│   ├── policies_oct.py       price-guided zone agents (policies_v8.py: rebuilt variant)
│   ├── policies_v5.py        learned decentralised zone agents
│   └── policies_trigger.py   timer-triggered control for the alarm-vs-timer test
├── detector/            Poisson CUSUM and BOCPD shift detectors
├── simulator_patches/   bridge to RL4AMOD: demand injection, rider queue, conservation fix
├── experiments/         episode runners, analysis scripts, figure scripts
├── configs/             every controller as a JSON spec (frozen per experiment)
│   ├── cohort/              cohort, fleet and "nobody waits" arms (research extension)
│   ├── rl4amod/             RL4AMOD learned-agent arms (research extension)
│   └── nyc/                 recorded NYC multipliers and zone mapping (research extension)
├── statistics/          computed results; each file is regenerated by one analysis script
│   └── extension/           research-extension result tables, training logs, propositions
├── decisions/           experiment plans and pass bars, with SHA-256 records written before the runs
├── demo/                offline web demo: page, server, recorded episodes, live simulation
├── tests/               LP parity, dual prices, queue edge cases, add-on equivalence
├── scripts/             environment self-check
├── docs/                architecture, method, results, reproduction, images
├── paper/               IEEE paper draft (LaTeX source, figures, PDF)
└── checkpoints/         RL4AMOD agents retrained for the paper extension
```

## How the results were tested

```mermaid
flowchart LR
    dev["Develop and tune<br/>on dev seeds only"] --> plan["Write the plan:<br/>hypothesis, seeds,<br/>pass bars, analysis"]
    plan --> hash["SHA-256 of plan,<br/>configs and code"]
    hash --> run["Run on fresh seeds<br/>never seen before"]
    run --> raw[("raw_results/<br/>per-step CSVs")]
    raw --> stats["Analysis script<br/>paired by seed,<br/>CIs, Holm/Bonferroni"]
    stats --> out["statistics/*.json<br/>pass or fail,<br/>reported either way"]
```

- **Fresh seeds.** Tuning used development seeds; every reported test runs on seed ranges used nowhere else
  (for example 600–649 for the 50-seed Brooklyn test).
- **Paired comparisons.** All controllers in a test see the identical demand trace for a given seed; the seed is the unit of analysis.
- **Fixed before running.** Each test's plan, pass bars and code were hashed into `decisions/` before its results
  existed. Multiple comparisons are corrected (Bonferroni for the co-primary tests, Holm for secondary ones).
- **Failures are kept.** Seven pre-specified checks failed; each is listed with its numbers in [docs/results.md](docs/results.md#what-did-not-pass).
- **Recomputable.** All 16 files in `statistics/` regenerate from the raw episode data with one command each
  ([docs/reproduce.md](docs/reproduce.md)).

## Limitations

- The simulator is macroscopic: cars move between zones with fixed travel times; there is no street-level routing.
- Zone maps in the demo are laid out by travel time, because the city files contain no coordinates.
- Learned zone agents keep 97.75% of central profit but lose 23.4% more riders, well past the 10% target.
- Price-guided agents in Shenzhen keep 98.18% of central profit, below the 99% target, while losing 7.7% fewer riders.
- Over a 12-hour day the planner loses 15.7% fewer riders, but its profit edge does not last: +$1,360 in the first three-hour block, −$824 in the last.
- Results for rider patience use a geometric (memoryless) model; a fixed-deadline model gives 18.7% to 22.5% fewer lost
  riders, but other patience distributions were not tested.

## Acknowledgements

Simulator and city data: [RL4AMOD](https://github.com/StanfordASL/RL4AMOD) (Stanford Autonomous Systems Lab), used at
commit `76bea1b` with the small patch layer in `simulator_patches/`. LPs are solved with
[HiGHS](https://highs.dev) through SciPy.

## Contributions

Planned, designed, implemented and debugged by Parth Mishra, written with the help of AI tools.
The project began as a three-person team entry (with Nirdesh Bhandari and Bibek Chaudhary) at the Optiver Perceptron Hackathon 2026, where it was a finalist.

## License

[MIT](LICENSE)
