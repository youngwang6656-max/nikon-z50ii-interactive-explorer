"""Procedural module 04: layered electronics, shielding, and thermal path."""

from __future__ import annotations

import bpy

from z50ii import electronics_detail as circuitry
from z50ii.geometry import rounded_box
from z50ii.materials import get_material
from z50ii.metadata import attach_part_metadata


MODULE_ID = "04_mainboard_thermal"

PART_META = {
    "Z50II-04-001": (None, "主电路板", "Main PCB", 24, (0, 1, 0), 38, ("Z50II-04-002", "Z50II-04-003", "Z50II-04-004", "Z50II-04-005", "Z50II-04-006", "Z50II-04-007", "Z50II-04-008", "Z50II-04-009", "Z50II-04-010", "Z50II-04-012", "Z50II-05-005", "Z50II-08-006", "Z50II-08-007", "Z50II-08-008", "Z50II-08-009", "Z50II-08-010")),
    "Z50II-04-002": ("Z50II-04-001", "影像处理器封装", "Processor package", 23, (0, 0, 1), 24, ("Z50II-02-003", "Z50II-04-006", "Z50II-04-008", "Z50II-06-001", "Z50II-06-002")),
    "Z50II-04-003": ("Z50II-04-001", "存储器封装A", "Memory package A", 23, (0, 0, -1), 22, ("Z50II-04-006", "Z50II-04-009")),
    "Z50II-04-004": ("Z50II-04-001", "存储器封装B", "Memory package B", 23, (0, -1, 0), 10, ("Z50II-04-006", "Z50II-04-009")),
    "Z50II-04-005": ("Z50II-04-001", "电源管理元件组", "Power-management cluster", 23, (1, 0, 0), 24, ("Z50II-04-006", "Z50II-04-010")),
    "Z50II-04-006": ("Z50II-04-001", "前部EMI屏蔽罩", "Front EMI shield", 20, (0, 0, 1), 32, ("Z50II-02-001", "Z50II-08-009")),
    "Z50II-04-007": ("Z50II-04-001", "后部EMI屏蔽罩", "Rear EMI shield", 20, (0, 0.7071067811865476, -0.7071067811865476), 34, ("Z50II-07-001", "Z50II-08-007", "Z50II-08-008", "Z50II-08-009", "Z50II-08-010")),
    "Z50II-04-008": ("Z50II-04-002", "导热垫", "Thermal pad", 22, (0, 0, 1), 20, ("Z50II-04-009",)),
    "Z50II-04-009": ("Z50II-04-001", "导热扩散片", "Heat spreader", 21, (0, 0, 1), 26, ("Z50II-04-006",)),
    "Z50II-04-010": ("Z50II-04-001", "次级控制电路板", "Secondary control PCB", 22, (0, 0.7071067811865476, 0.7071067811865476), 28, ("Z50II-04-007", "Z50II-04-011", "Z50II-08-010")),
    "Z50II-04-011": ("Z50II-04-010", "射频屏蔽罩", "RF shield can", 21, (0, 1, 0), 22, ("Z50II-04-007",)),
    "Z50II-04-012": ("Z50II-04-001", "排线连接器组", "Flex-connector bank", 21, (0, 1, 0), 20, ("Z50II-04-007", "Z50II-08-007", "Z50II-08-008", "Z50II-08-009", "Z50II-08-010")),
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


def _board_outline(width, height):
    half_w, half_h = width / 2, height / 2
    return (
        (-half_w + 4.0, -half_h), (half_w - 4.0, -half_h),
        (half_w, -half_h + 5.0), (half_w, -15.0), (15.0, -15.0),
        (15.0, -5.0), (half_w, -5.0), (half_w, half_h - 7.0),
        (half_w - 6.0, half_h), (-half_w + 5.0, half_h),
        (-half_w, half_h - 5.0), (-half_w, -half_h + 4.0),
    )


def _package(name, size, location, collection, array_index=None):
    root = rounded_box(name, size, location, 0.21, collection, get_material("pcb_black"))
    circuitry.package_detail(root, location, size, array_index)
    return root


def build_mainboard_thermal() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    package_mat = get_material("pcb_black")
    spreader_mat = get_material("copper_metal")
    pad_mat = get_material("thermal_pad_blue")
    connector_mat = get_material("silk_white")

    main_pcb = circuitry.main_board("Z50II-04-001_main_pcb", _board_outline(48.5, 51.5), collection)
    _annotate(main_pcb, "Z50II-04-001", "主板两面可见走线、镀金焊盘和贴片元件。四个安装孔贯穿板层，布线及元件位置为示意。", "Both faces show routed traces, gold lands and surface-mounted parts. Four plated bores pass through the laminate. Circuit layout and component positions are illustrative.")

    processor = _package("Z50II-04-002_processor_package", (11.0, 1.60, 11.0), (-3.0, 21.15, 18.0), collection, 0)
    _parent(rounded_box("Z50II_processor_heat_cap", (8.0, 0.33, 8.0), (-3.0, 20.165, 18.0), 0.16, collection, spreader_mat), processor)
    _annotate(processor, "Z50II-04-002", "EXPEED 7 影像处理器，位于导热垫下方。封装外形、顶盖标记及底部焊点阵列为示意。", "EXPEED 7 image processor below the thermal pad. The package shape, cap marking and underside contact array are illustrative.")

    memory_a = _package("Z50II-04-003_memory_package_a", (9.5, 1.25, 7.0), (-15.0, 21.325, 10.0), collection, 1)
    _annotate(memory_a, "Z50II-04-003", "处理器一侧的存储器封装 A，移开后可见对应的焊盘阵列。", "Memory package A beside the processor. Removing it reveals the matching array of lands.")
    memory_b = _package("Z50II-04-004_memory_package_b", (9.5, 1.25, 7.0), (9.5, 21.325, 18.0), collection, 2)
    _annotate(memory_b, "Z50II-04-004", "位于处理器另一侧的存储器封装 B，圆点标示封装方向。", "Memory package B on the opposite side of the processor, with an orientation dot.")

    power_cluster = _package("Z50II-04-005_power_management_cluster", (7.0, 1.35, 6.0), (14.0, 21.275, 0.0), collection)
    circuitry.power_components(power_cluster)
    _annotate(power_cluster, "Z50II-04-005", "电源管理芯片及周围的电感、陶瓷电容，作为一组拆出。", "Power controller, inductors and ceramic capacitors, shown as one removable group.")

    front_outline = (
        (-12, -16), (-7, -16), (-7, -5), (7, -5), (7, -16), (12, -16),
        (16, -11), (16, 9), (10, 16), (-13.5, 16), (-13.5, 12), (-16, 8), (-16, -12),
    )
    front_shield = circuitry.pressed_shield("Z50II-04-006_front_emi_shield", front_outline, 18.2, collection)
    _annotate(front_shield, "Z50II-04-006", "前部屏蔽罩覆盖电路板和扩散片的一部分，可见冲压加强筋、折边和两排通风孔。", "Front EMI shield with drawn ribs, folded edges and two rows of vents over the circuitry and part of the heat spreader.")

    rear_shield = circuitry.pressed_shield("Z50II-04-007_rear_emi_shield", _board_outline(45, 47), 25.8, collection, rear=True)
    _annotate(rear_shield, "Z50II-04-007", "后屏蔽罩位于排线连接器上方。四个孔位对准主板的安装孔，边缘留有排线缺口。", "Rear EMI shield over the flex sockets, with openings aligned to the four PCB mounting holes and an edge cut-out for the cable.")

    heat_spreader = circuitry.heat_spreader("Z50II-04-009_heat_spreader", collection)
    _annotate(heat_spreader, "Z50II-04-009", "扩散片将处理器产生的热量向外摊开。两处通孔与前屏蔽罩对齐，背面留有完整的导热垫接触区。", "The copper spreader distributes heat from the processor. Two holes align with the front shield, leaving an uninterrupted surface for the thermal pad.")

    thermal_pad = rounded_box("Z50II-04-008_thermal_pad", (10.0, 0.90, 10.0), (-3.0, 19.51, 18.0), 0.24, collection, pad_mat)
    thermal_pad["role"] = "detachable thermal interface"
    _annotate(thermal_pad, "Z50II-04-008", "与扩散片和处理器均分离的柔性导热界面垫。", "Flexible thermal interface pad physically separated from both spreader and processor.")

    secondary_pcb = circuitry.secondary_board("Z50II-04-010_secondary_control_pcb", collection)
    _annotate(secondary_pcb, "Z50II-04-010", "主板侧面的双面控制板，带控制芯片、陶瓷电容及屏蔽罩下的接地过孔。", "Double-sided control board with controller packages, ceramic capacitors and a row of ground vias under the RF shield.")

    rf_shield = circuitry.rf_can("Z50II-04-011_rf_shield_can", collection)
    _annotate(rf_shield, "Z50II-04-011", "覆盖次级控制板局部的独立折边射频屏蔽罩。", "Separate folded RF shield can covering a local region of the secondary board.")

    for index, (x, z) in enumerate(circuitry.SOCKETS, start=1):
        name = "Z50II-04-012_flex_connector_bank" if index == 1 else f"Z50II_flex_connector_{index}"
        connector = rounded_box(name, (8.0, 1.1, 1.6), (x, 24.0, z + .45), .14, collection, connector_mat)
        if index == 1:
            connector_bank = connector
        else:
            _parent(connector, connector_bank)
        latch = rounded_box(f"Z50II_flex_connector_latch_{index}", (6.5, .45, .8), (x, 24.70, z), .105, collection, package_mat)
        _parent(latch, connector_bank)
    circuitry.socket_contacts(connector_bank)
    _annotate(connector_bank, "Z50II-04-012", "主板背面的五组排线插座。每组包含翻盖锁扣、镀金触点及连接主板的弯折焊脚。", "Five rear flex sockets with individual flip latches, gold contacts and bent solder tails reaching the PCB lands.")

    return [
        main_pcb,
        processor,
        memory_a,
        memory_b,
        power_cluster,
        front_shield,
        rear_shield,
        thermal_pad,
        heat_spreader,
        secondary_pcb,
        rf_shield,
        connector_bank,
    ]


build = build_mainboard_thermal
