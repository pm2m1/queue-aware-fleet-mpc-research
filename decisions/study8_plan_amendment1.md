# Study 8, amendment 1: execution fix for macOS (2026-12-30, before any Study 8 result exists)

What happened: the first Study 8 launch on the author's Mac (commit e9f93a4) failed in every episode with
`KeyError: 'nyc_<date> is not a file in the archive'`. No result file was written (runs write `nyc_<date>.csv` only
after an evening finishes), and no Study 8 number has been seen.

Cause: `experiments/run_v15.py` set the recorded-multiplier file (`run_v12.NPZ`) inside its `__main__` block. On macOS,
Python's multiprocessing starts Pool workers by "spawn", which re-imports the script without running `__main__`, so the
workers fell back to the default multiplier file of Study 4 (`configs/nyc/multipliers.npz`), which has no geographic
Brooklyn evenings. The smoke test ran on Linux, where workers are forked and inherit the setting, so it passed.

Fix: `run_v15.py` now sets the file at module level (environment variable `FLEET_MULT` if given, else the geographic
Brooklyn multipliers), so spawned workers load the same file as the parent. Reproduced on Linux by forcing "spawn": the
old file fails with the same KeyError; the fixed file runs, and its per-step output under "spawn" equals its output
under "fork" exactly (development seed 9990, 4 steps, reactive and nowait_bonus4, flipped fares).

`experiments/analyze_phase1b.py` now also checks this amendment's hashes; nothing else in it changed. Design, arms,
seeds, endpoints and decision rules are unchanged. `decisions/study8_plan.sha256` is left as pushed; the hashes below
override its entries for the two changed files.
