"""Eight exploded plates with the same part locations as frame 1201.

Preserve the master lens axis, perspective and baseline. Reframe using
sensor shift and lens length, then check the visible surface of every ID.
"""
from pathlib import Path
import os
import sys
import json

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from render_reference import configure_render, configure_world, OUTPUT_DIR
from catalog_anchors import project, roots
DEST = OUTPUT_DIR/'modules'


def frame(scene,objects,base):
    cam = scene.camera
    cam.data.lens=base
    cam.data.shift_x=cam.data.shift_y=0
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    points=[]
    for ob in objects:
        if ob.type!='MESH':
            continue
        e=ob.evaluated_get(dg)
        points.extend(world_to_camera_view(scene,cam,e.matrix_world@Vector(v)) for v in e.bound_box)
    bounds = [(min(p[i] for p in points),max(p[i] for p in points)) for i in (0,1)]
    fraction = max(b-a for a,b in bounds) * 1.11
    cam.data.lens=base/fraction
    cam.data.shift_x=((bounds[0][0]+bounds[0][1])*.5-.5)/fraction
    cam.data.shift_y=((bounds[1][0]+bounds[1][1])*.5-.5)/fraction*.75
    bpy.context.view_layer.update()
    for p in points:
        assert p.z>0
    return fraction


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    scene=bpy.context.scene
    scene.frame_set(1201)
    data=scene.camera.data
    data.animation_data_clear()
    assert abs(data.lens-154)<.1
    base=data.lens
    table=roots()
    configure_render(scene)
    configure_world(scene)
    scene.cycles.samples=int(os.environ.get('Z50II_MODULE_SAMPLES','64'))
    scene.render.resolution_percentage=int(os.environ.get('Z50II_MODULE_SCALE','100'))
    scene.render.use_persistent_data=True
    selected=os.environ.get('Z50II_MODULES','01 02 03 04 05 06 07 08').split()
    for code in selected:
        group={pid:obj for pid,obj in table.items() if pid[6:8]==code}
        visible=[]
        for pid,root in table.items():
            for ob in [root,*root.children_recursive]:
                ob.hide_render=pid not in group
                if pid in group:
                    visible.append(ob)
        zoom=frame(scene,visible,base)
        anchors=project(scene,group,1024)
        assert len(anchors)==len(group),(code, set(p[6:] for p in group)-anchors.keys())
        for key,(x,y,*_) in anchors.items():
            assert .02<x<.98 and .02<y<.98,(key,x,y)
        report=DEST/f'{code}.json'
        report.write_text(json.dumps(anchors,indent=2),encoding='utf-8')
        print(f'Module {code}, {len(anchors)} parts, width {zoom:.4f}',flush=True)
        if os.environ.get('Z50II_MODULES_PROJECT_ONLY')!='1':
            scene.render.filepath=str(DEST/f'{code}.png')
            bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    main()
