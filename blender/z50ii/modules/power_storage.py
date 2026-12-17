"""Procedural module 05: removable battery, power path, and UHS-II storage."""

from __future__ import annotations

import bpy

from z50ii.precision import lettering, slab, rect_ring
from z50ii.geometry import flex_cable, panel, rounded_box
from z50ii.materials import get_material
from z50ii.metadata import attach_part_metadata


MODULE_ID = "05_power_storage"

PART_META = {
    "Z50II-05-001": (None, "EN-EL25a参考电池", "EN-EL25a reference battery", 3, (0, 0, -1), 60, ("Z50II-02-007",)),
    "Z50II-05-002": ("Z50II-01-003", "电池托架", "Battery cradle", 26, (0, 0, -1), 44, ("Z50II-02-004", "Z50II-05-001", "Z50II-05-003", "Z50II-05-007")),
    "Z50II-05-003": ("Z50II-05-002", "电池弹片触点", "Battery contacts", 25, (0, 0, -1), 28, ("Z50II-02-004", "Z50II-05-001")),
    "Z50II-05-004": ("Z50II-05-002", "电源电路板", "Power board", 28, (0, 0, -1), 30, ("Z50II-02-004", "Z50II-05-002", "Z50II-05-005", "Z50II-05-008")),
    "Z50II-05-005": ("Z50II-05-002", "UHS-II SD卡槽", "UHS-II SD slot", 23, (0, 0, -1), 34, ("Z50II-02-004", "Z50II-05-006", "Z50II-05-007")),
    "Z50II-05-006": ("Z50II-05-005", "可拆卸SD卡示意件", "Illustrative removable SD card", 3, (0, 0, -1), 46, ("Z50II-02-007",)),
    "Z50II-05-007": ("Z50II-02-007", "底部舱门锁扣", "Bottom-door latch", 5, (1, 0, 0), 18, ("Z50II-02-007",)),
    "Z50II-05-008": ("Z50II-05-004", "电源排线", "Power flex cable", 27, (0, 1, 0), 26, ("Z50II-02-004", "Z50II-05-001", "Z50II-05-002", "Z50II-05-005", "Z50II-07-001")),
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


def build_power_storage() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    battery_mat = get_material("Z50II Battery Shell", (0.035, 0.038, 0.041, 1), metallic=0.0, roughness=0.56)
    battery_cap_mat = get_material("Z50II Battery Cap", (0.018, 0.020, 0.022, 1), metallic=0.03, roughness=0.44)
    structure = get_material("Z50II Power Cradle", (0.055, 0.062, 0.068, 1), metallic=0.10, roughness=0.52)
    gold = get_material("Z50II Power Contacts", (0.72, 0.40, 0.08, 1), metallic=0.91, roughness=0.22)
    board_mat = get_material("Z50II Power PCB", (0.028, 0.19, 0.105, 1), metallic=0.08, roughness=0.44)
    package_mat = get_material("Z50II Power Packages", (0.018, 0.021, 0.023, 1), metallic=0.12, roughness=0.38)
    slot_mat = get_material("Z50II SD Slot Metal", (0.38, 0.41, 0.44, 1), metallic=0.94, roughness=0.29)
    sd_mat = get_material("Z50II Illustrative SD Card", (0.035, 0.040, 0.045, 1), metallic=0.0, roughness=0.46)
    flex_mat = get_material("Z50II Power Flex", (0.70, 0.35, 0.045, 1), metallic=0.28, roughness=0.40)

    # Grip bay runs down the photographer-right side, outboard of the mount.
    # All dimensions in mm. EN-EL25a 34 x 50.5 x 18 per Nikon's published
    # envelope. Key shapes and terminal spacing are reference geometry.
    cx=-48.60
    battery=rounded_box("Z50II-05-001_en_el25a_battery_shell",(34,17.31,48.55),
                        (cx,16.055,-11.675),1.84,collection,battery_mat)
    battery["envelopeMm"]=[34,50.5,18]
    slab("Z50II_battery_keyed_shoulder",(cx,15.85,12.48),31.30,16.25,4.14,1.74,
         battery,"button_black",face="top",bevel=.64)
    rect_ring("Z50II_battery_lid_joint",(cx,16.05,10.71),(33.99,17.19,1.92),
              (32.75,16.24,1.44),.25,battery,"pcb_black",face="top",bevel=.078)
    slab("Z50II_battery_label_recess",(cx,7.27,-10.92),25.13,33.73,.30,1.24,
         battery,"pcb_black",bevel=.12)
    for name,legend,x,z,w,h in (
        ("brand","Nikon",cx,1.56,15.66,3.68),("model","EN-EL25a",cx,-4.19,18.51,2.93),
        ("type","Li-ion BATTERY",cx,-9.13,15.71,1.46),("rating","7.6 V   1250 mAh",cx,-12.47,17.40,1.47),
        ("recycle","Li-ion",cx,-22.43,5.04,1.22),("polarity_a","+",cx-5.9,8.33,1.83,1.83),
        ("polarity_b","-",cx+5.9,8.33,1.83,.42)):
        lettering("Z50II_cell_"+name,legend,(x,7.073 if z<7 else 7.34,z),w,h,battery,
                  italic=name=="brand",bold=name in ("brand","model"),material="silk_white" if z>-11 else "silk_grey")
    for i,z in enumerate((-6.92,-15.43)):
        slab(f"Z50II_cell_divider_{i}",(cx,7.078,z),20.2,.163,.036,.07,battery,"silk_grey",segments=2)
    for side in (-1,1):
        slab(f"Z50II_battery_grip_rib_{side}",(cx+side*14.23,7.25,-11.56),.82,38.33,.49,.38,battery,
             "dial_black",bevel=.15)
        slab(f"Z50II_battery_guide_{side}",(cx+side*14.21,24.81,-10.14),.70,39.73,.35,.27,battery,
             "button_black",bevel=.13)
    # Moulded direction arrow and three small ribs at the finger notch.
    slab("Z50II_battery_arrow",(cx,7.065,-18.48),5.65,2.60,.034,0,battery,"silk_white",
         outline=((-2.82,-1.30),(2.82,-1.30),(0,1.30)))
    for i in range(3):
        slab(f"Z50II_battery_pull_{i}",(cx,7.27,-30.17-i*1.15),17.04,.55,.51,.24,
             battery,"button_black",bevel=.18,segments=4)
    terminal_x = [cx-5.8+i*2.9 for i in range(5)]
    slab("Z50II_battery_terminal_cap",(cx,24.26,10.83),17.2,5.69,1.26,.63,
         battery,"stray_light_trap",face="rear",bevel=.16)
    for index,x in enumerate(terminal_x,1):
        slab(f"Z50II_battery_terminal_{index}",(x,24.925,11.69),1.54,3.39,.15,.24,
             battery,"contact_gold",face="rear",bevel=.06)
    for j in range(6):
        slab(f"Z50II_cell_well_{j}",(cx-7.25+j*2.9,24.92,11.58),.69,4.53,.16,.15,
             battery,"button_black",face="rear",bevel=.051)
    _annotate(battery,"Z50II-05-001","可拆卸 EN-EL25a，外包络按尼康公布的 34 × 50.5 × 18 毫米建模。键槽和端子位置为推定。","Removable EN-EL25a at Nikon’s nominal 34 × 50.5 × 18 mm envelope. Keying and terminal positions are inferred.")

    cradle=rounded_box("Z50II-05-002_battery_cradle",(35.8,.47,50.60),(cx,25.97,-10.1),
                       .22,collection,structure)
    for name,size,loc in (
        ("left_front_rail",(.54,18.81,50.79),(-66.14,16.4,-10.1)),
        ("right_front_rail",(.54,18.81,50.79),(-31.04,16.4,-10.1)),
        ("left_lip",(3.26,.55,49.8),(-64.78,6.65,-10.3)),
        ("right_lip",(3.26,.55,49.8),(-32.39,6.65,-10.3)),
        ("upper_stop",(34.6,18.3,.94),(cx,15.97,15.3)),
    ):
        _parent(rounded_box(f"Z50II_battery_cradle_{name}",size,loc,.18,collection,structure),cradle)
    for index,x in enumerate((cx-10.44,cx+10.44)):
        slab(f"Z50II_cradle_damper_{index}", (x,15.2,14.735),6.67,11.03,.22,.80,cradle,
             "eyecup_rubber",face="bottom",bevel=.059)
    for j in (0,2):
        slab(f"Z50II_cradle_guide_{j}",(cx+11*(j-1),25.53,-13.1),1.56,39.70,.45,.74,cradle,
             "dial_black",bevel=.17)
    _annotate(cradle,"Z50II-05-002","开放式电池托架，带两侧导轨、导入唇和上端缓冲垫。","An open battery cage with side guides, lead-in lips and cushioned end stops.")

    contacts=rounded_box("Z50II-05-003_battery_contacts",(1.23,.20,3.31),
                         (terminal_x[0],25.15,11.69),.093,collection,gold)
    for index,x in enumerate(terminal_x[1:],2):
        _parent(rounded_box(f"Z50II_battery_spring_contact_{index}",(1.23,.20,3.31),
                            (x,25.15,11.69),.093,collection,gold),contacts)
    slab("Z50II_battery_contact_insulator",(cx,25.46,11.61),16.14,5.40,.42,.32,contacts,
         "button_black",bevel=.098)
    _annotate(contacts,"Z50II-05-003","电池顶部的五枚弹片触点及独立绝缘支座。","Five spring contacts on a separate insulating carrier at the top of the battery cradle.")

    power_board=panel("Z50II-05-004_power_board",((-9,-10),(7,-10),(9,-8),(9,8),(7,10),(-9,10)),
                      .84,(-52.1,4.90,-15.),(0,0,0),collection,board_mat)
    for i,(x,z,w,h) in enumerate(((-57,-19,4.6,4.9),(-50,-20,4.5,3),(-46,-14,3.2,5),(-55,-11,6.4,4))):
        slab(f"Z50II_power_board_package_{i}",(x,4.07,z),w,h,.74,.27,power_board,
             "pcb_black",bevel=.11)
        for j in range(4):
            for side in (-1,1):
                slab(f"Z50II_pwr_pin_{i}_{j}_{side}",(x+side*(w/2+.15),4.35,z+(j-1.5)*.66),.56,.29,.19,.063,
                     power_board,"solder",segments=1)
    for i in range(8):
        slab(f"Z50II_power_board_pad_{i}",(-58.4+1.79*i,4.411,-6.14),1.12,1.69,.14,.16,power_board,"contact_gold")
    lettering("Z50II_power_trace_legend","DC",(-59.31,4.431,-23.3),2.65,1.12,power_board)
    _annotate(power_board,"Z50II-05-004","带键位轮廓、功率封装、焊脚和连接焊盘的电源板。","Keyed power board with packages, soldered leads and connector pads.")
    # Full-size SD card. Nine legacy contacts plus eight additional UHS-II
    # lands face the spring bank. The shell, slider and pads stay in its envelope.
    sx, sz = -37.99, -17.03
    sd_slot=rounded_box("Z50II-05-005_uhs_ii_sd_slot",(26.5,.48,34.06),(sx,30.18,sz),.23,collection,slot_mat)
    for suffix,size,loc in (
        ("left_rail",(.77,3.14,32.31),(sx-12.90,28.80,sz)),
        ("right_rail",(.77,3.14,32.31),(sx+12.90,28.80,sz)),
        ("roof",(25.90,3.14,.76),(sx,28.80,sz+16.91)),
        ("lower_bridge",(25.90,.54,.74),(sx,29.98,sz-16.90)),
    ):
        _parent(rounded_box(f"Z50II_sd_slot_{suffix}",size,loc,.23,collection,slot_mat),sd_slot)
    for side in (-1,1):
        for j in range(3):
            slab(f"Z50II_card_leaf_{side}_{j}",(sx+side*11.48,27.04,sz+10.25*(j-1)),3.29,4.55,.25,
                 .53,sd_slot,"brushed_shield",bevel=.09)
    sd_card=panel("Z50II-05-006_sd_card",
                  ((-12,-16),(12,-16),(12,12.7),(8.7,16),(-12,16),(-12,8.3),(-11.2,8.3),(-11.2,2.5),(-12,2.5)),
                  1.82,(sx,28.43,sz),(0,0,0),collection,sd_mat)
    slab("Z50II_sd_card_lock_notch",(sx-11.51,28.45,sz+6.37),.91,3.7,1.52,.19,sd_card,"silk_white",bevel=.11)
    slab("Z50II_sd_card_insert",(sx,27.463,sz-2.08),20.77,24.87,.19,1.67,sd_card,"dark_anodized",bevel=.066)
    slab("Z50II_sd_card_red_stripe",(sx,27.344,sz+6.16),20.60,3.49,.057,.25,sd_card,"red_accent",bevel=.019)
    lettering("Z50II_sd_card_speed","UHS-II",(sx,27.287,sz+6.16),8.86,1.77,sd_card)
    lettering("Z50II_sd_card_standard","SDXC",(sx,27.31,sz-.14),15.70,3.76,sd_card,italic=True)
    lettering("Z50II_sd_card_class","II",(sx+6.81,27.31,sz-10.82),1.82,2.22,sd_card)
    lettering("Z50II_card_lock","LOCK",(sx-9.11,27.32,sz+2.86),3.56,.66,sd_card,angle=90)
    for i in range(3):
        slab(f"Z50II_sd_card_pull_{i}",(sx-2.98,27.331,sz-9.62-i*.79),9.4,.30,.12,.13,
             sd_card,"button_black",segments=3)
    for row,count in enumerate((9,8)):
        for col in range(count):
            idx=1+col+9*row
            x=sx+(-10.02+2.22*col if not row else -8.84+2.51*col)
            z=sz+(12.24-.88*(col in (0,8)) if not row else 6.72)
            slab(f"Z50II_sd_card_contact_{idx:02}",(x,29.35,z),
                 1.61 if row else 1.52,2.98 if row else 4.66,.071,.17,
                 sd_card,"contact_gold",face="rear",bevel=.026)
            slab(f"Z50II_sd_slot_uhs_contact_{idx:02}",(x,29.71,z),.77,2.82 if row else 3.83,.49,.33,
                 sd_slot,"contact_gold",bevel=.17)
    sd_card["contactsByRow"]=[9,8]
    _annotate(sd_slot,"Z50II-05-005","具有折边导轨、端部桥和 9+8 枚弹片的 UHS-II SD 卡槽。","Folded UHS-II SD cage with edge guides, retaining tabs and two rows of 9 + 8 contacts.")
    _annotate(sd_card,"Z50II-05-006","可拆卸全尺寸 UHS-II SD 卡示意件，带写保护滑块和双排触点。不表示随附存储卡。","Illustrative removable full-size UHS-II SD card with write protection tab and two banks of contacts. Not presented as an included accessory.")

    latch=rounded_box("Z50II-05-007_bottom_door_latch",(5.0,3.,1.43),(-60.31,27.62,-37.02),
                      .44,collection,structure)
    slab("Z50II_bottom_door_latch_hook",(-63.32,27.62,-37.0),1.30,4.05,1.12,.27,latch,
         "button_black",face="top",bevel=.19)
    slab("Z50II_bottom_door_latch_spring",(-57.05,27.62,-36.81),1.69,.78,.68,.26,latch,
         "brushed_shield",face="top",bevel=.16)
    _annotate(latch,"Z50II-05-007","底部舱门内侧的滑动锁扣，带独立锁钩和弹片。","Sliding inner bottom-door latch with separate hook and spring leaf.")

    power_flex=flex_cable("Z50II-05-008_power_flex_cable",
                          ((-51,26.68,11.8),(-51,26.68,16.93),(-51,24.5,18.72),
                           (-51,6.82,18.72),(-51,4.86,16.29),(-51,4.86,-4.31)),
                          3.0,.18,collection,flex_mat)
    _parent(rounded_box("Z50II_power_flex_battery_connector",(6.9,.41,1.95),(-51,26.68,11.8),.13,collection,package_mat),power_flex)
    _parent(rounded_box("Z50II_power_flex_board_connector",(6.9,.42,1.1),(-51,4.85,-4.28),.16,collection,package_mat),power_flex)
    _annotate(power_flex,"Z50II-05-008","绕开电池顶部和托架、带两端连接器的电源排线。","Flexible circuit routed over the battery cradle, with connectors on both ends.")

    return [battery, cradle, contacts, power_board, sd_slot, sd_card, latch, power_flex]


build = build_power_storage
