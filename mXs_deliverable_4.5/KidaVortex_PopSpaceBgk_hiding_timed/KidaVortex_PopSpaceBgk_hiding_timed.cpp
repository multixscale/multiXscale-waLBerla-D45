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
//! \file KidaVortex_PopSpaceBgk_hiding_timed.cpp
//! \brief Fully periodic 3D Kida vortex, D3Q27, population-space BGK (lbmpy PopulationSpaceBGK)
//!        with an order-3 polynomial equilibrium. Timed run with no VTK output, with communication hiding:
//!        the inner cells are updated while the halo exchange is in flight, the outer slabs afterwards.
//
//======================================================================================================================

#include "blockforest/all.h"
#include "core/all.h"
#include "domain_decomposition/SharedSweep.h"
#include "stencil/D3Q27.h"
#include "timeloop/all.h"

#include "walberla/v8/HaloExchange.hpp"
#include "walberla/v8/Memory.hpp"
#include "walberla/v8/Sweep.hpp"

#if defined(WALBERLA_BUILD_WITH_GPU_SUPPORT)
#   include "gpu/DeviceSelectMPI.h"
#endif

#include "gen/KidaVortex_PopSpaceBgk_hiding_timed_sweeps.hpp"

namespace KidaVortex_PopSpaceBgk_hiding_timed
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
   const real_t L_0      = appParams.getParameter< real_t >("L0");        // length scale in cells

   const real_t latticeViscosity = (u_0 * L_0) / reynolds;
   const uint_t numTimeSteps = 200; // fixed for timed runs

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

   // ============================================================================================================== //
   //   Communication hiding: split the stream-collide sweep into an inner region and six outer slabs                //
   // ============================================================================================================== //
   // thickness of the outer slabs in x, y and z
   Config::BlockHandle hidingParams = config->getBlock("CommunicationHiding");
   const Vector3< cell_idx_t > split =
      hidingParams.getParameter< Vector3< cell_idx_t > >("innerOuterSplit", Vector3< cell_idx_t >(1, 1, 1));

   for (uint_t i = 0; i < 3; ++i)
   {
      if (2 * split[i] >= cell_idx_c(cellsPerBlock[i]))
      {
         WALBERLA_ABORT("innerOuterSplit " << split << " leaves no inner cells for cellsPerBlock " << cellsPerBlock)
      }
   }
   const Cell innerOuterSplit{ split[0], split[1], split[2] };

   sweep::SweepFactory sweepFactory{ blocks };
   auto streamCollideInner = sweepFactory.commHidingSweep< sweep::INNER >(*streamCollide, innerOuterSplit);
   auto streamCollideOuter = sweepFactory.commHidingSweep< sweep::OUTER >(*streamCollide, innerOuterSplit);

   // no initial halo exchange is needed: every time step starts one before the inner update, and the
   // outer slabs, which read the ghost layers, are updated only after it has finished

   // ============================================================================================================== //
   //   Time loop: start the exchange, update the inner cells, wait for the exchange, update the outer slabs       //
   // ============================================================================================================== //
   SweepTimeloop loop{ blocks->getBlockStorage(), numTimeSteps };

   // the wrapper sweeps are called with a block pointer; "mutable" because calling them may change them
   loop.add() << BeforeFunction([haloExchange] { haloExchange->startCommunication(); }, "start communication")
              << Sweep([streamCollideInner](IBlock* block) mutable { streamCollideInner(block); },
                       "StreamCollide inner");
   loop.add() << BeforeFunction([haloExchange] { haloExchange->wait(); }, "wait for communication")
              << Sweep([streamCollideOuter](IBlock* block) mutable { streamCollideOuter(block); },
                       "StreamCollide outer");

   RemainingTimeLogger logger{ numTimeSteps };
   loop.addFuncAfterTimeStep(logger, "remaining time logger");

   WALBERLA_LOG_INFO_ON_ROOT("\nFully periodic Kida vortex flow\n"
                             << "\t1. Uniform grid with (" << cells[0] << "," << cells[1] << "," << cells[2]
                             << ") cells, " << numBlocks[0] * numBlocks[1] * numBlocks[2] << " blocks\n"
                             << "\t2. Stencil: D3Q27\n"
                             << "\t3. Collision operator: population-space BGK\n"
                             << "\t4. Equilibrium: polynomial, order 3\n"
                             << "\t5. Lattice viscosity: " << latticeViscosity << "\n"
                             << "\t6. Timed run with " << numTimeSteps << " time steps\n"
                             << "\t7. Communication hiding: on, innerOuterSplit " << innerOuterSplit << "\n"
                             << "\t8. Parameters: L0 = " << L_0 << ", Reynolds = " << reynolds << ", u_0 = " << u_0)

   // ============================================================================================================== //
   //   Timed run                                                                                                    //
   // ============================================================================================================== //
   WcTimingPool timingPool;
   WcTimer timer;

   // warm-up: one untimed time step, so that everything created on first use (the shadow PDF buffer of
   // StreamCollide, first touch of managed memory) exists before the timer starts
   loop.singleStep();
   // reset the step counter, so that loop.run() below still does numTimeSteps steps
   loop.setCurrentTimeStepToZero();

   // start all ranks together, with no GPU work pending
   sweep::sync();
   WALBERLA_MPI_WORLD_BARRIER()
   timer.start();
   loop.run(timingPool);
   sweep::sync();   // GPU work is launched asynchronously: wait for it before stopping the timer
   timer.end();

   // the slowest rank determines the run time
   real_t time = real_c(timer.last());
   WALBERLA_MPI_SECTION() { mpi::reduceInplace(time, mpi::MAX); }

   const real_t cellUpdates = real_c(cells[0] * cells[1] * cells[2]) * real_c(numTimeSteps);
   const real_t mlups       = cellUpdates / time * 1e-6_r;

   WALBERLA_LOG_RESULT_ON_ROOT("Wall time: " << time << " s, MLUPS: " << mlups)
}

} // namespace KidaVortex_PopSpaceBgk_hiding_timed

int main(int argc, char** argv)
{
   KidaVortex_PopSpaceBgk_hiding_timed::run(argc, argv);
   return EXIT_SUCCESS;
}
