"""Check relative motion against removed parts, peers and the remaining body.

The axial paths inside the camera are checked by assert_removal_motion.py.
This test follows the authored presentation motion after release and verifies
that previously staged parts never block a later extraction.
"""
import sys
from pathlib import Path
from collections import defaultdict
from math import ceil
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from z50ii.presentation import roots, placement, waypoints

MAX_SPACING = .00020
ZERO = Vector()
scene = bpy.context.scene
assert scene.frame_current == 1
parts = roots()
assert len(parts) == 100
graph = bpy.context.evaluated_depsgraph_get()
bounds, vertices, faces, trees = {}, {}, {}, {}
meshes = defaultdict(list)
for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    root = obj
    while root and not root.get("partId"):
        root = root.parent
    if not root:
        continue
    key = root["partId"]
    meshes[key].append(obj)
    e = obj.evaluated_get(graph)
    points = vertices[obj] = [e.matrix_world @ v.co for v in e.data.vertices]
    faces[obj] = [tuple(p.vertices) for p in e.data.polygons]
    bounds[obj] = [(min(v[i] for v in points),max(v[i] for v in points)) for i in range(3)]
for key, members in meshes.items():
    bounds[key] = [(min(bounds[o][i][0] for o in members),max(bounds[o][i][1] for o in members))
                   for i in range(3)]
assert set(parts) == set(meshes)


def hits(a, b, off):
    return all(l + d <= y and h + d >= x for (l,h),(x,y),d in zip(bounds[a], bounds[b], off))


def check(a, b, start, end):
    """Limit relative translation sampling to the interval of intersecting bounds."""
    left,right = 0.,1.
    delta = end-start
    for (lo,hi),(l,h),p,v in zip(bounds[a],bounds[b],start,delta):
        if abs(v)<1e-10:
            if lo+p>h or hi+p<l:
                return 0
            continue
        f,g = (l-hi-p)/v, (h-lo-p)/v
        left,right = max(left,min(f,g)), min(right,max(f,g))
        if right < left:
            return 0
    count = max(1, ceil((right-left)*delta.length/MAX_SPACING))
    for i in range(count+1):
        off = start.lerp(end, left+(right-left)*i/count)
        for u in meshes[a]:
            if not hits(u,b,off):
                continue
            translated = None
            for w in meshes[b]:
                if not hits(u,w,off):
                    continue
                if translated is None:
                    translated = BVHTree.FromPolygons([v+off for v in vertices[u]],faces[u])
                if w not in trees:
                    trees[w] = BVHTree.FromPolygons(vertices[w],faces[w])
                assert not translated.overlap(trees[w]), (a,b,u.name,w.name,off)
    return count+1


paths = {key: [Vector(o["explodeAxis"])*o["explodeDistance"], *waypoints(key), placement(key)]
         for key,o in parts.items()}


def at(path, time):
    length = len(path)-1
    i = min(length-1,int(time*length))
    f = time*length-i
    return path[i].lerp(path[i+1], f*f*(3-2*f))


samples = 0
for a, obj in parts.items():
    for b, other in parts.items():
        prior = other["step"] < obj["step"]
        if prior:
            samples += check(a,b,-paths[b][-1],paths[a][0]-paths[b][-1])
        if obj["step"] == other["step"]:
            if a>=b:
                continue
            if len(paths[a]) == len(paths[b]):
                offsets = [u-v for u,v in zip(paths[a],paths[b])]
            else:
                # Short chords for the relative motion of unequal cubic paths.
                offsets = [at(paths[a],i/360)-at(paths[b],i/360) for i in range(361)]
        else:
            base = paths[b][-1] if prior else ZERO
            offsets = [u-base for u in paths[a]]
        for u,v in zip(offsets,offsets[1:]):
            samples += check(a,b,u,v)
print(f"Post-release and previous-part clearance passed, {samples} relative samples, spacing <= 0.20 mm.")
