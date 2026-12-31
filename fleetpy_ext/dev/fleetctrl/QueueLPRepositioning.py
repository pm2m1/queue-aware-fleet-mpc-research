"""Our planners as FleetPy repositioning modules, for the FleetPy NYC study (decisions/study11_plan.md).

Each repositioning step (op_repo_timestep seconds, one LP step) builds a zone-level fleet state and solves
policies/mpc_lp_queue_v3.solve_mpc_queue, the same LP as the macro studies, then sends idle vehicles along the LP's
first-step rebalancing flows. Passenger matching stays with FleetPy's batch assignment; only repositioning changes.

  op_qlp_mode = "queue"  : our planner. The riders now waiting unassigned (PatientBatchFleetcontrol.waiting_unassigned)
                           enter the first step's demand, and later steps keep a fluid backlog with per-step
                           abandonment op_qlp_p and wait cost op_qlp_kappa (cents per waiting rider per step).
  op_qlp_mode = "nowait" : no-wait look-ahead. Same LP with p = 1 (no backlog, equal to mpc_lp_v3) and the waiting
                           riders left out: the planner sees only the demand forecast.

Both modes use the same demand forecast: FleetPy's myopic forecast (op_fc_type: myopic), which projects the requests of
the last op_forecast_temporal_resolution seconds forward. Zones: Manhattan_Taxi_Zones. Each zone is represented by the
node nearest to the mean position of its nodes; zone-to-zone travel steps, fares and driving cost come from those nodes.
"""
from __future__ import annotations

import logging
import os
import sys
import time

import numpy as np
import pandas as pd

from src.fleetctrl.repositioning.RepositioningBase import RepositioningBase
from src.fleetctrl.planning.VehiclePlan import RoutingTargetPlanStop
from src.misc.globals import *

LOG = logging.getLogger(__name__)
_REPO = os.environ.get("QUEUE_REPO") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)
from policies.mpc_lp_queue_v3 import solve_mpc_queue  # noqa: E402

INPUT_PARAMETERS_QueueLPRepositioning = {
    "doc": __doc__,
    "inherit": "RepositioningBase",
    "input_parameters_mandatory": [G_OP_REPO_TS, "op_qlp_mode"],
    "input_parameters_optional": ["op_qlp_H", "op_qlp_p", "op_qlp_kappa"],
    "mandatory_modules": [],
    "optional_modules": [],
}


class _Same:
    """arr.dt[t], arr.rt[t], arr.price[t] for any t: the zone matrices do not change within an evening."""
    def __init__(self, m):
        self.m = m

    def __getitem__(self, k):
        return self.m


class _Arr:
    pass


