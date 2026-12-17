"""Detail geometry belongs to the correct moving parent and resolves at macro level."""
import bpy
import bmesh
from mathutils import Vector

objects = bpy.data.objects
body = objects["Z50II-02-003_top_shell"]
for name in ("Z50II_flash_release", "Z50II_flash_slide_channel", "Z50II_flash_mark",
             "Z50II_flash_rib_0", "Z50II_flash_rib_3"):
    item = objects[name]
    assert item.parent == body
    for v in item.data.vertices:
        x,y,z = (item.matrix_world @ v.co)*1000
        assert 14 < x < 24 and 9 < y < 28 and 39 < z < 48, (name,x,y,z)
for side in (-1,1):
    for n in range(3):
        port = objects[f"Z50II_mic_port_{side}_{n}"]
        assert port.parent == body
        assert port.matrix_world.translation.x*1000*side > 22
assert objects["Z50II_switch_index"].parent == objects["Z50II-02-011_power_collar"]
assert abs(objects["Z50II_power_collar_lever"].matrix_world.translation.x+.05352) < .0008
assert objects["Z50II_top_shoulder_joint"].parent == body
grip = objects["Z50II-02-002_grip_rubber"]
heel = objects["Z50II_grip_heel"]
assert heel.parent == grip
heel_z = max((heel.matrix_world @ v.co).z for v in heel.data.vertices)
rubber_z = min((grip.matrix_world @ v.co).z for v in grip.data.vertices)
assert .000025 < rubber_z - heel_z < .00024
assert objects["Z50II_heel_reveal"].parent == grip
for tag, apertures in (("audio", ((16.41,13.57),(16.41,6.51))),
                       ("data", ((17.48,-14.1),(17.48,-5.73),(20.15,-9.32)))):
    panel = objects["Z50II_recess_"+tag]
    assert panel.parent == objects["Z50II-02-005_left_side_cover"]
    inv = panel.matrix_world.inverted()
    def blocked(y,z):
        return panel.ray_cast(inv @ Vector((.059,y*.001,z*.001)),
                              inv.to_3x3() @ Vector((-1,0,0)),distance=.006)[0]
    for y,z in apertures:
        assert not blocked(y,z)
        assert blocked(12,z)
assert objects["Z50II_card_bay_foam"].parent == objects["Z50II-02-007_battery_door"]
socket = objects["Z50II-01-007_tripod_socket"]
bm = bmesh.new()
bm.from_mesh(socket.data)
assert all(e.is_manifold for e in bm.edges)
assert bm.calc_volume(signed=True) > 2.0e-7
bm.free()
assert abs(socket["pitchMm"] - 1.27) < .001
# Successive turns must repeat. Opposing faces must be half a pitch apart.
def bore(z, side):
    inv = socket.matrix_world.inverted()
    origin = inv @ Vector((.004,.015,z*.001))
    direction = inv.to_3x3() @ Vector((side,0,0))
    hit, pt, normal, _ = socket.ray_cast(origin,direction,distance=.006)
    assert hit and normal.dot(direction) < 0, (hit,z,side)
    return (pt-origin).length*1000
samples=[bore(-38+i*1.27/16,1) for i in range(16)]
assert max(samples)>3.10 and 2.38<min(samples)<2.56, samples
for i,r in enumerate(samples):
    assert abs(bore(-38 + i*1.27/16 + 1.27,1)-r)<.005
    assert abs(bore(-38 + i*1.27/16 + .635,-1)-r)<.005
antenna = objects["Z50II-08-006_wifi_bluetooth_antenna"]
for name in ("Z50II_antenna_meander","Z50II_antenna_matching","Z50II_antenna_coax_terminal",
             "Z50II_antenna_feed_pin"):
    assert objects[name].parent == antenna
assert len(objects["Z50II_antenna_meander"].data.vertices) > 64
print("Flash slide, lower grip seam, continuous tripod thread, antenna and coax feed verified")
