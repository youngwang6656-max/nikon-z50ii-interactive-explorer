"""Millimetre-based surface construction for the camera's small mechanical features."""
from __future__ import annotations

from functools import lru_cache
from math import cos, radians, sin
import os
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from .constants import mm
from .materials import assign_material, get_material


# Local XY artwork basis, as seen from outside the machine.
PLANES = {
    "front": ((1, 0, 0), (0, 0, 1)),
    "rear": ((-1, 0, 0), (0, 0, 1)),
    "top": ((1, 0, 0), (0, 1, 0)),
    "bottom": ((1, 0, 0), (0, -1, 0)),
    "right": ((0, 1, 0), (0, 0, 1)),
    "left": ((0, -1, 0), (0, 0, 1)),
}


def basis(face, angle=0):
    u, v = (Vector(a).normalized() for a in (PLANES[face] if isinstance(face, str) else face))
    t = radians(angle)
    return u * cos(t) + v * sin(t), v * cos(t) - u * sin(t), u.cross(v).normalized()


def mesh_part(name, vertices, faces, parent, material, *, bevel=0, smooth=False, collection=None,
              origin=(0, 0, 0), segments=3):
    """Create a mesh directly, avoiding context-dependent operators and scene-wide updates."""
    data = bpy.data.meshes.new(name + "_mesh")
    pivot = Vector(origin)
    data.from_pydata([tuple((Vector(p) - pivot) * 0.001) for p in vertices], [], faces)
    data.update()
    if smooth:
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    obj = bpy.data.objects.new(name, data)
    (collection if collection is not None else parent.users_collection[0]).objects.link(obj)
    obj.matrix_world = Matrix.Translation(pivot * 0.001)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted_safe()
    assign_material(obj, get_material(material) if isinstance(material, str) else material)
    if bevel:
        mod = obj.modifiers.new(name="Mould edge", type="BEVEL")
        mod.width = mm(bevel)
        mod.segments = segments
        mod.limit_method = "ANGLE"
        mod.harden_normals = True
    return obj


