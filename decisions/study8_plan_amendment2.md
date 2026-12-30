# Study 8, amendment 2: the reactive-invariance gate rested on a wrong premise (2026-12-31, before P8a was computed)

What happened: `experiments/analyze_phase1b.py` stopped on its first check of part (a), as the plan requires:
the reactive rule's riders lost differed between the `original` and `flip` fare tables (largest difference 157 riders in
one evening-seed). The assertion fires before any comparison is computed, so no P8a, S8a1-S8a3 or other Study 8 number
had been computed or seen when this was written.

Explanation: the plan said "reactive ignores fares". That is true of its rebalancing rule (`reactive_fluid`), but not of
how it serves riders. In `experiments/run_v11.py` every arm that is not a joint planner serves riders with
`policies.greedy_match`, the exact optimum of RL4AMOD's own matching LP: in each origin region, idle cars go to waiting
riders in descending order of fare. Under the flipped table that order changes (longer trips first), so the reactive
rule serves a different mix of riders. This is the RL4AMOD matching used for the reactive and equal-distribution arms in
every study since Study 1; no code is wrong. The 8-step smoke test did not show it because capacity rarely binds that early.

Consequence for interpretation (stated before seeing results): under `flip`, both `nowait` and `reactive` serve
long trips first when capacity binds, `nowait` through its LP and `reactive` through fare-ordered matching within each
origin. P8a therefore compares profit-optimal look-ahead with a fare-greedy myopic rule, not with proportional service,
under both tables. The controlled contrast S8a1 (the change of log(lost_nowait / lost_reactive) between tables, same
demand and seeds) remains the cleanest test of the fare effect on look-ahead relative to that rule.

Decision: proceed with the analysis exactly as registered (P8a, its decision rule, S8a1-S8a3), with the gate reported
instead of asserted, plus one descriptive line: the reactive rule's own change in riders lost between tables. The paper
reports the gate failure, its cause and this caveat beside P8a.
