"""Tables of the weak- and strong-scaling runs of kida_weak.sh and kida_strong.sh.

Usage: python3 mXs_deliverable_4.5/utils/summarize_scaling.py scaling_weak.csv weak
       python3 mXs_deliverable_4.5/utils/summarize_scaling.py scaling_strong.csv strong

For each node count and variant (no hiding, hiding) prints the median of the runs, the spread
(largest minus smallest value, relative to the median), the parallel efficiency and the gain from
hiding. Weak scaling: MLUPS per node, efficiency t_1 / t_n. Strong scaling: time per step,
efficiency t_1 / (n t_n). t_n is the median time per step on n nodes; the gain from hiding
comes from the median MLUPS.

Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
"""

import csv
import statistics
import sys
from collections import defaultdict

GCDS_PER_NODE = 8

if len(sys.argv) != 3 or sys.argv[2] not in ("weak", "strong"):
    sys.exit(__doc__)
results_file, kind = sys.argv[1], sys.argv[2]

# per (nodes, hiding): MLUPS per node and time per step in ms, one value per run
mlups_per_node = defaultdict(list)
step_ms = defaultdict(list)
cells_per_block = {}
with open(results_file, newline="") as f:
    for row in csv.DictReader(f):
        nodes = int(row["processes"]) // GCDS_PER_NODE
        hiding = int(row["commHiding"])
        mlups_per_node[(nodes, hiding)].append(float(row["MLUPs"]) / nodes)
        step_ms[(nodes, hiding)].append(1e3 * float(row["wallTime"]) / int(row["timeSteps"]))
        cells_per_block[nodes] = row["cellsPerBlock"]

node_counts = sorted({nodes for nodes, _ in step_ms})


def median(values):
    return statistics.median(values) if values else float("nan")


def spread(values):
    """Largest minus smallest value, relative to the median, in percent."""
    return 100 * (max(values) - min(values)) / median(values) if values else float("nan")


def efficiency(nodes, hiding):
    t_1, t_n = median(step_ms[(1, hiding)]), median(step_ms[(nodes, hiding)])
    return t_1 / t_n if kind == "weak" else t_1 / (nodes * t_n)


if kind == "weak":
    value, label, fmt = mlups_per_node, "MLUPS per node", "{:.0f}"
else:
    value, label, fmt = step_ms, "time per step (ms)", "{:.1f}"

print(f"{kind} scaling, {label}: median (spread), efficiency; runs per point in the last column\n")
print(f"{'nodes':>5s}  {'cells per GCD':>13s}  {'no hiding':>16s}  {'hiding':>16s}  "
      f"{'eff. no hiding':>14s}  {'eff. hiding':>11s}  {'gain from hiding':>16s}  {'runs':>5s}")
for nodes in node_counts:
    columns = []
    for hiding in (0, 1):
        values = value[(nodes, hiding)]
        columns.append(f"{fmt.format(median(values))} ({spread(values):.1f}%)" if values else "no runs")
    # the gain from hiding: how much more throughput, from the median MLUPS
    gain = 100 * (median(mlups_per_node[(nodes, 1)]) / median(mlups_per_node[(nodes, 0)]) - 1)
    runs = f"{len(step_ms[(nodes, 0)])}/{len(step_ms[(nodes, 1)])}"
    print(f"{nodes:>5d}  {cells_per_block[nodes]:>13s}  {columns[0]:>16s}  {columns[1]:>16s}  "
          f"{efficiency(nodes, 0):>14.3f}  {efficiency(nodes, 1):>11.3f}  {gain:>+15.1f}%  {runs:>5s}")

if 1 not in node_counts:
    print("\nno 1-node runs: the efficiencies need them (for strong scaling, the 1-node weak-scaling rows)")
