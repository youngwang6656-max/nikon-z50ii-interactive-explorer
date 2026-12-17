"""Compute print callout anchors on the visible meshes of the 1201 spread.

Ray tests are against evaluated scene geometry, including the other modules.
No pixel, material, object transform or camera is changed in the saved files.
"""
from pathlib import Path
import json
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from z50ii.presentation import roots

def project(scene,table,width=1280):
    camera = scene.camera
    dg = bpy.context.evaluated_depsgraph_get()
    vertices, faces, owners, ranges = [], [], [], {}
    for pid, root in sorted(table.items()):
        start = len(vertices)
        for ob in [root, *root.children_recursive]:
            if ob.type != 'MESH' or ob.hide_render:
                continue
            e = ob.evaluated_get(dg)
            mesh = e.to_mesh()
            try:
                at = len(vertices)
                vertices.extend(e.matrix_world @ v.co for v in mesh.vertices)
                mesh.calc_loop_triangles()
                for t in mesh.loop_triangles:
                    a,b,c = t.vertices
                    faces.append((a+at,b+at,c+at))
                    owners.append(pid[6:])
            finally:
                e.to_mesh_clear()
        assert len(vertices) > start, pid
        ranges[pid[6:]] = (start,len(vertices))
    mesh = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    w,h = width,round(width*scene.render.resolution_y/scene.render.resolution_x)
    corner = camera.data.view_frame(scene=scene)
    top_right = camera.matrix_world @ corner[0]
    bottom_right = camera.matrix_world @ corner[1]
    top_left = camera.matrix_world @ corner[3]
    origin = camera.matrix_world.translation
    start = top_left - origin
    hor = (top_right - top_left)/w
    vert = (bottom_right - top_right)/h
    # A distance transform over only the occupied pixels chooses the most
    # readable point inside each visible surface, including hollow rings.
    rows = [[None]*(w+2) for _ in range(h+2)]
    costs = [[0]*(w+2) for _ in range(h+2)]
    points = {key:[] for key in ranges}
    for y in range(1,h+1):
        base = start + vert*(y-.5)
        row = rows[y]
        for x in range(1,w+1):
            d = base + hor*(x-.5)
            hit,_,i,_ = mesh.ray_cast(origin,d)
            if i is not None:
                pid = owners[i]
                row[x]=pid
                costs[y][x]=1+min(
                    costs[y-1][x] if rows[y-1][x]==pid else 0,
                    costs[y][x-1] if row[x-1]==pid else 0)
    for y in range(h,0,-1):
        for x in range(w,0,-1):
            pid=rows[y][x]
            if not pid:
                continue
            d=min(costs[y][x],
                  1+costs[y+1][x] if rows[y+1][x]==pid else 1,
                  1+costs[y][x+1] if rows[y][x+1]==pid else 1)
            costs[y][x]=d
            points[pid].append((x,y,d))
    result={}
    for pid, entries in points.items():
        if not entries:
            continue
        cx=sum(e[0] for e in entries)/len(entries)
        cy=sum(e[1] for e in entries)/len(entries)
        x,y,d=max(entries,key=lambda e: 3*e[2]*e[2]-.04*((e[0]-cx)**2+(e[1]-cy)**2))
        hit,_,i,_=mesh.ray_cast(origin,start+hor*(x-.5)+vert*(y-.5))
        assert owners[i]==pid
        u,v,_=world_to_camera_view(scene,camera,hit)
        assert abs(u-(x-.5)/w)<1.e-4 and abs(v-1+(y-.5)/h)<1.e-4
        result[pid]=[round(u,6),round(v,6),len(entries),d]
    return result


def main():
    scene = bpy.context.scene
    scene.frame_set(1201)
    table = roots()
    result=project(scene,table)
    assert len(result)==len(table), set(table)-set(result)
    outfile = HERE.parent/'artifacts'/'renders'/'anchors.json'
    outfile.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('Spread anchors',len(result),'of',len(table),'parts.',flush=True)

if __name__ == '__main__':
    main()
