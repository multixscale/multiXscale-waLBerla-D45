"""Count the instructions in each StreamCollide kernel of an AMDGPU assembly file.

Usage: python count_asm.py <file.s>

Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
"""

import re
import sys
from collections import Counter


def short_name(mangled_name):
    """KidaVortex_<case>_timed::gen::... -> <case>, e.g. 'PopSpaceBgk'."""
    found = re.search(r"KidaVortex_([A-Za-z]+)_timed", mangled_name)
    return found.group(1) if found else mangled_name


# instruction counts per kernel: {kernel name: Counter({mnemonic: count})}
kernels = {}
current_kernel = None

with open(sys.argv[1]) as asm:
    for line in asm:
        # a kernel starts at its label, e.g. "_ZN12KidaVortex3D...StreamCollide...:"
        label = re.match(r"^(_Z\S*StreamCollide\S*):", line)
        if label:
            current_kernel = short_name(label.group(1))
            kernels[current_kernel] = Counter()
            continue

        # ... and ends at the next ".Lfunc_end" label
        if current_kernel and line.startswith(".Lfunc_end"):
            current_kernel = None
            continue

        # instruction lines start with whitespace and a lower-case mnemonic;
        # directives start with "." and comments with ";", so they don't match
        if current_kernel:
            instruction = re.match(r"^\s+([a-z][a-z0-9_]*)", line)
            if instruction:
                kernels[current_kernel][instruction.group(1)] += 1

# instruction groups to report: (row label, test on the mnemonic)
groups = [
    ("global loads",            lambda m: m.startswith("global_load")),
    ("global stores",           lambda m: m.startswith("global_store")),
    ("scratch loads/stores",    lambda m: m.startswith(("scratch_", "buffer_"))),
    ("AGPR moves (v_accvgpr)",  lambda m: m.startswith("v_accvgpr")),
    ("f64 fma",                 lambda m: m.startswith(("v_fma_f64", "v_fmac_f64"))),
    ("f64 mul",                 lambda m: m.startswith("v_mul_f64")),
    ("f64 add",                 lambda m: m.startswith("v_add_f64")),
    ("f64 div/rcp steps",       lambda m: m.startswith(("v_div_", "v_rcp_f64"))),
    ("other vector (v_*)",      lambda m: m.startswith("v_") and not m.startswith(
        ("v_fma_f64", "v_fmac_f64", "v_mul_f64", "v_add_f64", "v_div_", "v_rcp_f64", "v_accvgpr"))),
    ("scalar (s_*)",            lambda m: m.startswith("s_") and m != "s_waitcnt"),
    ("waits (s_waitcnt)",       lambda m: m == "s_waitcnt"),
    ("total",                   lambda m: True),
]

names = list(kernels)
print(f"{'':26s}" + "".join(f"{name[:24]:>26s}" for name in names))
for label, belongs in groups:
    counts = [sum(n for m, n in kernels[name].items() if belongs(m)) for name in names]
    print(f"{label:26s}" + "".join(f"{c:>26d}" for c in counts))

# the assembly rows of Table 1: all instructions, FP64 fma + mul + add (division steps not
# counted), and scratch (spill) loads and stores
def group_count(name, label):
    belongs = dict(groups)[label]
    return sum(n for m, n in kernels[name].items() if belongs(m))


print("\nTable 1 rows")
print(f"{'':26s}" + "".join(f"{name[:24]:>26s}" for name in names))
table_rows = [
    ("Instructions in kernel", lambda name: group_count(name, "total")),
    ("FP64 operations in kernel", lambda name: sum(group_count(name, g) for g in ("f64 fma", "f64 mul", "f64 add"))),
    ("Scratch (spill) instr.", lambda name: group_count(name, "scratch loads/stores")),
]
for label, value in table_rows:
    print(f"{label:26s}" + "".join(f"{value(name):>26d}" for name in names))
