#!/bin/bash -l
# Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
#
# Cost of communication hiding on one MI250X GCD with 160^3 cells, where there is no inter-process
# communication to hide: no hiding, hiding with waLBerla's default inner/outer split (1,1,1), and
# hiding with the split (8,1,1) that keeps the inner region aligned with the field rows.
# One throwaway run, then three rounds; each round runs the three variants one after the other.
#
# Usage, from the repository root after building KidaVortex_PopSpaceBgk_timed and
# KidaVortex_PopSpaceBgk_hiding_timed with the mxs-lumi-g preset:
#   sbatch --account=<your project> mXs_deliverable_4.5/utils/kida_hiding_split.sh build/mxs-lumi-g
# Output: the job log kidahidingsplit.<job id>.out; read it with
#   python3 mXs_deliverable_4.5/utils/summarize_hiding_split.py kidahidingsplit.<job id>.out
#
#SBATCH --job-name=kidahidingsplit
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
cells="<160,160,160>"

# run <variant name>: one run of that variant
run() {
    case $1 in
        nohiding) app=KidaVortex_PopSpaceBgk_timed;        extra="" ;;
        split1)   app=KidaVortex_PopSpaceBgk_hiding_timed; extra="-CommunicationHiding.innerOuterSplit=<1,1,1>" ;;
        split8)   app=KidaVortex_PopSpaceBgk_hiding_timed; extra="-CommunicationHiding.innerOuterSplit=<8,1,1>" ;;
    esac
    srun "${apps_dir}/${app}/${app}" "${apps_dir}/${app}/${app}.prm" -Domain.cellsPerBlock="${cells}" ${extra} || exit 1
}

echo "===== throwaway ====="
run nohiding

for round in 1 2 3; do
    for variant in nohiding split1 split8; do
        echo "===== round ${round}, ${variant} ====="
        run ${variant}
    done
done
