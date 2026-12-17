"""Check physical-scale texture coordinates and printable markings on the final assembly."""
import bpy
from mathutils import Vector

count=0
for o in bpy.data.objects:
    if o.type != "MESH" or not o.active_material:
        continue
    mat=o.active_material.name
    if mat not in {"body_black","grip_rubber","brushed_shield"}:
        continue
    assert o.data.uv_layers.active, (o.name, "missing UVs")
    assert o.get("metricUV"), (o.name, "missing metric mapping")
    coords = o.data.uv_layers.active.data
    if mat != "grip_rubber" or o.name!="Z50II-02-002_grip_rubber":
        continue
    points=[Vector(v.uv) for v in coords]
    assert max(p.x for p in points)-min(p.x for p in points) > 2
    assert max(p.y for p in points)-min(p.y for p in points) > 2.7
    count+=1
assert count == 1
for role, low, high in (("grip_rubber",1.1,3.5),("body_black",.3,1.4)):
    mat=bpy.data.materials[role]
    normal=next(n for n in mat.node_tree.nodes if n.type=="NORMAL_MAP")
    assert low < normal.inputs["Strength"].default_value < high
for name in ("Z50II-03-010_sensor_cover_glass", "Z50II-03-009_sensor_package"):
    s=bpy.data.objects[name]
    assert s.data.uv_layers.active.name == "OpticalGate", name
    uv=[v.uv for v in s.data.uv_layers.active.data]
    assert max(p.x for p in uv)-min(p.x for p in uv) > .99
    assert max(p.y for p in uv)-min(p.y for p in uv) > .99
    bsdf=next(n for n in s.active_material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    assert bsdf.inputs["Base Color"].is_linked
    assert bsdf.inputs["Base Color"].links[0].from_node.image.name == "optical-stack.png"
print("Physical surface mapping and DX filter coating verified")
