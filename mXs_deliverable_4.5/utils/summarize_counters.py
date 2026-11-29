"""Average the hardware counters of the StreamCollide kernel per application.

Usage: python3 utils/summarize_counters.py [<folder>]
<folder> holds the cnt_<application>_<counter set> folders written by kida_counters.sh
(default: the current folder). The first StreamCollide dispatch of each run (the untimed warm-up
step) is left out.

Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
"""

import csv
import glob
import os
import sys
from collections import defaultdict

CASES = ["KidaVortex_PopSpaceBgk_timed", "KidaVortex_MomSpaceBgkPopCollision_timed",
         "KidaVortex_MomSpaceBgkMomCollision_timed"]
SHORT = {case: case[len("KidaVortex_"):-len("_timed")] for case in CASES}   # works in Python 3.6
COUNTER_SETS = ["traffic", "cycles", "insts", "units"]
folder_root = sys.argv[1] if len(sys.argv) > 1 else "."

# per_dispatch[case][counter][dispatch id] = counter value, summed over all rows of that dispatch
per_dispatch = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
counter_order = []

# durations[case][counter set][dispatch id] = kernel duration in ns (End_Timestamp - Start_Timestamp)
durations = defaultdict(lambda: defaultdict(dict))
set_order = []

for path in sorted(glob.glob(os.path.join(folder_root, "cnt_*", "**", "*_counter_collection.csv"), recursive=True)):
    # e.g. "cnt_KidaVortex_PopSpaceBgk_timed_traffic": application, then the counter set
    folder = os.path.relpath(path, folder_root).split(os.sep)[0]
    case, set_name = folder[len("cnt_"):].rsplit("_", 1)
    if case not in CASES or set_name not in COUNTER_SETS:
        print(f"skipping {path}: unknown application or counter set")
        continue
    if set_name not in set_order:
        set_order.append(set_name)

    with open(path) as csv_file:
        rows = [row for row in csv.DictReader(csv_file) if "StreamCollide" in row["Kernel_Name"]]
    if not rows:
        print(f"no StreamCollide rows in {path}")
        continue

    warm_up = min(int(row["Dispatch_Id"]) for row in rows)
    for row in rows:
        dispatch = int(row["Dispatch_Id"])
        if dispatch == warm_up:
            continue
        counter = row["Counter_Name"]
        if counter not in counter_order:
            counter_order.append(counter)
        per_dispatch[case][counter][dispatch] += float(row["Counter_Value"])
        durations[case][set_name][dispatch] = int(row["End_Timestamp"]) - int(row["Start_Timestamp"])


def mean_per_dispatch(case, counter):
    values = per_dispatch[case][counter].values()
    return sum(values) / len(values) if values else float("nan")


print("Mean per StreamCollide call (warm-up call left out)\n")
print(f"{'counter':22s}" + "".join(f"{SHORT[case]:>26s}" for case in CASES) + f"{'PopSpace / SRT':>16s}")
for counter in counter_order:
    means = [mean_per_dispatch(case, counter) for case in CASES]
    ratio = means[0] / means[1] if means[1] else float("nan")
    print(f"{counter:22s}" + "".join(f"{m:>26.4g}" for m in means) + f"{ratio:>16.3f}")

# the counter rows of Table 1, in the units of the table
def table_row(label, values, fmt):
    print(f"{label:34s}" + "".join(f"{fmt.format(v):>26s}" for v in values))


def per_wave(case, counter):
    return mean_per_dispatch(case, counter) / mean_per_dispatch(case, "SQ_WAVES")


def megabytes(case, counter):
    # FETCH_SIZE and WRITE_SIZE are in KiB (1024 bytes); the table uses MB (10^6 bytes)
    return mean_per_dispatch(case, counter) * 1024 / 1e6


print("\nTable 1 rows")
print(f"{'':34s}" + "".join(f"{SHORT[case]:>26s}" for case in CASES))
if "SQ_WAVES" in counter_order:
    table_row("Waves per call", [mean_per_dispatch(case, "SQ_WAVES") for case in CASES], "{:,.0f}")
if "SQ_WAVES" in counter_order and "SQ_INSTS_VALU" in counter_order:
    table_row("Vector instructions per wave", [per_wave(case, "SQ_INSTS_VALU") for case in CASES], "{:.0f}")
if "SQ_WAVES" in counter_order and "SQ_INSTS_VMEM_RD" in counter_order and "SQ_INSTS_VMEM_WR" in counter_order:
    table_row("Memory reads / writes per wave",
              [f"{per_wave(case, 'SQ_INSTS_VMEM_RD'):.0f} / {per_wave(case, 'SQ_INSTS_VMEM_WR'):.0f}" for case in CASES],
              "{}")
if "FETCH_SIZE" in counter_order:
    table_row("Data read per call (MB)", [megabytes(case, "FETCH_SIZE") for case in CASES], "{:.0f}")
if "WRITE_SIZE" in counter_order:
    table_row("Data written per call (MB)", [megabytes(case, "WRITE_SIZE") for case in CASES], "{:.0f}")

print("\ncalls used per application (first counter):",
      {SHORT[case]: len(per_dispatch[case][counter_order[0]]) for case in CASES} if counter_order else "none")

print("\nMean StreamCollide duration per call while counters were collected, in microseconds")
print(f"{'counter set':22s}" + "".join(f"{SHORT[case]:>26s}" for case in CASES) + f"{'PopSpace / SRT':>16s}")
for set_name in set_order:
    means = []
    for case in CASES:
        values = durations[case][set_name].values()
        means.append(sum(values) / len(values) / 1000 if values else float("nan"))
    ratio = means[0] / means[1] if means[1] else float("nan")
    print(f"{set_name:22s}" + "".join(f"{m:>26.1f}" for m in means) + f"{ratio:>16.3f}")
