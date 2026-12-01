#!/bin/bash -l
# Written with Claude Opus 5.5 (Anthropic) during the LUMI-G performance study.
#
# Strong scaling of PopSpaceBgk on LUMI-G: 960^3 cells in total, one block per GCD, one MPI rank per GCD,
# without communication hiding (KidaVortex_PopSpaceBgk_timed) and with it
# (KidaVortex_PopSpaceBgk_hiding_timed, inner/outer split (8,1,1)). One throwaway run, then three
# rounds; each round runs both variants, so that slow phases of the machine affect them alike.
#
# The 1-node configuration is the same as the first weak-scaling point; to save a node-hour,
# copy its rows from scaling_weak.csv into scaling_strong.csv instead of running --nodes=1.
#
# Usage, from the repository root after building both applications with the mxs-lumi-g preset;
# one job per node count, run one after the other because they append to the same results file:
#   sbatch --account=<your project> --nodes=<1, 2, 4 or 8> --dependency=singleton \
#       mXs_deliverable_4.5/utils/kida_strong.sh build/mxs-lumi-g
# Output, in the folder sbatch was called from: one line per timed run appended to scaling_strong.csv,
# and the job log kidastrong.<job id>.out. Read the results with
#   python3 mXs_deliverable_4.5/utils/summarize_scaling.py scaling_strong.csv strong
#
#SBATCH --job-name=kidastrong
#SBATCH --output=%x.%j.out
#SBATCH --partition=standard-g
#SBATCH --ntasks-per-node=8
#SBATCH --gpus-per-node=8
#SBATCH --time=0-01:00:00

module purge
module load LUMI/25.09 partition/G PrgEnv-cray cray-mpich rocm/6.4.4 lumi-CrayPath

# without it, managed memory stays in host memory and is read over the CPU-GPU link
export HSA_XNACK=1

if [ $# -lt 1 ]; then
    echo "usage: sbatch --account=<your project> --nodes=<n> --dependency=singleton $0 <build directory>" >&2
    exit 1
fi
apps_dir=$(realpath "$1")/mXs_deliverable_4.5
results=$PWD/scaling_strong.csv

NP=$(( SLURM_JOB_NUM_NODES * 8 ))   # one rank per GCD

# blocks per direction (one block per rank) and cells per block; blocks x cells = 960^3
case $NP in
     8) BLOCKS="<2,2,2>"; CELLS="<480,480,480>" ;;
    16) BLOCKS="<2,2,4>"; CELLS="<480,480,240>" ;;
    32) BLOCKS="<2,4,4>"; CELLS="<480,240,240>" ;;
    64) BLOCKS="<4,4,4>"; CELLS="<240,240,240>" ;;
     *) echo "no block layout for $NP ranks" >&2; exit 1 ;;
esac

# usage: run <hiding: 0 or 1> <results file>
# Runs one timed application on all ranks and appends one line to the results file:
#   processes,cellsPerBlock,timeSteps,commHiding,wallTime,MLUPs
TIME_STEPS=200   # fixed in the timed applications

run () {
    local hiding=$1 results=$2 app
    if [ "$hiding" = 1 ]; then
        app=KidaVortex_PopSpaceBgk_hiding_timed   # inner/outer split (8,1,1) from its parameter file
    else
        app=KidaVortex_PopSpaceBgk_timed
    fi

    echo "===== ${NP} ranks, blocks ${BLOCKS}, cells per block ${CELLS}, hiding ${hiding} ====="
    # the output goes to the job log and, for reading the result, to a temporary file
    local output
    output=$(mktemp)
    srun -n $NP --cpu-bind=map_cpu:49,57,17,25,1,9,33,41 \
        "${apps_dir}/${app}/${app}" "${apps_dir}/${app}/${app}.prm" \
        "-Domain.blocks=${BLOCKS}" "-Domain.cellsPerBlock=${CELLS}" 2>&1 | tee "$output"
    local status=${PIPESTATUS[0]}   # the exit status of srun, not of tee
    if [ "$status" -ne 0 ]; then
        rm -f "$output"
        exit 1   # stop the job at the first failed run
    fi

    # "Wall time: <seconds> s, MLUPS: <value>" -> "<seconds>,<value>"
    local result
    result=$(sed -nE 's/.*Wall time: ([^ ]+) s, MLUPS: ([^ ]+).*/\1,\2/p' "$output")
    rm -f "$output"
    if [ -z "$result" ]; then
        echo "no result line in the output of this run" >&2
        exit 1
    fi

    [ -s "$results" ] || [ "$results" = /dev/null ] || echo "processes,cellsPerBlock,timeSteps,commHiding,wallTime,MLUPs" > "$results"
    local cells_csv=${CELLS//[<>]/}   # "<480,480,240>" -> "480,480,240"
    echo "${NP},${cells_csv//,/x},${TIME_STEPS},${hiding},${result}" >> "$results"
}

run 0 /dev/null      # throwaway run: the first run in a job was once 12.7% slower

for round in 1 2 3; do
    for hiding in 0 1; do
        run $hiding "$results"
    done
done
