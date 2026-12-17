"""Procedural module 03: Z mount, shutter curtains, and fixed DX sensor."""

from __future__ import annotations

from math import radians

import bpy

from z50ii.geometry import cylinder, panel, rounded_box
from z50ii.electronics_detail import sensor_board_detail
from z50ii.precision import slab, button, ring
from z50ii.optics import build_bayonet, build_contacts, light_baffle, sensor_perimeter
from z50ii.materials import get_material
from z50ii.metadata import attach_part_metadata


MODULE_ID = "03_mount_shutter_sensor"

PART_META = {
    "Z50II-03-001": (None, "Z卡口环", "Z mount ring", 29, (0, -1, 0), 38, ("Z50II-02-001",)),
    "Z50II-03-002": ("Z50II-03-001", "卡口密封圈", "Mount gasket", 30, (0, -1, 0), 34, ("Z50II-03-001",)),
    "Z50II-03-003": ("Z50II-03-001", "卡口触点座", "Mount contact block", 30, (0, -1, 0), 32, ("Z50II-03-001", "Z50II-03-004")),
    "Z50II-03-004": ("Z50II-03-003", "卡口触点针组", "Mount contact-pin bank", 29, (0, -1, 0), 30, ("Z50II-02-001",)),
    "Z50II-03-005": ("Z50II-03-001", "卡口间隔环", "Mount spacer", 31, (0, -1, 0), 30, ("Z50II-03-002", "Z50II-03-003")),
    "Z50II-03-006": ("Z50II-03-008", "快门前帘", "Shutter front curtain", 32, (0, -1, 0), 28, ("Z50II-03-005",)),
    "Z50II-03-007": ("Z50II-03-008", "快门后帘", "Shutter rear curtain", 33, (0, -1, 0), 27, ("Z50II-03-006",)),
    "Z50II-03-008": ("Z50II-01-005", "快门框架", "Shutter frame", 34, (0, -1, 0), 26, ("Z50II-03-007",)),
    "Z50II-03-009": ("Z50II-01-005", "固定式DX传感器封装", "Fixed DX sensor package", 37, (0, -1, 0), 25, ("Z50II-03-010",)),
    "Z50II-03-010": ("Z50II-03-009", "传感器盖玻璃", "Sensor cover glass", 36, (0, -1, 0), 24, ("Z50II-03-012",)),
    "Z50II-03-011": ("Z50II-03-009", "传感器电路板", "Sensor PCB", 38, (0, -1, 0), 28, ("Z50II-03-009", "Z50II-08-009")),
    "Z50II-03-012": ("Z50II-03-009", "传感器防尘框", "Sensor dust shield", 35, (0, -1, 0), 24, ("Z50II-03-008",)),
}


def _clear(collection: bpy.types.Collection) -> None:
    objects = tuple(collection.all_objects)
    mesh_data = {obj.data for obj in objects if obj.type == "MESH" and obj.data is not None}
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in mesh_data:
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


def _rectangular_frame(name, width, height, depth, location_y, collection, material):
    root = rounded_box(name, (width, depth, 1.8), (0, location_y, height / 2), 0.35, collection, material)
    _parent(rounded_box(f"{name}_bottom", (width, depth, 1.8), (0, location_y, -height / 2), 0.35, collection, material), root)
    _parent(rounded_box(f"{name}_left", (1.8, depth, height - 1.8), (-width / 2, location_y, 0), 0.35, collection, material), root)
    _parent(rounded_box(f"{name}_right", (1.8, depth, height - 1.8), (width / 2, location_y, 0), 0.35, collection, material), root)
    return root


