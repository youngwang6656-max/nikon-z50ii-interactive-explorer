"""Closed exterior geometry must present its outside to back-face culling and specular light."""
import bmesh
import bpy

dg = bpy.context.evaluated_depsgraph_get()
bad = []
tested = 0
for obj in bpy.data.objects:
    if obj.type != "MESH" or not any(c.name.startswith(("01_", "02_", "03_", "04_", "05_", "06_", "07_", "08_")) for c in obj.users_collection):
        continue
    e = obj.evaluated_get(dg)
    mesh = e.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        if any(not edge.is_manifold for edge in bm.edges):
            continue
        volume = bm.calc_volume(signed=True) * 1e9
        tested += 1
        if volume < -0.00001:
            bad.append((obj.name, round(volume, 3)))
    finally:
        e.to_mesh_clear()
        bm.free()
assert not bad, (len(bad), bad[:20])
assert tested > 540
for o in bpy.data.objects:
    if not o.get("seatCenterMm"):
        continue
    for child in o.children:
        for v in child.data.vertices:
            assert (child.matrix_world @ v.co - o.matrix_world.translation).length < .004, (child.name, "detached head or thread")
print(f"Verified outward normals on {tested} closed submeshes")
