"""Operation counts of the collision rules for lbmpy's SRT method with the collision in population space and in
raw-moment space, and PopulationSpaceBGK, for the guided equilibrium (D2Q9 only) and the polynomial equilibria
of order 2 and 3, with and without zero-centered storage, on the D2Q9, D3Q15, D3Q19 and D3Q27 stencils.
The operation counts of the simplified and unsimplified PopulationSpaceBGK collision rules is also presented.

Usage, from the repository root:
    mXs_deliverable_4.5/.venv/bin/python mXs_deliverable_4.5/utils/operation_counts.py

Counts are printed as additions/multiplications/divisions = total.
"""

import sympy as sp
from lbmpy import LBStencil, LBMConfig, create_lb_collision_rule
from lbmpy.enums import CollisionSpace
from lbmpy.equilibrium import DiscreteHydrodynamicMaxwellian
from lbmpy.equilibrium.entropic_equilibrium import D2Q9GuidedEquilibrium
from lbmpy.methods import DensityVelocityComputation
from lbmpy.methods.creationfunctions import create_from_equilibrium, CollisionSpaceInfo
from lbmpy.methods.populationspace import PopulationSpaceBGK

omega = sp.symbols("omega")
nu = sp.symbols("nu")
compressible = True


def fmt(c):
    extra = {k: v for k, v in c.items() if k not in ("adds", "muls", "divs") and v}
    text = f"{c['adds']}/{c['muls']}/{c['divs']} = {sum(c.values())}"
    return text + (f" {extra}" if extra else "")


def srt_rule_from_equilibrium(stencil, equilibrium, space):
    zc = equilibrium.deviation_only   # zero-centered storage goes with a deviation-only equilibrium
    cqc = DensityVelocityComputation(stencil, compressible=compressible, zero_centered=zc)
    method = create_from_equilibrium(
        stencil, equilibrium, cqc, omega, CollisionSpaceInfo(space), zero_centered=zc
    )
    return create_lb_collision_rule(lbm_config=LBMConfig(stencil=stencil, lb_method=method))


def row(label, zc, method, count):
    return f"{label:14s} |       {zc:2s}       | {method:16s} | {count}"


def print_group(stencil, label, zc, equilibrium):
    """The three collision rules for one equilibrium: native PopSpace, native MomSpace, new PopSpace."""
    for space, method in [(CollisionSpace.POPULATIONS, "Native PopSpace"),
                          (CollisionSpace.RAW_MOMENTS, "Native MomSpace")]:
        rule = srt_rule_from_equilibrium(stencil, equilibrium, space)
        print(row(label, zc, method, fmt(rule.operation_count)))
    rule = PopulationSpaceBGK(stencil=stencil, feq=equilibrium, lattice_viscosity=nu).get_collision_rule()
    print(row(label, zc, "New PopSpace", fmt(rule.operation_count)))
    print("-" * 72)


for stencil_name in ["D2Q9", "D3Q15", "D3Q19", "D3Q27"]:
    stencil = LBStencil(stencil_name)
    print("=" * 72)
    print(f"Operation counts on the {stencil.name} stencil")
    print("=" * 72)
    print("  Equilibrium  | Zero centering | Collision method | Operation counts")
    print("-" * 72)

    # the guided equilibrium exists only for D2Q9 and has no deviation-only form
    if stencil.name == "D2Q9":
        print_group(stencil, "Guided", "--", D2Q9GuidedEquilibrium(stencil))

    for order in [2, 3]:
        for deviation in [True, False]:
            equilibrium = DiscreteHydrodynamicMaxwellian(
                stencil=stencil,
                compressible=compressible,
                deviation_only=deviation,
                c_s_sq=stencil.theta,
                order=order,
            )
            print_group(stencil, f"PolyEq Order {order}", "T" if deviation else "F", equilibrium)
    print()


# operation counts of the PopulationSpaceBGK with and without simplifications.
print("=" * 72)
print("PopulationSpaceBGK without and with simplifications")
print("=" * 72)
print("  Equilibrium  | Stencil | simplify=False        | simplify=True")
print("-" * 72)
for stencil_name in ["D2Q9", "D3Q15", "D3Q19", "D3Q27"]:
    stencil = LBStencil(stencil_name)
    equilibria = []
    if stencil.name == "D2Q9":
        equilibria.append(("Guided", D2Q9GuidedEquilibrium(stencil)))
    for order in [2, 3]:
        equilibria.append((f"PolyEq Order {order}", DiscreteHydrodynamicMaxwellian(
            stencil=stencil, compressible=compressible, deviation_only=True, c_s_sq=stencil.theta, order=order)))
    for label, equilibrium in equilibria:
        counts = [fmt(PopulationSpaceBGK(stencil=stencil, feq=equilibrium, lattice_viscosity=nu,
                                         simplify=simplify).get_collision_rule().operation_count)
                  for simplify in (False, True)]
        print(f"{label:14s} | {stencil.name:7s} | {counts[0]:21s} | {counts[1]}")
    print("-" * 72)
