"""Hailing fleet control with patient riders, for the FleetPy NYC study (decisions/study11_plan.md).

FleetPy's RidePoolingBatchAssignmentFleetcontrol rejects a request that no vehicle can reach within op_max_wait_time
at the first batch after it arrives (or retries once, with op_max_wait_time_2). Our papers model riders who wait in a
queue and give up after a random patience. This subclass does that and changes nothing else:

  * each request draws a patience T from the rider world (op_patience_world: "exp" with mean op_patience_mean seconds,
    or "deadline" with T = op_patience_mean), with a generator seeded by (random_seed, request id), so every arm sees
    the same patience for the same rider;
  * at every batch an unassigned request that is still within its patience stays in the pool, and its latest pickup is
    moved to (next batch + op_max_wait_time): a vehicle assigned later must still reach it within op_max_wait_time;
  * once the patience has run out it is rejected as FleetPy rejects it (REJECTION_REASON.NO_VEHICLE_AVAILABLE), which
    also tells the repositioning module.

Set user_max_decision_time above the longest patience so that FleetPy's own decision timeout never fires first.
waiting_unassigned() lists the queue for the repositioning module.
"""
from __future__ import annotations

import logging
import zlib

import numpy as np

from src.fleetctrl.RidePoolingBatchAssignmentFleetcontrol import RidePoolingBatchAssignmentFleetcontrol
from src.fleetctrl.RidePoolingBatchOptimizationFleetControlBase import RidePoolingBatchOptimizationFleetControlBase
from src.misc.globals import *

LOG = logging.getLogger(__name__)

INPUT_PARAMETERS_PatientBatchFleetcontrol = {
    "doc": __doc__,
    "inherit": "RidePoolingBatchAssignmentFleetcontrol",
    "input_parameters_mandatory": [],
    "input_parameters_optional": ["op_patience_world", "op_patience_mean"],
    "mandatory_modules": [],
    "optional_modules": [],
}


def draw_patience(world, mean, seed, rid):
    """Patience in seconds of request rid; the same for every arm with the same seed."""
    key = zlib.crc32(str(rid).encode())
    rng = np.random.default_rng([int(seed), int(key)])
    if world == "exp":
        return float(rng.exponential(mean))
    if world == "deadline":
        return float(mean)
    raise ValueError(f"unknown rider world {world}")


class PatientBatchFleetcontrol(RidePoolingBatchAssignmentFleetcontrol):
    def __init__(self, op_id, operator_attributes, list_vehicles, routing_engine, zone_system, scenario_parameters,
                 dir_names, op_charge_depot_infra=None, list_pub_charging_infra=[]):
        super().__init__(op_id, operator_attributes, list_vehicles, routing_engine, zone_system, scenario_parameters,
                         dir_names, op_charge_depot_infra=op_charge_depot_infra,
                         list_pub_charging_infra=list_pub_charging_infra)
        self.patience_world = operator_attributes.get("op_patience_world", "exp")
        self.patience_mean = float(operator_attributes.get("op_patience_mean", 300))
        self.patience_seed = int(scenario_parameters.get(G_RANDOM_SEED, 0))
        self.deadline = {}          # rid -> time after which the rider leaves if still unassigned
        self.n_retained = 0         # rider-batches kept in the queue (diagnostic)

    def user_request(self, rq, sim_time):
        super().user_request(rq, sim_time)
        rid = rq.get_rid_struct()
        if rid in self.unassigned_requests_1:
            self.deadline[rid] = rq.rq_time + draw_patience(self.patience_world, self.patience_mean,
                                                            self.patience_seed, rid)
        return {}

    def waiting_unassigned(self):
        """Requests in the queue now: list of PlanRequest objects (unassigned, patience not yet over)."""
        return [self.rq_dict[rid] for rid in self.unassigned_requests_1 if rid in self.rq_dict
                and self.rid_to_assigned_vid.get(rid) is None]

    def _call_time_trigger_request_batch(self, simulation_time):
        RidePoolingBatchOptimizationFleetControlBase._call_time_trigger_request_batch(self, simulation_time)
        if self.sim_time % self.optimisation_time_step != 0:
            return
        keep = {}
        for rid in list(self.unassigned_requests_1.keys()):
            prq = self.rq_dict.get(rid)
            if prq is None:
                continue
            vid = self.rid_to_assigned_vid.get(rid)
            if vid is not None:
                self._create_user_offer(prq, simulation_time, assigned_vehicle_plan=self.veh_plans[vid])
                self.deadline.pop(rid, None)
            elif simulation_time + self.optimisation_time_step <= self.deadline.get(rid, -1):
                keep[rid] = 1; self.n_retained += 1
                self.RPBO_Module.delete_request(rid)
                self.change_prq_time_constraints(simulation_time, rid,
                                                 simulation_time + self.optimisation_time_step + self.max_wait_time)
                self.RPBO_Module.add_new_request(rid, prq)
            else:
                self._create_rejection(prq, simulation_time, reason=REJECTION_REASON.NO_VEHICLE_AVAILABLE)
                self.deadline.pop(rid, None)
        self.unassigned_requests_1 = keep
        self.unassigned_requests_2 = {}
