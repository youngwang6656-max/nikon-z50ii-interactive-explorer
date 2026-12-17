"""Slowed focal-plane shutter principle, not production linkage or timing data.

One scalar per curtain is sufficient. 0 retracts above the sensor, 1 closes
over the DX area, 2 retracts below it. All lengths here are millimetres.
"""
from mathutils import Vector

FIRST = 2401
LAST = 2557
STOPS = (
    (0, 0, 0), (6, 0, 0), (25, 1, 0), (39, 1, 0),
    (43, 1.08, 0), (89, 2, .92), (93, 2, 1), (106, 2, 1),
    (118, 1, 1), (130, 0, 1), (136, 0, 1), (151, 0, 0), (156, 0, 0),
)
PROFILES = tuple((15 + .28*i, -7.32 + 2.44*i, -16.68 + .28*i) for i in range(7))


def manifest():
    return dict(first=FIRST, last=LAST, fps=24, stops=STOPS, profilesMm=PROFILES,
                curtainIds=("Z50II-03-006", "Z50II-03-007"))


def delta(index, state):
    top, closed, lower = PROFILES[index]
    if state <= 1:
        return (closed - top) * state
    return (closed - top) + (lower - closed) * (state - 1)


def key_shutter(scene, parts, body_camera):
    import bpy
    data = bpy.data.cameras.new("Studio_Gate_Camera")
    data.clip_start = .0001
    data.clip_end = 5
    data.sensor_width = 36
    data.lens = 110
    camera = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(camera)
    camera.hide_select = True
    camera.location = (.001, -.106, .0011)
    camera.rotation_euler = (Vector((0,.009,0))-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.timeline_markers.new("装配视角", frame=1).camera = body_camera
    scene.timeline_markers.new("焦平面快门 · 慢动作原理", frame=FIRST).camera = camera
    scene.timeline_markers.new("前帘预闭合", frame=2431)
    scene.timeline_markers.new("曝光狭缝", frame=2467)
    scene.timeline_markers.new("后帘闭合", frame=2503)
    scene.timeline_markers.new("返回机身", frame=LAST+1).camera = body_camera
    scene.frame_end = 2581
    for order, pid in enumerate(manifest()["curtainIds"]):
        root = parts[pid]
        for obj in [root, *root.children]:
            index = int(obj.get("bladeIndex", obj.get("followerIndex", 6)))
            base = obj.location.copy()
            # Root is the leading blade. Other slats and the guide links are
            # children of this blade. Subtract parent travel exactly once.
            for key in STOPS:
                half = key[order+1]
                step = delta(index, half) - (0 if obj == root else delta(0, half))
                obj.location.z = base.z + step * .001
                obj.keyframe_insert(data_path="location", index=2, frame=FIRST+key[0])
            obj.location = base
    scene.camera = body_camera
    return camera
