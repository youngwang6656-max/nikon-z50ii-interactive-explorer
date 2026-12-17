"""Procedural module 01: open reference chassis, ribs, cages, and lands."""

from __future__ import annotations

from math import radians, cos, sin, tau

import bpy
from mathutils import Matrix

from z50ii.geometry import cylinder, rounded_box, torus
from z50ii.precision import turn, ring, button, slab, rounded_outline, mesh_part, bridge_faces
from z50ii.electronics_detail import profile_plate
from z50ii.materials import get_material
from z50ii.metadata import attach_part_metadata


MODULE_ID = "01_chassis_front"


PART_META = {
    "Z50II-01-001": (None, "镁合金主机架", "Magnesium chassis", 40, (0, 1, 0), 42, ("Z50II-01-003", "Z50II-01-005", "Z50II-01-007", "Z50II-01-008", "Z50II-04-001", "Z50II-08-006")),
    "Z50II-01-002": ("Z50II-01-001", "前部内框", "Front inner frame", 39, (0, -1, 0), 32, ("Z50II-01-004", "Z50II-02-018", "Z50II-03-005")),
    "Z50II-01-003": ("Z50II-01-001", "握柄内框", "Grip inner frame", 39, (0, -1, 0), 35, ("Z50II-02-001", "Z50II-02-002", "Z50II-02-006")),
    "Z50II-01-004": ("Z50II-01-002", "卡口支撑板", "Mount support plate", 38, (0, -1, 0), 30, ("Z50II-02-001", "Z50II-02-017", "Z50II-03-005")),
    "Z50II-01-005": ("Z50II-01-001", "传感器导轨框", "Sensor rail frame", 39, (0, 1, 0), 34, ("Z50II-03-011", "Z50II-04-001", "Z50II-04-002", "Z50II-04-003", "Z50II-04-004", "Z50II-04-005", "Z50II-04-006", "Z50II-04-008", "Z50II-04-009", "Z50II-08-009")),
    "Z50II-01-006": ("Z50II-01-001", "底部加强板", "Bottom reinforcement plate", 38, (0, 1, 0), 28, ("Z50II-02-001", "Z50II-02-004", "Z50II-05-004", "Z50II-08-017")),
    "Z50II-01-007": ("Z50II-01-006", "三脚架接口座", "Tripod socket", 39, (0, 0, -1), 22, ("Z50II-01-006",)),
    "Z50II-01-008": ("Z50II-01-001", "肩带环加强件（成对）", "Strap-lug reinforcement pair", 39, (0, 1, 0), 24, ("Z50II-02-001", "Z50II-02-019", "Z50II-02-020", "Z50II-07-001")),
}


