"""Check the load path across the new framed castings and open fastener bores."""
from mathutils import Vector
import bpy, bmesh
from math import cos, sin, pi

dg=bpy.context.evaluated_depsgraph_get()
for no in (1,2,4):
    part=next(o for o in bpy.data.objects if o.get("partId")==f"Z50II-01-{no:03}")
    assert part["mainApertureMm"]==55
    e=part.evaluated_get(dg)
    bm=bmesh.new()
    bm.from_mesh(e.data)
    assert all(edge.is_manifold for edge in bm.edges), (part.name, "cast frame must be closed")
    assert bm.calc_volume(signed=True)>1.0e-7
    bm.free()
    def hit(x,z):
        inv=e.matrix_world.inverted()
        return e.ray_cast(inv@Vector((x*.001,-.01,z*.001)),inv.to_3x3()@Vector((0,1,0)),distance=.060)[0]
    for a in range(64):
        c,s=cos(a*pi/32),sin(a*pi/32)
        assert not hit(27.29*c,27.29*s)
        assert hit(28.18*c,28.18*s)
    for x,z in part["castingBoresMm"]:
        assert not hit(x,z),(part.name,x,z)
        assert hit(x-1.35,z) or hit(x+1.35,z)
    assert len(part["castingBoresMm"])>=4
print("Continuous bearing lands, clear through-bores and outside normals verified for all three castings")
