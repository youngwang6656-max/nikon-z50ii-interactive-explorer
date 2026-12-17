"""Probe actual electronics surfaces in an assembled master scene."""

from collections import defaultdict

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree


collection = bpy.data.collections["04_mainboard_thermal"]
parts = {obj["partId"]: obj for obj in collection.all_objects if obj.get("partId")}
assert len(parts) == 12
graph = bpy.context.evaluated_depsgraph_get()


def surfaces(part_id):
    """Index tessellated faces in world mm, so a ray sees the visible finish."""
    root = parts[part_id]
    vertices, triangles, finishes = [], [], []
    for obj in (root, *root.children_recursive):
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.data
        start = len(vertices)
        vertices.extend((evaluated.matrix_world @ vertex.co) * 1000.0 for vertex in mesh.vertices)
        for triangle in mesh.loop_triangles:
            triangles.append(tuple(start + index for index in triangle.vertices))
            finishes.append(mesh.materials[triangle.material_index].name)
    tree = BVHTree.FromPolygons(vertices, triangles, all_triangles=True)

    def probe(x, z, y, sign):
        hit, _normal, face, _distance = tree.ray_cast(Vector((x, y, z)), Vector((0, sign, 0)))
        return (finishes[face], hit.y) if hit is not None else (None, None)

    return probe


pcb = surfaces("Z50II-04-001")
errors = defaultdict(list)

# Aligned rows of slots can produce zero-area triangles or reversed edges
# when a planar sheet is tessellated. Check the evaluated solids before GLB.
for part_id, root in parts.items():
    bm = bmesh.new()
    try:
        bm.from_mesh(root.evaluated_get(graph).data)
        if any(not edge.is_contiguous for edge in bm.edges):
            errors["open or inverted sheet"].append(part_id)
        if any(face.calc_area() < 1e-11 for face in bm.faces):
            errors["collapsed face"].append(part_id)
    finally:
        bm.free()

# A disk painted over a board must not pass for an open, plated mounting hole.
for x, z in ((-19, -20), (18, -18), (-18, 19), (17, 18)):
    for y, sign in ((15, 1), (30, -1)):
        if any(pcb(x + dx, z, y, sign)[0] for dx in (-0.5, 0, 0.5)):
            errors["blocked mounting bore"].append((x, z, sign))
        for dx, dz in ((1.4, 0), (-1.4, 0), (0, 1.4), (0, -1.4)):
            if pcb(x + dx, z + dz, y, sign)[0] != "contact_gold":
                errors["missing plated annulus"].append((x, z, dx, dz, sign))

# Check the visible routing on both boards. Hidden strips inside the laminate,
# or a blank back face, would still have a material assigned but fail here.
for board_id, probe, left, right, top in (
    ("main", pcb, -23, 23, 24),
    ("control", surfaces("Z50II-04-010"), 25, 37, 14),
):
    for y, sign in ((15, 1), (30, -1)):
        samples = [
            probe(ix / 4, iz / 4, y, sign)[0]
            for ix in range(left * 4, right * 4)
            for iz in range(-top * 4, top * 4)
        ]
        for finish in ("pcb_trace", "solder", "contact_gold", "ceramic_tan"):
            if samples.count(finish) < len(samples) * 0.004:
                errors["missing exposed circuitry"].append((board_id, sign, finish))

# The processor and both memory packages must lift off actual matching pads.
for part_id, cx, cz in (
    ("Z50II-04-002", -3, 18),
    ("Z50II-04-003", -15, 10),
    ("Z50II-04-004", 9.5, 18),
):
    package = surfaces(part_id)
    for dx, dz in ((-3, -2), (3, 2), (-3, 2), (3, -2)):
        x, z = cx + dx, cz + dz
        land, land_y = pcb(x, z, 15, 1)
        terminal, terminal_y = package(x, z, 24, -1)
        if (land, terminal) != ("contact_gold", "solder") or not 0.002 < land_y - terminal_y < 0.03:
            errors["unseated package terminal"].append((part_id, x, z, land, terminal))

