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
