# Queue-Aware Fleet MPC

**Keeping a ride-hailing fleet in the right places when demand shifts without warning, and counting the riders who give up waiting.**

> **Research version.** This repository extends the hackathon project [pm2m1/queue-aware-fleet-mpc](https://github.com/pm2m1/queue-aware-fleet-mpc)
> into a research paper ([`paper/main.pdf`](paper/main.pdf)). The hackathon material below is unchanged; the new studies, figures and
> code are in [Research extension (December 2026)](#research-extension-december-2026).
>
> **Phase 1 (ITSC 2027):** Proposition 3, three new pre-registered studies and a 5-page ITSC draft are in
> [Phase 1: ITSC 2027 studies](#phase-1-itsc-2027-studies-december-2026).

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
- [Phase 1: ITSC 2027 studies (December 2026)](#phase-1-itsc-2027-studies-december-2026): Proposition 3, geographic Brooklyn, SUMO, offline RL, rider metrics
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

## Phase 1: ITSC 2027 studies (December 2026)

> Everything above this section is unchanged. This section adds what the second research phase produced: one new
> proposition, three new pre-registered studies (5, 6, 7), rider-centric metrics, an exploratory patience sweep for a
> follow-up paper, and a shorter IEEE ITSC 2027 draft ([`paper/itsc/main.pdf`](paper/itsc/main.pdf)). The raw episodes are
> attached to release [`v3.0-itsc`](https://github.com/pm2m1/queue-aware-fleet-mpc-research/releases/tag/v3.0-itsc).
> Target: IEEE ITSC 2027 (deadline 1 March 2027).

### What Phase 1 asked

The research extension above left one open question. In synthetic surges on RL4AMOD Brooklyn, look-ahead without a
backlog lost about 10% **more** riders than the hand-written reactive rule. On the two real NYC surges it was a null.
Phase 1 asked four things:

- **Why?** When does profit-seeking look-ahead cost riders, and can that be predicted before running anything? (Proposition 3)
- **Real geography.** Does the result hold on a Brooklyn built from real TLC zones, real 2024 fares and 40 recorded evenings? (Study 5)
- **Vehicles, not flows.** Does the rider gain survive a vehicle-based traffic simulator? (Study 6, SUMO)
- **Stronger baselines.** Does it beat offline RL agents trained on RL4AMOD's own data, and how far is it from a perfect forecast? (Study 7)

### Phase 1 at a glance

![Phase 1 summary: riders lost and profit for eight pre-registered comparisons across Studies 5, 6 and 7.](docs/images/phase1_summary.png)

*Riders lost (a) and profit (b), first-named arm vs second. Every comparison is pre-registered and run on fresh seeds.
Study 5 intervals resample evenings (40 evenings × 5 seeds); Study 6 and 7 intervals resample seeds (10,000 resamples,
ratio of totals). Open marker: the CQL agent, which scored below equal distribution in RL4AMOD's own test loop, so the
win against it carries no weight.*

| Study | What it tested | Result | Verdict |
|---|---|---|---|
| **5. Geographic Brooklyn, 40 recorded evenings** (Apr 2024 – Dec 2025) | Ours vs no-wait look-ahead, all evenings | **−17.2%** [−18.2, −16.4] riders lost, **−2.3%** [−2.9, −1.9] profit. Fewer riders lost on all 40 evenings | Rider gain supported. Profit non-inferiority (−0.5%) **failed** |
| | No-wait vs reactive, 23 surge evenings (Prop. 3 prediction) | **−29.7%** [−32.6, −26.9] riders lost, +20.1% profit. Look-ahead lost fewer riders on every evening | Registered prediction ("look-ahead will not lose more") **held** |
| | Ours vs reactive, all evenings | −42.7% [−45.5, −39.9] riders lost, +18.7% profit | Secondary |
| **6. SUMO LuST Luxembourg**, 50 cars per region | Ours vs no-wait look-ahead | **−18.5%** [−19.9, −17.1] riders lost (17.4% vs 21.4% of requests), **−0.97%** [−1.29, −0.68] profit | Rider gain **replicates** |
| | Ours vs equal distribution / reactive | −15.6% / −14.5% riders lost, +12.0% / +14.6% profit | Secondary |
| | Surge regime only, ours vs no-wait | −9.6% riders lost, +0.38% profit | Secondary |
| **7. Stronger baselines**, RL4AMOD Brooklyn, queue world (no-queue world in brackets) | Ours vs offline IQL | −30.2% [−31.1, −29.3] riders lost, +5.3% profit (−30.9%, +6.6%) | Ours beats IQL |
| | Ours vs published SAC-GNN | −20.9% [−22.3, −19.6], +7.7% (−19.7%, +7.1%) | Ours beats SAC-GNN |
| | Ours vs offline CQL | −30.5%, +28.8% (−33.3%, +38.4%) | Weak baseline, no weight |
| | Gap to a perfect-forecast oracle | Ours leaves 25.9% [23.5, 28.9] of the reactive rule's riders-lost gap to the oracle open (23.6% without a queue), so it closes about 74% (76%) | Reported, not a test |

IQL is a real baseline: in RL4AMOD's own test loop it earns $56,861 against $50,392 for equal distribution (10 of 10
wins), more than the published SAC-GNN. CQL, trained with the same defaults, earns $42,881 there (0 of 10 wins).

### Proposition 3: when look-ahead costs riders

Think of one planning period in which there are more requests than car-minutes. A planner that maximises profit and
treats unserved riders as gone fills its capacity with the trips that earn most **per car-minute**. If those are the long
trips, it serves fewer riders than a rule that serves everyone in proportion: a long trip uses the car-minutes of several
short ones. If short trips earn more per minute, the effect reverses.

- **(a)** If net margin per car-minute rises with trip time (and capacity binds), the profit-optimal plan serves the
  fewest riders of any plan that uses the full capacity. For two trip classes the shortfall is exactly
  (1 − φ) λ_B (τ_B / τ_A − 1).
- **(b)** Pricing waiting riders (wait cost κ, retention 1 − p) adds w = κ(1 − p)/p to every rider served. Above a
  threshold that depends only on fares and trip times, the plan serves shortest trips first. This is a single-period
  surrogate, not derived from the multi-period LP.
- **(c)** If margin per car-minute falls with trip time, look-ahead does not cost riders.

These are sufficient conditions, not an "if and only if". The proposition itself is a fractional-knapsack argument; the
contribution is the planner-level statement and the pre-registered test. The sign of the rank correlation between trip
time and margin per car-minute is used as a one-number proxy:

| Scenario | Fares | corr(trip time, margin per minute) | Predicted effect of look-ahead on riders when capacity binds |
|---|---|---:|---|
| RL4AMOD Brooklyn | 2013-style taxi fares | +0.19 | costs riders |
| RL4AMOD Shenzhen | RL4AMOD fares | +0.14 | costs riders |
| Geographic Brooklyn | 2024 ride-hail fares (base charge, falling per-minute rate) | **−0.50** | does not cost riders |

The prediction for the geographic Brooklyn was written into [`decisions/geo_plan_amendment1.md`](decisions/geo_plan_amendment1.md)
and hashed before any of its counts or runs. It held strongly (look-ahead lost 29.7% fewer riders on surges).

How strong is the support? Honestly, partial. On RL4AMOD's own fares (positive correlation) look-ahead lost more riders
only in the synthetic surge (+10.1%) and shock + drift (+14%) regimes. Over all eight synthetic regimes it lost 3.3%
fewer, and over the 8 rank-matched NYC evenings 6.8% [−7.8, −5.9] fewer. That fits "the penalty appears when capacity
binds", but the confirming case is one network that also differs in geography, fleet and demand. A controlled test
(the same geographic Brooklyn with the fare table's sign flipped) is the next step.

**Prior work.** Trip-length selection driven by revenue is known on the driver side:
- taxi drivers who see destinations shift toward longer trips ([Wang, Wu & Zhu 2019](https://doi.org/10.1287/mksc.2019.1187));
- airport drivers decline low-earning trips in FIFO queues ([Castro et al. 2022](https://doi.org/10.1145/3490486.3538353));
- per-minute surge payments make drivers reject trips by length ([Garg & Nazerzadeh 2022](https://doi.org/10.1287/mnsc.2021.4058)).

Those papers study individual drivers and fix incentives through pay or queue design. Proposition 3 is the analogue for a
central planner, where no driver chooses. Statement, proof and checks:
[`statistics/extension/PROPOSITION3.md`](statistics/extension/PROPOSITION3.md) (5,000 random instances, no violation;
the two-class formula is exact to 1e-14).

### Study 5: the geographic Brooklyn and 40 recorded evenings

The RL4AMOD Brooklyn has no published mapping to real NYC zones, so Study 4 had to rank-match regions. Study 5 builds a
Brooklyn from scratch:

- **Regions.** The 61 Brooklyn TLC taxi zones, grouped into 14 contiguous regions by connectivity-constrained Ward clustering.
- **Demand, fares, times.** Region-pair demand, median fares and median trip times from intra-Brooklyn high-volume
  for-hire requests, January–March 2024, 19:00–23:00.
- **Fleet.** 1,904 cars (14 × 136, rounded up from 1,900, the smallest multiple of 100 at which plain look-ahead loses at most
  11% of riders without shocks, RL4AMOD Brooklyn's level; [`configs/geo/fleet_calibration.txt`](configs/geo/fleet_calibration.txt)).
- **Evenings.** All 640 evenings of April 2024 – December 2025 were scored by how far each region's demand moved from its
  usual level. The 40 most disrupted were kept: 23 surges (New Year's Eves, Halloweens and others) and 17 others (mostly
  slumps such as Christmas Day).
- **Runs.** 40 evenings × 5 fresh seeds × 3 arms = 600 episodes, no solver failure.

<p align="center"><img src="paper/itsc/fig_geo.png" alt="Per-evening change in riders lost on 40 recorded evenings: (a) our planner vs no-wait look-ahead, (b) no-wait look-ahead vs the reactive rule; surge evenings and other evenings marked separately." width="60%"></p>

*Each dot is one recorded evening (ratio of totals over 5 seeds), sorted by the share of riders our planner loses.
(a) Our planner vs no-wait look-ahead: fewer riders lost on all 40 evenings. (b) No-wait look-ahead vs the reactive rule:
fewer riders lost on all 40, as Proposition 3 predicts for these fares. Negative is better for the first-named arm.*

What changed compared with RL4AMOD's Brooklyn: with long trips no longer the most profitable, keeping waiting riders now
costs profit (−2.3%). The wait cost κ = $4 is an operator's choice; the trade-off curve over κ has not been run yet.

### Rider-centric metrics

Riders lost is one number. These add the tail, the worst-served area, and how fast the queue clears
([`experiments/rider_metrics.py`](experiments/rider_metrics.py)).

| Setting | Arm | Riders lost | P95 wait (min) | Gini of regional loss | Worst region lost | Recovery (steps) |
|---|---|---:|---:|---:|---:|---:|
| Geographic Brooklyn, 40 evenings | **ours** | **20.9%** | **4.1** | 0.25 | **26.6%** | – |
| | no-wait | 25.2% | 5.3 | 0.30 | 35.4% | – |
| | reactive | 36.4% | 6.5 | 0.24 | 50.0% | – |
| Study 7, queue world (4-min steps) | **ours** | **16.1%** | **5.45** | 0.40 | 54.8% | 9.0 |
| | oracle (perfect forecast) | 15.2% | 5.5 | 0.42 | 61.8% | 7.7 |
| | reactive | 18.9% | 5.8 | 0.39 | 61.1% | 8.7 |
| | SAC-GNN | 20.4% | 6.4 | 0.50 | 49.4% | 8.3 |
| | IQL | 23.1% | 6.55 | 0.55 | 79.2% | 7.9 |
| | CQL | 23.2% | 9.35 | 0.38 | 78.8% | 8.0 |
| | equal distribution | 25.9% | 6.6 | 0.39 | 47.0% | 7.6 |

Where ours does **not** win:
- **Recovery is the slowest.** It takes 9.0 steps for the waiting queue to return within 10% of its no-shock level,
  against 7.6–8.7 for the others. It keeps riders waiting instead of losing them, so the queue stays longer.
- **Equity is not better.** Its Gini of regional loss rates is about the reactive rule's in both settings. In Study 7 its
  worst region loses 54.8% of riders, more than equal distribution (47.0%) or SAC-GNN (49.4%).

### Study 6: vehicle-based replication in SUMO

- **Scenario.** RL4AMOD's mesoscopic SUMO scenario of Luxembourg (LuST): individual vehicles on queue-based road links,
  8 regions, 07:00–09:00, one-minute decisions. Riders leave after 10 min of waiting.
- **Design.** 4 controllers × 3 regimes (stationary, ×3 surge in two regions, ×0.25 collapse) × fresh seeds 3300–3304.
  The primary fleet of 50 cars per region was fixed on a development seed, where no-wait look-ahead lost 10.0% of riders
  under stationary demand ([`decisions/sumo_plan_amendment1.md`](decisions/sumo_plan_amendment1.md)).
- **Execution.** All 120 runs ran in Docker (linux/amd64, SUMO 1.20.0, the version RL4AMOD's code expects). SUMO 1.29 was
  tried first and rejected before any study run: on the same test it lost 560 riders instead of 117. A Docker test
  matched the cloud run exactly (2,037 requests, 1,920 served, 117 lost, profit 19,752.597). Every planner step solved in
  time (0 solver failures, 2.1–4.8 s per step).
- **The crash.** At RL4AMOD's default 90 cars per region, 21 of 60 runs crashed: SUMO 1.20 segfaults after repeated
  "No route for vehicle" warnings on one unreachable road edge (`--32698#0`) of the published scenario. The crash is
  deterministic per seed and was reproduced natively on x86. It is **uneven by arm**: ours 5 (all in the surge), no-wait 1,
  equal distribution 5, reactive 10. That setting is reported only on the 5 seed × regime cells where all four arms
  finished ([`statistics/extension/sumo_lust_completeness.csv`](statistics/extension/sumo_lust_completeness.csv)). Full
  record: [`decisions/sumo_note_runtime.md`](decisions/sumo_note_runtime.md).

### Exploratory: is planning patience a performative parameter? (NeurIPS track)

Not pre-registered, development seeds 1–3 only. The planner's patience parameter p is fitted from abandonments, but
which riders get the chance to abandon depends on the plan that p produces. Refitting after each deployment converges to
a self-consistent value p_PS that need not be the value p_PO that gives the best decisions
([`decisions/dfl_design.md`](decisions/dfl_design.md), [`experiments/analyze_dflx.py`](experiments/analyze_dflx.py)).

| True rider world | Regime | Best planning p (objective J) | Refit fixed point p_PS | J lost at p_PS |
|---|---|---:|---:|---:|
| geometric p = 0.1 | stationary / surge | 0.1 / 0.1 | 0.10 / 0.10 | 0% / 0% |
| geometric p = 0.3 | stationary / surge | 0.45 / 0.2 | 0.30 / 0.30 | 0.07% / 0.84% |
| geometric p = 0.6 | stationary / surge | 0.6 / 0.3 | 0.60 / 0.60 | 0% / 0.69% |
| 6-min deadline | stationary / surge | 0.3 / 0.1 | 0.12 / 0.16 | 0.81% / 1.43% |

J = profit − $4 × waiting rider-steps, realised in the true world. The effect has the expected sign but is about 1% of
the objective. Under surge, the best planning p is about half the true p in 3 of 4 worlds. Verdict: weak go, re-assessed
in mid-March 2027. Any claim needs its own pre-registration on fresh seeds.

### How Phase 1 plugs into the pipeline

New parts are drawn in blue. As before, every earlier runner and controller is reused unchanged.

```mermaid
flowchart TB
    subgraph DATA["Demand and scenarios"]
        direction LR
        RL["RL4AMOD Brooklyn"]
        HV["NYC TLC HVFHV trips<br/>2024-2025"] --> GEO["Geographic Brooklyn<br/>configs/geo/"]
        LUST["RL4AMOD SUMO LuST<br/>Luxembourg"]
    end
    subgraph CTRL["Controllers"]
        direction LR
        Q["Queue-aware MPC (ours)"]
        NW["No-wait look-ahead"]
        R["Reactive / equal distribution"]
        OR["Hindsight oracle<br/>policies_oracle.py"]
        OFF["Offline IQL / CQL<br/>rl4amod_offline.py"]
        SAC["Published SAC-GNN"]
    end
    subgraph RUN["Runners"]
        direction LR
        V12["run_v12"] --> V13["run_v13<br/>geographic Brooklyn"] --> V14["run_v14<br/>+ oracle arm"]
        SB["sumo_bridge.py"] --> RS["run_sumo.py"]
    end
    subgraph OUT["Analysis"]
        direction LR
        AE["analyze_extension.py<br/>study5/6/7"] --> ST["statistics/extension/"]
        RM["rider_metrics.py"] --> ST
        DF["analyze_dflx.py<br/>exploratory"] --> ST
        ST --> P["paper/itsc/"]
    end
    P3["Proposition 3<br/>fare-table prediction"] -. registered before Study 5 .-> AE
    DATA --> RUN
    CTRL --> RUN
    RUN --> OUT

    classDef new fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    class HV,GEO,LUST,OR,OFF,V13,V14,SB,RS,AE,RM,DF,P,P3 new
```

### New files in Phase 1

```text
policies/policies_oracle.py         hindsight reference: the queue-aware LP fed the realised future demand
experiments/
├── run_v13.py                      run_v12 + the geographic Brooklyn and its recorded multipliers
├── run_v14.py                      run_v13 + the oracle arm (Study 7)
├── rl4amod_offline.py              trains RL4AMOD's IQL / CQL with its own loops and defaults (PuLP for CPLEX), resumable
├── sumo_bridge.py, run_sumo.py     our controllers inside RL4AMOD's SUMO environment (Study 6)
├── rider_metrics.py                P95 wait, zone Gini, worst zone, recovery time from stored episodes
├── analyze_dflx.py                 exploratory patience sweep (NeurIPS track)
└── phase1/run_phase1.sh            resumable runner for every Phase 1 lane; *_cmds.txt hold the exact commands
configs/geo/                        geographic Brooklyn: zones → regions, fares, travel times, multipliers, evening scores
configs/strong/                     Study 7 arms (pass A without CQL, pass B CQL only)
configs/dfl/                        exploratory sweep grid
decisions/                          geo, sumo and strong plans, amendments, hashes, fresh-seed checks, SUMO runtime note
statistics/extension/               geo_recorded*.csv, sumo_lust*.csv, strong_baselines.csv, rider_metrics*.csv,
                                    dflx_exploratory*.csv, PROPOSITION3.md
paper/itsc/                         ITSC 2027 draft: main.tex, prop3.tex, refs.bib, figures, main.pdf
docs/images/phase1_summary.png      the summary figure above
```

### Reproducing Phase 1

```bash
# 1. Regenerate the tables from the raw episodes (studies 1-4 need the v2.0-research files too)
gh release download v2.0-research --pattern raw_results_extension.zip
gh release download v3.0-itsc --pattern 'raw_results_*.zip'
for z in raw_results_*.zip; do unzip -o "$z" -d RAW; done
# RAW must now hold runs_geo/, runs_sumo/, runs_strong/ and runs_strong_cql/ beside the earlier folders
python experiments/analyze_extension.py RAW statistics/extension
python experiments/analyze_dflx.py RAW/runs_dflx statistics/extension/dflx_exploratory.csv

# 2. Or rerun from scratch (resumable; each lane skips work that already exists)
git clone https://github.com/StanfordASL/RL4AMOD && (cd RL4AMOD && git checkout 76bea1b)
export REPO=$PWD RL4AMOD_DIR=$PWD/../RL4AMOD OUT=$PWD/../phase1_out PY=$(which python) JOBS=8
bash experiments/phase1/run_phase1.sh geo        # Study 5: 600 episodes
bash experiments/phase1/run_phase1.sh iql        # train IQL + RL4AMOD test loop
CQL_THREADS=8 bash experiments/phase1/run_phase1.sh cql   # train CQL (about 11 h on 15 cores)
bash experiments/phase1/run_phase1.sh eval       # Study 7 pass A (all arms but CQL)
bash experiments/phase1/run_phase1.sh evalcql    # Study 7 pass B (CQL only)
bash experiments/phase1/run_phase1.sh sumo       # Study 6: run inside a linux/amd64 container with SUMO 1.20.0
```

For Study 6 use SUMO 1.20.0 (`eclipse-sumo`, `traci`, `sumolib` 1.20.0). On macOS the 1.20 wheel does not load, so the
runs here used a `linux/amd64` Docker image with Python 3.11, SUMO 1.20.0, torch 2.15.0 (CPU) and torch_geometric
2.8.1; the exact package versions are listed in [`decisions/sumo_note_runtime.md`](decisions/sumo_note_runtime.md).
Do not use SUMO 1.29: it changes the results.

### Honest status after Phase 1

What holds:
- **Fewer riders lost than look-ahead without a backlog** in every setting tried: two RL4AMOD cities, rank-matched and
  geographic recorded NYC, and a vehicle-based SUMO model (−8.6% to −18.5%).
- **Beats every serious learned baseline tried**, including offline IQL trained on RL4AMOD's own data.
- **The look-ahead puzzle has an explanation** that predicted the sign on a new network before the run.

What does not, or not yet:
- **Not free everywhere.** Profit +0.3% on RL4AMOD Brooklyn, but −2.3% on the geographic Brooklyn (pre-registered
  non-inferiority failed) and −0.97% in SUMO.
- **Proposition 3 is a sufficient condition with partial support.** The correlation is a proxy, and the clean
  confirmation is on one network. The fare-flip control has not been run.
- **Equity and recovery are not wins.** See the rider-metrics table.
- **SUMO covers one city, three regimes, five seeds**, and the default fleet setting crashes unevenly by arm.
- **The learned agents use RL4AMOD's defaults and never see the backlog.**
- **The method is assembled from known parts.** The contribution is the condition, the attribution and the
  pre-registered tests.

### ITSC paper status

[`paper/itsc/main.pdf`](paper/itsc/main.pdf) (source [`paper/itsc/main.tex`](paper/itsc/main.tex),
[`paper/itsc/prop3.tex`](paper/itsc/prop3.tex), [`paper/itsc/refs.bib`](paper/itsc/refs.bib)) is a complete 5-page
draft that has been through one independent critical read. Still to do before 1 March 2027: the fare-flip control for
Proposition 3, a κ sweep (profit–riders trade-off), and a learned-agents figure that shows IQL. Same authorship as
above: Parth Mishra, with thanks to hackathon teammates Nirdesh Bhandari and Bibek Chaudhary.

## Phase 1, completed: fare-flip control, κ sweep, bonus baseline, SUMO rerun (December 2026)

> Everything above this section is unchanged. This section finishes Phase 1. It adds Study 8 (three pre-registered
> parts on the macro simulator) and Study 6b (a registered rerun of the SUMO study on fresh seeds), and it replaces the
> "Still to do" list under *ITSC paper status* above: all three items there are now done. The ITSC draft
> ([`paper/itsc/main.pdf`](paper/itsc/main.pdf)) is 6 pages and includes everything below. The raw runs are attached to
> release [`v3.1-phase1b`](https://github.com/pm2m1/queue-aware-fleet-mpc-research/releases/tag/v3.1-phase1b).

### What was still open

Phase 1 left three weak points, all raised by an independent critical read of the draft:

- **Proposition 3 was tested only across two different networks**, so fares, geography and demand changed together.
  The clean test is to change only the fares.
- **The wait cost κ = $4 was one point.** How much rider gain does each dollar of profit buy, and is any of it free?
- **The strongest simple rival was missing:** no-wait look-ahead that just values each served rider more.

Plus one engineering gap: **SUMO crashed** in 21 of 60 runs at RL4AMOD's default fleet.

### Phase 1 completion at a glance

| Study | What it tested | Result | Verdict |
|---|---|---|---|
| **8a. Fare flip**, geographic Brooklyn, 23 surge evenings × 5 seeds, both fare tables (690 episodes) | Registered prediction: with fares that reward long trips per minute, no-wait look-ahead loses **more** riders than the reactive rule | No-wait vs reactive **−9.7%** [−11.9, −7.7] riders lost, +10.5% profit (original fares −29.8%) | Prediction **refuted** |
| | Did the fares move look-ahead the predicted way? | Riders lost, no-wait / reactive: 0.70 → 0.90. Log change **+0.25** [0.23, 0.27]. Served trips 3.6 → 0.9 min shorter than reactive's | Direction **supported** |
| **8b. κ sweep**, 40 evenings × 2 seeds, κ ∈ {0, 1, 2, 4, 8, 16}, both fare tables (1,280 episodes) | Price of the rider gain; smallest κ with fewer riders lost at no profit loss | κ = 0: **−3.8%** [−4.6, −3.1] riders lost at **+0.09%** profit (flipped fares −2.0%, +0.04%). Jump under flipped fares between κ = 2 and κ = 4 | Free gain at κ = 0 on **both** fare tables |
| **8c. Served-rider bonus** (+$4 per served rider), 840 episodes | Ours vs the bonus baseline | RL4AMOD Brooklyn **−7.9%** [−8.2, −7.7] riders lost, **+0.25%** [0.20, 0.29] profit. Geographic Brooklyn −5.9% riders lost, −1.4% profit | **Ours beats it** on RL4AMOD Brooklyn; **no clear winner** on the geographic Brooklyn |
| **6b. SUMO rerun**, fresh seeds 3600–3604, 300 runs, 50 cars per region | Ours vs no-wait, deadline / geometric rider world | **−14.3%** [−15.1, −13.7] / **−13.3%** [−13.8, −12.8] riders lost; profit −0.36% / −1.06% | Rider gain **replicates** on fresh seeds |
| | Gap to the oracle | Ours closes 85% / 89% of the reactive rule's riders-lost gap to the oracle | Reported, not a test |
| | Crash fix (S6b1: "every run finishes") | 10 of 150 runs at 90 cars per region still crashed, all in the surge | **Failed** |

All simulator checks passed except one: 0 failed episodes in 8a and 8c, and 1 solver failure in 1,280 episodes of 8b
(that cell dropped, as registered). Riders and vehicles were conserved to 2·10⁻¹² ([`statistics/extension/study8_gates.csv`](statistics/extension/study8_gates.csv)).

### Study 8a: changing only the fares

The fare table of the geographic Brooklyn was replaced by `a·τ^1.2` per region pair, with `a` set so that the
demand-weighted mean fare over all trips stays at $14.73 (inter-region trips alone go from $17.44 to $18.55; short
intra-region trips get cheaper) ([`configs/geo/fare_flip_usd.csv`](configs/geo/fare_flip_usd.csv)). Demand,
travel times, fleet, evenings and seeds are the same. Margin per car-minute now rises with trip time everywhere:

| Scenario | Spearman (τ, margin per minute), off-diagonal OD pairs | Demand-weighted |
|---|---|---|
| RL4AMOD Brooklyn | +0.19 | +0.62 |
| RL4AMOD Shenzhen | +0.14 | +0.13 |
| Geographic Brooklyn, real 2024 fares | −0.50 | −0.55 |
| Geographic Brooklyn, flipped fares | +1.00 | +1.00 |

Source: [`statistics/extension/fare_correlation.csv`](statistics/extension/fare_correlation.csv), computed by
[`experiments/fare_correlation.py`](experiments/fare_correlation.py). The number the paper uses is the unweighted one;
both have the same sign in every scenario.

**What happened.** Look-ahead still lost fewer riders than the reactive rule (−9.7%), so the registered sign
prediction was refuted. But the fares pushed it exactly the way Proposition 3 says: relative to the reactive rule its
riders lost rose by 29% [26, 31], and its advantage in short trips nearly vanished. On this network look-ahead's better
repositioning presumably outweighs the composition penalty.

**The price under flipped fares.** Our default planner (κ = $4) lost 30.5% fewer riders than no-wait look-ahead but
earned 14.3% [−16.4, −12.5] less, and 5.3% [−8.0, −3.0] less than the reactive rule
([`statistics/extension/study8_fareflip.csv`](statistics/extension/study8_fareflip.csv)).

**Why the comparison is softer than planned.** The reactive rule serves waiting riders through RL4AMOD's fare-ordered
matching, in this and every earlier study, so it is a fare-greedy myopic rule and never the proportional service of
Proposition 3. Under the flipped fares it also favours long trips. A registered check assumed the reactive rule would be
unaffected by fares. It moved by up to 157 riders in one evening-seed (0.04% in total), so that premise was wrong.
This was written down and pushed as
[`decisions/study8_plan_amendment2.md`](decisions/study8_plan_amendment2.md) before the main test was computed.

### Study 8b: the price of keeping riders

![Profit vs riders lost as the wait cost κ varies, under real and flipped fares.](statistics/extension/fig_kappa.png)

*Profit vs riders lost relative to no-wait look-ahead, geographic Brooklyn, 40 recorded evenings, seeds 3510–3511, as
our planner's wait cost κ varies: (a) real 2024 fares, (b) flipped fares. The reactive rule uses the same seeds; the
served-rider bonus point (panel a) comes from Study 8c, seeds 3520–3524. Bars: 95% evening-bootstrap intervals. Panel
(b) uses the 79 evening-seed cells where every arm finished.*

| κ ($ per rider-step) | Real fares: riders lost | Real fares: profit | Flipped: riders lost | Flipped: profit |
|---|---|---|---|---|
| 0 | −3.8% | +0.09% | −2.0% | +0.04% |
| 1 | −11.8% | −0.63% | −7.3% | −0.69% |
| 2 | −15.0% | −1.33% | −11.6% | −1.90% |
| 4 (default) | −17.4% | −2.30% | −31.0% | −10.5% |
| 8 | −18.7% | −3.29% | −36.4% | −14.8% |
| 16 | −19.2% | −4.22% | −37.1% | −16.2% |

All relative to no-wait look-ahead ([`statistics/extension/study8_kappa.csv`](statistics/extension/study8_kappa.csv);
flipped columns from the complete cells,
[`study8_kappa_flip_complete_cells.csv`](statistics/extension/study8_kappa_flip_complete_cells.csv)).

- **Keeping the backlog in the plan is free.** With κ = 0 the planner only knows that unserved riders may still be
  there next step. That alone saves 2–4% of riders with no profit loss on both fare tables.
- **Beyond that, κ is an operator's dial.** Under real fares the trade-off is smooth.
- **Under flipped fares it jumps** between κ = 2 and κ = 4, consistent with Proposition 3(b): the value of an unserved
  rider, κ(1−p)/p, passes the shortest-trips-first threshold for 51% of region-pair comparisons at κ = 2 and 98.5% at
  κ = 4 ([`statistics/extension/prop3b_thresholds_flip.csv`](statistics/extension/prop3b_thresholds_flip.csv), from
  [`experiments/prop3b_thresholds.py`](experiments/prop3b_thresholds.py), a reporting script written after the results).

### Study 8c: is a served-rider bonus enough?

The simplest rival to modelling waiting riders is to keep no-wait look-ahead and add $4 to every served trip
([`policies/policies_bonus.py`](policies/policies_bonus.py)).

| Network | Bonus vs no-wait | Ours vs no-wait | **Ours vs bonus** |
|---|---|---|---|
| RL4AMOD Brooklyn (10 seeds × 8 regimes) | −8.8% riders lost, +0.07% profit | −16.1%, +0.31% | **−7.9%** [−8.2, −7.7] riders lost, **+0.25%** [0.20, 0.29] profit |
| Geographic Brooklyn (40 evenings × 5 seeds) | −12.1%, −0.94% | −17.3%, −2.35% | −5.9% [−6.6, −5.4] riders lost, −1.4% [−1.7, −1.2] profit |

On RL4AMOD Brooklyn the backlog beats the bonus on both counts. On the geographic Brooklyn it is a trade, not a win:
the bonus point (other seeds) sits near our κ curve at κ = 1. The bonus was tested at one value, κ at six ([`statistics/extension/study8_bonus.csv`](statistics/extension/study8_bonus.csv)).

### Study 6b: SUMO rerun with a crash fix, an oracle and a second rider world

- **Fix.** Planning only on the largest strongly connected set of taxi edges, with no stop edge under 50 m
  (`--reachable-only`, [`experiments/sumo_bridge.py`](experiments/sumo_bridge.py)). Both filters were found by rerunning
  crashed Study 6 cells; a no-teleport option was tried and rejected because it gridlocked.
- **Added.** The oracle (our LP on the realised future demand) in place of RL4AMOD's MPC, which needs CPLEX. And a
  geometric rider world beside the deadline world.
- **Design.** 5 arms × 3 regimes × fresh seeds 3600–3604 × 2 rider worlds × 2 fleets (50 and 90 cars per region) = 300
  runs in Docker, SUMO 1.20.0 ([`decisions/sumo_plan_amendment2.md`](decisions/sumo_plan_amendment2.md)).

| Cell | Runs finished | Ours vs no-wait, riders lost | Profit | Ours vs reactive | Oracle gap closed |
|---|---|---|---|---|---|
| Deadline world, 50 cars | 75 / 75 | **−14.3%** [−15.1, −13.7] | −0.36% [−0.59, −0.14] | −15.1%, +15.2% profit | 85% |
| Geometric world, 50 cars | 75 / 75 | **−13.3%** [−13.8, −12.8] | −1.06% [−1.25, −0.76] | −14.3%, +18.2% profit | 89% |
| Deadline world, 90 cars | 73 / 75 | not interpretable | | | |
| Geometric world, 90 cars | 67 / 75 | not interpretable | | | |

**The 90-car setting is still broken.** The registered rule (S6b2) writes "rider gain holds" for both 90-car cells
in the CSV; we do not count it. All 10 crashes are in the surge (ours 6, oracle 3, reactive 1). In each, SUMO
closed the connection without an error message. The geometric world at 90 cars has **no** surge seed where every arm
finished, so its numbers come only from stationary and collapse runs where almost nobody is lost. The deadline world
keeps 3 of 5 surge seeds. Because crashes hit our planner and the oracle most, dropping them is not neutral. The
registered analysis still writes these cells to
[`statistics/extension/sumo_lust_amend2.csv`](statistics/extension/sumo_lust_amend2.csv); read them with
[`sumo_lust_amend2_completeness.csv`](statistics/extension/sumo_lust_amend2_completeness.csv),
[`sumo_lust_amend2_surge_completeness.csv`](statistics/extension/sumo_lust_amend2_surge_completeness.csv) and
[`sumo_lust_amend2_crashes.csv`](statistics/extension/sumo_lust_amend2_crashes.csv). The last two, and the pooled loss rates in
[`sumo_lust_amend2_rates_all_runs.csv`](statistics/extension/sumo_lust_amend2_rates_all_runs.csv), come from
[`experiments/sumo2_crash_report.py`](experiments/sumo2_crash_report.py), a reporting script written after the
results; the hashed analysis script was not changed. The failed runs were **not**
rerun: they are seeded, and rerunning until they pass would break the pre-registration.

### Pre-registrations and amendments

Each file was hashed and pushed before the results it governs were computed.

| File | What it fixes |
|---|---|
| [`decisions/study8_plan.md`](decisions/study8_plan.md) | Arms, endpoints, fresh seeds, decision rules for 8a–8c |
| [`decisions/study8_plan_amendment1.md`](decisions/study8_plan_amendment1.md) | macOS starts worker processes fresh ("spawn"), which lost a setting made under `__main__`; first launch crashed before any result. Fixed at module level |
| [`decisions/study8_plan_amendment2.md`](decisions/study8_plan_amendment2.md) | The reactive-invariance check rested on a wrong premise (fare-ordered matching); reported, not asserted |
| [`decisions/sumo_plan_amendment2.md`](decisions/sumo_plan_amendment2.md) | Study 6b: crash fix, oracle arm, geometric world, seeds 3600–3604 |

### New files

| Path | What it is |
|---|---|
| [`experiments/run_v15.py`](experiments/run_v15.py) | Study 8 runner: fare-table override, served-rider bonus, recorded multipliers |
| [`policies/policies_bonus.py`](policies/policies_bonus.py) | Served-rider bonus wrapper for any planner |
| [`experiments/fare_correlation.py`](experiments/fare_correlation.py) | Fare-structure correlation of Proposition 3, per scenario |
| [`experiments/analyze_phase1b.py`](experiments/analyze_phase1b.py) | Checks the hashes, recomputes every Study 8 and 6b table from raw runs |
| [`experiments/prop3b_thresholds.py`](experiments/prop3b_thresholds.py) | Proposition 3(b) thresholds for the flipped fares, per κ (reporting only) |
| [`experiments/sumo2_crash_report.py`](experiments/sumo2_crash_report.py) | Crash list, surge completeness and pooled loss rates for Study 6b (reporting only) |
| [`experiments/phase1/run_phase1b.sh`](experiments/phase1/run_phase1b.sh) | Queued lanes: `s8flip`, `s8kappa`, `s8bonus`, `study8`, `sumo2` |
| `experiments/run_sumo.py`, `experiments/sumo_bridge.py` | Opt-in flags `--reachable-only`, `--rider-world`, `--arm oracle`; default behaviour unchanged |
| `configs/geo/fare_flip_usd.csv`, `configs/study8/arms.json` | Flipped fare table, Study 8 arms |

### Reproducing

```bash
# Study 8 (macro simulator, about 17 h on a 14-core laptop)
REPO=$PWD RL4AMOD_DIR=/path/to/RL4AMOD OUT=$HOME/phase1_out PY=python JOBS=14 \
  bash experiments/phase1/run_phase1b.sh study8
# Study 6b: the same script with lane `sumo2`, run inside the linux/amd64 SUMO 1.20.0 Docker image
# exactly as Study 6 was (decisions/sumo_note_runtime.md); about 4-5 h with JOBS=8
# Recompute every table from the raw runs
python experiments/analyze_phase1b.py $HOME/phase1_out statistics/extension
python experiments/sumo2_crash_report.py $HOME/phase1_out statistics/extension
```

### Honest status at the end of Phase 1

What holds:
- **Modelling waiting riders saves riders** on every network, fare table and simulator tried, from 2% (κ = 0, free) to
  37% (large κ, at a profit cost), and replicates in SUMO on fresh seeds (−13% to −14%).
- **The backlog alone is free**: κ = 0 loses no profit on either fare table.
- **It beats a served-rider bonus** on RL4AMOD Brooklyn.

What does not:
- **Proposition 3's sign prediction failed** when only the fares changed, so the Study 5 surge result would have held
  under either fare table and no longer discriminates. Fares move look-ahead's rider outcome in the
  predicted direction, but on our geographic Brooklyn not past the reactive rule. The paper now states it as a claim
  about direction.
- **On the geographic Brooklyn, ours vs the bonus is a trade**, and any rider gain beyond κ = 0 costs profit. Under
  flipped fares the default κ earns less than the reactive rule (−5.3%).
- **The reactive comparator is fare-greedy in every study**, so Proposition 3 is never tested against its own
  comparator.
- **SUMO at 90 cars per region still crashes** in the surge.
- **DAgger imitation of the oracle and graph meta-RL were dropped.** The oracle already bounds what a learned planner
  could add.

### ITSC paper status, end of Phase 1

[`paper/itsc/main.pdf`](paper/itsc/main.pdf) is a complete 6-page draft with Study 8 (new Section V-C and Fig. 2, the
κ figure), the SUMO rerun, a redrawn learned-agents figure (IQL, SAC-GNN, retrained Shenzhen SAC, CQL in grey), the
refuted fare-flip prediction stated plainly, and the dropped baselines listed as limitations. Every Phase 1 and Study 8 number is in a CSV
under [`statistics/extension/`](statistics/extension/); the synthetic-shock attribution numbers of Section V-A come
from the research extension above ([`docs/results.md`](docs/results.md)).

## Study 9: Proposition 3 against its own comparator (December 2026)

> Everything above this section is unchanged. It closes one gap that the Phase 1 status listed above: *the reactive
> comparator is fare-greedy in every study, so Proposition 3 is never tested against its own comparator.* Study 9 tests it.
> Pre-registration: [`decisions/study9_plan.md`](decisions/study9_plan.md), hashed and pushed to GitHub
> before any run.

Proposition 3 compares profit-optimal look-ahead with *proportional* service. Every earlier reactive rule served the
highest fares first. Study 9 adds `reactive_prop`: reactive rebalancing, but each origin serves its waiting riders in
proportion to their destinations, blind to fares. Same 23 recorded surge evenings on the geographic Brooklyn, fresh seeds
3540–3544, both fare tables, three arms: 690 episodes.

| No-wait look-ahead vs | Fares | Riders lost | Profit | Registered as |
|---|---|---|---|---|
| proportional service | flipped (margin rises with trip time) | **+14.0%** [13.3, 14.7] | +20.9% [19.3, 22.8] | P9a: **supported** |
| proportional service | recorded 2024 | −11.4% [−13.2, −9.6] | +15.3% [14.2, 16.6] | P9b: consistent |
| fare-greedy reactive rule | flipped | −9.8% [−11.8, −7.8] | +10.4% [9.8, 11.0] | reproduces Study 8a (−9.7%) |
| fare-greedy reactive rule | recorded 2024 | −29.8% [−32.7, −26.9] | +20.1% [19.2, 20.9] | reproduces the surge result |

Ratio of totals minus 1; 95% intervals from 10,000 evening-bootstrap resamples. All gates passed: 0 solver failures,
rider conservation within 3e-12, and `reactive_prop`'s riders lost identical under both fare tables (gate G9, difference 0).

**What it shows.** Against its own comparator, Proposition 3's sign flips exactly as predicted: when long trips earn more
per car-minute, look-ahead loses more riders than proportional service; under the recorded fares it loses fewer. The
log change between tables is +0.25 [0.23, 0.27] (S9c, predicted > 0), the same as Study 8a. Look-ahead's mean served trip
went from 0.7 min shorter than proportional service's to 2.0 min longer (S9e, predicted larger under flipped fares).

**Why Study 8a did not see it.** The fare-greedy rule shares the mechanism: it serves the highest fares, which are the
longer trips, first. Its mean served trip is 2.9 min longer than proportional service's under both tables, and it loses
26% more riders than proportional service under both (flipped +26.3% [23.5, 29.2], recorded +26.2% [23.5, 29.1]).
Against that rule look-ahead still wins under both tables.

**Honest scope.** One network, one flipped fare table. The proposition is a single-period fluid statement; Study 9 checks
its sign, not its size.

| File | What it does |
|---|---|
| [`policies/policies_prop.py`](policies/policies_prop.py) | Proportional matching and the `reactive_prop` arm |
| [`experiments/run_v16.py`](experiments/run_v16.py) | Study 9 runner (run_v15 plus `reactive_prop`) |
| [`experiments/analyze_study9.py`](experiments/analyze_study9.py) | Checks the hashes and gates, recomputes every Study 9 number from raw runs |
| `statistics/extension/study9_*.csv` | Gates, comparator table, trip times and loss shares |

Reproduce: `OUT=... bash experiments/phase1/run_study9.sh`, then
`python experiments/analyze_study9.py $OUT statistics/extension`. The ITSC draft
([`paper/itsc/main.pdf`](paper/itsc/main.pdf), still 6 pages) now reports Study 9 in the abstract, contribution 1,
Section V-C, the limitations and the conclusion.

## Study 10: a certified communication trigger for the decentralised planner (January 2027)

> Everything above this section is unchanged. Pre-registration: [`decisions/study10_plan.md`](decisions/study10_plan.md),
> hashed and pushed before any run on its fresh seeds (3700-3719).

Zone agents serve their own queues and follow the last fleet plan; a coordinator re-plans only when a trigger fires.
Proposition 2 bounds what a stale plan can lose. The certified trigger (`ma_bound`, `policies/policies_bound.py`) calls the
coordinator when that bound, built from the demand that arrived against the demand forecast, passes 0.35 x the plan's
value. It is compared at the same call budget with the stored alarm trigger (`ma_event`: re-plan on any detector alarm)
and a timer (`ma_timer`). RL4AMOD Brooklyn, 8 regimes x 20 seeds x 4 arms = 640 episodes; 0 solver failures,
conservation within 1e-12; call rates 0.609 (alarm), 0.612 (timer), 0.625 (certified).

| Riders lost, all regimes | Change | Rule |
|---|---|---|
| Certified vs alarm trigger | **+3.0%** [2.4, 3.6] | B10a: certified trigger loses (stated in advance) |
| Certified vs timer | **-2.4%** [-2.7, -2.0] | B10b: certified trigger wins |
| Alarm trigger vs timer | -5.2% [-5.6, -4.7] | |
| Certified / alarm vs always re-planning centrally | +4.9% / +1.8% | |

| Riders lost, by regime type | Certified vs alarm | Alarm vs timer |
|---|---|---|
| Demand shifts (surge, collapse, drift, shock + drift, correlated, wrong forecast) | +5.7% [5.1, 6.3] | -7.6% |
| Quiet (stationary, false spike) | **-16.3%** [-17.1, -15.5] | +17.2% |

**What it shows.** A trigger derived from the theory beats a timer at the same budget, but the detector-alarm trigger
is better overall, because on real demand shifts an alarm fires sooner than accumulated forecast error builds up. The
alarm trigger has a blind spot, and Study 10 reproduces it: in quiet regimes it loses 17% more riders than a timer,
while the certified trigger is the best of the three there (16% fewer riders lost than the alarm). Profit differences are
under 1.2% throughout. Tables: `statistics/extension/study10_*.csv`; analysis `experiments/analyze_study10.py`.

## Study 11: our planner inside FleetPy, a vehicle-level NYC simulator (December 2026)

> Everything above this section is unchanged. Study 11 tests the planner in a simulator we did not write:
> [FleetPy](https://github.com/TUM-VT/FleetPy) (TU Munich), commit `8e9ab33`, unchanged, on its Manhattan network and
> November 2018 TLC demand. Pre-registration: [`decisions/study11_plan.md`](decisions/study11_plan.md), hashed and
> pushed to GitHub before any test run.

**Set-up.** 300 cars, one rider per car, every car and rider simulated individually; FleetPy's batch matching every
60 s; our LP replaces only the repositioning (every 180 s). One change to FleetPy's behaviour, applied to every arm:
riders who are not matched at once wait with exponential patience (mean 5 minutes) instead of being rejected. An
unannounced surge quadruples demand from three Midtown zones (Penn Station/MSG, Times Square, Garment District) from
18:30 to 19:15. 16 test evenings (13-16 November 2018 x four 10% rider samples), 17:00-21:00, plus 4 evenings without the
surge: 88 runs, all finished, 5,600 LP calls, 0 solver failures. The cloud machine restarted once mid-study; the two
runs it cut off were started again from the beginning, unchanged.

| Surge evenings (16) | Riders lost | Profit |
|---|---|---|
| Ours vs no-wait look-ahead | **-1.1%** [-1.8, -0.4], P11a supported | +0.3% [0.05, 0.5] |
| Ours vs FleetPy's reactive rule (Alonso-Mora et al. 2016) | -7.1% [-11.8, -4.4] | +1.7% [1.3, 2.2] |
| Ours, wait cost 0, vs no-wait | -0.6% [-1.4, 0.2] | +0.05% |
| No-wait look-ahead vs no repositioning | -39.0% [-42.9, -36.4] | +24.0% |
| Ours vs no-wait, surge window only (18:30-19:45) | +0.5% [-0.6, 1.6] | |
| Ours vs no-wait, 4 evenings without the surge | -2.3% [-3.5, -1.0] | +0.3% [-0.2, 0.8] |

Ratio of totals minus 1; 95% intervals from 10,000 evening-bootstrap resamples.

**What it shows, plainly.** The registered prediction holds: our planner loses fewer riders than no-wait look-ahead
in a vehicle-level simulator, at no profit cost. But the gain is small, **1.1%**, against about 5% on the development
evening; choosing the wait cost on one evening overstated it. Inside the surge window itself there is no measurable gain;
the gain comes from the rest of the evening. The large effect at vehicle level is look-ahead repositioning itself: 39%
fewer riders lost than no repositioning and 6-7% fewer than FleetPy's own reactive rule.

| File | What it does |
|---|---|
| [`fleetpy_ext/`](fleetpy_ext/) | FleetPy modules (our LP as repositioning, patient riders, scipy version of FleetPy's reactive rule), surge maker, runner, set-up script |
| [`experiments/analyze_study11.py`](experiments/analyze_study11.py) | Checks the hashes and gates, recomputes every Study 11 number from FleetPy's raw output |
| `statistics/extension/study11_*.csv` | Gates, comparisons, per-run table, arm means |

Reproduce: `FLEETPY=~/FleetPy bash fleetpy_ext/setup_fleetpy.sh`, then `FLEETPY=~/FleetPy bash fleetpy_ext/run_study11.sh`,
then `python experiments/analyze_study11.py fleetpy_ext/studies/queue_nyc/results statistics/extension`. Raw outputs:
release `v3.2-fleetpy`.

## Study 12: is refitting the patience model enough? (January 2027)

> Everything above this section is unchanged. Development verdict: [`decisions/phase2_go_nogo.md`](decisions/phase2_go_nogo.md)
> (no-go for a decision-focused-learning win). Confirmatory pre-registration:
> [`decisions/study12_plan.md`](decisions/study12_plan.md), hashed and pushed before any run on its fresh seeds.

The planner needs rider patience, but it only sees patience through its own decisions: riders it serves quickly never
reveal how long they would have waited. Eight ways to learn patience were run against seven rider worlds (geometric with
p = 0.1, 0.3, 0.6; a hard deadline; two-stage; a mixture; zone-varying), in calm and surge regimes, each with 16
deployments, 5 fresh training seeds (4101-4105) and 3 fresh evaluation seeds (4201-4203): 560 fleet runs, 560 call-centre
runs, and a grid of fixed planning patience values as the benchmark. All runs finished; 6 LP solver failures among the
fleet learners' deployments and 12 in the grid (out of tens of thousands of LP calls), none in the call centre.

| Fleet, J (profit - $4 x waiting rider-steps) | Change | Rule |
|---|---|---|
| Refit vs best fixed planning patience, misspecified worlds pooled | **-0.59%** [-0.64, -0.54] | P12a supported (within 1%) |
| Refit vs fixed guess p = 0.3, surge, all worlds | **+1.73%** [+1.67, +1.78] | P12b supported |
| Refit vs fixed guess, calm regimes | +0.00% [-0.03, +0.03] | |
| DFL-PO / DFL-LP vs refit (misspecified) | -0.75% / -0.12% | decision-focused learners trail refit (secondary, S12c) |
| Bandit vs refit | -1.58% | **uninformative: the bandit never explored (bug, see below)** |
| Fitting the true patience (oracle fit) vs refit (misspecified) | -0.68% [-0.73, -0.62] | refit beats knowing the truth |
| Call centre: refit vs fixed (surge) | +0.04% | null, as in development |

**What it shows.** Refitting the patience model to the planner's own logs (the performatively stable point) gets within
0.6% of the best fixed planning patience when the patience model is wrong, and within about 1.1% in the worst single
cell. That leaves little for decision-focused learning to win, and the decision-focused learners in fact trail refit.
Learning patience at all is worth 1.7% under surges and nothing in calm demand. One result is counter-intuitive:
fitting the geometric model to fully observed patience (`oracle_fit`) does 0.7% worse than refitting on the planner's
own censored logs. When the model is wrong, the best-fitting patience depends on which riders are observed, and the
planner's own logs weight the riders its decisions actually affect (Proposition 4(c) shows the fit moves with the
serving rule). Tables: `statistics/extension/study12_*.csv`; analysis `experiments/analyze_study12.py`.

**A bug found in review.** The bandit baseline (`experiments/dfl_learn.py`) started every arm at a prior mean of 0 while
J is about 100,000, so after its first pull that arm always won the Thompson draw and the bandit never explored. Its
final planning p is the same in all 14 fleet cells for a given training seed. The file is hashed in the Study 12 plan,
so the bandit's numbers stay as run, but they say nothing about a working bandit (this also applies to the development
figure of -1.7% in `decisions/phase2_go_nogo.md`). In four of 14 cells refit was 0.92-1.08% short of the grid best, and
the pooled shortfall (-0.59%) was larger than in development (-0.08%).

## AMoD-Shock baseline leaderboard (January 2027)

Seven baselines on the benchmark's held-out test seeds (5000-5004), three macro tracks:
[`benchmark/LEADERBOARD.md`](benchmark/LEADERBOARD.md). Riders lost vs look-ahead without a rider queue (`nowait`):

| Track | Ours | Oracle (knows future demand) | Reactive | Equal distribution |
|---|---|---|---|---|
| Brooklyn, synthetic shocks | **-16.1%** [-16.7, -15.4] | -23.5% | +3.6% | +59.6% |
| Shenzhen, synthetic shocks | **-10.5%** [-11.2, -9.8] | -35.6% | +58.5% | +79.3% |
| Brooklyn, 40 recorded NYC evenings | **-17.3%** [-17.4, -17.2] | -21.6% | +44.5% | +41.5% |

With the wait cost set to zero (`ours_k0`) the backlog alone loses 0.4% and 3.8% fewer riders than `nowait` on the
two Brooklyn tracks but **28.0% more** in Shenzhen [24.9, 31.1], a result we have not explained: the wait cost is not
optional there. Ours earns +0.3% and +1.2% more profit than `nowait` on the synthetic tracks and 2.4% less on the recorded evenings.
Equal distribution's rebalancing LP is infeasible on some steps (as in `statistics/ed.json`); no other baseline failed.

## Papers and verification (January 2027)

| Draft | Folder | What it covers |
|---|---|---|
| ITSC 2027 (6 pages) | [`paper/itsc/`](paper/itsc/) | When look-ahead helps or hurts riders (Prop. 3, Studies 4-9), abandonment-aware MPC |
| NeurIPS (null plus theory) | [`paper/neurips/`](paper/neurips/) | Learning rider patience under policy-dependent censoring: Prop. 4, Study 12 |
| IEEE T-ITS (journal) | [`paper/tits/`](paper/tits/) | Everything: Props. 1-4, all studies, both vehicle-level simulators, decentralisation, trigger, benchmark |

The NeurIPS draft uses a look-alike of the official page layout; swap in the official style file and checklist before
submitting, and remove the author name for anonymous review. Before the drafts, every confirmatory study from 9 to 12
was recomputed from its raw runs (all tables identical), every pre-registration hash was checked, new citations were
resolved, and an independent review checked every number in the drafts:
[`decisions/verification_2027-01.md`](decisions/verification_2027-01.md).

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
