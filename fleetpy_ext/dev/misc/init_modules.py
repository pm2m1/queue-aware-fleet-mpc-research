"""FleetPy development-content hook (FleetPy loads dev.misc.init_modules if it exists). Registers the modules of the
FleetPy NYC study (decisions/study11_plan.md); every other hook adds nothing."""


def _none():
    return {}


add_dev_simulation_environments = add_dev_routing_engines = add_broker_modules = _none
add_charging_strategy_modules = add_dynamic_fleetsizing_strategy_modules = add_dynamic_pricing_strategy_modules = _none
add_forecast_models = add_pt_control_modules = add_request_models = add_reservation_strategy_modules = _none
add_ride_pooling_batch_optimizer_modules = _none


def add_fleet_control_modules():
    return {"PatientBatchFleetcontrol": ("dev.fleetctrl.PatientBatchFleetcontrol", "PatientBatchFleetcontrol")}


def add_repositioning_modules():
    return {"QueueLP": ("dev.fleetctrl.QueueLPRepositioning", "QueueLPRepositioning"),
            "AlonsoMoraScipy": ("dev.fleetctrl.AlonsoMoraScipy", "AlonsoMoraScipy")}
