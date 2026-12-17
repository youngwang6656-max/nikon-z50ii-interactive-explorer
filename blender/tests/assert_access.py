"""Sample the display, flash and access-door arcs against the closed assembly."""
import sys
from pathlib import Path
from math import radians
from collections import defaultdict

import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from z50ii.presentation import roots, articulation_manifest

sc = bpy.context.scene
sc.frame_set(1)
parts = roots()
dg = bpy.context.evaluated_depsgraph_get()
vertices, faces, trees, bounds = {}, {}, {}, {}
meshes = defaultdict(list)


def box(points):
    return [(min(v[dim] for v in points), max(v[dim] for v in points)) for dim in range(3)]


def overlaps(b1, b2):
    return all(lo <= mx and mn <= hi for (lo, hi), (mn, mx) in zip(b1, b2))


for key, root in parts.items():
    for obj in [root, *root.children_recursive]:
        if obj.type != "MESH":
            continue
        e = obj.evaluated_get(dg)
        points = vertices[obj] = [e.matrix_world @ v.co for v in e.data.vertices]
        faces[obj] = [tuple(f.vertices) for f in e.data.polygons]
        bounds[obj] = box(points)
        meshes[key].append(obj)
    bounds[key]=[(min(bounds[o][i][0] for o in meshes[key]),max(bounds[o][i][1] for o in meshes[key]))
                 for i in range(3)]


def check(key, selected, origin, axis, angle):
    bad = {}
    for step in range(abs(int(angle))+1):
        deg = step if angle > 0 else -step
        rotation = Matrix.Translation(origin) @ Matrix.Rotation(radians(deg),4,axis) @ Matrix.Translation(-origin)
        for group in selected:
            for obj in meshes[group]:
                vb = [rotation @ p for p in vertices[obj]]
                bb = box(vb)
                tree = None
                for stationary in parts:
                    if stationary in selected or not overlaps(bb, bounds[stationary]):
                        continue
                    for other in meshes[stationary]:
                        if not overlaps(bb, bounds[other]):
                            continue
                        if not tree:
                            tree = BVHTree.FromPolygons(vb,faces[obj])
                        if other not in trees:
                            trees[other] = BVHTree.FromPolygons(vertices[other],faces[other])
                        if tree.overlap(trees[other]):
                            bad.setdefault((obj.name,other.name), []).append(deg)
    return {pair:(min(values), max(values)) for pair, values in bad.items()}


if "partial" in sys.argv:
    from z50ii import presentation
    presentation.ARTICULATION = presentation.ARTICULATION[2:]
joints = list(articulation_manifest())
if "partial" not in sys.argv:
    assert {j[0] for j in joints} == {"lcd","flash","ports","battery"}
for key, origin, axis, angle, members in joints:
    if "access" in sys.argv and key not in ("ports","battery"):
        continue
    selected = {"Z50II-"+m for m in members}
    contacts = check(key, selected, origin, axis, angle)
    expected = {
        "lcd": {("Z50II_lcd_frame_back_plate",f"Z50II_rear_lcd_stop_{x}"):(0,0) for x in (-28,30)},
        "flash": {("Z50II-06-007_flash_outer_head","Z50II-06-009_flash_hinge"):(-72,0)},
        "ports": {},
        "battery": {},
    }
    assert contacts == expected[key], (key, contacts)
    print(key, angle, "degrees, verified one degree at a time",flush=True)

# The second axis moves with the sleeve. The controller always restores pitch
# before it folds the lateral hinge. Test both stages with the port lids open
# and shut, including the friction drum, rear casting and strap anchor.
def move(selected, m):
    for member in selected:
        for obj in meshes[member]:
            vertices[obj] = [m @ p for p in vertices[obj]]
            bounds[obj] = box(vertices[obj])
        bounds[member] = [(min(bounds[o][i][0] for o in meshes[member]),
                           max(bounds[o][i][1] for o in meshes[member])) for i in range(3)]
    trees.clear()


def rotation(origin, axis, angle):
    return Matrix.Translation(origin) @ Matrix.Rotation(radians(angle),4,axis) @ Matrix.Translation(-origin)


if "partial" not in sys.argv and "access" not in sys.argv:
    info = {key: (origin, axis, angle, {"Z50II-"+m for m in members})
            for key, origin, axis, angle, members in joints}
    origin, axis, angle, lateral = info["lcd"]
    out = rotation(origin, axis, angle)
    assert angle == -180 and abs(out.to_3x3()[0][0]+1) < 1e-6
    pitch = bpy.data.objects["Z50II_LCD_TILT_PIVOT"]
    center = out @ pitch.matrix_world.translation
    tilt_axis = out.to_3x3() @ Vector(pitch["pivotAxis"])
    panel = lateral - {"Z50II-07-006"}
    port, normal, aperture, lids = info["ports"]
    move(lids, rotation(port, normal, aperture))
    assert check("lcd", lateral, origin, axis, angle) == expected["lcd"]
    move(lateral, out)
    for doors in ("open","closed"):
        for travel in pitch["rangeDeg"]:
            collisions = check("tilt", panel, center, tilt_axis, travel)
            assert not collisions, (doors, travel, len(collisions), list(collisions.items())[:6])
        if doors == "open":
            move(lids, rotation(port, normal, -aperture))
    print("Screen side swing and -90 to +180 degree pitch clear with both port-door states.")
