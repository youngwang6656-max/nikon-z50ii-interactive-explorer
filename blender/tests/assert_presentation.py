"""Portable source scene, physical extraction, separation and repeatable closing."""
import sys
from pathlib import Path
from math import radians
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from z50ii import presentation as motion

sc=bpy.context.scene
assert sc.frame_current==1 and sc.frame_start==1
assert sc.camera and sc.camera.type=="CAMERA" and sc.camera.data.clip_start<=.001
assert sc.frame_end>=2300
assert len([m for m in sc.timeline_markers if m.name[:2].isdigit()])==40
for image in bpy.data.images:
    if image.source=="FILE" and image.filepath:
        assert image.packed_file and image.filepath.startswith("//"),(image.name,image.filepath)
roots=motion.roots()
base={key:o.matrix_world.copy() for key,o in roots.items()}
assert len(roots)==100
for step in range(40):
    sc.frame_set(1 + 30*step + 12)
    for key,o in roots.items():
        if o["step"]!=step+1:
            continue
        v=o.matrix_world.translation-base[key].translation
        assert (v-Vector(o["explodeAxis"])*o["explodeDistance"]).length < 2e-7,(step+1,key,v)
for key,o in roots.items():
    path = motion.waypoints(key)
    if not path:
        continue
    curves = sorted([c for c in o.animation_data.action.fcurves if c.data_path=='location'],
                    key=lambda c:c.array_index)
    for i,point in enumerate(path,1):
        frac=i/(len(path)+1)
        frames=(1+30*(o["step"]-1)+12+18*frac,1277+15*(40-o["step"])+9*(1-frac))
        for frame in frames:
            actual=Vector([c.evaluate(frame) for c in curves])-Vector([c.evaluate(1) for c in curves])
            assert (point-actual).length<2e-7,(key,frame,actual,point)
sc.frame_set(1201)
dg=bpy.context.evaluated_depsgraph_get()
boxes={}
bvhs={}
for key,o in roots.items():
    pos=o.matrix_world.translation
    assert (pos-base[key].translation-motion.placement(key)).length<2e-7,(key,pos)
    points=[]
    faces=[]
    for child in [o,*o.children_recursive]:
        if child.type!="MESH":continue
        e=child.evaluated_get(dg)
        n=len(points)
        points.extend(e.matrix_world@v.co for v in e.data.vertices)
        faces.extend(tuple(n+i for i in p.vertices) for p in e.data.polygons)
    boxes[key]=[(min(v[i] for v in points),max(v[i] for v in points)) for i in range(3)]
    bvhs[key]=BVHTree.FromPolygons(points,faces)
checked=0
for i,a in enumerate(sorted(roots)):
    for b in sorted(roots)[:i]:
        checked+=1
        if any(lo>mx or hi<mn for (lo,hi),(mn,mx) in zip(boxes[a],boxes[b])):continue
        assert not bvhs[a].overlap(bvhs[b]),(a,b,"presentation collision")
assert checked==4950
for frame in (1901,sc.frame_end,1):
    sc.frame_set(frame)
    for key,o in roots.items():
        assert max(abs(x-y) for u,v in zip(o.matrix_world,base[key]) for x,y in zip(u,v))<2e-7,(frame,key)
sc.frame_set(1981)
assert abs(bpy.data.objects["Z50II_LCD_SCREEN_PIVOT"].rotation_euler.z-radians(-105))<.0001
assert abs(roots["Z50II-06-007"].rotation_euler.x-radians(-72))<.0001
for key, origin, axis, angle, members in motion.articulation_manifest():
    from mathutils import Matrix
    sc.frame_set({"lcd":2641, "flash":1981, "ports":2110, "battery":2250}[key])
    matrix = Matrix.Translation(origin) @ Matrix.Rotation(radians(angle),4,axis) @ Matrix.Translation(-origin)
    for code in members:
        pid = "Z50II-"+code
        target = matrix @ base[pid]
        assert max(abs(x-y) for u,v in zip(roots[pid].matrix_world,target) for x,y in zip(u,v)) < 2e-6, pid
for frame, degrees in ((2641,0),(2681,90),(2741,-90),(2821,180),(2891,0)):
    sc.frame_set(frame)
    pivot = bpy.data.objects["Z50II_LCD_TILT_PIVOT"]
    swing = bpy.data.objects["Z50II_LCD_SCREEN_PIVOT"]
    assert abs(swing.rotation_euler.z + radians(180)) < .00001
    assert abs(pivot.rotation_euler.x - radians(degrees)) < .00001
    normal = (roots["Z50II-07-004"].matrix_world.to_3x3() @ Vector((0,1,0))).normalized()
    expected = Matrix.Rotation(radians(-180),3,"Z") @ Matrix.Rotation(radians(degrees),3,"X") @ Vector((0,1,0))
    assert normal.dot(expected) > .99999, (frame, normal, expected)
sc.frame_set(1)
print("Source ready: 40 physical extraction keys, 4,950 disjoint endpoint pairs, exact reassembly, four working hinges and LCD secondary swivel.")
