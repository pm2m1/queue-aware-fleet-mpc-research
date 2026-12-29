# Study 6: runtime note (29 Dec 2026, not an amendment to the endpoints)

On the 2-CPU cloud machine, 16 of 120 runs finished in about 10 h. The LP arms (final_qA, nowait) use H = 60 one-minute
steps and a 60 s solver limit. Under CPU contention some solves hit the limit and fell back to greedy matching: final_qA
collapse seed 3300 had 32 of 120 fallback steps, nowait surge seed 3300 had 5. So results here depend on machine load,
which they must not.

Decision: stop Study 6 on this machine and finish it on a machine with >= 8 cores, one run per core
(experiments/phase1/run_phase1.sh sumo). Keep the 16 finished runs only if their solver_failures == 0; rerun the others
(delete their JSON first). Endpoints, seeds and rules in sumo_plan.md and amendment 1 are unchanged. Every run's
solver_failures count will be reported with the results.

Disclosure: before this decision I looked at the 16 finished runs, all seed 3300-3301 (lost riders and profit per arm).

## Addendum (29 Dec 2026, evening): where Study 6 actually ran, and the SUMO 1.20 crash

Execution: all 120 runs were rerun from scratch on the author's Mac (15 cores) inside Docker, image `fleet-sumo`:
python 3.11-slim (linux/amd64 under Rosetta), eclipse-sumo/traci/sumolib 1.20.0, torch 2.15.0 CPU, numpy 1.26.4,
scipy 1.13.0, pandas 2.2.1, networkx 3.3, pulp 2.9.0, scikit-learn 1.9.1, torch_geometric 2.8.1. The 16 cloud runs were
discarded. Check against the cloud: an identical 1 h ED test (seed 1, 50 per region) gave identical output (2,037
requests, 1,920 served, 117 lost, profit 19,752.597). SUMO 1.29 (native macOS) was tried and rejected before any study
run: on the same test it lost 560 riders, with about 120 "could not assign stop after rerouting" errors.

Result of the Mac run: 99 of 120 finished, all with 0 solver failures (planner latency 2.1-4.8 s per step). 21 runs
ended with "FatalTraCIError: Connection closed by SUMO". All 21 are at 90 vehicles per region (the secondary fleet):
- surge: ED 4, final_qA 5, nowait 1, reactive 5;
- collapse: ED 1, reactive 3;
- stationary: reactive 2.
The primary fleet (50 per region) finished 60/60.

Diagnosis: a90_collapse_reactive_3303 was rerun natively on x86 in the cloud (no Docker, no emulation). It crashes in
the same way after about 85 s. With SUMO's own log kept, the kernel log shows a segfault (null pointer) in sumo, preceded
by repeated "No route for vehicle 'taxi…' found" and "No connection between edge … and edge '--32698#0'" warnings. So the
crash is deterministic for the seed. It comes from SUMO 1.20 meeting an unreachable destination edge (--32698#0) in
RL4AMOD's Luxembourg region set. It is not caused by the machine, Docker or the planner. More vehicles make it more
likely.

Decision (recorded before any Study 6 statistic was computed; per-run lost counts of the 99 finished runs had been seen
in the raw listing):
- The primary endpoint (50 per region) is complete and is analysed exactly as pre-registered.
- The secondary fleet (90 per region) is reported only on seed × regime cells where all four arms finished. The crash
  count by arm is reported with it. No crashed run is repeated with a changed seed.
- Any fix to the region edge set would be a sensitivity analysis under its own amendment, run on all 120 cells, and
  reported beside, never instead of, these results.
