"""run_v14 (Dec 2026) = run_v13 + the hindsight reference arm `oracle_q` (policies/policies_oracle.py), for Study 7
(decisions/strong_plan.md). The runner passes realised future demand only to specs whose "est" is "oracle"."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import experiments.run_v13 as v13
import experiments.run_v11 as base
from policies.policies_oracle import make_oracle

base.make_v3 = make_oracle

if __name__ == "__main__":
    if "--mult" in sys.argv:
        import experiments.run_v12 as v12
        i = sys.argv.index("--mult"); v12.NPZ = os.path.abspath(sys.argv[i + 1]); del sys.argv[i:i + 2]
    base.main()
