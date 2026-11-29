"""Time per call of the StreamCollide kernel from the runs of kida_kerneltrace.sh.

Usage: python3 utils/summarize_kerneltrace.py [<folder>]
<folder> holds the trace_<application>_<round> folders written by kida_kerneltrace.sh
(default: the current folder). The first StreamCollide call of each run (the untimed warm-up
step, which also allocates the shadow PDF buffer) is left out; the other 200 calls are averaged.

Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
"""

import csv
import glob
import os
import sys

APPLICATIONS = ["KidaVortex_PopSpaceBgk_timed", "KidaVortex_MomSpaceBgkPopCollision_timed",
                "KidaVortex_MomSpaceBgkMomCollision_timed"]
SHORT = {app: app[len("KidaVortex_"):-len("_timed")] for app in APPLICATIONS}   # works in Python 3.6
folder_root = sys.argv[1] if len(sys.argv) > 1 else "."

# mean_time[application][round] = mean StreamCollide time per call in microseconds
mean_time = {app: {} for app in APPLICATIONS}
calls = {app: {} for app in APPLICATIONS}

for path in sorted(glob.glob(os.path.join(folder_root, "trace_*", "**", "*_kernel_trace.csv"), recursive=True)):
    # e.g. "trace_KidaVortex_PopSpaceBgk_timed_3": application, then the round
    folder = os.path.relpath(path, folder_root).split(os.sep)[0]
    app, round_name = folder[len("trace_"):].rsplit("_", 1)
    if app not in APPLICATIONS:
        print(f"skipping {path}: unknown application")
        continue

    with open(path, newline="") as csv_file:
        launches = [(int(row["Start_Timestamp"]), int(row["End_Timestamp"]))
                    for row in csv.DictReader(csv_file) if "StreamCollide" in row["Kernel_Name"]]
    if len(launches) < 2:
        print(f"skipping {path}: fewer than two StreamCollide calls")
        continue

    launches.sort()                       # in the order they ran
    durations = [(end - start) / 1e3 for start, end in launches[1:]]   # warm-up call left out
    mean_time[app][int(round_name)] = sum(durations) / len(durations)
    calls[app][int(round_name)] = len(durations)

rounds = sorted({r for app in APPLICATIONS for r in mean_time[app]})

print("Mean StreamCollide time per call in microseconds (warm-up call left out)\n")
print(f"{'round':8s}" + "".join(f"{SHORT[app]:>26s}" for app in APPLICATIONS))
for r in rounds:
    print(f"{r:<8d}" + "".join(f"{mean_time[app].get(r, float('nan')):>26.1f}" for app in APPLICATIONS))

print(f"{'range':8s}" + "".join(
    f"{(f'{min(mean_time[app].values()):.0f} - {max(mean_time[app].values()):.0f}' if mean_time[app] else 'nan'):>26s}"
    for app in APPLICATIONS))

# how much longer the moment-space SRT kernel takes than the population-space SRT kernel, per round
pop, mom = APPLICATIONS[1], APPLICATIONS[2]
print(f"\n{SHORT[mom]} longer than {SHORT[pop]}, per round:")
for r in rounds:
    if r in mean_time[pop] and r in mean_time[mom]:
        print(f"  round {r}: {100 * (mean_time[mom][r] / mean_time[pop][r] - 1):.1f} %")

print("\ncalls used per run:", {SHORT[app]: sorted(set(calls[app].values())) for app in APPLICATIONS})
