"""run_v16 (Study 9, decisions/study9_plan.md) = run_v15 + one arm kind:
  * {"kind": "reactive_prop", "k": 3}: the reactive rule's rebalancing with proportional, fare-blind matching
    (policies/policies_prop.py), the comparator of Proposition 3.
Every other kind, city, flag and environment variable (FLEET_FARES, FLEET_MULT) runs exactly as in run_v15."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import experiments.run_v15 as v15          # applies run_v13/v14/v15 patches (geo city, oracle, fares, bonus)
import experiments.run_v11 as base
import experiments.run_v12 as v12
from policies.policies_prop import ReactiveProp

_inner = base.make_v3


def make_v3(spec, seed):
    if spec.get("kind") == "reactive_prop":
        return ReactiveProp(k=spec.get("k", 3))
    return _inner(spec, seed)


base.make_v3 = make_v3                      # module level, so spawned workers (macOS) get it too

if __name__ == "__main__":
    if "--mult" in sys.argv:
        i = sys.argv.index("--mult"); os.environ["FLEET_MULT"] = v12.NPZ = os.path.abspath(sys.argv[i + 1]); del sys.argv[i:i + 2]
    base.main()
