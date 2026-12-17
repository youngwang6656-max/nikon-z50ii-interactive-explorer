"""External dimensions, media contacts and spiral-thread geometry."""
import bpy
from mathutils import Vector

deps = bpy.context.evaluated_depsgraph_get()
def bounds(obj):
    e=obj.evaluated_get(deps)
    points=[e.matrix_world @ v.co * 1000 for v in e.data.vertices]
    return [(min(p[i] for p in points),max(p[i] for p in points)) for i in range(3)]

def envelope(root, expected):
    extents = [bounds(o) for o in [root,*root.children_recursive] if o.type == "MESH"]
    dims = [max(bb[i][1] for bb in extents)-min(bb[i][0] for bb in extents) for i in range(3)]
    assert all(abs(a-b)<.08 for a,b in zip(dims,expected)), (root.name,dims)
    print(root.name,"envelope mm", [round(v,3) for v in dims])

parts={o["partId"]:o for o in bpy.data.objects if o.get("partId")}
battery=parts["Z50II-05-001"]
sd=parts["Z50II-05-006"]
envelope(battery,(34,18,50.5))
envelope(sd,(24,2.1,32))
for removable in (battery, sd):
    top = max(bounds(o)[2][1] for o in (removable,*removable.children_recursive) if o.type=="MESH")
    released = top - removable["explodeDistance"]*1000
    assert released <= -42, (removable.name, "still inside housing at full travel", released)
assert {"EN-EL25a", "7.6 V   1250 mAh"} <= {o.get("legendText") for o in battery.children}
assert [sum(o.name.startswith(prefix) for o in bpy.data.objects) for prefix in ("Z50II_sd_card_contact_", "Z50II_sd_slot_uhs_contact_")]==[17,17]
for number in range(1,18):
    contact=bpy.data.objects[f"Z50II_sd_card_contact_{number:02}"]
    seat=bpy.data.objects[f"Z50II_sd_slot_uhs_contact_{number:02}"]
    assert contact.parent==sd and seat.parent==parts["Z50II-05-005"]
    gap=bounds(seat)[1][0]-bounds(contact)[1][1]
    assert 0.02<=gap<=.18, (contact.name,gap)
    assert abs(contact.matrix_world.translation.x-seat.matrix_world.translation.x)<1e-5
for pid in range(11,17):
    bolt=parts[f"Z50II-08-{pid:03}"]
    assert len([c for c in bolt.children if c.name.endswith("_helix")])==1
print("Storage envelope, both UHS-II contact rows, battery lettering and screw threads verified")
