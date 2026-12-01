#!/bin/bash -l
# Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
#
# PopSpaceBgk on one MI250X GCD with 512^3 cells, the largest block that fits into the 64 GB of
# HBM of one GCD: MLUPS of 200 timed steps, and the peak host memory of the run. The fields live in
# managed memory and are first populated in host memory, so the run needs about 47 GiB of host
# memory as well.
#
# Usage, from the repository root after building KidaVortex_PopSpaceBgk_timed with the mxs-lumi-g
# preset:
#   sbatch --account=<your project> mXs_deliverable_4.5/utils/kida_single_gcd.sh build/mxs-lumi-g
# Output: the job log kidasinglegcd.<job id>.out with the MLUPS line. The peak host memory is the
# MaxRSS of the job step:
#   sacct -j <job id> --format=JobID,MaxRSS
#
#SBATCH --job-name=kidasinglegcd
#SBATCH --output=%x.%j.out
#SBATCH --partition=small-g
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gpus-per-node=1
#SBATCH --mem=60G
#SBATCH --time=0-00:15:00

module purge
module load LUMI/25.09 partition/G PrgEnv-cray cray-mpich rocm/6.4.4 lumi-CrayPath

# without it, managed memory stays in host memory and is read over the CPU-GPU link
export HSA_XNACK=1

if [ $# -lt 1 ]; then
    echo "usage: sbatch --account=<your project> $0 <build directory>" >&2
    exit 1
fi
app=KidaVortex_PopSpaceBgk_timed
app_dir=$(realpath "$1")/mXs_deliverable_4.5/${app}

# the parameter file sets 100^3 cells; the command line overrides it
srun "${app_dir}/${app}" "${app_dir}/${app}.prm" -Domain.cellsPerBlock="<512,512,512>" || exit 1
