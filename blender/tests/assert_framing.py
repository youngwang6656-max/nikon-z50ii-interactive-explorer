"""Check the full assembly and the deliberately cropped gate macro separately."""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from z50ii.presentation import roots

sc = bpy.context.scene
sc.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
camera = sc.camera
stage = bpy.data.objects["Studio_Cyclorama"]
profile = np.array([v.co[:] for v in stage.data.vertices][::2])
parts = list(roots().values())
# Start with the eight corners of every individual mesh. Fall back to the
# actual evaluated vertices when a curved or rotated object nears a limit.
corners = []
owners = []
meshes = []
for idx, root in enumerate(parts):
    inv = root.matrix_world.inverted()
    for obj in [root, *root.children_recursive]:
        if obj.type != "MESH" or obj.hide_render:
            continue
        child = obj.evaluated_get(dg)
        xform = inv @ child.matrix_world
        corners.append([(*(xform @ v), 1) for v in map(Vector, child.bound_box)])
        owners.append(idx)
        meshes.append(obj)
corners = np.array(corners, dtype=np.float64)
owners = np.array(owners)
cache = {}


def positions(index):
    ob = meshes[index].evaluated_get(dg)
    if index not in cache:
        verts = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
        ob.data.vertices.foreach_get("co", verts)
        cache[index] = np.column_stack((verts.reshape(-1, 3), np.ones(len(verts)//3)))
    return cache[index] @ np.array(ob.matrix_world).T


def limits(points):
    clip = points @ projection.T
    u = np.abs(clip[..., :2] / clip[..., 3:4])
    xy = np.amax(u, axis=(-2, -1))
    loc = points @ stage_inverse.T
    height = np.interp(loc[..., 1], profile[:, 1], profile[:, 2])
    gap = np.amin(loc[..., 2] - height, axis=-1)
    return xy, gap


worst = (0, 0, "")
lowest = (10, 0, "")
for frame in range(1, sc.frame_end+1):
    sc.frame_set(frame)
    if sc.camera != camera:
        assert sc.camera.name == "Studio_Gate_Camera" and 2401 <= frame <= 2557
        projection = np.array(sc.camera.calc_matrix_camera(dg, x=1600, y=1200) @ sc.camera.matrix_world.inverted())
        gate = np.array([(x, y, z, 1) for x in (-.0133,.0133) for y in (.008, .014) for z in (-.010,.010)])
        clip = gate @ projection.T
        assert np.all(np.abs(clip[:, :2] / clip[:, 3:4]) < .98), frame
        continue
    projection = np.array(camera.calc_matrix_camera(dg, x=1600, y=1200) @ camera.matrix_world.inverted())
    stage_inverse = np.array(stage.matrix_world.inverted())
    matrices = np.array([o.matrix_world for o in parts])
    world = corners @ matrices[owners].transpose(0, 2, 1)
    extent, clearance = limits(world)
    for i in np.flatnonzero((extent > .96) | (clearance < -.000001)):
        extent[i], clearance[i] = limits(positions(i))
    i, j = np.argmax(extent), np.argmin(clearance)
    worst = max(worst, (float(extent[i]), frame, meshes[i].name))
    lowest = min(lowest, (float(clearance[j]), frame, meshes[j].name))
print("Framing and sweep bounds:", sc.frame_end, "frames,", len(meshes), "meshes.", worst, lowest)
sc.frame_set(1)
assert worst[0] <= .98, worst
assert lowest[0] > -.000001, lowest
