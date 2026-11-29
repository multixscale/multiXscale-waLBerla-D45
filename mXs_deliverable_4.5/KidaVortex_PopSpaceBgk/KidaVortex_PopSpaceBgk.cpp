//======================================================================================================================
//
//  This file is part of waLBerla. waLBerla is free software: you can
//  redistribute it and/or modify it under the terms of the GNU General Public
//  License as published by the Free Software Foundation, either version 3 of
//  the License, or (at your option) any later version.
//
//  waLBerla is distributed in the hope that it will be useful, but WITHOUT
//  ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
//  FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License
//  for more details.
//
//  You should have received a copy of the GNU General Public License along
//  with waLBerla (see COPYING.txt). If not, see <http://www.gnu.org/licenses/>.
//
//  This work is part of Deliverable 4.5 of the MultiXscale EuroHPC project.
//  author: Anirudh Jonnalagadda, Ph.D.
//
//! \file KidaVortex_PopSpaceBgk.cpp
//! \brief Fully periodic 3D Kida vortex, D3Q27, population-space BGK (lbmpy PopulationSpaceBGK)
//!        with an order-3 polynomial equilibrium. Untimed run with VTK output.
//
//======================================================================================================================

#include "blockforest/all.h"
#include "core/all.h"
#include "domain_decomposition/SharedSweep.h"
#include "stencil/D3Q27.h"
#include "timeloop/all.h"
#include "vtk/all.h"

#include "walberla/v8/HaloExchange.hpp"
#include "walberla/v8/Memory.hpp"
#include "walberla/v8/Sweep.hpp"

#if defined(WALBERLA_BUILD_WITH_GPU_SUPPORT)
#   include "gpu/DeviceSelectMPI.h"
#endif

#include "gen/KidaVortex_PopSpaceBgk_sweeps.hpp"

