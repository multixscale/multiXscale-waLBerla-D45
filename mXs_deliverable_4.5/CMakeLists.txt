#   Applications of MxS deliverable 4.5 (fully periodic 3D Kida vortex on waLBerla v8 with SweepGen).
#   Built when WALBERLA_BUILD_MXS_DELIVERABLE is ON (see the presets in CMakeUserPresets.json).

if(NOT WALBERLA_ENABLE_SWEEPGEN)
    message (FATAL_ERROR "mXs_deliverable_4.5 needs SweepGen: set WALBERLA_ENABLE_SWEEPGEN to ON.")
endif()

add_subdirectory (KidaVortex_PopSpaceBgk)
add_subdirectory (KidaVortex_PopSpaceBgk_timed)
add_subdirectory (KidaVortex_PopSpaceBgk_hiding_timed)
add_subdirectory (KidaVortex_MomSpaceBgkPopCollision_timed)
add_subdirectory (KidaVortex_MomSpaceBgkMomCollision_timed)