class QueueLPRepositioning(RepositioningBase):
    def __init__(self, fleetctrl, operator_attributes, dir_names, solver="Gurobi"):
        super().__init__(fleetctrl, operator_attributes, dir_names, solver=solver)
        self.mode = operator_attributes["op_qlp_mode"]
        assert self.mode in ("queue", "nowait"), self.mode
        self.step = int(operator_attributes[G_OP_REPO_TS])
        self.H = int(operator_attributes.get("op_qlp_H", 8))
        self.p = float(operator_attributes.get("op_qlp_p", 0.45)) if self.mode == "queue" else 1.0
        self.kappa = float(operator_attributes.get("op_qlp_kappa", 0.0)) if self.mode == "queue" else 0.0
        self.zones = list(self.zone_system.get_all_zones())
        self.zidx = {z: k for k, z in enumerate(self.zones)}
        self.n = len(self.zones)
        self._build_zone_matrices(fleetctrl, operator_attributes)
        self.log = []          # one row per LP call: diagnostics
        self.log_f = os.path.join(self.output_dir, f"4-{self.fleetctrl.op_id}_qlp_log.csv")

    # ---------------------------------------------------------------- set-up
    def _build_zone_matrices(self, fleetctrl, oa):
        nodes_f = os.path.join(self.routing_engine.network_name_dir, "base", "nodes.csv") \
            if hasattr(self.routing_engine, "network_name_dir") else None
        rep = {}
        nz = pd.read_csv(os.path.join(self.zone_system.zone_network_dir, "node_zone_info.csv"))
        xy = pd.read_csv(nodes_f).set_index("node_index") if nodes_f and os.path.exists(nodes_f) else None
        for z in self.zones:
            nodes = nz.loc[nz[G_ZONE_ZID] == z, G_ZONE_NID].values
            if xy is not None:
                P = xy.loc[nodes, ["pos_x", "pos_y"]].values
                k = int(np.argmin(((P - P.mean(0)) ** 2).sum(1)))
                rep[z] = int(nodes[k])
            else:
                rep[z] = int(nodes[0])
        self.rep = rep
        n = self.n; tt = np.zeros((n, n)); dist = np.zeros((n, n))
        for i, zi in enumerate(self.zones):
            for j, zj in enumerate(self.zones):
                if i == j:
                    continue
                _, t_ij, d_ij = self.routing_engine.return_travel_costs_1to1((rep[zi], None, None), (rep[zj], None, None))
                tt[i, j], dist[i, j] = t_ij, d_ij
        off = ~np.eye(n, dtype=bool)
        self.tt, self.dist = tt, dist
        steps = np.maximum(1, np.rint(tt / self.step)).astype(int)
        np.fill_diagonal(steps, 1)                       # a trip inside a zone takes one step
        intra_d = np.median(dist[off]) / 4.0             # rough distance of a trip inside a zone
        d_full = dist.copy(); np.fill_diagonal(d_full, intra_d)
        # the fleet control sets its fares after it builds this module, so read them from the operator attributes
        fare = np.maximum(oa.get(G_OP_FARE_B, 0) + oa.get(G_OP_FARE_D, 0) * d_full, oa.get(G_OP_FARE_MIN, 0))
        m_cost = float(fleetctrl.sim_vehicles[0].distance_cost)            # cents per metre (FleetPy units)
        speed = (dist[off] / np.maximum(tt[off], 1)).mean()           # m per s
        a = _Arr(); a.n = n
        a.reb = [(i, j) for i in range(n) for j in range(n) if i != j]
        a.dt = _Same(steps); a.rt = _Same(steps); a.price = _Same(fare)
        a.beta = m_cost * speed * self.step                              # cents per vehicle per step of driving
        self.arr = a; self.steps = steps; self.fare = fare

    # ---------------------------------------------------------------- state
    def _state(self, sim_time):
        n, H, step = self.n, self.H, self.step
        acc = np.zeros(n); dacc = np.zeros((H, n)); idle = {i: [] for i in range(n)}
        for vid, plan in self.fleetctrl.veh_plans.items():
            veh = self.fleetctrl.sim_vehicles[vid]
            if not plan.list_plan_stops:
                z = self.zone_system.get_zone_from_pos(veh.pos)
                if z in self.zidx:
                    acc[self.zidx[z]] += 1; idle[self.zidx[z]].append(veh)
                continue
            last = plan.list_plan_stops[-1]
            z = self.zone_system.get_zone_from_pos(last.get_pos())
            if z not in self.zidx:
                continue
            arr_t, dep_t = last.get_planned_arrival_and_departure_time()
            t_free = dep_t if dep_t is not None else arr_t
            if t_free is None:
                continue
            k = int(max(0, np.ceil((t_free - sim_time) / step)))
            if k < H:
                dacc[k, self.zidx[z]] += 1
        D = np.zeros((1, H, n, n))
        fc = self.zone_system.get_trip_od_forecasts(sim_time, sim_time + step)
        for o, row in fc.items():
            if o not in self.zidx:
                continue
            for d, v in row.items():
                if d in self.zidx:
                    D[0, :, self.zidx[o], self.zidx[d]] = v
        n_wait = 0
        if self.mode == "queue" and hasattr(self.fleetctrl, "waiting_unassigned"):
            for prq in self.fleetctrl.waiting_unassigned():
                o = self.zone_system.get_zone_from_pos(prq.o_pos); d = self.zone_system.get_zone_from_pos(prq.d_pos)
                if o in self.zidx and d in self.zidx:
                    D[0, 0, self.zidx[o], self.zidx[d]] += 1; n_wait += 1
        return acc, dacc, D, idle, n_wait

    # ---------------------------------------------------------------- main
    def determine_and_create_repositioning_plans(self, sim_time, lock=None):
        self.zone_system.time_trigger(sim_time)
        self.sim_time = sim_time
        if lock is None:
            lock = self.lock_repo_assignments
        acc, dacc, D, idle, n_wait = self._state(sim_time)
        t0 = time.perf_counter()
        _, _, info = solve_mpc_queue(self.arr, 0, acc, dacc, D, self.H, self.p, wait_cost=self.kappa,
                                     return_plan=True)
        row = dict(sim_time=sim_time, status=info["status"], solve_s=round(time.perf_counter() - t0, 3),
                   idle=int(acc.sum()), waiting=n_wait, forecast=float(D[0, 1].sum()), moved=0)
        if info["status"] != 0:
            self.log.append(row); self._flush()
            return []
        flow = info["reb_plan"][0]
        changed = []
        for i in range(self.n):
            out = flow[i].copy(); out[i] = 0
            cars = idle[i]
            if not cars or out.sum() < 0.5:
                continue
            # integer flows: floor, then largest remainders, never more cars than are idle here
            m = min(len(cars), int(np.rint(out.sum())))
            base = np.floor(out).astype(int); rem = out - base
            extra = m - base.sum()
            if extra > 0:
                base[np.argsort(-rem)[:extra]] += 1
            elif extra < 0:
                for j in np.argsort(rem):
                    while extra < 0 and base[j] > 0:
                        base[j] -= 1; extra += 1
            for j in np.nonzero(base)[0]:
                target = self.rep[self.zones[j]]
                for _ in range(base[j]):
                    if not cars:
                        break
                    # nearest idle car of zone i to the target
                    k = min(range(len(cars)), key=lambda c: self.routing_engine.return_travel_costs_1to1(
                        cars[c].pos, (target, None, None))[1])
                    veh = cars.pop(k)
                    ps = RoutingTargetPlanStop((target, None, None), locked=lock,
                                               planstop_state=G_PLANSTOP_STATES.REPO_TARGET)
                    plan = self.fleetctrl.veh_plans[veh.vid]
                    plan.add_plan_stop(ps, veh, sim_time, self.routing_engine)
                    self.fleetctrl.assign_vehicle_plan(veh, plan, sim_time)
                    if lock:
                        self.fleetctrl.lock_current_vehicle_plan(veh.vid)
                    changed.append(veh.vid); row["moved"] += 1
        self.log.append(row); self._flush()
        if os.environ.get("QLP_DEBUG"):
            print(row, flush=True)
        return changed

    def _flush(self):
        if len(self.log) >= 20:
            self.write_log()

    def record_repo_stats(self):
        super().record_repo_stats()
        self.write_log()

    def write_log(self):
        if not self.log:
            return
        df = pd.DataFrame(self.log)
        df.to_csv(self.log_f, mode="a", header=not os.path.exists(self.log_f), index=False)
        self.log = []
