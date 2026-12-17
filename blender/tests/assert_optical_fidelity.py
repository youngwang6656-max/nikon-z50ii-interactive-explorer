"""Regression probes for the assembled mount, light baffle, sensor and upper contacts."""
from math import cos, radians, sin
import bpy
from mathutils import Vector

dg = bpy.context.evaluated_depsgraph_get()
parts = {o["partId"]: o for o in bpy.data.objects if o.get("partId")}
mount, block, pins, spacer, sensor = (parts[f"Z50II-03-{i:03}"] for i in (1, 3, 4, 5, 9))


def hit(obj, x, z):
    e = obj.evaluated_get(dg)
    inv = e.matrix_world.inverted()
    start = inv @ Vector((x * 0.001, -0.014, z * 0.001))
    ok, point, normal, _ = e.ray_cast(start, inv.to_3x3() @ Vector((0, 1, 0)))
    if ok:
        return (e.matrix_world @ point).y * 1000


# A working bayonet has a planar datum outside its four counterbores.
for angle in range(0, 360, 5):
    for radius in (27.88, 29.1, 30.6, 32.0):
        a = radians(angle)
        if angle % 90 == 45 and abs(radius-30) <= 1.55:
            continue
        surface = hit(mount, cos(a) * radius, sin(a) * radius)
        assert surface is not None, ("missing steel at polar coordinate", radius, angle)
        assert abs(sensor.matrix_world.translation.y * 1000 - surface - 16.0) < 0.04
    assert hit(mount, 27.36 * cos(a), 27.36 * sin(a)) is None

for i, theta in enumerate((45,135,225,315),1):
    x,z = 30*cos(radians(theta)), 30*sin(radians(theta))
    assert hit(mount, x, z) is None, "missing through bore"
    y = hit(mount, x+1.25,z)
    assert y is not None and -1.74 < y < -1.65, ("check counterbore floor",y)
    head = bpy.data.objects["Z50II_mount_JIS_"+str(i)]
    y = hit(head,x,z)
    rim = hit(head,x+1.18,z)
    assert rim > -2.4 and y-rim > .35, ("flat or proud screw",i,y,rim)
    assert hit(mount,x+1.85,z) < -2.39
for i in range(11,17):
    fastener = parts[f"Z50II-08-{i:03}"]
    cap = bpy.data.objects[fastener.name+"_head"]
    n = Vector(fastener["removalAxis"])
    point = fastener.matrix_world.translation+n*.005
    tangent = Vector((1,0,0))*.00117
    inv = cap.matrix_world.inverted()
    def measure(origin):
        ok, p, _, _ = cap.ray_cast(inv@origin, inv.to_3x3() @ -n)
        assert ok
        return (cap.matrix_world@p-point).dot(n)*1000
    assert measure(point+tangent) - measure(point) > .38

tips = [pins] + [o for o in pins.children_recursive if o.name.startswith("Z50II_mount_contact_pin_")]
assert len(tips) == 11
centers = [p.matrix_world.translation * 1000 for p in tips]
assert all(p.z > 17.0 for p in centers), "mount contacts belong above optical centre"
assert max(p.z for p in centers) - min(p.z for p in centers) > 1
assert all(abs((p.x**2 + p.z**2)**0.5 - 22.4) < 0.05 for p in centers)
assert abs(max(p.x for p in centers) + min(p.x for p in centers)) < 0.1
assert not any(o.get("decalLabel") == "SENSOR" for o in bpy.data.objects)
baffle_meshes = [o for o in (spacer, *spacer.children_recursive, block) if o.type == "MESH"]
for x, z in ((0, 0), (11.2, 7.3), (-11.2, -7.3), (11, -7)):
    assert all(hit(o, x, z) is None for o in baffle_meshes), "cropped active area"
for angle in range(0, 360, 4):
    for radius in (18.5, 20.0, 24.3, 26.6, 27.3):
        a = radians(angle)
        assert any(hit(o, radius * cos(a), radius * sin(a)) is not None for o in baffle_meshes), (angle, radius)
print("Z mount seating plane, unobstructed DX aperture, upper contact arc and stray-light baffles verified")

# The seven parked lamellae must occupy distinct depth planes, even at rest.
for n in (6,7):
    base = next(o for o in bpy.data.objects if o.get("partId")==f"Z50II-03-{n:03d}")
    leaves = [base, *(obj for obj in base.children if "lamella_" in obj.name)]
    assert len(leaves)==7
    spans=[]
    for leaf in leaves:
        values=[(leaf.matrix_world@v.co).y*1000 for v in leaf.data.vertices]
        spans.append((min(values),max(values)))
    spans.sort()
    assert all(b+.005 < c for (_,b),(c,_) in zip(spans,spans[1:])), ("overlapping slats",spans)
    assert len([o for o in base.children if o.get("curtainLink")])==2
print("Two independent seven-leaf curtain packs with spaced blades and pivot links.")
