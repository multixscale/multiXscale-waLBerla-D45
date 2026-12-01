#!/usr/bin/env python3
"""Weak-scaling plots from the results file written by the Kida vortex runs.

Makes two figures, in the style of Figs. 9 and 10 of the paper:
  weak_mlups_per_node.pdf/.png  MLUPS per node against the number of nodes
  weak_efficiency.pdf/.png      parallel efficiency t(1 node) / t(n nodes)

Each point is the median of the repeated runs; the error bars span the fastest and slowest run.
Each figure shows the whole range from zero, with an inset close to the data.

usage: python3 plot_weak.py <scaling_weak.csv>
"""
import csv
import statistics
import sys
from collections import defaultdict

import matplotlib.pyplot as plt

GCDS_PER_NODE = 8

# one entry per hiding setting: label, colour, marker
SERIES = {
    0: ("Communication hiding off", "#257de0", "o"),
    1: ("Communication hiding on", "#f47230", "s"),
}

# read the runs, grouped by (number of nodes, hiding on/off)
mlups = defaultdict(list)          # MLUPS of each run
time_per_step = defaultdict(list)  # seconds per time step of each run
with open(sys.argv[1], newline="") as f:
    for row in csv.DictReader(f):
        nodes = int(row["processes"]) // GCDS_PER_NODE
        hiding = int(row["commHiding"])
        mlups[(nodes, hiding)].append(float(row["MLUPs"]))
        time_per_step[(nodes, hiding)].append(float(row["wallTime"]) / int(row["timeSteps"]))

node_counts = sorted({nodes for nodes, _ in mlups})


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


# position of the inset in the axes coordinates of the main plot: [left, bottom, width, height]
INSET = [0.47, 0.12, 0.50, 0.46]


def zoom_inset(ax):
    """An inset with the same axes style, for a closer look at the region of the data."""
    inset = ax.inset_axes(INSET)
    inset.set_xscale("log", base=2)
    inset.set_xticks(node_counts)
    inset.set_xticklabels([str(n) for n in node_counts])
    inset.grid(True, color="#e0e0e0", linewidth=0.8)
    inset.set_axisbelow(True)
    inset.tick_params(labelsize=8)
    return inset


def mark_zoomed_region(ax, inset):
    """Frame the region shown in the inset, without the connecting lines across the plot."""
    indicator = ax.indicate_inset_zoom(inset, edgecolor="gray")
    # newer matplotlib returns an object with .connectors, older ones a (frame, connectors) pair
    connectors = indicator.connectors if hasattr(indicator, "connectors") else indicator[1]
    for line in connectors:
        line.set_visible(False)


def plot_mlups(ax):
    for hiding, (label, colour, marker) in SERIES.items():
        per_node = [[value / nodes for value in mlups[(nodes, hiding)]] for nodes in node_counts]
        medians = [statistics.median(values) for values in per_node]
        below = [m - min(values) for m, values in zip(medians, per_node)]
        above = [max(values) - m for m, values in zip(medians, per_node)]
        ax.errorbar(node_counts, medians, yerr=[below, above], label=label, color=colour,
                    marker=marker, markersize=7, linewidth=2, capsize=3)


def plot_efficiency(ax):
    ax.axhline(1.0, color="black", linestyle="--", linewidth=1, label="Ideal")
    for hiding, (label, colour, marker) in SERIES.items():
        base = statistics.median(time_per_step[(node_counts[0], hiding)])
        efficiency = [base / statistics.median(time_per_step[(nodes, hiding)]) for nodes in node_counts]
        ax.plot(node_counts, efficiency, label=label, color=colour, marker=marker, markersize=7, linewidth=2)


# figure 1: MLUPS per node; the whole range from zero, and an inset close to the data
fig, ax = plt.subplots(figsize=(6.4, 4.2))
plot_mlups(ax)
style_axes(ax, "MLUPS per node")
ax.set_ylim(0, 1.15 * ax.get_ylim()[1])  # room above the highest point
ax.legend(frameon=False, loc="center left", bbox_to_anchor=(0, 0.42))  # left of the inset

inset = zoom_inset(ax)
plot_mlups(inset)
inset.set_ylim(0.875 * inset.get_ylim()[1], 1.0125 * inset.get_ylim()[1])
mark_zoomed_region(ax, inset)

fig.tight_layout()
#fig.savefig("weak_mlups_per_node.pdf")
fig.savefig("weak_mlups_per_node.png", dpi=800)

# figure 2: parallel efficiency, t(1 node) / t(n nodes) with median times; the whole range
# from zero, and an inset close to the data
fig, ax = plt.subplots(figsize=(6.4, 4.2))
plot_efficiency(ax)
style_axes(ax, "Parallel efficiency")
ax.set_ylim(0, 1.1)
ax.legend(frameon=False, loc="center left", bbox_to_anchor=(0, 0.42))  # left of the inset

inset = zoom_inset(ax)
plot_efficiency(inset)
inset.set_ylim(0.95, 1.02)
mark_zoomed_region(ax, inset)

fig.tight_layout()
#fig.savefig("weak_efficiency.pdf")
fig.savefig("weak_efficiency.png", dpi=800)

# the numbers behind the plots
print("nodes  hiding  median MLUPS/node  efficiency")
for hiding in SERIES:
    base = statistics.median(time_per_step[(node_counts[0], hiding)])
    for nodes in node_counts:
        per_node = statistics.median(mlups[(nodes, hiding)]) / nodes
        efficiency = base / statistics.median(time_per_step[(nodes, hiding)])
        print(f"{nodes:5d}  {'on ' if hiding else 'off'}     {per_node:17.0f}  {efficiency:10.3f}")
