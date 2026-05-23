"""
3D geometry engine for the bracket use case, using a real B-rep kernel (OpenCASCADE
via CadQuery). Replaces the 2D shapely sector with actual solids.

What it does, all on EXACT geometry (not meshes):
  1. Build the bracket as a parametric solid (an L-bracket with a mounting hole).
  2. Build the adjacent hydraulic line as a cylinder.
  3. Compute the TRUE minimum distance (clearance) between the two solids.
  4. Compute mass properties (volume, mass, center of mass) of the bracket.
  5. Detect interference (clearance <= 0).
  6. Apply the ECN event: move the line 1.2 mm toward the bracket, recheck.
  7. Export STEP for downstream tools.

Everything below the CadQuery fluent layer is OCP (OpenCASCADE) calls:
  - BRepExtrema_DistShapeShape  -> exact surface-to-surface distance
  - GProp_GProps / BRepGProp     -> exact mass properties from the B-rep
"""

import cadquery as cq
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp

DENSITY_AL = 2.70e-6   # kg/mm^3, 7075 aluminum-ish
REQ_CLEARANCE = 5.0    # mm, from the spec


# ----------------------------- build the solids -----------------------------
def make_bracket():
    """Parametric L-bracket: vertical web + horizontal foot, with a mount hole.
    Returns a cadquery Workplane wrapping an OCCT solid."""
    web = cq.Workplane("XY").box(40, 8, 50, centered=(True, True, False))   # upright
    foot = (cq.Workplane("XY").box(40, 30, 8, centered=(True, False, False))
            .translate((0, 4, 0)))                                          # base flange
    bracket = web.union(foot)
    # mounting hole through the foot (cut a cylinder explicitly to avoid
    # face-selection ambiguity on the unioned solid)
    hole = (cq.Workplane("XY").center(0, 18).circle(3)
            .extrude(8).translate((0, 0, 0)))
    bracket = bracket.cut(hole)
    return bracket


def make_hydraulic_line(y_offset):
    """Hydraulic line as a horizontal cylinder running along X, parallel to the
    bracket web. y_offset sets how far it sits from the bracket in +Y."""
    return (cq.Workplane("YZ").workplane(offset=-30)
            .center(y_offset, 25).circle(5)        # 10 mm dia line
            .extrude(60))


# --------------------------- B-rep kernel queries ----------------------------
def min_distance(shape_a, shape_b):
    """Exact minimum distance between two B-rep shapes (OCCT)."""
    dss = BRepExtrema_DistShapeShape(shape_a.val().wrapped, shape_b.val().wrapped)
    dss.Perform()
    return dss.Value()


def mass_properties(shape, density):
    """Exact volume / mass / center of mass from the B-rep (OCCT GProp)."""
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.val().wrapped, props)
    vol = props.Mass()                 # 'Mass' here = volume for VolumeProperties
    com = props.CentreOfMass()
    return vol, vol * density, (com.X(), com.Y(), com.Z())


# --------------------------------- run --------------------------------------
if __name__ == "__main__":
    bracket = make_bracket()

    vol, mass, com = mass_properties(bracket, DENSITY_AL)
    print(f"[B-rep] bracket volume = {vol:,.1f} mm^3   mass = {mass*1000:,.2f} g")
    print(f"[B-rep] center of mass = ({com[0]:.2f}, {com[1]:.2f}, {com[2]:.2f}) mm")

    # nominal configuration
    line_nom = make_hydraulic_line(y_offset=15.0)
    clr_nom = min_distance(bracket, line_nom)
    verdict_nom = "PASS" if clr_nom >= REQ_CLEARANCE else "FAIL"
    print(f"\n[B-rep] nominal clearance  = {clr_nom:.3f} mm  "
          f"(req >= {REQ_CLEARANCE}) -> {verdict_nom}")

    # ECN event: neighbor change pushes the line 1.2 mm toward the bracket
    line_ecn = make_hydraulic_line(y_offset=15.0 - 1.2)
    clr_ecn = min_distance(bracket, line_ecn)
    verdict_ecn = "PASS" if clr_ecn >= REQ_CLEARANCE else "FAIL"
    interfering = clr_ecn <= 0.0
    print(f"[B-rep] post-ECN clearance = {clr_ecn:.3f} mm  "
          f"(req >= {REQ_CLEARANCE}) -> {verdict_ecn}"
          f"{'  *** INTERFERENCE ***' if interfering else ''}")

    # what the GEOMETRY engine hands to the KG (typed, with units)
    print("\n[engine output -> KG triples]")
    print(f"  bracket_4471 :hasVolume        '{vol:.1f}'^^:mm3")
    print(f"  bracket_4471 :hasMass          '{mass*1000:.2f}'^^:gram")
    print(f"  inv_geo_nom  :producedClearance '{clr_nom:.3f}'^^:mm")
    print(f"  inv_geo_ecn  :producedClearance '{clr_ecn:.3f}'^^:mm")
    print(f"  inv_geo_ecn  :verdict           '{verdict_ecn}'")

    # export STEP for downstream tools (PLM, FEA, viewer)
    cq.exporters.export(bracket, "bracket_4471.step")
    cq.exporters.export(bracket.union(line_nom), "assembly_nominal.step")
    print("\n[export] wrote bracket_4471.step, assembly_nominal.step")
