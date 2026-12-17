"""Face-on silhouette, connected body skins and right-hand control layout."""
import bpy
from mathutils import Vector

parts = {o["partId"][6:]:o for o in bpy.data.objects if o.get("partId")}
dg = bpy.context.evaluated_depsgraph_get()


def hit(root, x, z, start=-40, stop=5):
    p = Vector((x, start, z)) * .001
    for o in [root, *root.children_recursive]:
        if o.type != "MESH":
            continue
        e = o.evaluated_get(dg)
        inv = e.matrix_world.inverted()
        ok, loc, _, _ = e.ray_cast(inv @ p, inv.to_3x3() @ Vector((0, 1, 0)))
        if ok and (e.matrix_world @ loc).y * 1000 < stop:
            return True
    return False


assert parts["02-014"].matrix_world.translation.x < -.022, "mode dial must be on the handgrip side"
assert parts["02-018"].matrix_world.translation.x > .033
assert parts["02-010"].matrix_world.translation.y < -.012
assert parts["02-013"].matrix_world.translation.x < -.049
fn1, fn2 = (parts[k].matrix_world.translation*1000 for k in ("02-016","02-017"))
assert fn2.x - fn1.x > 2 and fn1.z - fn2.z > 12
assert all(35 < (p.x**2+p.z**2)**.5 < 40 for p in (fn1,fn2))
for x in range(-48, 53, 2):
    for z in range(-35, 31, 2):
        if x*x+z*z > 34*34:
            assert any(hit(parts[p], x,z) for p in ("02-001","02-002","02-003","02-016","02-017","02-018")), (x,z)
for x in range(-12, 13, 2):
    for z in (36,38,40,44,48,50):
        assert any(hit(parts[p],x,z) for p in ("06-007","02-003","02-001")), ("open crown",x,z)
legend = {o.get("legendText") for o in bpy.data.objects}
assert {"Nikon","Fn1","Fn2","Z","ISO","U1","U2","U3","SCN","AUTO","ON","OFF"} <= legend
assert bpy.data.objects["Z50II_Decal_Nikon"].parent == parts["06-007"]
print("Continuous fascia, closed crown, correct control handedness and curved function-button layout verified.")
