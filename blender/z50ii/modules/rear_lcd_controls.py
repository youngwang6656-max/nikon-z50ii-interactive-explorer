"""Procedural module 07: hollow rear shell, closed vari-angle LCD, controls."""

from __future__ import annotations

from math import cos, sin, tau

import bpy
from mathutils import Matrix

from z50ii.constants import mm
from z50ii.materials import get_material
from z50ii.metadata import attach_part_metadata
from z50ii.precision import bridge_faces, button, indexed_head, mesh_part, slab, ring, turn
from z50ii.rear_detail import controls, display_stack, housing


MODULE_ID = "07_rear_lcd_controls"

PART_META = {
    "Z50II-07-001": ("Z50II-02-001", "后壳", "Rear shell", 11, (0, 1, 0), 45, ("Z50II-07-005", "Z50II-07-006", "Z50II-07-008", "Z50II-07-009", "Z50II-07-010", "Z50II-07-011", "Z50II-07-012", "Z50II-08-013", "Z50II-08-014", "Z50II-08-017")),
    "Z50II-07-002": ("Z50II-07-001", "液晶屏框架", "LCD frame", 8, (0, 1, 0), 28, ("Z50II-07-003",)),
    "Z50II-07-003": ("Z50II-07-002", "液晶显示面板", "LCD panel", 7, (0, 1, 0), 24, ("Z50II-07-004",)),
    "Z50II-07-004": ("Z50II-07-002", "液晶屏盖玻璃", "LCD cover glass", 6, (0, 1, 0), 20, ()),
    "Z50II-07-005": ("Z50II-07-001", "液晶屏内侧铰臂", "Inner LCD hinge arm", 10, (-1, 0, 0), 24, ("Z50II-07-007",)),
    "Z50II-07-006": ("Z50II-07-002", "液晶屏外侧铰臂", "Outer LCD hinge arm", 10, (0, 1, 0), 28, ("Z50II-07-007",)),
    "Z50II-07-007": ("Z50II-07-001", "液晶屏铰链转轴", "LCD hinge pivot", 9, (0, 0, 1), 60, ("Z50II-07-002", "Z50II-08-012", "Z50II-08-014", "Z50II-08-017")),
    "Z50II-07-008": ("Z50II-07-001", "菜单按钮", "MENU button", 3, (0, 1, 0), 16, ()),
    "Z50II-07-009": ("Z50II-07-001", "播放按钮", "Playback button", 3, (0, 1, 0), 16, ()),
    "Z50II-07-010": ("Z50II-07-001", "删除按钮", "Delete button", 3, (0, 1, 0), 16, ()),
    "Z50II-07-011": ("Z50II-07-001", "方向键", "Direction pad", 3, (0, 1, 0), 18, ()),
    "Z50II-07-012": ("Z50II-07-011", "OK确认按钮", "OK button", 3, (0, 1, 0), 16, ()),
}


def _clear(collection: bpy.types.Collection) -> None:
    objects = tuple(collection.all_objects)
    meshes = {obj.data for obj in objects if obj.type == "MESH" and obj.data is not None}
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def _parent(child: bpy.types.Object, parent: bpy.types.Object) -> bpy.types.Object:
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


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


def _hollow_knuckles(
    name,
    pivot_center_mm,
    intervals_mm,
    outer_radius_mm,
    bore_radius_mm,
    collection,
    material,
    *,
    segments=64,
):
    """Build one or more closed annular hinge sleeves on a shared Z axis."""
    x, y, z = pivot_center_mm
    vertices, faces = [], []
    section_faces = bridge_faces(segments, 4, wrap=True)
    for low, high in intervals_mm:
        start = len(vertices)
        for r, dz in ((outer_radius_mm, low), (outer_radius_mm, high),
                      (bore_radius_mm, high), (bore_radius_mm, low)):
            vertices.extend((x + r * cos(i * tau / segments), y + r * sin(i * tau / segments),
                             z + dz) for i in range(segments))
        faces.extend(tuple(start + i for i in face) for face in section_faces)
    obj = mesh_part(name, vertices, faces, None, material, origin=pivot_center_mm,
                    collection=collection, bevel=0.14)
    for polygon in obj.data.polygons:
        polygon.use_smooth = abs(polygon.normal.z) < 0.5
    return obj


def _hinge_web(parent, name, size, location, bevel, collection, material, *, attachment):
    width, depth, height = size
    web = slab(name, location, width, height, depth, bevel, parent, material, face="rear",
               collection=collection, bevel=min(bevel * 0.55, depth * 0.26))
    web["hingeOwnerPartId"] = parent["partId"] if parent.get("partId") else name.split("_")[0]
    web["knuckleAttachment"] = attachment
    return web


