#!/bin/bash -l
# Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
#
# Hardware counters of the StreamCollide kernel of the three timed Kida vortex applications on one
# MI250X GCD (100^3 cells, 200 time steps, from each application's parameter file).
#
# Usage, from mXs_deliverable_4.5 after building the three applications with the mxs-lumi-g preset:
#   sbatch --account=<your project> utils/kida_counters.sh ../build/mxs-lumi-g
# Output: one folder cnt_<application>_<counter set>/ per run, in the folder sbatch was called from,
# holding rocprofv3's CSV files, and the job log kidacounters.<job id>.out.
#
#SBATCH --job-name=kidacounters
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

# one rocprofv3 run per counter set: a run fails if its counters don't fit in one pass
counter_sets=(
    "traffic:FETCH_SIZE WRITE_SIZE"
    "cycles:SQ_WAVE_CYCLES SQ_WAIT_ANY SQ_WAIT_INST_ANY SQ_ACTIVE_INST_ANY"
    "insts:SQ_WAVES SQ_INSTS_VALU SQ_INSTS_VMEM_RD SQ_INSTS_VMEM_WR"
    "units:MemUnitStalled VALUBusy TCC_HIT_sum TCC_MISS_sum"
)

for app in "${applications[@]}"; do
    for set in "${counter_sets[@]}"; do
        set_name=${set%%:*}    # the text before the colon, e.g. "traffic"
        counters=${set#*:}     # the text after the colon, e.g. "FETCH_SIZE WRITE_SIZE"

        echo "===== ${app}, ${set_name}: ${counters} ====="
        srun rocprofv3 --kernel-include-regex StreamCollide --output-format csv \
             -d "cnt_${app}_${set_name}" --pmc ${counters} \
             -- "${apps_dir}/${app}/${app}" "${apps_dir}/${app}/${app}.prm" || exit 1
    done
done
