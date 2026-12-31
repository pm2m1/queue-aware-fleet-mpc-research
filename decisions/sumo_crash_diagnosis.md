# SUMO 1.20 crash at 90 taxis per region: diagnosis and one attempted fix (2026-12-31)

Study 6b (`decisions/sumo_plan_amendment2.md`) left 10 of 150 runs at 90 taxis per region crashed, all in the surge
(ours 6, oracle 3, reactive 1; `statistics/extension/sumo_lust_amend2_crashes.csv`). The plan for the rest of the
research allowed one more diagnosis and one targeted fix, with an amendment and a rerun only if all 10 then finished.

## Diagnosis (cloud, native x86, SUMO 1.20.0, `experiments/sumo_crash_diag.py`)
- The crash is deterministic: `g90_surge_reactive_3603` crashes in the cloud exactly as on the Mac.
- The study runs pass `-W true`, so SUMO's own logs were empty. With warnings kept and SUMO under gdb, the crash is a
  segmentation fault in `RTree<Named*>::Search`, called from `MSStageDriving::isWaitingFor` <- `MSEdge::getWaitingVehicle`
  <- `MSStageDriving::proceed` <- `MSTransportableControl::checkWaiting` <- `MSNet::simulationStep`.
- Just before it: `Teleporting vehicle 'taxi6#8'; waited too long`, `Vehicle 'taxi6#8' teleports beyond arrival edge`,
  `Removing person 'p35o0d6#2' at removal of vehicle 'taxi6#8'`. A jammed taxi is teleported past its arrival edge and
  removed with a person assigned to it; a waiting person's ride stage then looks up a vehicle that no longer exists.
  This is a use-after-free inside SUMO 1.20's taxi device, not a fault of the planner, the bridge or the machine.

## Fix tried: a longer teleport wait (`--time-to-teleport 900`; the scenario sets 600)
- `g90_surge_reactive_3603` then finished with no teleport and a plausible loss (2,459 of 6,202 riders; reactive loses
  2,081-2,275 in other surge cells at 90 taxis).
- `d90_surge_final_qA_3600` and `d90_surge_final_qA_3603` still crashed, with no teleport in SUMO's log. So the same
  bug is reached without teleport removal as well, and no teleport setting removes it.
- The rule was "only if all 10 finish". Two did not, so no amendment 3 was registered and the 90-taxi cells were not
  rerun. The remaining test runs were stopped.

## Consequence
The 90-taxi setting of RL4AMOD's Luxembourg scenario cannot be run reliably with SUMO 1.20 and this taxi dispatch; it
stays reported only in the repository, as in Study 6b. The 50-taxi results are unaffected (150 of 150 runs finished).
SUMO 1.29 was rejected earlier for a different reason (it lost 560 riders instead of 117 on the Study 6 check), so a
version change is not a clean way out either. Diagnostic files: `.cache/sumo_diag/` in the cloud workspace (not committed).
