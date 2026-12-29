# Study 6, amendment 1 (2026-12-29, before any fresh-seed run)

On development seed 1, at RL4AMOD's default 90 taxis per region, both equal distribution and the strong baseline lose
under 1% of riders in a 1-hour stationary episode (10 and 20 of 2,037), which leaves no headroom for a rider comparison.

Development seed 1 (stationary, 2 h), strong baseline: 40 taxis per region lose 20.9% of riders, 50 lose 10.0%, 55 lose 6.6%.

Change: the primary setting uses 50 taxis per region (400), chosen on development seed 1 so that the strong baseline
loses 10% of riders, the same rule as the geographic Brooklyn calibration. The default 90 taxis per region is run as a
secondary setting with the same arms, regimes and seeds. Endpoints, rules, seeds and rng are unchanged; the primary
test is now made at 50 taxis per region.
