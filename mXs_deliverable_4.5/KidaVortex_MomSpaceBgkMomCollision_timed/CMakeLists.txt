walberla_link_files_to_builddir (*.prm)

add_executable (KidaVortex_MomSpaceBgkMomCollision_timed)
target_sources (KidaVortex_MomSpaceBgkMomCollision_timed PRIVATE KidaVortex_MomSpaceBgkMomCollision_timed.cpp)
walberla_set_gpu_language (KidaVortex_MomSpaceBgkMomCollision_timed.cpp)

walberla_generate_sources (KidaVortex_MomSpaceBgkMomCollision_timed SCRIPTS KidaVortex_MomSpaceBgkMomCollision_timed_sweeps.py AUTO_LANGUAGE)

target_link_libraries (
    KidaVortex_MomSpaceBgkMomCollision_timed
    PRIVATE walberla::v8 walberla::blockforest walberla::core walberla::domain_decomposition walberla::timeloop
)