namespace KidaVortex_PopSpaceBgk
{
using namespace walberla;
using namespace walberla::v8;

// managed (unified) memory in GPU builds, host memory otherwise
using MemoryTag = memtag::automatic;

using LbStencil     = stencil::D3Q27;
using ScalarField_T = memory::Field< real_t, 1, MemoryTag >;
using VectorField_T = memory::Field< real_t, 3, MemoryTag >;
using PdfField_T    = memory::Field< real_t, LbStencil::Q, MemoryTag >;

void run(int argc, char** argv)
{
   Environment env{ argc, argv };

#if defined(WALBERLA_BUILD_WITH_GPU_SUPPORT)
   // one GPU per MPI rank on a node
   gpu::selectDeviceBasedOnMpiRank();
#endif

   const auto config = env.config();

   // ============================================================================================================== //
   //   Domain: one block per MPI rank, periodic in x, y and z                                                       //
   // ============================================================================================================== //
   Config::BlockHandle domainParams = config->getBlock("Domain");
   const Vector3< uint_t > numBlocks     = domainParams.getParameter< Vector3< uint_t > >("blocks");
   const Vector3< uint_t > cellsPerBlock = domainParams.getParameter< Vector3< uint_t > >("cellsPerBlock");

   const Vector3< uint_t > cells{ numBlocks[0] * cellsPerBlock[0], numBlocks[1] * cellsPerBlock[1],
                                  numBlocks[2] * cellsPerBlock[2] };

   // one unit of length per cell
   const AABB domainAabb{ 0_r, 0_r, 0_r, real_c(cells[0]), real_c(cells[1]), real_c(cells[2]) };

   auto blocks = blockforest::createUniformBlockGrid(domainAabb, numBlocks[0], numBlocks[1], numBlocks[2],
                                                     cellsPerBlock[0], cellsPerBlock[1], cellsPerBlock[2],
                                                     /* oneBlockPerProcess */ true,
                                                     /* periodic in x, y, z */ true, true, true);

   // ============================================================================================================== //
   //   Physical parameters                                                                                          //
   // ============================================================================================================== //
   Config::BlockHandle appParams = config->getBlock("ApplicationParameters");
   const real_t u_0      = appParams.getParameter< real_t >("u_0");       // velocity scale
   const real_t reynolds = appParams.getParameter< real_t >("Reynolds");  // Re = u_0 L0 / nu
   const real_t runtime  = appParams.getParameter< real_t >("runtime");   // in units of L0 / u_0
   const real_t L_0      = appParams.getParameter< real_t >("L0");        // length scale in cells

   const real_t latticeViscosity = (u_0 * L_0) / reynolds;
   const uint_t numTimeSteps     = static_cast< uint_t >(runtime * L_0 / u_0);

   // ============================================================================================================== //
   //   Fields and initial state                                                                                     //
   // ============================================================================================================== //
   ScalarField_T rho{ *blocks };
   VectorField_T u{ *blocks };
   PdfField_T pdfs{ *blocks };

   gen::SetInitialState setInitialState{ blocks, rho, u, u_0 };
   gen::InitPdfs initPdfs{ pdfs, rho, u };

   for (auto& block : *blocks)
   {
      setInitialState(&block);
      initPdfs(&block);
   }

   // ============================================================================================================== //
   //   Halo exchange of the PDFs (pull streaming) and the stream-collide sweep                                      //
   // ============================================================================================================== //
   auto haloExchange = HaloExchange::create< LbStencil, MemoryTag >(blocks)
                          .sync(halo_exchange::streamPullSync< LbStencil >(pdfs))
                          .makeShared();

   auto streamCollide = std::make_shared< gen::LBM::StreamCollide >(pdfs, rho, u, latticeViscosity);

   // fill the ghost layers once before the first time step
   (*haloExchange)();

   // ============================================================================================================== //
   //   Time loop: stream-collide, then the halo exchange                                                            //
   // ============================================================================================================== //
   SweepTimeloop loop{ blocks->getBlockStorage(), numTimeSteps };

   loop.add() << Sweep(makeSharedSweep(streamCollide), "StreamCollide")
              << AfterFunction(SharedFunctor(haloExchange), "communication");

   RemainingTimeLogger logger{ numTimeSteps };
   loop.addFuncAfterTimeStep(logger, "remaining time logger");

   // ============================================================================================================== //
   //   VTK output                                                                                                   //
   //     vtkWriteFrequency > 0: every vtkWriteFrequency steps (starting with step 0) and the final step              //
   //     vtkWriteFrequency = 0: the initial and the final step                                                      //
   // ============================================================================================================== //
   Config::BlockHandle outputParams = config->getBlock("OutputParameters");
   const uint_t vtkWriteFrequency   = outputParams.getParameter< uint_t >("vtkWriteFrequency", 0);

   auto vtkOutput = vtk::createVTKOutput_BlockData(*blocks, "vtk", vtkWriteFrequency, 0, false, "vtk_results",
                                                   "simulation_step", false, true, true, false, 0);

   // in GPU builds the fields are read on the host: wait for the GPU first
   vtkOutput->addBeforeFunction([]() { sweep::sync(); });

   // density and velocity, in double precision
   vtkOutput->addCellDataWriter(make_shared< memory::FieldVtkWriter< ScalarField_T, real_t > >(rho, "density"));
   vtkOutput->addCellDataWriter(make_shared< memory::FieldVtkWriter< VectorField_T, real_t > >(u, "velocity"));

   if (vtkWriteFrequency > 0)
      loop.addFuncBeforeTimeStep(vtk::writeFiles(vtkOutput), "VTK Output");
   else
      vtkOutput->forceWrite(0);

   // ============================================================================================================== //
   //   Run                                                                                                          //
   // ============================================================================================================== //
   WALBERLA_LOG_INFO_ON_ROOT("\nFully periodic Kida vortex flow\n"
                             << "\t1. Uniform grid with (" << cells[0] << "," << cells[1] << "," << cells[2]
                             << ") cells, " << numBlocks[0] * numBlocks[1] * numBlocks[2] << " blocks\n"
                             << "\t2. Stencil: D3Q27\n"
                             << "\t3. Collision operator: population-space BGK\n"
                             << "\t4. Equilibrium: polynomial, order 3\n"
                             << "\t5. Lattice viscosity: " << latticeViscosity << "\n"
                             << "\t6. Time steps: " << numTimeSteps << "\n"
                             << "\t7. VTK write frequency: " << vtkWriteFrequency << "\n"
                             << "\t8. Parameters: L0 = " << L_0 << ", Reynolds = " << reynolds << ", u_0 = " << u_0
                             << ", runtime = " << runtime)

   loop.run();

   // final state
   vtkOutput->forceWrite(numTimeSteps);
}

} // namespace KidaVortex_PopSpaceBgk

int main(int argc, char** argv)
{
   KidaVortex_PopSpaceBgk::run(argc, argv);
   return EXIT_SUCCESS;
}