def _clear(collection: bpy.types.Collection) -> None:
    for obj in tuple(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def _parent(child: bpy.types.Object, parent: bpy.types.Object) -> bpy.types.Object:
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


def _rail(name, size, location, bevel, collection, material, parent, rotation_z=0.0):
    obj = rounded_box(name, size, location, bevel, collection, material)
    obj.rotation_euler[2] = radians(rotation_z)
    return _parent(obj, parent)


def _annotate(obj, part_id, description_zh, description_en):
    parent_id, name_zh, name_en, step, axis, distance, dependencies = PART_META[part_id]
    return attach_part_metadata(
        obj,
        part_id=part_id,
        module_id=MODULE_ID,
        parent_id=parent_id,
        name_zh=name_zh,
        name_en=name_en,
        description_zh=description_zh,
        description_en=description_en,
        step=step,
        explode_axis=axis,
        explode_distance_mm=distance,
        depends_on=dependencies,
        is_reference_geometry=True,
    )


def _mirror_export_hierarchy_x(collection: bpy.types.Collection) -> None:
    """Mirror each world-space point once and preserve the winding of closed solids."""
    bpy.context.view_layer.update()
    reflect = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
    objects = list(collection.all_objects)
    parents = {o: o.parent for o in objects}
    transforms = {o: o.matrix_world.copy() for o in objects}
    for obj in objects:
        obj.parent = None
        obj.matrix_world = reflect @ transforms[obj] @ reflect
        if obj.type == "MESH":
            obj.data.transform(reflect)
            obj.data.flip_normals()
            obj.data.update()
    bpy.context.view_layer.update()
    for obj in objects:
        if parents[obj] is not None:
            obj.parent = parents[obj]
            obj.matrix_parent_inverse = parents[obj].matrix_world.inverted()
    bpy.context.view_layer.update()


def _circle(x, z, r, steps=32):
    return [(x+r*cos(i*tau/steps), z+r*sin(i*tau/steps)) for i in range(steps)]


def _casting(name, contour, y, thickness, bores, windows, collection, finish, *, shouldered=False):
    # The chassis assembly is handed at the end. Keep all bores in the same
    # construction plane as their cast seats, including the real open throat.
    holes = [_circle(0,0,28.7 if shouldered else 27.5,144)]
    half = thickness / 2
    land = ((27.5,-half),(27.5,half+.57),(28.47,half+.57),
            (28.7,half+.34)) if shouldered else None
    holes += [_circle(x,z,.96,24) for x,z in bores]
    holes += [[(x+u,z+v) for u,v in rounded_outline(w,h,r,4)] for x,z,w,h,r in windows]
    part=profile_plate(name,contour,holes,(0,y,0),thickness,collection,metal=finish,flange=land)
    part["mainApertureMm"]=55
    part["castingBoresMm"]=[[-x,z] for x,z in bores]
    part["accessWindows"]=len(windows)
    mod=part.modifiers.new("Cast edge radii","BEVEL")
    mod.limit_method="ANGLE"
    mod.width=.000172
    mod.segments=3
    mod.harden_normals=True
    for i,(x,z) in enumerate(bores):
        turn(f"{name}_socket_{i}",((.965,-.018),(1.94,-.018),(1.88,.25),(1.69,.41),(1.14,.41),(.965,.24)),
             (x,y-thickness/2,z),part,finish,n=32)
        ring(f"{name}_counterbore_{i}",(x,y-thickness/2-.41,z),1.058,1.587,.026,part,
             "dark_anodized",n=28)
    return part


def _tripod_insert(collection):
    """A continuous 1/4–20 internal helix with lead-in and blind-end relief."""
    pitch = 1.27
    n = 64
    rings = []

    def section(z, radius):
        rings.append([(-4 + radius*cos(tau*i/n), 15 + radius*sin(tau*i/n), z) for i in range(n)])

    for z, r in ((-40.19, 4.73), (-40.14, 4.83), (-40.0, 4.96), (-39.78, 5.0),
                 (-32.43, 5.0), (-31.90, 4.83), (-31.90, 2.65), (-32.68, 2.65)):
        section(z, r)
    for k in range(81):
        z = -32.85 - pitch*k/16
        loop = []
        for i in range(n):
            # The chassis is mirrored across X once after construction.
            phase = (k/16 - i/n) % 1.0
            flank = min(1, max(0, (abs(phase-.5)-.085)/.32))
            radius = 2.49 + .685*flank
            radius += (3.18-radius)*max(0, 1-min(k,80-k)/5)
            loop.append((-4 + radius*cos(tau*i/n), 15 + radius*sin(tau*i/n), z))
        rings.append(loop)
    for z, r in ((-39.57, 3.18), (-40.08, 3.66), (-40.19, 3.85)):
        section(z, r)
    part = mesh_part("Z50II-01-007_tripod_socket", [v for pts in rings for v in pts],
                     bridge_faces(n, len(rings), wrap=True), None, "mount_metal",
                     origin=(-4,15,-35.8), collection=collection, smooth=True)
    for i in (5, len(rings)-1):
        for j in range(n):
            part.data.polygons[i*n+j].use_smooth = False
    part["pitchMm"] = pitch
    part["designation"] = "1/4-20 UNC · approximate profile"
    return part


def build_chassis_front() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    magnesium = get_material("Z50II Magnesium Alloy", (0.14, 0.15, 0.16, 1), metallic=0.74, roughness=0.39)
    dark = get_material("Z50II Dark Structural Metal", (0.04, 0.045, 0.05, 1), metallic=0.82, roughness=0.34)
    stainless = get_material("Z50II Stainless Hardware", (0.43, 0.46, 0.49, 1), metallic=0.93, roughness=0.24)

    # Cast magnesium aperture with relieved windows kept outboard of the
    # optical throat. Narrow the grip-side section to clear the battery rails.
    perimeter=[(-41,-31.31),(26.45,-31.31),(30.20,-27.56),(30.20,16.77),
               (36.06,18.77),(37.52,20.22),(37.52,28.44),(35.41,30.55),
               (-40.57,30.55),(-43.59,27.53),(-43.59,-28.72)]
    bosses=((-39.85,25.65),(-39.85,-26.66),(33.93,25.71),(26.28,-26.31),
            (-24.29,-24.25),(-24.29,24.25),(24.29,24.25))
    windows=((-36.64,3.23,8.60,18.8,1.73),(-36.64,-15.33,8.60,14.72,1.82),
             (-35.11,18.93,10.59,8.6,1.76),(-31.86,-26.18,7.04,4.10,1.77),
             (24.92,-20.95,6.05,4.82,1.61),(28.37,27.10,3.62,3.28,1.44))
    chassis=_casting("Z50II-01-001_magnesium_chassis",perimeter,12.42,1.62,bosses,
                     windows,collection,"cast_magnesium",shouldered=True)
    chassis["integralShoulderMm"] = .57
    for i,(x,z,w,h) in enumerate(((-42.32,-1.20,1.42,49.10),(-30.93,-.37,1.16,43.26),
                                  (-5.73,-30.24,62.2,1.06),(-1.14,29.63,70.03,1.05),
                                  (29.47,-2.27,1.09,45.78),(-36.5,-7.02,10.09,.98),
                                  (-36.3,13.52,10.67,1.25))):
        slab(f"Z50II_cast_web_{i}",(x,11.23,z),w,h,.83,.42,chassis,"cast_magnesium",bevel=.21)
    _annotate(chassis,"Z50II-01-001","带减重窗、承载翻边、加强筋和贯通安装座的镁合金主机架示意。","Inferred magnesium casting with relieved windows, stiffening ribs and through-bored seats.")

    perimeter=[(-34.59,-29.79),(22.66,-29.79),(30.14,-22.31),(30.14,17.88),
               (36.91,18.89),(36.91,23.81),(28.98,23.81),(24.21,29.83),
               (-24.21,29.83),(-29.10,24.02),(-36.99,23.80),(-36.99,-27.39)]
    bores=((-33.59,20.81),(-33.59,-22.29),(33.38,21.23),(25.65,-22.44),
           (-23.18,22.41), (22.51,22.41))
    front_frame=_casting("Z50II-01-002_front_inner_frame",perimeter,7.55,1.61,bores,
                         ((-32.40,5.36,5.66,17.21,1.57),(-32.40,-12.04,5.66,12.63,1.57),
                          (26.92,16.49,4.83,3.39,.67),(-23.63,-23.04,6.92,5.02,1.03)),
                         collection,"dark_anodized")
    ring("Z50II_inner_aperture_bead",(0,6.62,0),27.51,28.89,.38,front_frame,"dark_anodized",n=112,bevel=.099)
    _annotate(front_frame,"Z50II-01-002","带侧向安装耳、过线窗和阶梯式圆孔的前框。","Front frame incorporating lateral mounting ears, wiring slots and an annular shoulder.")

    grip_frame=rounded_box("Z50II-01-003_grip_inner_frame",(1.2,2.2,49),(47.2,1.26,-6),.41,collection,magnesium)
    _rail("Z50II_grip_cage_front_outer",(2.1,3.,46),(60,-5,-7),.57,collection,magnesium,grip_frame)
    _rail("Z50II_grip_cage_rear_outer",(2.3,1.2,48),(62,2.42,-7),.53,collection,magnesium,grip_frame)
    for index,z in enumerate((17,5,-10,-25)):
        _rail(f"Z50II_grip_cage_crossmember_{index+1}",(15.68,1.44,1.84),(53.79,-1.82,z),.32,collection,magnesium,grip_frame,-24)
        _rail(f"Z50II_grip_cage_palm_tie_{index+1}",(4,8.4,1.72),(61.04,-1.53,z),.43,collection,magnesium,grip_frame)
    _rail("Z50II_grip_cage_palm_web",(1.28,11.81,42),(63.14,-3.04,-6.02),.55,collection,magnesium,grip_frame)
    _annotate(grip_frame, "Z50II-01-003", "由纵梁、横梁和掌托薄壁网组成的开放握柄笼架。", "Open grip cage formed by longitudinal rails, cross-members, and a thin palm web.")

    locs = [(30.01*cos(radians(a)),30.01*sin(radians(a))) for a in (45,135,225,315)]
    mount_plate=_casting("Z50II-01-004_mount_support_plate",_circle(0,0,32.57,144),4.86,
                         1.75,locs,[],collection,"brushed_shield")
    ring("Z50II_plate_seat",(0,3.74,0),27.56,28.13,.59,mount_plate,"mount_metal",n=128,bevel=.071)
    ring("Z50II_plate_chamfer",(0,3.87,0),32.04,32.51,.43,mount_plate,"dark_anodized",n=128,bevel=.075)
    _annotate(mount_plate, "Z50II-01-004", "围绕预留卡口原点的环形支撑板和四个紧固安装面。", "Annular support and four fastening lands around the reserved mount origin.")

    sensor_top = rounded_box("Z50II-01-005_sensor_rail_frame", (17, 1.6, 2.5), (11.5, 15, 16), 0.5, collection, dark)
    for suffix, size, location in (
        ("top_left", (4, 1.6, 2.5), (-18, 15, 16)),
        ("bottom", (38, 1.6, 2.5), (-1, 15, -16)),
        ("left", (2.5, 1.6, 29.5), (-20, 15, 0)),
        ("right", (2.5, 1.6, 29.5), (18, 15, 0)),
    ):
        _rail(f"Z50II-01-005_sensor_rail_{suffix}", size, location, 0.5, collection, dark, sensor_top)
    for x, z in ((-19, 16), (17, 16), (-19, -16), (17, -16)):
        _parent(cylinder(f"Z50II_sensor_rail_boss_{x}_{z}", 1.8, 2.0, (x, 15, z), (90, 0, 0), collection, dark, vertices=24), sensor_top)
    _annotate(sensor_top, "Z50II-01-005", "为后续传感器模块保留空间的四边导轨和角部安装柱。", "Four-sided rail with corner bosses reserving the later sensor-module volume.")

    # The reinforcement follows the real bottom-shell bay opening rather than
    # spanning it with a solid plate. The selectable root is the central plate;
    # four child rails frame the opening outside its X/Y sweep footprint.
    bottom_plate = rounded_box("Z50II-01-006_bottom_reinforcement_plate", (56, 18, 1.8), (-10, 15, -33.2), 0.6, collection, magnesium)
    for suffix, size, location in (
        ("bay_left", (.49, 22.5, 1.8), (66.84, 16.1, -33.2)),
        ("bay_right", (6.0, 27.2, 1.8), (20.2, 17.0, -33.2)),
        ("bay_front", (46.07, .85, 1.8), (43.60, 3.11, -33.2)),
        ("bay_rear", (30.83, 1.6, 1.8), (35.34, 32.2, -33.2)),
    ):
        _rail(f"Z50II_bottom_plate_{suffix}", size, location, 0.45, collection, magnesium, bottom_plate)
    for x in (-31, -8):
        _rail(f"Z50II_bottom_plate_longitudinal_rib_{x}", (2.0, 16, 2.4), (x, 15, -31.8), 0.45, collection, magnesium, bottom_plate)
    for x in (-18, -2, 12):
        _rail(f"Z50II_bottom_plate_cross_rib_{x}", (18, 2.0, 2.4), (x, 15, -31.8), 0.45, collection, magnesium, bottom_plate)
    _annotate(bottom_plate, "Z50II-01-006", "带冲压式纵横加强筋和三脚架安装区的1.8毫米底部加强板。", "1.8 mm base reinforcement with formed longitudinal/cross ribs and tripod land.")

    tripod_socket = _tripod_insert(collection)
    button("Z50II_tripod_dark_stop",(-4,15,-32.56),2.67,.44,tripod_socket,
           "stray_light_trap",face="bottom",n=44)
    _parent(torus("Z50II_tripod_socket_land", 7.2, 1.2, (-4, 15, -31.6), (0, 0, 0), collection, magnesium), tripod_socket)
    for angle in (0, 90, 180, 270):
        x = -4 + 10 * cos(radians(angle))
        y = 15 + 6 * sin(radians(angle))
        if angle == 270:
            y += .97
        web = rounded_box(f"Z50II_tripod_socket_web_{angle}", (6.08 if angle == 270 else 8, 2.0, 2.0), (x, y, -31.8), 0.45, collection, magnesium)
        web.rotation_euler[2] = radians(angle)
        _parent(web, tripod_socket)
    _annotate(tripod_socket, "Z50II-01-007", "由金属接口、环形安装面与四向加强肋组成的参考三脚架座。", "Reference tripod socket with metal insert, annular land, and four reinforcing webs.")

    left_reinforcement = rounded_box("Z50II-01-008_strap_lug_reinforcement_pair", (2.5, 7, 8.6), (-52.5, 18, 21.7), 0.65, collection, dark)
    _parent(rounded_box("Z50II-01-008_strap_lug_reinforcement_right", (2.5, 7, 10), (61.5, 18, 21), 0.65, collection, dark), left_reinforcement)
    _rail("Z50II_strap_reinforcement_left_web", (13, 2, 2), (-47, 18, 25), 0.45, collection, dark, left_reinforcement, -30)
    _rail("Z50II_strap_reinforcement_right_web", (13, 2, 2), (56, 18, 25), 0.45, collection, dark, left_reinforcement, 30)
    _annotate(left_reinforcement, "Z50II-01-008", "左右肩带眼载荷位置的成对安装柱与斜撑参考件。", "Paired reference mounting posts and diagonal webs at the strap-eyelet load paths.")

    _mirror_export_hierarchy_x(collection)

    return [chassis, front_frame, grip_frame, mount_plate, sensor_top, bottom_plate, tripod_socket, left_reinforcement]


build = build_chassis_front
