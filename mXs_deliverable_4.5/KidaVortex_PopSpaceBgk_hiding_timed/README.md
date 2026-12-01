# KidaVortex_PopSpaceBgk_hiding_timed

Timed run of the fully periodic 3D Kida vortex with the population space implementation of the BGK collision operator.
The simulation uses:

- The D3Q27 stencil, the pull streaming pattern, 3rd order polynomial equilibrium distribution
- Overlapping communication during computation.
- Managed (unified) memory in GPU builds, host memory in CPU builds.

The same case without communication hiding is `../KidaVortex_PopSpaceBgk_timed`.

The case can be built using presets provided in the `CMakeUserPresets.json` file.
The executable and associated parameter file are in `build/<preset>/mXs_deliverable_4.5/KidaVortex_PopSpaceBgk_hiding_timed/`.

For a CUDA accelerated GPU build
```bash
cmake --preset mxs-cuda
cmake --build --preset mxs-cuda --target KidaVortex_PopSpaceBgk_hiding_timed -j 16
```

On LUMI, first load:
```bash
module purge
module load LUMI/25.09 partition/G PrgEnv-cray cray-mpich rocm/6.4.4 buildtools/25.09 lumi-CrayPath
```
Then build using the `mxs-lumi-g` cmake preset.
Prior to running, ensure that the `HSA_XNACK` environment variable is set (`export HSA_XNACK=1`). Without it,
managed memory stays in host memory and is read over the CPU–GPU link.
