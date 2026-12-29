# Study 7, amendment 1 (2026-12-29, before any evaluation episode)

Reason: on this 2-CPU machine CQL training runs at 1,171 s per 1,000 updates (measured), so RL4AMOD's default 200,000
updates would take about 65 h. IQL runs at about 60 s per 1,000 and finishes here.

Change (execution only): the evaluation runs in two passes on the same worlds, regimes and seeds 3400-3409.
- Pass A, now: every arm except `cql_bk` (`configs/strong/arms_noncql.json`), into `runs_strong/`.
- Pass B, after CQL is trained elsewhere (GPU or many-core machine, same script and defaults): `cql_bk` alone
  (`configs/strong/arms_cql.json`), into `runs_strong_cql/`.
Each episode is independent and arms share demand traces given the seed, so splitting the arms changes no number.
Arms, specs, endpoints, rules and the bootstrap seed in strong_plan.md are unchanged. If CQL cannot be trained to the
default budget, the CQL comparison is reported as not run, never with a shorter budget presented as the default.
CQL training may use several torch threads (`CQL_THREADS` in `experiments/phase1/run_phase1.sh`); that changes speed,
not the algorithm, data or budget.
No evaluation episode had been run when this was written.
