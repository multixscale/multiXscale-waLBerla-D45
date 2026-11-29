walberla_link_files_to_builddir (*.prm)

add_executable (KidaVortex_MomSpaceBgkPopCollision_timed)
target_sources (KidaVortex_MomSpaceBgkPopCollision_timed PRIVATE KidaVortex_MomSpaceBgkPopCollision_timed.cpp)
walberla_set_gpu_language (KidaVortex_MomSpaceBgkPopCollision_timed.cpp)

walberla_generate_sources (KidaVortex_MomSpaceBgkPopCollision_timed SCRIPTS KidaVortex_MomSpaceBgkPopCollision_timed_sweeps.py AUTO_LANGUAGE)

target_link_libraries (
    KidaVortex_MomSpaceBgkPopCollision_timed
    PRIVATE walberla::v8 walberla::blockforest walberla::core walberla::domain_decomposition walberla::timeloop
)
