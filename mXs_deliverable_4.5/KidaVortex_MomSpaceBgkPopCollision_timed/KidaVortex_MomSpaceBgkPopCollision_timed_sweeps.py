"""Code generation for KidaVortex_MomSpaceBgkPopCollision_timed.

Generates, in namespace KidaVortex_MomSpaceBgkPopCollision_timed::gen:
    LBM::StreamCollide   stream (pull) and collide, D3Q27, lbmpy's SRT method
                         (collision in population space), order-3 polynomial equilibrium; also writes
                         density and velocity
    InitPdfs             PDFs at equilibrium of the given density and velocity
    SetInitialState      Kida vortex initial density and velocity
"""

import sympy as sp
import pystencils as ps

from lbmpy import LBStencil, Stencil, LBMConfig, Method, create_lb_method
from lbmpy.enums import CollisionSpace
from lbmpy.macroscopic_value_kernels import macroscopic_values_setter
from lbmpy.methods import CollisionSpaceInfo
from lbmpy.relaxationrates import relaxation_rate_from_lattice_viscosity

from pystencilssfg import SourceFileGenerator

import sweepgen as sg
from sweepgen.symbolic import cell, domain
from sweepgen.prefabs import LbmBulk
from sweepgen.build_config import get_build_config


with SourceFileGenerator() as sfg:
    sg.Sweep.use_v8core_fields()
    sfg.namespace("KidaVortex_MomSpaceBgkPopCollision_timed::gen")

    # ========================================== #
    #   initial density and velocity (Kida)      #
    # ========================================== #
    dtype = get_build_config(sfg).get_pystencils_config().get_option("default_dtype")
    rho, u = ps.fields(f"rho, u(3): {dtype}[3D]", layout="fzyx")

    @sg.flow.generate_sweep(sfg)
    def SetInitialState(_eq):
        u_0 = sp.symbols("u_0")

        # coordinates mapped to [0, 2pi) over the whole domain
        x = 2 * sp.pi * (cell.x() - domain.x_min()) / (domain.x_max() - domain.x_min())
        y = 2 * sp.pi * (cell.y() - domain.y_min()) / (domain.y_max() - domain.y_min())
        z = 2 * sp.pi * (cell.z() - domain.z_min()) / (domain.z_max() - domain.z_min())

        _eq.store[rho()] = 1
        _eq.store[u(0)] = u_0 * sp.sin(x) * (sp.cos(3 * y) * sp.cos(z) - sp.cos(y) * sp.cos(3 * z))
        _eq.store[u(1)] = u_0 * sp.sin(y) * (sp.cos(3 * z) * sp.cos(x) - sp.cos(z) * sp.cos(3 * x))
        _eq.store[u(2)] = u_0 * sp.sin(z) * (sp.cos(3 * x) * sp.cos(y) - sp.cos(x) * sp.cos(3 * y))

    # ========================================== #
    #   collision operator                       #
    # ========================================== #
    stencil = LBStencil(Stencil.D3Q27)

    method = create_lb_method(
        stencil=stencil,
        method=Method.SRT,
        relaxation_rate=relaxation_rate_from_lattice_viscosity(sp.Symbol("nu")),
        continuous_equilibrium=False,   # polynomial (discrete) equilibrium
        compressible=True,
        zero_centered=False,
        equilibrium_order=3,
        collision_space_info=CollisionSpaceInfo(CollisionSpace.POPULATIONS),
    )

    # ========================================== #
    #   stream and collide (pull streaming)      #
    # ========================================== #
    lbm_bulk = LbmBulk(sfg, "LBM", LBMConfig(stencil=stencil, lb_method=method, zero_centered=False))
    sfg.generate(lbm_bulk)

    # ========================================== #
    #   initial PDFs at equilibrium              #
    # ========================================== #
    init_pdfs = macroscopic_values_setter(
        lb_method=lbm_bulk.lb_method,
        density=lbm_bulk.rho.center,
        velocity=lbm_bulk.u.center_vector,
        pdfs=lbm_bulk.pdfs,
        set_pre_collision_pdfs=False,
    )
    sfg.generate(sg.Sweep("InitPdfs", init_pdfs))