def build_rear_lcd_controls() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    hinge_mat = get_material("dial_black")
    rear_shell = housing(collection)
    _annotate(rear_shell, "Z50II-07-001", "带翻转屏收纳凹槽、按键环座和橡胶拇指托的后壳。", "Rear casting with recessed monitor cradle, switch seats and a contoured rubber thumb rest.")

    lcd_frame, lcd_panel, cover_glass = display_stack(collection)
    _annotate(lcd_frame, "Z50II-07-002", "以关闭状态嵌入后壳的3.2英寸级屏幕承载框。", "3.2-inch-class screen carrier seated in the rear shell in its closed position.")
    _annotate(lcd_panel, "Z50II-07-003", "与框架和盖玻璃保持独立层间距的触控液晶显示层。", "Touch LCD display layer with explicit spacing from both carrier and cover glass.")
    _annotate(cover_glass, "Z50II-07-004", "关闭屏幕最外侧的独立薄型盖玻璃。", "Independent thin cover glass at the outermost face of the closed display.")

    # Outboard axis clears the shoulder during the last quarter of the
    # 180 degree swing. The horizontal pivot stays on the moving knuckle.
    pivot_center = (53.55, 39.75, -2.0)
    transverse = (45.67, 37.10, -2.0)
    screen_pivot = bpy.data.objects.new("Z50II_LCD_SCREEN_PIVOT", None)
    screen_pivot.empty_display_type = "PLAIN_AXES"
    screen_pivot.empty_display_size = mm(8.0)
    screen_pivot.matrix_world = Matrix.Translation(tuple(mm(value) for value in pivot_center))
    screen_pivot["motionGroupId"] = "rear-lcd-screen"
    screen_pivot["pivotAxis"] = [0.0, 0.0, 1.0]
    screen_pivot["closedAngleDeg"] = 0.0
    screen_pivot["openAngleDeg"] = -180.0
    screen_pivot["purpose"] = "Browser animation pivot for the complete rear LCD screen group"
    collection.objects.link(screen_pivot)
    tilt = bpy.data.objects.new("Z50II_LCD_TILT_PIVOT", None)
    tilt.empty_display_type = "PLAIN_AXES"
    tilt.empty_display_size = mm(4.0)
    tilt.matrix_world = Matrix.Translation(tuple(mm(x) for x in transverse))
    tilt["pivotOriginMm"] = list(transverse)
    tilt["pivotAxis"] = [1.0, 0.0, 0.0]
    tilt["rangeDeg"] = [-90.0, 180.0]
    tilt["purpose"] = "Rotate the three screen layers only after fully opening the side hinge"
    collection.objects.link(tilt)
    _parent(tilt, screen_pivot)

    inner_arm = _hollow_knuckles(
        "Z50II-07-005_inner_hinge_arm",
        pivot_center,
        ((-15.0, -6.0), (6.0, 15.0)),
        3.0,
        1.65,
        collection,
        hinge_mat,
    )
    inner_arm["pivotOriginMm"] = list(pivot_center)
    inner_arm["pivotAxis"] = [0.0, 0.0, 1.0]
    inner_arm["kinematicRole"] = "stationary"
    inner_arm["boreRadiusMm"] = 1.65
    inner_arm["outerRadiusMm"] = 3.0
    inner_arm["knuckleZIntervalsMm"] = [-17.0, -8.0, 4.0, 13.0]
    _annotate(inner_arm, "Z50II-07-005", "由机身侧轴套、竖向连杆和下端安装面构成的内侧铰臂。", "Inner hinge arm with body-side hub, vertical link, and lower mounting land.")
    for suffix, z in (("lower", -12.5), ("upper", 8.5)):
        _hinge_web(inner_arm, f"Z50II_inner_hinge_arm_{suffix}_strap",
                   (7.82, 0.84, 3.45), (46.9, 34.76, z), 0.38, collection,
                   hinge_mat, attachment=False)
        _hinge_web(inner_arm, f"Z50II_inner_hinge_arm_{suffix}_bridge",
                   (1.51, 5.93, 4.1), (50.48, 37.33, z), 0.42, collection,
                   hinge_mat, attachment=True)
        ring("Z50II_lcd_"+suffix+"_spacer", (53.55,39.75, -7.80 if z < 0 else 3.8),
             1.70, 2.50, .22, inner_arm, "dark_anodized", face="top", n=42, bevel=.035)
    _hinge_web(inner_arm, "Z50II_inner_hinge_arm_spine",
               (2.2, 0.84, 24.0), (43.1, 34.78, -2), 0.36, collection,
               hinge_mat, attachment=False)
    for z in (-5.2, 1.2):
        indexed_head(f"Z50II_hinge_spine_insert_{z}", (43.1, 35.21, z),
                     0.62, inner_arm, face="rear", angle=z * 11, material="dark_anodized")
    _hinge_web(inner_arm, "Z50II_inner_hinge_arm_body_land",
               (4.5, 0.90, 3.3), (42.6, 34.80, -15.0), 0.46, collection,
               hinge_mat, attachment=False)

    outer_arm = _hollow_knuckles(
        "Z50II-07-006_outer_hinge_arm",
        pivot_center,
        ((-5.6, 5.6),),
        2.8,
        1.65,
        collection,
        hinge_mat,
    )
    outer_arm["pivotOriginMm"] = list(pivot_center)
    outer_arm["pivotAxis"] = [0.0, 0.0, 1.0]
    outer_arm["boreRadiusMm"] = 1.65
    outer_arm["outerRadiusMm"] = 2.8
    outer_arm["knuckleZIntervalsMm"] = [-7.6, 3.6]
    _annotate(outer_arm, "Z50II-07-006", "外侧铰臂绕竖轴侧开。横向阻尼转轴承托屏幕，并带动三层屏体俯仰。", "Moving hinge arm with a transverse friction drum for pitching the three screen layers.")
    _hinge_web(outer_arm, "Z50II_outer_hinge_arm_bridge", (5.13, 2.70, 5.1),
               (49.23, 38.77, -2), 0.71, collection, hinge_mat, attachment=True)
    _hinge_web(outer_arm, "Z50II_outer_hinge_arm_screen_land", (2.82, 3.1, 6.24),
               (47.54, 37.19, -2), 0.84, collection, hinge_mat, attachment=False)
    button("Z50II_lcd_swivel_drum", (46.70, 37.10, -2), 2.04, 1.96, outer_arm,
           "button_black", face="right", n=48, bevel=0.19)
    # A two-part face coupling leaves an axial escape route for the carrier.
    # Even the thrust washers stay with the outer arm during disassembly.
    ring("Z50II_lcd_thrust_washer", (45.77,37.10,-2), .95,1.83,.18,outer_arm,
         "dark_anodized",face="right",n=48,bevel=.028)
    for i in range(3):
        ring(f"Z50II_lcd_drum_land_{i}", (46.08+.49*i,37.10,-2),1.92,2.11,.18,outer_arm,
             "dial_black",face="right",n=48,bevel=.041)
    turn("Z50II_lcd_rotor", ((.95,-1.43),(1.51,-1.43),(1.76,-.70),(1.76,.97),
          (1.58,1.19),(.95,1.19)), (44.44,37.10,-2), lcd_frame,"dial_black",
          face="right", n=52, bevel=.08)
    button("Z50II_lcd_tilt_axle",(44.345,37.10,-2),.96,2.56,lcd_frame,
           "dark_anodized",face="right",n=48,bevel=.045)
    hinge_pivot = button("Z50II-07-007_hinge_pivot", pivot_center, 1.45, 34.0, None,
                         "dark_anodized", face="top", collection=collection, n=40, bevel=0.16)
    hinge_pivot["pivotOriginMm"] = list(pivot_center)
    hinge_pivot["pivotAxis"] = [0.0, 0.0, 1.0]
    hinge_pivot["closedAngleDeg"] = 0.0
    hinge_pivot["openAngleDeg"] = -180.0
    hinge_pivot["motionGroupId"] = "rear-lcd-screen"
    hinge_pivot["kinematicRole"] = "axis"
    hinge_pivot["pinRadiusMm"] = 1.45
    hinge_pivot["pinZIntervalMm"] = [-19.0, 15.0]
    hinge_pivot["solidPin"] = True
    _annotate(hinge_pivot, "Z50II-07-007", "贯穿内外铰臂的竖轴。先绕竖轴侧开，再绕屏幕侧边的横轴翻转。", "Vertical pin through both hinge arms. Open the lateral hinge before turning the screen around its transverse shaft.")

    for moving in (lcd_frame, lcd_panel, cover_glass, outer_arm):
        moving["pivotObject"] = screen_pivot.name
        moving["pivotOriginMm"] = list(pivot_center)
        moving["pivotAxis"] = [0.0, 0.0, 1.0]
        moving["motionGroupId"] = "rear-lcd-screen"
        moving["kinematicRole"] = "moving"
        moving["closedAngleDeg"] = 0.0
        moving["openAngleDeg"] = -180.0
        _parent(moving, screen_pivot if moving == outer_arm else tilt)

    menu, playback, delete, dpad, ok_button = controls(rear_shell, collection)
    _annotate(menu, "Z50II-07-008", "嵌入独立圆形沉座的MENU按钮。", "MENU button seated in a dedicated circular counterbore.")
    _annotate(playback, "Z50II-07-009", "嵌入独立圆形沉座的播放按钮。", "Playback button seated in a dedicated circular counterbore.")
    _annotate(delete, "Z50II-07-010", "嵌入独立圆形沉座的删除按钮。", "Delete button seated in a dedicated circular counterbore.")
    _annotate(dpad, "Z50II-07-011", "带有中央通孔和四处凸起方向标记的环形多重选择器。", "Concave multi-selector with four raised direction marks and a through opening for the OK button.")
    _annotate(ok_button, "Z50II-07-012", "位于方向键真实中心开孔中的独立OK确认按钮。", "Independent OK button seated in the direction pad's true central opening.")

    return [rear_shell, lcd_frame, lcd_panel, cover_glass, inner_arm, outer_arm, hinge_pivot, menu, playback, delete, dpad, ok_button]


build = build_rear_lcd_controls
