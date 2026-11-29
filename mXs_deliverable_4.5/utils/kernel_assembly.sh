#!/bin/bash
# Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
# Writes the gfx90a assembly of the generated kernels of one or more applications and counts the
# instructions in each StreamCollide kernel. Needs no GPU: it only compiles, so it runs on a login node.
#
# How it works: the build already knows the exact command that compiles each generated kernel file
# (<target>_sweeps.hip). We take that command from ninja, and change it so that the compiler writes
# device assembly instead of an object file:
#   -c                     ->  --cuda-device-only -S   (device code only, as assembly)
#   -o <object file>       ->  -o <target>_gfx90a.s
#   -MD -MT ... -MF ...    ->  removed                 (dependency file, not needed here)
#
# Usage, from mXs_deliverable_4.5 after building with the mxs-lumi-g preset:
#   bash utils/kernel_assembly.sh ../build/mxs-lumi-g KidaVortex_PopSpaceBgk_timed [<more targets> ...]
# Output: <target>_gfx90a.s in the current directory, and the instruction table of each target.

set -euo pipefail   # stop at the first error, unset variable or failing command in a pipe

if [ $# -lt 2 ]; then
    echo "usage: $0 <build directory> <target> [<target> ...]" >&2
    exit 1
fi

build_dir=$(realpath "$1")
shift
script_dir=$(dirname "$(realpath "$0")")   # count_asm.py lives next to this script
out_dir=$PWD

for target in "$@"; do
    # the compile command of the generated kernel file
    compile_command=$(ninja -C "$build_dir" -t commands "$target" | grep -- "-c .*${target}_sweeps\.hip" || true)
    if [ -z "$compile_command" ]; then
        echo "$target: no compile command for ${target}_sweeps.hip found in $build_dir" >&2
        exit 1
    fi

    asm_file="$out_dir/${target}_gfx90a.s"
    assembly_command=$(echo "$compile_command" | sed -E \
        -e 's/ -MD -MT [^ ]+ -MF [^ ]+//' \
        -e "s| -o [^ ]+| -o $asm_file|" \
        -e 's/ -c / --cuda-device-only -S /')

    # ninja's commands use paths relative to the build directory, so run it from there
    echo "== $target"
    (cd "$build_dir" && eval "$assembly_command")
    python3 "$script_dir/count_asm.py" "$asm_file"
done
