"""Photograph each of the actual editable assemblies for the parts index.

Only render visibility and the temporary photographic rig change here.
No transforms are applied or written back to the master.
"""
from pathlib import Path
import sys
import os
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from render_reference import configure_render, configure_world
from z50ii.presentation import roots
from z50ii.studio_lighting import LIGHTS

DEST = HERE.parent / 'artifacts' / 'renders' / 'parts'
# Directions are in Blender world axes, Z up. The key follows the dial face,
# socket or contact strip. The default is a slightly raised front view.
ANGLES = (
    ((-.54, -1, .36), '01-003 02-002 02-016 02-017 03-005 06-001 06-007'),
    ((.28, -1, .19), '03-001 03-006 03-007 03-008 03-009 03-010 04-001 04-002 04-003 04-004 04-005 04-010 05-001 05-004 05-005 05-006'),
    ((.31, -1, .66), '01-001 01-002 01-004 01-005 01-008 02-001 02-012 03-002 03-004 03-011 03-012 04-006 04-007 04-008 04-009 05-002 05-003 08-006'),
    ((.14, -.34, 1), '01-006 02-003 02-010 02-011 02-013 02-014 02-015 06-005 06-006 06-010'),
    ((.39, -.53, -1), '01-007 02-004 05-007'),
    ((.17, .42, 1), '02-007 05-008 08-007'),
    ((1, -.37, .22), '02-005 02-008 02-009 02-019 07-005 07-006 07-007 08-001 08-002 08-003 08-004 08-005'),
    ((-1, -.42, .28), '02-006 02-020 06-004'),
    ((-.27, 1, .27), '06-003 07-001 07-002 07-003 07-004 07-008 07-009 07-010 07-011 07-012 08-008 08-009 08-010 08-017 08-018'),
    ((1, .65, .43), '08-011 08-013'),
    ((-1, .65, .43), '08-012 08-014'),
    ((.84, -.82, -.73), '08-015 08-016'),
    ((.30, -.25, -1), '06-008'),
    ((.76, -.77, .40), '04-011 04-012 03-003 06-002 06-009'),
)
DIRECTIONS = {code:Vector(direction).normalized() for direction, codes in ANGLES for code in codes.split()}


def photograph(scene, pid, objects):
    for ob in objects:
        ob.hide_render = False
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in objects:
        if obj.type != 'MESH':
            continue
        evaluated = obj.evaluated_get(dg)
        points.extend(evaluated.matrix_world @ Vector(v) for v in evaluated.bound_box)
    assert points, pid
    normal = DIRECTIONS.get(pid, Vector((.54,-1,.38)).normalized())
    rotation = (-normal).to_track_quat('-Z', 'Y')
    inv = rotation.inverted()
    local = [inv @ p for p in points]
    lo = Vector([min(p[k] for p in local) for k in range(3)])
    hi = Vector([max(p[k] for p in local) for k in range(3)])
    center = rotation @ ((lo+hi)*.5)
    aspect = scene.render.resolution_x/scene.render.resolution_y
    width = max(hi.x-lo.x,(hi.y-lo.y)*aspect)*1.085
    camera = scene.camera
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = width
    camera.location = center + normal*.38
    camera.rotation_euler = rotation.to_euler()
    for name,(position, power, w, h) in LIGHTS.items():
        light = bpy.data.objects[name]
        x,y,z = position
        light.location = center + rotation @ Vector((x,z,-y))
        light.rotation_euler = (center-light.location).to_track_quat('-Z','Y').to_euler()
        light.data.energy = power * (1.08 if 'Rim' not in name else 1.)
        light.data.size = w
        light.data.size_y = h
    bpy.context.view_layer.update()
    scene.render.filepath = str(DEST / f'{pid}.png')
    bpy.ops.render.render(write_still=True)
    for ob in objects:
        ob.hide_render = True
    print(f'Index {pid} rendered.',flush=True)


def main():
    scene=bpy.context.scene
    scene.frame_set(1)
    table = roots()
    assert len(table) == 100
    mapping={key[6:]:[obj,*obj.children_recursive] for key,obj in table.items()}
    for obj in list(scene.objects):
        obj.animation_data_clear()
        if obj.type in ('CAMERA','LIGHT'):
            obj.data.animation_data_clear()
        if obj.type=='MESH' or obj.get('studioAsset'):
            obj.hide_render=True
    configure_render(scene)
    configure_world(scene)
    scene.render.film_transparent=True
    scene.render.image_settings.color_mode='RGBA'
    scene.render.resolution_x=720
    scene.render.resolution_y=504
    scene.render.resolution_percentage=100
    scene.render.use_persistent_data=True
    scene.cycles.samples=int(os.environ.get('Z50II_CATALOG_SAMPLES', '32'))
    scene.cycles.adaptive_threshold=.026
    scene.view_settings.exposure=-4.1
    DEST.mkdir(parents=True, exist_ok=True)
    chosen = os.environ.get('Z50II_CATALOG_PARTS','').split()
    skip = os.environ.get('Z50II_CATALOG_RESUME','0') == '1'
    # Small paired or six-piece groups get an additional optical close-up
    # for the printed index. The group in the master remains intact.
    for key in ('01-008', '08-017'):
        mapping[key+'-detail'] = [mapping[key][0]]
        DIRECTIONS[key+'-detail'] = Vector((.28,1,.34)).normalized()
    for pid in chosen or sorted(mapping):
        if skip and (DEST / f'{pid}.png').exists():
            continue
        photograph(scene, pid, mapping[pid])


if __name__=='__main__':
    main()
