"""Procedural module 02: profiled Z50II-like exterior skins and controls."""

from __future__ import annotations

import bpy

from z50ii.bodywork import (front_body, sculpt_grip, grip_controls, top_assembly,
                            top_controls, side_covers, underside)
from z50ii.metadata import attach_part_metadata


MODULE_ID = "02_outer_shell_controls"


PART_META = {
    "Z50II-02-001": (None, "前壳", "Front shell", 17, (0, -1, 0), 55, ("Z50II-02-002", "Z50II-02-003", "Z50II-02-004", "Z50II-02-005", "Z50II-02-006", "Z50II-02-016", "Z50II-02-017", "Z50II-02-018", "Z50II-07-001")),
    "Z50II-02-002": ("Z50II-02-001", "握柄橡胶", "Grip rubber", 16, (0, -1, 0), 38, ("Z50II-02-006", "Z50II-02-010", "Z50II-02-011", "Z50II-02-012")),
    "Z50II-02-003": ("Z50II-02-001", "顶壳", "Top shell", 15, (0, 0, 1), 42, ("Z50II-02-013", "Z50II-02-014", "Z50II-02-015", "Z50II-06-006", "Z50II-06-009", "Z50II-08-011", "Z50II-08-012")),
    "Z50II-02-004": ("Z50II-02-001", "底壳", "Bottom shell", 14, (0, 0, -1), 35, ("Z50II-02-007", "Z50II-05-007", "Z50II-08-015", "Z50II-08-016", "Z50II-08-017")),
    "Z50II-02-005": ("Z50II-02-001", "左侧盖", "Left side cover", 12, (1, 0, 0), 30, ("Z50II-02-019", "Z50II-02-008", "Z50II-02-009", "Z50II-08-012", "Z50II-08-014")),
    "Z50II-02-006": ("Z50II-02-001", "右握柄盖", "Right grip cover", 13, (-1, 0, 0), 34, ("Z50II-02-020", "Z50II-08-011", "Z50II-08-013")),
    "Z50II-02-007": ("Z50II-02-004", "电池舱门", "Battery door", 2, (0, 0, -1), 24, ()),
    "Z50II-02-008": ("Z50II-02-005", "上接口舱门", "Upper port door", 2, (1, 0, 0), 22, ()),
    "Z50II-02-009": ("Z50II-02-005", "下接口舱门", "Lower port door", 2, (1, 0, 0), 22, ()),
    "Z50II-02-010": ("Z50II-02-002", "快门释放按钮", "Shutter-release button", 3, (0, 0, 1), 18, ()),
    "Z50II-02-011": ("Z50II-02-010", "电源环", "Power collar", 4, (0, 0, 1), 18, ("Z50II-02-010",)),
    "Z50II-02-012": ("Z50II-02-002", "前指令拨轮", "Front command dial", 4, (0, -1, 0), 20, ()),
    "Z50II-02-013": ("Z50II-02-003", "后指令拨轮", "Rear command dial", 4, (0, 0, 1), 20, ()),
    "Z50II-02-014": ("Z50II-02-003", "模式拨盘", "Mode dial", 4, (0, 0, 1), 22, ()),
    "Z50II-02-015": ("Z50II-02-003", "照片／视频选择器", "Photo/video selector", 3, (0, 0, 1), 18, ()),
    "Z50II-02-016": ("Z50II-02-001", "Fn1按钮", "Fn1 button", 3, (0, -1, 0), 16, ()),
    "Z50II-02-017": ("Z50II-02-001", "Fn2按钮", "Fn2 button", 4, (0, -1, 0), 16, ("Z50II-02-016",)),
    "Z50II-02-018": ("Z50II-02-001", "镜头释放按钮", "Lens-release button", 3, (0, -1, 0), 16, ()),
    "Z50II-02-019": ("Z50II-02-005", "左肩带环", "Left strap lug", 4, (1, 0, 0), 24, ()),
    "Z50II-02-020": ("Z50II-02-006", "右肩带环", "Right strap lug", 4, (-1, 0, 0), 24, ()),
}


def _annotate(obj: bpy.types.Object, part_id: str, description_zh: str, description_en: str):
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


def build_outer_shell_controls() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    for obj in tuple(collection.all_objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and not data.users:
            bpy.data.meshes.remove(data)
    front, fn1, fn2, release = front_body(collection)
    grip = sculpt_grip(collection)
    shutter, collar, wheel = grip_controls(grip, collection)
    top = top_assembly(collection)
    rear, mode, selector = top_controls(top, collection)
    side, right, upper, lower, left_lug, right_lug = side_covers(collection)
    base, door = underside(collection)
    roots = (
        (front,"环绕卡口的连续薄壁前壳，带功能键开孔、安装座及底部电池通道。","Thin continuous front skin with keyed button apertures, mounting seats and an open battery service path."),
        (grip,"包覆握柄骨架的防滑蒙皮，带掌托曲面、红色饰条和前拨轮凹槽。","Non-slip grip wrapping the internal cage, with a sculpted palm rest, red inlay and a front-dial pocket."),
        (top,"独立机顶壳，包含模式拨盘支承座、扬声器孔、取景器外罩和热靴平台。","Top shell with dial support, speaker grille, viewfinder arch and accessory-shoe deck."),
        (base,"带电池舱止口、三脚架孔和防滑筋的底盖。","Base plate with battery-door reveal, tripod access and anti-slip ridges."),
        (side,"带两个分隔接口门孔的侧盖。","Port-side moulding with two separately accessible openings."),
        (right,"握柄外侧蒙皮与拇指侧回边。","Curved outer grip panel and thumb-side return."),
        (door,"带锁扣滑块和铰轴的电池与存储卡舱盖。","Battery and memory card cover with hinge pin and sliding latch."),
        (upper,"保护麦克风和耳机／遥控接口的上部软盖。","Upper flexible connector flap with hinge and pull tab."),
        (lower,"保护 HDMI 和 USB 接口的下部软盖。","Lower flexible connector flap with hinge and pull tab."),
        (shutter,"嵌入握柄顶面独立电源环的快门按钮。","Shutter release seated within a separate power switch."),
        (collar,"环绕快门按钮的电源开关，带防滑拨片。","Power switch around the shutter release with a ribbed lever."),
        (wheel,"握柄前部外露的副指令拨轮。","Sub-command dial exposed through the front grip recess."),
        (rear,"拇指操作的后部主指令拨轮。","Rear, thumb-operated main command dial."),
        (mode,"含自动、场景、曝光和三组用户模式标记的滚花拨盘。","Knurled mode dial with auto, scene, exposure and three user positions."),
        (selector,"位于模式拨盘旁的照片和视频模式切换拨杆。","Still-photo and movie selector beside the mode dial."),
        (fn1,"沿卡口上段布置的 Fn1 自定义功能键。","Upper customizable function key on the lens-mount perimeter."),
        (fn2,"靠近卡口下缘的倾斜 Fn2 功能键。","Angled lower function key beside the mount."),
        (release,"卡口外缘的镜头释放键，保留镜头接口。","Ribbed lens-release key beside the reserved lens interface."),
        (left_lug,"接口侧金属肩带眼与压入式衬圈。","Metal strap eye and pressed bushing on the port side."),
        (right_lug,"握柄侧金属肩带眼与压入式衬圈。","Metal strap eye and pressed bushing on the grip side."),
    )
    bpy.context.view_layer.update()
    return [_annotate(obj, f"Z50II-02-{i:03d}", zh, en) for i,(obj,zh,en) in enumerate(roots,1)]


build = build_outer_shell_controls
