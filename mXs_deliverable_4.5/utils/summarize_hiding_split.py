"""Time per step of the runs of kida_hiding_split.sh.

Usage: python3 mXs_deliverable_4.5/utils/summarize_hiding_split.py kidahidingsplit.<job id>.out

For each variant (no hiding, hiding with split (1,1,1), hiding with split (8,1,1)) prints the time
per step of every round, the median, and the median relative to no hiding. The throwaway run is
left out.

Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
"""

import re
import statistics
import sys

TIME_STEPS = 200   # fixed in the timed applications
VARIANTS = ["nohiding", "split1", "split8"]
LABELS = {"nohiding": "no hiding", "split1": "hiding, split (1,1,1)", "split8": "hiding, split (8,1,1)"}

# step_ms[variant] = time per step in ms, one value per round
step_ms = {variant: [] for variant in VARIANTS}
variant = None
with open(sys.argv[1]) as log:
    for line in log:
        header = re.search(r"===== round \d+, (\w+) =====", line)
        if header:
            variant = header.group(1)
            continue
        if "===== throwaway =====" in line:
            variant = None
            continue
        wall = re.search(r"Wall time: ([0-9.eE+-]+) s", line)
        if wall and variant in step_ms:
            step_ms[variant].append(float(wall.group(1)) / TIME_STEPS * 1e3)
            variant = None

print(f"{'variant':24s}{'rounds (ms per step)':>30s}{'median':>10s}{'vs no hiding':>14s}")
reference = statistics.median(step_ms["nohiding"]) if step_ms["nohiding"] else float("nan")
for variant in VARIANTS:
    values = step_ms[variant]
    if not values:
        print(f"{LABELS[variant]:24s}{'no runs found':>30s}")
        continue
    median = statistics.median(values)
    rounds = ", ".join(f"{v:.2f}" for v in values)
    print(f"{LABELS[variant]:24s}{rounds:>30s}{median:>10.2f}{100 * (median / reference - 1):>+13.1f}%")
