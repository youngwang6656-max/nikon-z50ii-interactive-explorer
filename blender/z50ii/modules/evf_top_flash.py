"""Procedural module 06: layered EVF, ISO shoe, flash, and top PCB."""

from __future__ import annotations

from math import cos, pi, sin

import bpy

from z50ii.geometry import cylinder, rounded_box
from z50ii.materials import get_material
from z50ii.metadata import attach_part_metadata
from z50ii.electronics_detail import dial_board
from z50ii.viewfinder import accessory_shoe, flash_unit, rear_eyepiece


MODULE_ID = "06_evf_top_flash"

PART_META = {
    "Z50II-06-001": ("Z50II-02-003", "电子取景器内壳", "EVF housing", 17, (0, 1, 0), 32, ("Z50II-02-003", "Z50II-06-003", "Z50II-06-004")),
    "Z50II-06-002": ("Z50II-06-001", "电子取景器显示屏", "EVF display", 18, (0, -1, 0), 25, ("Z50II-06-001",)),
    "Z50II-06-003": ("Z50II-06-001", "电子取景器目镜", "EVF eyepiece lens", 5, (0, 1, 0), 18, ()),
    "Z50II-06-004": ("Z50II-06-001", "屈光度调节轮", "Diopter wheel", 5, (-1, 0, 0), 16, ("Z50II-02-014",)),
    "Z50II-06-005": ("Z50II-02-003", "热靴导轨", "Hot-shoe rails", 4, (0, 0, 1), 18, ()),
    "Z50II-06-006": ("Z50II-06-005", "热靴触点板", "Hot-shoe contact plate", 5, (0, 0, 1), 16, ("Z50II-06-005",)),
    "Z50II-06-007": ("Z50II-06-009", "内置闪光灯灯头外壳", "Flash outer head", 4, (0, 0, 1), 32, ()),
    "Z50II-06-008": ("Z50II-06-007", "闪光灯反光杯", "Flash reflector", 5, (0, 0, 1), 18, ("Z50II-06-007",)),
    "Z50II-06-009": ("Z50II-02-003", "闪光灯铰链", "Flash hinge", 6, (0, 0, 1), 24, ("Z50II-06-007", "Z50II-06-008")),
    "Z50II-06-010": ("Z50II-02-003", "顶部控制电路板", "Top-control PCB", 22, (0, 0, 1), 26, ("Z50II-02-003", "Z50II-08-007")),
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


def _rail_frame(name, center, width, height, depth, collection, material):
    x, y, z = center
    rail = 1.25
    root = rounded_box(name, (width, depth, rail), (x, y, z + height / 2), 0.35, collection, material)
    _parent(rounded_box(f"{name}_bottom", (width, depth, rail), (x, y, z - height / 2), 0.35, collection, material), root)
    _parent(rounded_box(f"{name}_left", (rail, depth, height - rail), (x - width / 2, y, z), 0.35, collection, material), root)
    _parent(rounded_box(f"{name}_right", (rail, depth, height - rail), (x + width / 2, y, z), 0.35, collection, material), root)
    return root


def build_evf_top_flash() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    structural = get_material("Z50II EVF Structural Polymer", (0.022, 0.026, 0.030, 1), metallic=0.05, roughness=0.50)
    optical = get_material("Z50II EVF Optical Glass", (0.025, 0.080, 0.105, 1), metallic=0.16, roughness=0.07)
    oled = get_material("Z50II EVF OLED", (0.018, 0.060, 0.075, 1), metallic=0.25, roughness=0.13)
    steel = get_material("Z50II Hot Shoe Steel", (0.46, 0.49, 0.52, 1), metallic=0.96, roughness=0.21)
    shoe_black = get_material("Z50II Hot Shoe Insulator", (0.020, 0.023, 0.026, 1), metallic=0.02, roughness=0.45)
    gold = get_material("Z50II Top Electrical Contacts", (0.76, 0.44, 0.08, 1), metallic=0.92, roughness=0.20)
    reflector_mat = get_material("Z50II Flash Reflector", (0.72, 0.74, 0.76, 1), metallic=0.97, roughness=0.12)
    diffuser = get_material("Z50II Flash Diffuser", (0.74, 0.79, 0.82, 1), metallic=0.0, roughness=0.18)

    housing = _rail_frame("Z50II-06-001_evf_housing", (0.0, 26.0, 45.5), 19.0, 10.0, 8.5, collection, structural)
    for index, y in enumerate((22.0, 25.0, 28.0), start=1):
        _parent(_rail_frame(f"Z50II_evf_baffle_{index}", (0.0, y, 45.5), 15.8, 7.2, 0.45, collection, structural), housing)
    housing["opticalAxis"] = [0.0, 1.0, 0.0]
    housing["isHollow"] = True
    _annotate(housing, "Z50II-06-001", "位于外部取景器隆起内部的开放式光学通道，包含三道遮光挡圈。", "Open optical tunnel inside the exterior EVF hump, including three light-control baffles.")

    display = rounded_box("Z50II-06-002_evf_display", (13.2, 0.48, 7.2), (0.0, 21.25, 45.5), 0.25, collection, oled)
    _parent(rounded_box("Z50II_evf_display_carrier", (15.6, 0.60, 9.2), (0.0, 21.70, 45.5), 0.50, collection, structural), display)
    _parent(rounded_box("Z50II_evf_display_flex_socket", (6.0, 1.0, 1.8), (0.0, 22.5, 40.6), 0.25, collection, gold), display)
    display["layerIndex"] = 0
    _annotate(display, "Z50II-06-002", "与目镜分层的微型显示面板、载板和排线插座参考组件。", "Microdisplay reference assembly separated from the eyepiece, with carrier and flex socket.")

    eyepiece, diopter = rear_eyepiece(collection)
    _annotate(eyepiece, "Z50II-06-003", "带柔性眼罩、光学镜片和眼感应窗的目镜组件。", "Eyepiece with a rubber eyecup, coated optic and eye-sensor window.")
    _annotate(diopter, "Z50II-06-004", "取景器侧面的细齿屈光度调节轮。", "Finely ridged diopter control alongside the finder.")
    rails, contact_plate = accessory_shoe(collection)
    _annotate(rails, "Z50II-06-005", "带双导轨、向内压边和弹片的附件热靴。", "Accessory shoe with two folded rails and sprung retainers.")
    _annotate(contact_plate, "Z50II-06-006", "绝缘触点板包含中央同步触点和四个辅助触点。", "Insulated hot-shoe contact plate with central sync and four auxiliary contacts.")
    flash_head, reflector, hinge = flash_unit(collection)
    _annotate(flash_head, "Z50II-06-007", "带斜置前脸的内置闪光灯外罩，转动原点位于铰轴中心。", "Sloped cover of the built-in flash with a pivot at the hinge centre.")
    _annotate(reflector, "Z50II-06-008", "包含横置闪光管、反光杯和带棱纹扩散窗的灯组。", "Flash module with a horizontal tube, reflector and fluted diffuser.")
    _annotate(hinge, "Z50II-06-009", "灯罩两侧共用的金属横轴与衬套。", "Transverse metal pivot with a pair of end bushings.")

    top_pcb = dial_board("Z50II-06-010_top_control_pcb", collection)
    top_pcb["shellInterface"] = "seated beneath top/front shell overlap"
    _annotate(top_pcb, "Z50II-06-010", "位于顶壳下方的薄型控制板，带开关封装和排线座。", "Thin control board below the top shell with switch packages and a flex socket.")

    return [housing, display, eyepiece, diopter, rails, contact_plate, flash_head, reflector, hinge, top_pcb]


build = build_evf_top_flash