def _curtain(name, location_y, slant_deg, collection, material):
    # In the assembled inspection pose the vertical-travel curtains are parked
    # together in the upper cassette, leaving the DX aperture and its lower edge
    # unobstructed. Their separated Y planes remain visible in exploded mode.
    root = None
    for i in range(7):
        y = location_y + (i - 3) * .051
        label = name if not i else f"{name}_lamella_{i+1:02d}"
        leaf = slab(label, (0,y,15.0+.28*i), 26.50,2.70,.036,.27,root,material,
                    angle=-slant_deg, collection=collection, segments=4, bevel=.006)
        leaf["bladeIndex"] = i
        if not i:
            root = leaf
            root["leafPitchMm"] = .051
            root["leafThicknessMm"] = .036
    for side in (-1,1):
        x=side*11.52
        y=location_y-.22
        z=15.86-side*slant_deg*.195
        link=slab(f"{name}_link_{side}",(x,y,z),1.29,4.0,.082,.60,root,
                  "dark_anodized", angle=18*side, bevel=.023)
        link["curtainLink"]=True
        for i in (-1,1):
            seat=(x-i*side*.393,y-.048,z+i*1.217)
            ring(f"{name}_pin_ring_{side}_{i}",seat,.163,.356,.033,root,"brushed_shield",n=20)
            button(f"{name}_pin_{side}_{i}",seat,.157,.093,root,"dark_anodized",n=16)
    for follower in root.children:
        if "bladeIndex" not in follower:
            follower["followerIndex"] = 6
    return root


