"""Ribbon stacks must be closed, follow the turns, and retain finite gauge."""
import bpy
import bmesh
from mathutils import Vector

ids = ("05-008", "08-007", "08-008", "08-009", "08-010")
for pid in ids:
    root = next(o for o in bpy.data.objects if o.get("partId") == "Z50II-"+pid)
    mesh = root.data
    for o in [root,*[child for child in root.children if child.name.endswith("_traces")]]:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        assert all(edge.is_manifold for edge in bm.edges), (o.name, "has open edges")
        assert bm.calc_volume(signed=True) > 0
        bm.free()
    assert root.get("traceCount",0)>=4 and any(c.name.endswith("_traces") for c in root.children)
    assert len(mesh.vertices) >= 32
    for i in range(0, len(mesh.vertices), 4):
        a,b,c,d=(mesh.vertices[i+k].co for k in range(4))
        assert abs((b-a).length * 1000 - root["widthMm"])<.001
        assert abs((c-b).length * 1000 - root["gaugeMm"])<.001
        assert abs((b-a).normalized().dot((c-b).normalized()))<.001
print("Five closed flexible circuits with trace groups and consistent cross sections verified")
