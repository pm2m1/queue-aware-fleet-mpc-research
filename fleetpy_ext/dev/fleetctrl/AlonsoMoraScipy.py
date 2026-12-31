"""FleetPy's reactive repositioning (Alonso-Mora et al. 2016: idle vehicles go to where riders were rejected since the
last repositioning step), with its Gurobi assignment replaced by scipy's linear_sum_assignment. The two solve the same
problem: each rejection origin, repeated as often as riders were rejected there, is a slot; every vehicle or every slot
(whichever is fewer) is matched, at least total travel time. Nothing else changes. For decisions/study11_plan.md."""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment

from src.fleetctrl.repositioning.AlonsoMoraRepositioning import AlonsoMoraRepositioning

BIG = 1e9


class AlonsoMoraScipy(AlonsoMoraRepositioning):
    def _solve_gurobi(self, vid_to_origin_tt, origin_to_counts, sim_time):
        vids = list(vid_to_origin_tt.keys())
        slots = [o for o, c in origin_to_counts.items() for _ in range(int(c))]
        if not vids or not slots:
            return {}
        C = np.full((len(vids), len(slots)), BIG)
        for a, v in enumerate(vids):
            for b, o in enumerate(slots):
                if o in vid_to_origin_tt[v]:
                    C[a, b] = vid_to_origin_tt[v][o]
        r, c = linear_sum_assignment(C)
        return {vids[a]: slots[b] for a, b in zip(r, c) if C[a, b] < BIG}
