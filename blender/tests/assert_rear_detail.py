"""Physical rear-surface coverage and rear-control placement on the assembled model."""

from math import hypot

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


parts = {obj["partId"]: obj for obj in bpy.data.objects if obj.get("partId")}
assert len(parts) == 100
rear = {int(key[-3:]): obj for key, obj in parts.items() if key.startswith("Z50II-07-")}
assert len(rear) == 12
depsgraph = bpy.context.evaluated_depsgraph_get()


def geometry(obj):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        vertices = [evaluated.matrix_world @ v.co * 1000 for v in mesh.vertices]
        faces = [tuple(p.vertices) for p in mesh.polygons]
        return vertices, faces
    finally:
        evaluated.to_mesh_clear()


def rear_surface(objects):
    vertices, faces = [], []
    for obj in objects:
        if obj.type != "MESH":
            continue
        obj_verts, obj_faces = geometry(obj)
        base = len(vertices)
        vertices.extend(obj_verts)
        faces.extend(tuple(base + v for v in face) for face in obj_faces)
    return BVHTree.FromPolygons(vertices, faces)


def gaps(surface, xs, zs):
    return [
        (x, z) for x in xs for z in zs
        if surface.ray_cast(Vector((x, 56, z)), Vector((0, -1, 0)), 26)[0] is None
    ]


# A continuous recessed floor should remain in place when the LCD is opened.
# Sample only within the central footprint, excluding the separate hinge ends,
# external screw seats and the curved corners of the outer skin.
shell = rear_surface((rear[1], *rear[1].children_recursive))
missing = gaps(shell, range(-34, 44), range(-36, 21))
missing += gaps(shell, range(44, 55), range(-19, 16))
assert not missing, ("open LCD reveals internals", len(missing), missing[:8])
# The lower screw seats are true through bores. The shell must be open
# exactly on both axes and the two fitted module-08 screw heads must close them.
fasteners = []
for key in ("Z50II-08-013", "Z50II-08-014"):
    screw = parts[key]
    x, _, z = screw["seatCenterMm"]
    assert gaps(shell, (x,), (z,)) == [(x, z)], (key, "blocked screw seat")
    fasteners.extend((screw, *screw.children_recursive))
assembly = rear_surface((*bpy.data.collections["07_rear_lcd_controls"].all_objects, *fasteners))
for x in (-53.8, 48):
    assert not gaps(assembly, (x-.8, x, x+.8), (-34.4,)), ("head does not close bore", x)
missing = gaps(assembly, range(-59, 43, 2), range(-35, 27, 2))
# The raised eyepiece from module 06 occupies the center of the upper rail.
missing += gaps(assembly, (*range(-59, -20, 2), *range(21, 43, 2)), (27, 29))
assert not missing, ("rear apertures", len(missing), missing[:8])

# The 3.2-inch 3:2 active area must be present in geometry, independent of the
# carrier's screenDiagonalInches metadata.
verts, _ = geometry(rear[4])
width, height = [max(v[i] for v in verts) - min(v[i] for v in verts) for i in (0, 2)]
assert abs(hypot(width, height) / 25.4 - 3.2) < 0.03, (width, height)
assert abs(width / height - 1.5) < 0.02, (width, height)
assert rear[4].active_material.name == "display_glass"
thumb = bpy.data.objects["Z50II_rear_thumb_rest"]
assert thumb.active_material.name == "grip_rubber" and thumb.data.uv_layers.active

# From the rear the viewer's right corresponds to -X. MENU and playback are
# below the multi-selector. Delete and drive mode sit left of the viewfinder.
menu, playback, delete, pad, ok = [rear[i].matrix_world.translation * 1000 for i in range(8, 13)]
assert playback.z < menu.z < pad.z and abs(menu.x - playback.x) < 1
assert delete.x > 30 and delete.z > 20 and pad.x < -35
assert hypot(pad.x - ok.x, pad.z - ok.z) < 0.01
pad_surface = rear_surface((rear[11], *rear[11].children_recursive))
assert gaps(pad_surface, (ok.x,), (ok.z,)), "OK center blocked by multi-selector"
for role in ("menu", "playback", "delete", "dpad", "disp", "info", "ae_lock",
             "zoom_in", "zoom_out", "drive", "monitor"):
    assert bpy.data.objects[f"Z50II_rear_{role}_seat"].parent == rear[1], role
# Switch stems on each removable button pass through the casting and finish
# against the switch substrate on the inside, including all four rocker feet.
casting = rear_surface((rear[1],))
for index in (8, 9, 10, 11, 12):
    key = rear[index]
    center = key.matrix_world.translation * 1000
    key_surface = rear_surface((key, *key.children_recursive))
    offsets = ((0, 0),) if index != 11 else ((5.5, 0), (-5.5, 0), (0, 5.5), (0, -5.5))
    for dx, dz in offsets:
        x, z = center.x + dx, center.z + dz
        assert gaps(casting, (x,), (z,)), ("missing switch bore", key.name)
        tip = key_surface.ray_cast(Vector((x, 30, z)), Vector((0, 1, 0)), 5)[0]
        assert tip is not None and 33.7 < tip.y < 34.5, ("missing stem", key.name)
        pad = shell.ray_cast(tip, Vector((0, -1, 0)), 0.4)[0]
        assert pad is not None and pad.y < tip.y, ("unsupported stem", key.name)
for label, part in (("MENU", 8), ("OK", 12), ("DISP", 1), ("Nikon", 2)):
    glyph = bpy.data.objects[f"Z50II_rear_ink_{label}"]
    assert glyph in rear[part].children_recursive and glyph.type == "MESH", label
    assert len(glyph.data.polygons) > 8, label

# Every visible glyph should face the rear and sit just clear of a physical
# surface, including the four corners of the playback and monitor symbols.
objects = bpy.data.collections["07_rear_lcd_controls"].all_objects
hosts = rear_surface(obj for obj in objects if not obj.name.startswith("Z50II_rear_ink_"))
for obj in objects:
    if not obj.name.startswith("Z50II_rear_ink_"):
        continue
    points, faces = geometry(obj)
    for a, b, c, *_ in faces:
        assert (points[b] - points[a]).cross(points[c] - points[a]).y > 0, obj.name
    for point in points:
        _, _, _, depth = hosts.ray_cast(point, Vector((0, -1, 0)), 1)
        assert depth is not None and 0.03 < depth < 0.08, (obj.name, point, depth)
# Through bores, knuckles and flex conductors must remain closed solids after
# bevel evaluation, including when built again on the same scene.
for obj in objects:
    if obj.type != "MESH" or obj.name.startswith("Z50II_rear_ink_") or obj.get("legendText"):
        continue
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        assert all(e.is_manifold and e.is_contiguous for e in bm.edges), obj.name
        assert bm.calc_volume(signed=True) > 0, obj.name
        mesh.calc_loop_triangles()
        assert all(t.area > 1e-15 for t in mesh.loop_triangles), obj.name
    finally:
        bm.free()
        evaluated.to_mesh_clear()

# The spine of the stationary hinge is borne by an integral seat.
support = shell.ray_cast(Vector((43.1, 34.36, -2)), Vector((0, -1, 0)), 0.20)[0]
assert support is not None, "floating hinge"
print("Rear coverage, topology, active LCD geometry, control layout and legends passed")
