"""AMoD-Shock leaderboard: every policy against a reference policy on one track and world, from episodes.csv files.
Ratio of summed totals minus 1, with 95% percentile intervals from 10,000 bootstrap resamples of seeds (all scenarios of a
drawn seed kept), rng 20270110; the same paired design as every study in this repository.
usage: python -m benchmark.leaderboard --ref nowait OUT.md episodes.csv [episodes.csv ...]"""
import argparse
import numpy as np, pandas as pd


def boot(E, col, x, ref, B=10000, rng=20270110):
    w = E.pivot_table(index=["seed", "scenario"], columns="policy", values=col, aggfunc="sum")[[x, ref]].dropna()
    ps = w.groupby(level="seed").sum(); a, b = ps[x].to_numpy(), ps[ref].to_numpy()
    idx = np.random.default_rng(rng).integers(0, len(a), size=(B, len(a)))
    bs = a[idx].sum(1) / b[idx].sum(1) - 1; lo, hi = np.percentile(bs, [2.5, 97.5])
    return 100 * (a.sum() / b.sum() - 1), 100 * lo, 100 * hi, len(w)


def to_md(T):
    """Markdown table without optional dependencies."""
    cols = list(T.columns); fmt = lambda v: f"{v:.2f}" if isinstance(v, float) else ("" if v is None or (isinstance(v, float) and v != v) else str(v))
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in T.iterrows():
        lines.append("| " + " | ".join(fmt(r[c]) if not (isinstance(r[c], float) and r[c] != r[c]) else "" for c in cols) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ref", default="nowait"); ap.add_argument("out"); ap.add_argument("files", nargs="+")
    a = ap.parse_args(); E = pd.concat([pd.read_csv(f) for f in a.files], ignore_index=True)
    rows = []
    for pol in sorted(E.policy.unique()):
        s = E[E.policy == pol]
        row = dict(policy=pol, episodes=len(s), lost_pct=s.riders_lost.sum() / s.requests.sum() * 100,
                   profit=s.profit.mean(), J=s.J.mean(), wait_p95_min=s.wait_p95_min.mean(), solver_failures=int(s.solver_failures.sum()))
        if pol != a.ref:
            L = boot(E, "riders_lost", pol, a.ref); P = boot(E, "profit", pol, a.ref)
            row.update(lost_vs_ref=f"{L[0]:+.1f}% [{L[1]:+.1f}, {L[2]:+.1f}]", profit_vs_ref=f"{P[0]:+.2f}% [{P[1]:+.2f}, {P[2]:+.2f}]")
        rows.append(row)
    T = pd.DataFrame(rows).sort_values("lost_pct")
    md = to_md(T)
    open(a.out, "w").write(f"# AMoD-Shock leaderboard (reference: {a.ref})\n\n" + md + "\n"); print(md)


if __name__ == "__main__":
    main()