@lru_cache(maxsize=256)
def _outlines(text, bold, italic):
    """Tessellate once per legend. Only meshes are shipped, never a system font."""
    curve = bpy.data.curves.new("Legend outline", type="FONT")
    curve.body = text
    curve.resolution_u = 4
    curve.fill_mode = "FRONT"
    fonts = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
    candidates = [fonts / ("ariblk.ttf" if bold and italic else "arialbd.ttf" if bold else "arial.ttf"),
                  Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
                       else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    for path in candidates:
        if path.is_file():
            curve.font = bpy.data.fonts.load(str(path), check_existing=True)
            break
    curve.shear = 0.23 if italic else 0
    curve.space_character = 0.94 if italic else 1.0
    obj = bpy.data.objects.new("Legend template", curve)
    bpy.context.scene.collection.objects.link(obj)
    try:
        mesh = obj.to_mesh()
        if not mesh or not mesh.polygons:
            raise ValueError("No drawable outlines in " + repr(text))
        low_x = min(v.co.x for v in mesh.vertices)
        low_y = min(v.co.y for v in mesh.vertices)
        width = max(v.co.x for v in mesh.vertices) - low_x
        height = max(v.co.y for v in mesh.vertices) - low_y
        points = tuple(((v.co.x - low_x) / width - 0.5, (v.co.y - low_y) / height - 0.5) for v in mesh.vertices)
        faces = tuple(tuple(p.vertices) if p.normal.z > 0 else tuple(reversed(p.vertices[:]))
                      for p in mesh.polygons if abs(p.normal.z) > 0.99 and p.area > 1.0e-10)
        return points, faces
    finally:
        obj.to_mesh_clear()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.curves.remove(curve)


def lettering(name, text, center_mm, width_mm, height_mm, parent, *, face="front", angle=0,
              bold=True, italic=False, material="silk_white"):
    u, v, _ = basis(face, angle)
    center = Vector(center_mm)
    points, faces = _outlines(text, bold, italic)
    vertices = [center + u * (x * width_mm) + v * (y * height_mm) for x, y in points]
    obj = mesh_part(name, vertices, faces, parent, material, origin=center)
    obj["legendText"] = text
    obj["printedWidthMm"] = float(width_mm)
    return obj


def bridge_faces(count, rings, *, wrap=False, cap=False):
    """Bridge CCW perimeter samples in order, advancing along the face normal."""
    faces = []
    for j in range(rings if wrap else rings - 1):
        a = j * count
        b = ((j + 1) % rings) * count
        faces.extend((a + i, a + (i + 1) % count, b + (i + 1) % count, b + i)
                     for i in range(count))
    if cap:
        faces += [tuple(reversed(range(count))), tuple(range((rings - 1) * count, rings * count))]
    return faces


def turn(name, profile, center, parent, material, *, face="front", n=96, start=0, sweep=360,
         bevel=0, collection=None, pivot=None, smooth=True):
    """Revolve a CCW (radius, axial offset) profile. Axial offset increases toward the observer."""
    u, v, w = basis(face)
    c = Vector(center)
    full = sweep >= 359.9999
    count = n if full else n + 1
    rays = [u * cos(radians(start + sweep * i / n)) + v * sin(radians(start + sweep * i / n))
            for i in range(count)]
    verts = [c + d * radius + w * z for radius, z in profile for d in rays]
    faces = []
    for j in range(len(profile)):
        a, b = j * count, ((j + 1) % len(profile)) * count
        faces.extend((a + i, a + (i + 1) % count, b + (i + 1) % count, b + i)
                     for i in range(n))
    if not full:
        faces.extend((tuple(j * count for j in range(len(profile))),
                      tuple(j * count + n for j in reversed(range(len(profile))))))
    obj = mesh_part(name, verts, faces, parent, material, origin=center if pivot is None else pivot,
                    smooth=False, bevel=bevel, collection=collection)
    if smooth:
        # Preserve flat bearing faces and the stepped end cuts. Normal averaging
        # across the radial seams would make a planar flange look inflated.
        for index, poly in enumerate(obj.data.polygons):
            j = index // n
            if j < len(profile):
                poly.use_smooth = abs(profile[j][1] - profile[(j + 1) % len(profile)][1]) > 0.001
    return obj


def ring(name, center, inner, outer, depth, parent, material, **kwargs):
    h = depth * 0.5
    return turn(name, ((inner, -h), (outer, -h), (outer, h), (inner, h)), center, parent,
                material, **kwargs)


def rounded_outline(width, height, radius, segments=8):
    radius = min(radius, width / 2 - 0.001, height / 2 - 0.001)
    a, b = width / 2 - radius, height / 2 - radius
    outline = []
    for corner, (x, y) in enumerate(((a, b), (-a, b), (-a, -b), (a, -b))):
        for i in range(segments + 1):
            theta = radians(90 * (corner + i / segments))
            outline.append((x + radius * cos(theta), y + radius * sin(theta)))
    return outline


def slab(name, center, width, height, depth, radius, parent, material, *, face="front", angle=0,
         bevel=0, collection=None, segments=7, outline=None, pivot=None):
    outline = outline if outline is not None else rounded_outline(width, height, radius, segments)
    u, v, w = basis(face, angle)
    c = Vector(center)
    verts = [c + u*x + v*y + w*z for z in (-depth / 2, depth / 2) for x, y in outline]
    obj = mesh_part(name, verts, bridge_faces(len(outline), 2, cap=True), parent, material,
                    origin=center if pivot is None else pivot, bevel=bevel, collection=collection)
    for p in list(obj.data.polygons)[:-2]:
        p.use_smooth = radius > 0 and len(outline) > 12
    return obj


def button(name, center, radius, depth, parent, material, *, face="front", n=40, **kwargs):
    outline = [(radius * cos(radians(i * 360 / n)), radius * sin(radians(i * 360 / n))) for i in range(n)]
    return slab(name, center, 2 * radius, 2 * radius, depth, radius, parent, material,
                face=face, outline=outline, **kwargs)


def rect_ring(name, center, outside, inside, depth, parent, material, *, face="front", angle=0,
              bevel=0, collection=None, segments=6):
    u, v, w = basis(face, angle)
    c = Vector(center)
    boundary = rounded_outline(*outside, segments)
    opening = rounded_outline(*inside, segments)
    verts = [c + u*x + v*y + w*(z * depth/2) for loop, z in
             ((boundary, -1), (boundary, 1), (opening, 1), (opening, -1)) for x, y in loop]
    return mesh_part(name, verts, bridge_faces(len(boundary), 4, wrap=True), parent, material,
                     origin=center, bevel=bevel, collection=collection)


def recessed_head(name, face_center, parent, material, *, face="front", angle=0, radius=1.34,
                  height=.63, recess=.44):
    """Cold-formed drive recess and turned shoulder, contiguous solid.

    The head datum is the *top* of the rim. Sampling circular and cruciform
    profiles along identical rays keeps the taper from folding over itself.
    """
    from math import atan2
    u, v, w = basis(face, angle)
    c = Vector(face_center)
    # The first and last rays straddle an arm. Preserve the four shallow
    # lobes and the flared tool entry even when seen from the side.
    quadrant = ((1.,-.121),(1.,0.),(1.,.121),(.97,.167),(.70,.182),(.50,.198),
                (.35,.220),(.268,.268),(.220,.35),(.198,.50),(.182,.70),(.167,.97))
    outline = []
    for q in range(4):
        a = q * radians(90)
        for x,y in quadrant:
            phi = a + atan2(y,x)
            outline.append((u*cos(phi)+v*sin(phi), (x*x+y*y)**.5))
    rings = ((.825,-height,False),(.94,-height+.10,False),(.995,-height+.18,False),
             (1.,-.115,False),(.99,-.079,False),(.96,-.032,False),(.913,0,False),
             (.784,0,True),(.741,-.048,True),(.584,-recess+.068,True),(.500,-recess,True))
    verts = [c + ray*(radius*r*(scale if cut else 1)) + w*depth
             for r,depth,cut in rings for ray,scale in outline]
    n = len(outline)
    head = mesh_part(name, verts, bridge_faces(n,len(rings),cap=True), parent,
                     material, origin=c)
    head.data.materials.append(get_material("stray_light_trap"))
    for poly in head.data.polygons:
        section = poly.index//n
        poly.use_smooth = section < 6
        if 8 <= section < len(rings)-1 or poly.index == len(head.data.polygons)-1:
            poly.material_index = 1
    head["recessDepthMm"] = recess
    head["driveProfile"] = "tapered cruciform"
    return head


def cross_recess(name, center, radius, parent, *, face="front", angle=0, material="stray_light_trap"):
    """Darkened floor of a cross-head drive with a flared centre and tapered slots."""
    arm = ((1.00, -0.16), (1.00, 0.16), (0.44, 0.20), (0.25, 0.25), (0.20, 0.44))
    outline = []
    for quadrant in range(4):
        a = radians(quadrant * 90)
        outline.extend(((x*cos(a) - y*sin(a)) * radius, (y*cos(a) + x*sin(a)) * radius)
                       for x, y in arm)
    return slab(name, center, radius*2, radius*2, 0.025, 0, parent, material, face=face,
                outline=outline, angle=angle)


def indexed_head(name, center, radius, parent, *, face="front", angle=0, material="mount_metal"):
    c = Vector(center)
    w = basis(face)[2]
    button(name + "_countersink", c - w * 0.075, radius*1.14, 0.11, parent, "stray_light_trap", face=face, n=36)
    head = button(name, c, radius, 0.15, parent, material, face=face, n=36, bevel=0.065)
    cross_recess(name + "_cross", c + w * 0.082, radius*0.74, parent, face=face, angle=angle)
    return head
