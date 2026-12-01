#!/usr/bin/env python3
"""Strong-scaling plots from the results file written by the Kida vortex runs.

Makes two figures, in the style of plot_weak.py:
  strong_time_per_step.png  wall-clock time per time step against the number of nodes,
                            with the ideal line t(1 node) / n from the run without hiding
  strong_efficiency.png     parallel efficiency t(1 node) / (n * t(n nodes))

Each point is the median of the repeated runs; the error bars span the fastest and slowest run.

usage: python3 plot_strong.py <scaling_strong.csv>
"""
import csv
import statistics
import sys
from collections import defaultdict

import matplotlib.pyplot as plt

import matplotlib.ticker

GCDS_PER_NODE = 8

# one entry per hiding setting: label, colour, marker
SERIES = {
    0: ("Communication hiding off", "#257de0", "o"),
    1: ("Communication hiding on", "#f47230", "s"),
}

# read the runs, grouped by (number of nodes, hiding on/off)
time_per_step = defaultdict(list)  # milliseconds per time step of each run
with open(sys.argv[1], newline="") as f:
    for row in csv.DictReader(f):
        nodes = int(row["processes"]) // GCDS_PER_NODE
        hiding = int(row["commHiding"])
        time_per_step[(nodes, hiding)].append(1e3 * float(row["wallTime"]) / int(row["timeSteps"]))

node_counts = sorted({nodes for nodes, _ in time_per_step})


def style_axes(ax, ylabel):
    ax.set_xscale("log", base=2)
    ax.set_xticks(node_counts)
    ax.set_xticklabels([str(n) for n in node_counts])
    ax.set_xlabel("Number of nodes")
    ax.set_ylabel(ylabel)
    ax.grid(True, color="#e0e0e0", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


# figure 1: time per step, log-log, with the ideal line from the 1-node run without hiding
fig, ax = plt.subplots(figsize=(6.4, 4.2))
base = statistics.median(time_per_step[(node_counts[0], 0)])
ax.plot(node_counts, [base * node_counts[0] / n for n in node_counts],
        color="black", linestyle="--", linewidth=1, label="Ideal")
for hiding, (label, colour, marker) in SERIES.items():
    times = [time_per_step[(nodes, hiding)] for nodes in node_counts]
    medians = [statistics.median(values) for values in times]
    below = [m - min(values) for m, values in zip(medians, times)]
    above = [max(values) - m for m, values in zip(medians, times)]
    ax.errorbar(node_counts, medians, yerr=[below, above], label=label, color=colour,
                marker=marker, markersize=4, linewidth=2, capsize=4)
ax.set_yscale("log", base=2)
ax.set_yticks([16, 32, 64, 128])
ax.set_yticklabels(["16", "32", "64", "128"])
ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())  # no labels between the powers of two
style_axes(ax, "Time per step (ms)")
ax.legend(frameon=False, loc="upper right")
fig.tight_layout()
#fig.savefig("strong_time_per_step.pdf")
fig.savefig("strong_time_per_step.png", dpi=800)

# figure 2: parallel efficiency, t(1 node) / (n * t(n nodes)) with median times
fig, ax = plt.subplots(figsize=(6.4, 4.2))
ax.axhline(1.0, color="black", linestyle="--", linewidth=1, label="Ideal")
for hiding, (label, colour, marker) in SERIES.items():
    base = statistics.median(time_per_step[(node_counts[0], hiding)])
    efficiency = [base * node_counts[0] / (nodes * statistics.median(time_per_step[(nodes, hiding)]))
                  for nodes in node_counts]
    ax.plot(node_counts, efficiency, label=label, color=colour, marker=marker, markersize=4, linewidth=2)
style_axes(ax, "Parallel efficiency")
ax.set_ylim(0.7, 1.05)
ax.legend(frameon=False, loc="lower left")
fig.tight_layout()
#fig.savefig("strong_efficiency.pdf")
fig.savefig("strong_efficiency.png", dpi=800)

# the numbers behind the plots
print("nodes  hiding  median time per step (ms)  speed-up  efficiency")
for hiding in SERIES:
    base = statistics.median(time_per_step[(node_counts[0], hiding)])
    for nodes in node_counts:
        t = statistics.median(time_per_step[(nodes, hiding)])
        speedup = base / t
        print(f"{nodes:5d}  {'on ' if hiding else 'off'}     {t:25.2f}  {speedup:8.2f}  {speedup * node_counts[0] / nodes:10.3f}")
