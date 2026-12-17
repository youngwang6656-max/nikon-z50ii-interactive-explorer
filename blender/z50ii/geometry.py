"""Metre-native Blender primitive helpers with millimetre call-site inputs."""

from __future__ import annotations

from math import radians
from typing import Sequence

import bpy
from mathutils import Vector

from .constants import mm
from .materials import assign_material


def _rotation(rotation_deg: Sequence[float]) -> tuple[float, float, float]:
    return tuple(radians(value) for value in rotation_deg)


def _move_to_collection(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    for existing in tuple(obj.users_collection):
        existing.objects.unlink(obj)
    collection.objects.link(obj)


def _activate(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _apply_scale(obj: bpy.types.Object) -> None:
    _activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)


def _smooth(obj: bpy.types.Object) -> None:
    if isinstance(obj.data, bpy.types.Mesh):
        for polygon in obj.data.polygons:
            polygon.use_smooth = True


def _bevel(obj: bpy.types.Object, width_mm: float, *, segments: int = 3) -> None:
    if width_mm <= 0:
        return
    bevel = obj.modifiers.new(name="Edge soften", type="BEVEL")
    bevel.width = mm(width_mm)
    bevel.segments = segments
    bevel.limit_method = "ANGLE"
    if hasattr(bevel, "harden_normals"):
        bevel.harden_normals = True


def _finish(
    obj: bpy.types.Object,
    collection: bpy.types.Collection,
    material: bpy.types.Material | None,
    bevel_mm: float,
    *,
    smooth: bool = True,
) -> bpy.types.Object:
    _move_to_collection(obj, collection)
    _apply_scale(obj)
    _bevel(obj, bevel_mm)
    assign_material(obj, material)
    if smooth:
        _smooth(obj)
    return obj


def rounded_box(name, size_mm, location_mm, bevel_mm, collection, material):
    bpy.ops.mesh.primitive_cube_add(location=tuple(mm(value) for value in location_mm))
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = tuple(mm(value) for value in size_mm)
    return _finish(obj, collection, material, bevel_mm, smooth=False)


def cylinder(name, radius_mm, depth_mm, location_mm, rotation_deg, collection, material, vertices=64):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=mm(radius_mm),
        depth=mm(depth_mm),
        location=tuple(mm(value) for value in location_mm),
        rotation=_rotation(rotation_deg),
    )
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj, collection, material, min(radius_mm * 0.15, 0.35))


def torus(name, major_radius_mm, minor_radius_mm, location_mm, rotation_deg, collection, material):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=mm(major_radius_mm),
        minor_radius=mm(minor_radius_mm),
        major_segments=64,
        minor_segments=16,
        location=tuple(mm(value) for value in location_mm),
        rotation=_rotation(rotation_deg),
    )
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj, collection, material, min(minor_radius_mm * 0.2, 0.2))


def panel(name, outline_mm, thickness_mm, location_mm, rotation_deg, collection, material):
    outline = [tuple(point[:2]) for point in outline_mm]
    if len(outline) < 3:
        raise ValueError("A panel outline needs at least three points.")
    half_thickness = mm(thickness_mm) / 2.0
    vertices = [(mm(x), -half_thickness, mm(z)) for x, z in outline]
    vertices += [(mm(x), half_thickness, mm(z)) for x, z in outline]
    count = len(outline)
    # The XZ outline is viewed from -Y. Reverse the back face and connect the sidewalls.
    faces = [tuple(range(count)), tuple(reversed(range(count, count * 2)))]
    faces += [
        (index, index + count, (index + 1) % count + count, (index + 1) % count)
        for index in range(count)
    ]
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = tuple(mm(value) for value in location_mm)
    obj.rotation_euler = _rotation(rotation_deg)
    return _finish(obj, collection, material, min(thickness_mm * 0.3, 0.25))


def flex_cable(name, points_mm, width_mm, thickness_mm, collection, material):
    """Sweep a thin, closed circuit and its parallel conductors around radiused folds."""
    from .precision import bridge_faces, mesh_part
    points = [Vector(p) for p in points_mm]
    if len(points) < 2 or any((p-q).length < 1e-5 for p, q in zip(points, points[1:])):
        raise ValueError("A flex needs distinct consecutive stations.")
    path = [points[0]]
    for p, q, r in zip(points,points[1:],points[2:]):
        bend = min(2.15, (q-p).length*.40, (r-q).length*.40)
        a = q+(p-q).normalized()*bend
        b = q+(r-q).normalized()*bend
        for j in range(7):
            t=j/6
            path.append(a*(1-t)**2 + q*2*(1-t)*t + b*t*t)
    path.append(points[-1])
    directions=[(q-p).normalized() for p,q in zip(path,path[1:])]
    tangents=[directions[0]]+[(u+v).normalized() for u,v in zip(directions,directions[1:])]+[directions[-1]]
    # Parallel transport keeps gauge constant even along vertical stretches.
    previous=tangents[0]
    across=previous.cross(Vector((0.,0.,1.)))
    if across.length<.08:
        across=Vector((1.,0.,0.))
    frames=[]
    for p, tangent in zip(path,tangents):
        across=previous.rotation_difference(tangent) @ across
        across=(across-tangent*across.dot(tangent)).normalized()
        normal=tangent.cross(across).normalized()
        frames.append((p,across,normal))
        previous=tangent

    def strip(x, z, width, thickness):
        half=width*.5
        gauge=thickness*.5
        return [p+u*(x+a)+v*(z+b) for p,u,v in frames for a,b in
                ((-half,-gauge),(half,-gauge),(half,gauge),(-half,gauge))]
    faces = bridge_faces(4,len(frames),cap=True)
    ribbon=mesh_part(name,strip(0,0,width_mm,thickness_mm),faces,None,material,
                     bevel=min(.032,thickness_mm*.24),segments=2,collection=collection)
    count=max(4,round(width_mm/.28))
    pitch=width_mm/(count+1)
    verts,polys=[],[]
    for i in range(count):
        index=len(verts)
        verts.extend(strip((i-(count-1)/2)*pitch,thickness_mm*.5+.003,pitch*.47,.016))
        polys.extend([tuple(index+j for j in face) for face in faces])
    mesh_part(name+"_traces",verts,polys,ribbon,"copper_metal")
    ribbon["traceCount"]=count
    ribbon["widthMm"]=width_mm
    ribbon["gaugeMm"]=thickness_mm
    return ribbon


def fastener(name, location_mm, rotation_deg, collection, material, head_mm=3.0, length_mm=5.0):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=mm(head_mm) / 2.0,
        depth=mm(length_mm),
        location=tuple(mm(value) for value in location_mm),
        rotation=_rotation(rotation_deg),
    )
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj, collection, material, min(head_mm * 0.12, 0.25))
