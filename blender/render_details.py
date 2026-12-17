"""Studio studies of the exact production meshes. Never saves over the source scene."""
import os
import sys
from pathlib import Path
from math import atan2
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_reference import configure_render, configure_world, render, OUTPUT_DIR
from z50ii.presentation import roots, placement


def study(scene, name, ids, direction, *, spread=False, margin=1.14):
    catalog = roots()
    for obj, loc, rot, scale in rest:
        obj.location, obj.rotation_euler, obj.scale = loc, rot, scale
    visible = []
    for pid, obj in catalog.items():
        short = pid[6:]
        show = ids is None or short in ids
        obj.hide_render = not show
        if show and spread:
            obj.location += placement(pid)
        for child in [obj,*obj.children_recursive]:
            child.hide_render = not show
            if show and child.type == 'MESH':
                visible.append(child)
    if ids is not None:
        assert all("Z50II-"+pid in catalog for pid in ids)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    points = []
    for ob in visible:
        mesh = ob.evaluated_get(dg)
        points.extend(mesh.matrix_world @ Vector(v) for v in mesh.bound_box)
    assert points
    camera = scene.camera
    normal = Vector(direction).normalized()
    rotation = (-normal).to_track_quat('-Z','Y')
    local = [rotation.inverted() @ p for p in points]
    lo = Vector([min(p[k] for p in local) for k in range(3)])
    hi = Vector([max(p[k] for p in local) for k in range(3)])
    target = rotation @ ((lo+hi)*.5)
    width = max(hi.x-lo.x,(hi.y-lo.y)*4/3)*margin
    camera.data.type = 'PERSP'
    camera.data.lens = 108 if name in ('rear','controls') else 144
    camera.location = target + normal*(width*camera.data.lens/36)
    camera.rotation_euler = rotation.to_euler()
    floor = bpy.data.objects['Studio_Cyclorama']
    floor.rotation_euler = (0,0,atan2(normal.x,-normal.y))
    floor.location = Vector((target.x,target.y,min(p.z for p in points)-(.005 if ids else .000045)+.04074))
    if spread:
        floor.scale = (1.4,1.5,1.35)
    # The eye-side illumination is wrapped to the display for the rear shot.
    if name=='rear':
        for obj in scene.objects:
            if obj.type=='LIGHT' and obj.get("studioRole")!='access':
                obj.location.y *= -1
                obj.rotation_euler = (target-obj.location).to_track_quat('-Z','Y').to_euler()
    render(scene,name+'-studio.png')


if __name__=='__main__':
    scene = bpy.context.scene
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scene.frame_set(1)
    rest = []
    for obj in scene.objects:
        rest.append((obj,obj.location.copy(),obj.rotation_euler.copy(),obj.scale.copy()))
        obj.animation_data_clear()
        if obj.type in ("CAMERA","LIGHT"):
            obj.data.animation_data_clear()
    configure_render(scene)
    configure_world(scene)
    mode = os.environ.get("Z50II_RENDER_MODE","all")
    keys = {
        'electronics': ({f'04-{i:03}' for i in (1,2,3,4,5,10,11,12)}, (.245,-1,.185), False),
        'optical': ({f'03-{i:03}' for i in range(1,13)},(.72,-1,.40),True),
        'curtains': ({f'03-{i:03}' for i in (6,7,8,9,10,11,12)},(.58,-1,.29),False),
        'rear': (None, (-.41,1,.305),False),
    }
    if mode not in (*keys,'all'):
        raise ValueError(mode)
    for name, (ids, direction, explode) in keys.items():
        if mode in ('all',name):
            study(scene,name,ids,direction,spread=explode,margin=1.12 if name!='optical' else 1.16)