def build_mount_shutter_sensor() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    steel = get_material("Z50II Mount Stainless", (0.42, 0.45, 0.48, 1), metallic=0.95, roughness=0.22)
    gasket_mat = get_material("Z50II Mount Gasket", (0.012, 0.014, 0.015, 1), metallic=0.0, roughness=0.86)
    gold = get_material("Z50II Electrical Contacts", (0.76, 0.43, 0.08, 1), metallic=0.92, roughness=0.20)
    dark = get_material("Z50II Shutter Frame", (0.025, 0.028, 0.030, 1), metallic=0.70, roughness=0.34)
    curtain_mat = get_material("shutter_blade")
    sensor_mat = get_material("Z50II DX Sensor", (0.045, 0.095, 0.105, 1), metallic=0.34, roughness=0.12)
    glass = get_material("Z50II Sensor Cover Glass", (0.055, 0.095, 0.105, 1), metallic=0.12, roughness=0.08)
    pcb = get_material("Z50II Sensor PCB", (0.035, 0.18, 0.10, 1), metallic=0.10, roughness=0.45)

    mount_ring, gasket = build_bayonet(collection)
    _annotate(mount_ring, "Z50II-03-001", "以55毫米内径和16毫米法兰距为基准的Z卡口，包含分段卡爪、定位销和四个紧固座。", "Z bayonet with a 55 mm throat, 16 mm flange distance, locking pin, lugs and four fastener seats.")
    _annotate(gasket, "Z50II-03-002", "位于金属卡口后方的独立弹性防尘密封圈。", "Separate elastomer dust seal immediately behind the metal mount.")
    contact_block, pin_bank = build_contacts(collection)
    _annotate(contact_block, "Z50II-03-003", "在上方呈弧形排列的绝缘接触座，承托镜头通信触针。", "Curved insulating carrier for the upper bank of lens communication contacts.")
    _annotate(pin_bank, "Z50II-03-004", "11 枚圆头触针沿上缘弧线排布。针距与行程按外观估算。", "Eleven rounded contacts following the upper arc. Pitch and travel are approximations.")
    spacer = light_baffle(collection)
    _annotate(spacer, "Z50II-03-005", "从圆形卡口过渡到矩形 DX 画幅的消光腔，内含逐级遮光筋。", "Stepped light trap transitioning from the circular mount to the rectangular DX gate.")

    front_curtain = _curtain("Z50II-03-006_shutter_front_curtain", 8.6, 0.8, collection, curtain_mat)
    _annotate(front_curtain, "Z50II-03-006", "由七片薄金属叶片表达的前帘，位于卡口与传感器之间。", "Front curtain represented by seven thin metal lamellae between mount and sensor.")
    rear_curtain = _curtain("Z50II-03-007_shutter_rear_curtain", 9.4, -0.8, collection, curtain_mat)
    _annotate(rear_curtain, "Z50II-03-007", "与前帘分层对齐的第二组薄金属叶片。", "Second aligned set of thin metal lamellae, physically separated behind the front curtain.")

    shutter_frame = _rectangular_frame("Z50II-03-008_shutter_frame", 35.0, 25.0, 1.1, 10.5, collection, dark)
    _parent(cylinder("Z50II_shutter_motor_housing", 3.2, 4.2, (19.0, 10.5, -6.0), (90, 0, 0), collection, dark, vertices=32), shutter_frame)
    _parent(rounded_box("Z50II_shutter_guide_left", (1.0, 1.8, 20.0), (-14.2, 10.5, 0), 0.25, collection, steel), shutter_frame)
    _parent(rounded_box("Z50II_shutter_guide_right", (1.0, 1.8, 20.0), (14.2, 10.5, 0), 0.25, collection, steel), shutter_frame)
    _annotate(shutter_frame, "Z50II-03-008", "包含导轨和驱动罩的开放式纵走焦平面快门框架。", "Open vertical-travel focal-plane shutter frame with guides and drive housing.")

    dust_shield = _rectangular_frame("Z50II-03-012_dust_shield", 27.2, 19.4, 0.65, 11.8, collection, gasket_mat)
    _annotate(dust_shield, "Z50II-03-012", "在快门与盖玻璃之间形成独立周边防尘边界的开放框。", "Open perimeter dust shield forming a separate boundary between shutter and cover glass.")

    cover_glass = rounded_box("Z50II-03-010_sensor_cover_glass", (24.5, 0.45, 16.7), (0, 12.7, 0), 0.22, collection, glass)
    _annotate(cover_glass, "Z50II-03-010", "与感光面分离的薄型光学盖玻璃参考件。", "Thin optical cover-glass reference element separated from the photosensitive plane.")

    sensor = rounded_box("Z50II-03-009_sensor_package", (23.5, 0.60, 15.7), (0, 13.6, 0), 0.16, collection, sensor_mat)
    sensor["activeAreaMm"] = [23.5, 15.7]
    sensor["sensorMount"] = "fixed"
    sensor["hasIBIS"] = False
    _parent(rounded_box("Z50II_sensor_package_edge_connector", (12.0, 0.8, 1.4), (0, 14.0, -9.0), 0.25, collection, gold), sensor)
    _annotate(sensor, "Z50II-03-009", "23.5×15.7毫米DX有效面尺寸锚点；本参考模型为固定式传感器，不含机身防抖机构。", "23.5 x 15.7 mm DX active-area anchor; this reference model uses a fixed sensor and contains no in-body stabilization mechanism.")

    sensor_pcb = panel(
        "Z50II-03-011_sensor_pcb",
        ((-15.5, -10.5), (13.5, -10.5), (15.5, -8.5), (15.5, 8.5), (13.5, 10.5), (-15.5, 10.5)),
        1.0,
        (0, 15.2, 0),
        (0, 0, 0),
        collection,
        pcb,
    )
    for index, x in enumerate((-11.0, -5.5, 0.0, 5.5, 11.0), start=1):
        _parent(rounded_box(f"Z50II_sensor_pcb_pad_{index}", (3.4, 0.15, 1.2), (x, 15.78, -8.7), 0.15, collection, gold), sensor_pcb)
    _parent(rounded_box("Z50II_sensor_pcb_controller", (8.0, 1.1, 4.2), (0, 16.25, 5.2), 0.45, collection, dark), sensor_pcb)
    _annotate(sensor_pcb, "Z50II-03-011", "具有边缘焊盘、控制封装和定位切角的传感器载板。", "Sensor carrier PCB with edge pads, controller package, and keyed profile.")

    sensor_perimeter(dust_shield, sensor, sensor_pcb, shutter_frame)
    sensor_board_detail(sensor_pcb)
    return [
        mount_ring,
        gasket,
        contact_block,
        pin_bank,
        spacer,
        front_curtain,
        rear_curtain,
        shutter_frame,
        sensor,
        cover_glass,
        sensor_pcb,
        dust_shield,
    ]


build = build_mount_shutter_sensor