# A ZIF socket has exposed contacts and insulated gaps, not a continuous bar.
socket = surfaces("Z50II-04-012")
for cx, cz in ((-16, -17), (-7, -17), (2, -18.5), (12, -17), (18, -2)):
    gold = [socket(cx + dx * 0.05, cz - 0.8, 27, -1)[0] == "contact_gold" for dx in range(-60, 61)]
    if sum(a and not b for a, b in zip(gold, gold[1:])) < 10:
        errors["missing separate ZIF contacts"].append((cx, cz))
    for dx in (-2, 0, 2):
        terminal, terminal_y = socket(cx + dx, cz + 1.5, 22, 1)
        land, land_y = pcb(cx + dx, cz + 1.5, 25, -1)
        if (terminal, land) != ("solder", "contact_gold") or not 0.002 < terminal_y - land_y < 0.04:
            errors["floating ZIF contact"].append((cx, cz, dx, terminal, land))

# Keep the cap legible in isolation while leaving room for the thermal pad.
processor = surfaces("Z50II-04-002")
marks = [
    y for ix in range(-65, 6) for iz in range(165, 196)
    for finish, y in (processor(ix / 10, iz / 10, 15, 1),)
    if finish in ("silk_grey", "silk_white")
]
if len(marks) < 45 or not all(19.96 < y < 20.0 for y in marks):
    errors["missing or protruding processor legend"].append(len(marks))

# A raised bar on a solid plate cannot stand in for a punched slot. Probe
# both the opening and its adjacent web, on the two independent shields.
for part_id, xs, z in (
    ("Z50II-04-006", (-8, -4, 0, 4, 8), 8.7),
    ("Z50II-04-007", (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5), 13.2),
):
    shield = surfaces(part_id)
    for x in xs:
        if shield(x, z, 15, 1)[0] or not shield(x, z + .79, 15, 1)[0]:
            errors["closed or missing shield vent"].append((part_id, x, z))

# The paired upper apertures must stay clear through both metal layers,
# while the centre remains a solid copper path to the processor pad.
front_shield = surfaces("Z50II-04-006")
spreader = surfaces("Z50II-04-009")
for x in (-9.3, 7.25):
    for dx in (-.65, 0, .65):
        if front_shield(x + dx, 13.45, 15, 1)[0] or spreader(x + dx, 13.45, 15, 1)[0]:
            errors["blocked thermal-stack aperture"].append((x, dx))
for x in (-7.9, -3, 1.9):
    for z in (13.1, 18, 22.9):
        if spreader(x, z, 19.5, -1)[0] != "copper_metal":
            errors["gap in thermal contact face"].append((x, z))

# The RF can seats near the control board only at its flange. Its hollow
# underside needs room over the traces, with a thin metal roof above.
can = surfaces("Z50II-04-011")
edge = can(25.13, 7, 23, 1)[1]
inside = can(30, 7, 23, 1)[1]
outside = can(30, 7, 26, -1)[1]
if not (edge and inside and outside and 23.17 < edge < 23.30 and inside - edge > .8 and .2 < outside - inside < .6):
    errors["solid or unseated RF can"].append((edge, inside, outside))

assert not errors, {issue: (len(items), items[:5]) for issue, items in errors.items()}
print("Electronics detail passed: plated bores, double-sided boards, IC lands, five ZIF sockets, marking and shields")

for key,label in (("Z50II-06-010","rotary"),("Z50II-08-005","ports")):
    board = next(o for o in bpy.data.objects if o.get("partId")==key)
    art = {o.name:o for o in board.children}
    for side in ("a","b"):
        group = "Z50II_"+label+"_"+side
        assert len(art[group+"_lands"].data.vertices)>220
        assert len(art[group+"_routes"].data.vertices)>40
    assert board.get("platedMounts",0) >= 2
print("Both sides of the control and connector boards have lands, routing and plated holes.")
