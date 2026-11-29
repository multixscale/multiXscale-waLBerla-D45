#!/bin/bash -l
# Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
#
# Time per call of the StreamCollide kernel of the three timed Kida vortex applications on one
# MI250X GCD (100^3 cells, 200 time steps, from each application's parameter file). Four rounds;
# each round runs the three applications one after the other, so that a slow phase of the node
# does not fall on one application only.
#
# Usage, from mXs_deliverable_4.5 after building the three applications with the mxs-lumi-g preset:
#   sbatch --account=<your project> utils/kida_kerneltrace.sh ../build/mxs-lumi-g
# Output: one folder trace_<application>_<round>/ per run, in the folder sbatch was called from;
# the kernel statistics file in it (*kernel_stats.csv) gives the mean time per call.
#
#SBATCH --job-name=kidakerneltrace
#SBATCH --output=%x.%j.out
#SBATCH --partition=small-g
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gpus-per-node=1
#SBATCH --time=0-00:15:00

module purge
module load LUMI/25.09 partition/G PrgEnv-cray cray-mpich rocm/6.4.4 lumi-CrayPath

# without it, managed memory stays in host memory and is read over the CPU-GPU link
export HSA_XNACK=1

if [ $# -lt 1 ]; then
    echo "usage: sbatch --account=<your project> $0 <build directory>" >&2
    exit 1
fi
apps_dir=$(realpath "$1")/mXs_deliverable_4.5

applications=(
    KidaVortex_MomSpaceBgkMomCollision_timed
    KidaVortex_MomSpaceBgkPopCollision_timed
    KidaVortex_PopSpaceBgk_timed
)

for round in 1 2 3 4; do
    for app in "${applications[@]}"; do
        echo "===== round ${round}, ${app} ====="
        srun rocprofv3 --kernel-trace --stats --kernel-include-regex StreamCollide --output-format csv \
             -d "trace_${app}_${round}" \
             -- "${apps_dir}/${app}/${app}" "${apps_dir}/${app}/${app}.prm" || exit 1
    done
done
