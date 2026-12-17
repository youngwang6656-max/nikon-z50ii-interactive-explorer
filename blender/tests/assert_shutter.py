"""Verify all 14 blades, overlap across the DX image and return after the slow motion shot."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from z50ii.presentation import roots

scene = bpy.context.scene
scene.frame_set(1)
assert scene.frame_end >= 2558
catalog = roots()
trees = {}
shutter = [catalog[f"Z50II-03-00{i}"] for i in (6, 7)]
packs = [sorted([o for o in [r, *r.children] if "bladeIndex" in o], key=lambda o:o["bladeIndex"]) for r in shutter]
assert list(map(len, packs)) == [7, 7]
parts = [o for r in shutter for o in [r, *r.children_recursive]]
rest = {o: o.matrix_world.copy() for o in parts}
dg = bpy.context.evaluated_depsgraph_get()


def geometry(objects):
    vertices, faces = [], []
    for o in objects:
        if o.type != 'MESH':
            continue
        e = o.evaluated_get(dg)
        start = len(vertices)
        vertices.extend(e.matrix_world @ v.co for v in e.data.vertices)
        faces.extend(tuple(start + j for j in p.vertices) for p in e.data.polygons)
    return BVHTree.FromPolygons(vertices, faces)


for key in ("01-002", "02-001", "03-005", "03-008", "03-012"):
    root = catalog["Z50II-"+key]
    trees[key] = geometry([root, *root.children_recursive])


def occluded(leaf, x, z):
    matrix = leaf.matrix_world.inverted()
    ray = matrix @ Vector((x*.001,0,z*.001))
    return leaf.ray_cast(ray, Vector((0,1,0)), depsgraph=dg)[0]


for frame in range(2401,2558):
    scene.frame_set(frame)
    assert scene.camera.name == "Studio_Gate_Camera", frame
    for pack in packs:
        for obj in pack:
            assert abs(obj.matrix_world.translation.y - rest[obj].translation.y) < 1e-7
        heights = [o.matrix_world.translation.z * 1000 for o in pack]
        assert all(.18 < b-a < 2.51 for a,b in zip(heights,heights[1:])), (frame, heights)
    moving = [geometry([r, *r.children_recursive]) for r in shutter]
    assert not moving[0].overlap(moving[1]), frame
    for i, group in enumerate(moving):
        for key, fixed in trees.items():
            assert not group.overlap(fixed), (frame, key, i)
    if frame not in (2401,2431,2467,2503,2557):
        continue
    for x in (-11.7,-6,0,6,11.7):
        for k in range(-78,79):
            z = k / 10
            hits = [any(occluded(o,x,z) for o in pack) for pack in packs]
            if frame in (2401,2557):
                assert not any(hits), (frame,x,z,hits)
            elif frame == 2431:
                assert hits == [True,False], (frame,x,z,hits)
            elif frame == 2503:
                assert hits == [False,True], (frame,x,z,hits)
            elif abs(z) < 2:
                assert not any(hits), (frame,x,z,hits)
            elif abs(z) > 4:
                assert hits == [z<0,z>0], (frame,x,z,hits)
for obj, matrix in rest.items():
    assert (obj.matrix_world.translation - matrix.translation).length < 1e-7, obj.name
scene.frame_set(2558)
assert scene.camera.name == "Studio_Reference_Camera"
scene.frame_set(1)
print("Verified both curtains on 157 frames, 14 depth-separated blades and 3925 DX visibility probes.")
