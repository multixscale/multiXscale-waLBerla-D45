walberla_link_files_to_builddir (*.prm)

add_executable (KidaVortex_PopSpaceBgk)
target_sources (KidaVortex_PopSpaceBgk PRIVATE KidaVortex_PopSpaceBgk.cpp)
walberla_set_gpu_language (KidaVortex_PopSpaceBgk.cpp)

walberla_generate_sources (KidaVortex_PopSpaceBgk SCRIPTS KidaVortex_PopSpaceBgk_sweeps.py AUTO_LANGUAGE)

target_link_libraries (
    KidaVortex_PopSpaceBgk
    PRIVATE walberla::v8 walberla::blockforest walberla::core walberla::domain_decomposition walberla::timeloop
            walberla::vtk
)
