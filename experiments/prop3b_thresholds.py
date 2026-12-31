"""Proposition 3(b) thresholds for the flipped fare table (reporting, written after Study 8's results).
For every ordered pair of region-pair classes with tau_k > tau_j, the value of an unserved rider above which the plan
prefers the shorter trip is (f_k tau_j - f_j tau_k) / (tau_k - tau_j). An unserved rider is worth w = kappa (1-p)/p
(p = 0.3). Prints, per kappa of the Study 8 sweep, the share of class pairs whose threshold w reaches (unweighted).
usage: python experiments/prop3b_thresholds.py OUT.csv"""
import os, sys
import numpy as np, pandas as pd

G = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "configs", "geo")
F = pd.read_csv(os.path.join(G, "fare_flip_usd.csv"), index_col=0).to_numpy(float).ravel()
T = pd.read_csv(os.path.join(G, "travel_time_min.csv"), index_col=0).to_numpy(float).ravel()
keep = T > 0; f, t = F[keep], T[keep]
J, K = np.meshgrid(np.arange(len(t)), np.arange(len(t)), indexing="ij")
up = t[K] > t[J]
th = ((f[K] * t[J] - f[J] * t[K]) / np.where(up, t[K] - t[J], 1.0))[up]
rows = [dict(kappa=k, w=k * 0.7 / 0.3, share_pairs_switched=float((th <= k * 0.7 / 0.3).mean())) for k in [0, 1, 2, 4, 8, 16]]
out = pd.DataFrame(rows)
out.attrs = {}
out.to_csv(sys.argv[1], index=False)
print(out.round(3).to_string(index=False))
print(f"thresholds: median {np.median(th):.2f}, p90 {np.percentile(th, 90):.2f}, max {th.max():.2f} "
      f"(kappa for every pair: {th.max() / (0.7 / 0.3):.2f})")
