"""Procedural module 08: side I/O, routed flexes, antenna, and hardware."""

from __future__ import annotations

from math import cos, radians, sin, tau

import bpy
from mathutils import Vector

from z50ii.constants import mm
from z50ii.electronics_detail import port_board
from z50ii.geometry import cylinder, fastener, flex_cable, rounded_box, torus
from z50ii.materials import assign_material, get_material
from z50ii.metadata import attach_part_metadata
from z50ii.precision import basis, recessed_head, turn, button, bridge_faces, mesh_part, ring, rect_ring, slab, lettering


MODULE_ID = "08_io_flex_fasteners"

PART_META = {
    "Z50II-08-001": ("Z50II-08-005", "USB Type-C接口", "USB Type-C port", 21, (1, 0, 0), 22, ("Z50II-02-005", "Z50II-02-009", "Z50II-08-010")),
    "Z50II-08-002": ("Z50II-08-005", "Type-D HDMI接口", "Type-D HDMI port", 21, (1, 0, 0), 22, ("Z50II-02-005", "Z50II-02-009", "Z50II-08-010")),
    "Z50II-08-003": ("Z50II-08-005", "3.5毫米麦克风接口", "3.5 mm microphone jack", 21, (1, 0, 0), 22, ("Z50II-02-005", "Z50II-02-008", "Z50II-08-010")),
    "Z50II-08-004": ("Z50II-08-005", "3.5毫米输出／遥控接口", "3.5 mm output/remote jack", 21, (1, 0, 0), 22, ("Z50II-02-005", "Z50II-02-008", "Z50II-08-010")),
    "Z50II-08-005": ("Z50II-04-001", "接口子板", "I/O daughterboard", 22, (1, 0, 0), 30, ("Z50II-08-001", "Z50II-08-002", "Z50II-08-003", "Z50II-08-004", "Z50II-08-010")),
    "Z50II-08-006": ("Z50II-07-001", "Wi-Fi／Bluetooth天线", "Wi-Fi/Bluetooth antenna", 20, (0, 1, 0), 22, ("Z50II-07-001", "Z50II-08-008")),
    "Z50II-08-007": ("Z50II-06-010", "顶部控制排线", "Top-control flex cable", 19, (0, 1, 0), 24, ("Z50II-02-001", "Z50II-02-003", "Z50II-08-018")),
    "Z50II-08-008": ("Z50II-07-001", "后部控制排线", "Rear-control flex cable", 19, (0, 1, 0), 24, ("Z50II-07-001", "Z50II-08-018")),
    "Z50II-08-009": ("Z50II-03-011", "传感器排线", "Sensor flex cable", 19, (0, 1, 0), 26, ("Z50II-02-001", "Z50II-07-001", "Z50II-08-018")),
    "Z50II-08-010": ("Z50II-08-005", "接口板排线", "Port flex cable", 19, (1, 0, 0), 24, ("Z50II-02-001", "Z50II-02-005", "Z50II-08-018")),
    "Z50II-08-011": ("Z50II-02-003", "左上机壳螺钉", "Upper-left shell screw", 1, (0, 1, 0), 18, ()),
    "Z50II-08-012": ("Z50II-02-003", "右上机壳螺钉", "Upper-right shell screw", 1, (0, 1, 0), 18, ()),
    "Z50II-08-013": ("Z50II-07-001", "左后机壳螺钉", "Rear-left shell screw", 1, (0, 1, 0), 20, ()),
    "Z50II-08-014": ("Z50II-07-001", "右后机壳螺钉", "Rear-right shell screw", 1, (0, 1, 0), 20, ()),
    "Z50II-08-015": ("Z50II-02-004", "左下机壳螺钉", "Bottom-left shell screw", 1, (0, 0, -1), 18, ()),
    "Z50II-08-016": ("Z50II-02-004", "右下机壳螺钉", "Bottom-right shell screw", 1, (0, 0, -1), 18, ()),
    "Z50II-08-017": ("Z50II-01-001", "机壳垫圈组", "Shell washer set", 2, (0, 1, 0), 16, ("Z50II-08-011", "Z50II-08-012", "Z50II-08-013", "Z50II-08-014", "Z50II-08-015", "Z50II-08-016")),
    "Z50II-08-018": ("Z50II-01-001", "排线压板", "Cable clamp", 18, (-1, 0, 0), 18, ("Z50II-02-005", "Z50II-07-001")),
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


def _trapezoid_prism_x(name, outline_yz, depth, center_x, collection, material):
    half = depth / 2.0
    vertices = [(center_x - half, y, z) for y, z in outline_yz]
    vertices += [(center_x + half, y, z) for y, z in outline_yz]
    count = len(outline_yz)
    faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    faces.extend((index, (index + 1) % count, (index + 1) % count + count, index + count) for index in range(count))
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata([tuple(mm(value) for value in vertex) for vertex in vertices], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    assign_material(obj, material)
    bevel = obj.modifiers.new(name="Connector edge soften", type="BEVEL")
    bevel.width = mm(0.25)
    bevel.segments = 3
    return obj


def _flex_with_ends(name, points, width, collection, flex_mat, connector_mat):
    root = flex_cable(name, points, width, 0.28, collection, flex_mat)
    for suffix, point in (("start", points[0]), ("end", points[-1])):
        _parent(rounded_box(f"{name}_{suffix}_connector", (width + 2.0, 1.0, 2.0), point, 0.30, collection, connector_mat), root)
    root["routePointCount"] = len(points)
    root["routePointsMm"] = [list(point) for point in points]
    root["hasEndConnectors"] = True
    return root


def _printed_antenna(collection):
    # A continuous etched conductor and a separate short matching branch.
    # This pattern conveys construction only. It is not an RF tuning model.
    antenna = slab("Z50II-08-006_wifi_bluetooth_antenna",(-8.0,33.0,24.5),20,5,.286,.76,
                   None,"flex_amber",collection=collection,bevel=.047)
    slab("Z50II_antenna_carrier",(-18.79,33.0,24.5),2.40,3.39,.284,.43,antenna,"flex_amber",bevel=.04)
    path=[(-17.94,24.5),(-16.42,24.5),(-16.42,26.17)]
    for i in range(5):
        x=-15.13+3.16*i
        path.extend([(x,26.17),(x,22.85),(x+1.58,22.85),(x+1.58,26.17)])
    path.extend([(1.21,26.17),(1.21,23.85)])
    branch=[(-16.42,24.5),(-16.42,22.85),(-17.28,22.85)]
    def foil(name, route, half, y, surface, role):
        corners=[]
        for i,pt in enumerate(route):
            before=Vector(pt)-Vector(route[max(0,i-1)])
            after=Vector(route[min(len(route)-1,i+1)])-Vector(pt)
            slope=before.normalized()+after.normalized()
            offset=Vector((-slope.y,slope.x))*(half/max(abs(slope.x),abs(slope.y)))
            for h,d in ((-1,-1),(-1,1),(1,1),(1,-1)):
                p=Vector(pt)+offset*h
                corners.append((p.x,y+surface*d,p.y))
        return mesh_part(name,corners,bridge_faces(4,len(route),cap=True),antenna,role,
                         origin=(-8,33,24.5),bevel=.009,segments=2)
    foil("Z50II_antenna_meander",path,.238,33.156,.017,"contact_gold")
    foil("Z50II_antenna_matching",branch,.265,33.156,.017,"contact_gold")
    foil("Z50II_antenna_underlay",path,.238,32.844,.017,"copper_metal")
    foil("Z50II_antenna_stub",branch,.265,32.844,.017,"copper_metal")
    slab("Z50II_antenna_ground",(-18.67,32.844,24.5),2.31,2.94,.045,.34,
         antenna,"contact_gold",bevel=.018)
    for i,(x,z) in enumerate(((-19.41,25.54),(-19.41,23.46),(-17.22,22.84),(1.21,23.88))):
        ring(f"Z50II_antenna_plated_via_{i}",(x,33.00,z),.126,.309,.38,antenna,
             "contact_gold",face="rear",bevel=.023,n=18)
        button(f"Z50II_antenna_plated_bore_{i}",(x,33.00,z),.124,.36,antenna,"pcb_black",face="rear",n=18)
    ring("Z50II_antenna_coax_terminal",(-18.8,33.28,24.5),.694,1.01,.388,antenna,
         "mount_metal",face="rear",bevel=.067,n=36)
    button("Z50II_antenna_coax_insulation",(-18.8,33.26,24.5),.689,.275,antenna,
           "pcb_black",face="rear",n=32)
    button("Z50II_antenna_feed_pin",(-18.8,33.37,24.5),.292,.20,antenna,
           "contact_gold",face="rear",bevel=.05,n=24)
    return antenna


def build_io_flex_fasteners() -> list[bpy.types.Object]:
    collection = bpy.data.collections[MODULE_ID]
    _clear(collection)

    insulator = get_material("Z50II Connector Insulator", (0.018, 0.021, 0.024, 1), metallic=0.02, roughness=0.42)
    gold = get_material("Z50II Connector Contacts", (0.75, 0.43, 0.08, 1), metallic=0.92, roughness=0.20)
    flex_mat = get_material("Z50II Signal Flex", (0.72, 0.35, 0.045, 1), metallic=0.28, roughness=0.39)
    fastener_mat = get_material("dark_anodized")

    # Top to bottom: microphone, headphones/remote, micro HDMI and USB-C.
    # Construct actual openings. The tongues and contact fingers are set back
    # from each shell edge and stay with their individual selectable sockets.
    usb = rect_ring("Z50II-08-001_usb_c_port", (51.56,17.48,-14.10),
                    (3.65,8.67,1.71),(3.08,8.09,1.46),7.24,None,"brushed_shield",
                    face="right",collection=collection,bevel=.063,segments=9)
    slab("Z50II_usb_c_shadow",(48.71,17.48,-14.10),3.16,8.24,.41,1.50,usb,"stray_light_trap",face="right")
    slab("Z50II_usb_c_tongue",(51.83,17.48,-14.10),.62,6.44,5.63,.24,usb,"button_black",
         face="right",bevel=.075)
    for i in range(12):
        for side in (-1,1):
            slab(f"Z50II_usb_c_contact_{i}_{side}",(53.18,17.48+side*.333,-16.86+.501*i),.062,.19,2.39,
                 .019,usb,"contact_gold",face="right",segments=1)
    usb["connectorType"]="USB Type-C SuperSpeed"
    usb["openingCenterMm"]=[55.2,17.48,-14.1]
    _annotate(usb,"Z50II-08-001","竖置 USB Type-C 接口，中央舌片带双排接触簧片。","Vertically mounted USB Type-C connector with a central tongue and two rows of fingers.")

    profile=[(-1.29,-2.64),(-.66,-3.18),(.99,-3.18),(1.40,-2.82),(1.40,2.82),
             (.99,3.18),(-.66,3.18),(-1.29,2.64)]
    coords=[(x,17.48+y*s,-5.73+z*s) for x,s in ((47.98,1),(55.17,1),(55.17,.83),(47.98,.83))
            for y,z in profile]
    hdmi=mesh_part("Z50II-08-002_micro_hdmi_port",coords,bridge_faces(len(profile),4,wrap=True),None,
                   "brushed_shield",origin=(51.59,17.48,-5.73),collection=collection,bevel=.074)
    slab("Z50II_hdmi_insulator",(48.81,17.48,-5.73),2.33,5.24,.91,.42,hdmi,
         "stray_light_trap",face="right")
    slab("Z50II_hdmi_tongue",(51.76,17.27,-5.73),.46,4.88,5.69,.13,hdmi,
         "button_black",face="right",bevel=.061)
    for i in range(19):
        slab(f"Z50II_hdmi_contact_{i}",(53.73,17.27+(-1 if i%2 else 1)*.241,-7.92+i*.243),.04,.138,1.58,
             .013,hdmi,"contact_gold",face="right",segments=1)
    button("Z50II_charge_indicator",(54.97,20.15,-9.32),.52,.41,hdmi,"eyepiece_coat",face="right",n=20)
    hdmi["connectorType"]="HDMI Type-D"
    hdmi["openingCenterMm"]=[55.2,17.48,-5.73]
    _annotate(hdmi,"Z50II-08-002","带收角金属屏蔽壳的竖置 D 型 HDMI 接口。","Vertical Type-D HDMI connector with tapered metal shell.")

    def audio_socket(pid, name, z, kind):
        socket=ring(f"Z50II-08-{pid:03d}_{name}",(54.36,16.41,z),1.75,3.02,1.64,
                    None,"dark_anodized",face="right",collection=collection,n=48,bevel=.13)
        ring(f"Z50II_{name}_barrel",(50.84,16.41,z),1.78,2.61,6.03,socket,"button_black",
             face="right",n=36,bevel=.18)
        ring(f"Z50II_{name}_contact",(54.98,16.41,z),1.77,2.17,.49,socket,"brushed_shield",
             face="right",n=48,bevel=.064)
        ring(f"Z50II_{name}_spring",(51.26,16.41,z),1.59,1.84,.78,socket,"contact_gold",
             face="right",n=36)
        button(f"Z50II_{name}_end",(48.6,16.41,z),1.82,.46,socket,"stray_light_trap",face="right",n=32)
        socket["connectorType"]=kind
        socket["openingDiameterMm"]=3.5
        socket["openingCenterMm"]=[55.2,16.41,z]
        return socket
    microphone=audio_socket(3,"microphone_jack",13.57,"3.5 mm stereo microphone input")
    remote=audio_socket(4,"output_remote_jack",6.51,"3.5 mm audio output/remote")
    _annotate(microphone,"Z50II-08-003","3.5 毫米外接麦克风输入插孔，带绝缘筒和内簧片。","3.5 mm stereo microphone input with insulating barrel and spring contact.")
    _annotate(remote,"Z50II-08-004","3.5 毫米耳机及遥控复用插孔。","Separate 3.5 mm headphone and remote cord socket.")

    # Solder ears terminate at the corresponding landing pads. Each receptacle
    # leaves the board along +X, and the short tabs leave with it.
    for receptacle,z,w in ((usb,-14.10,8.69),(hdmi,-5.73,6.32)):
        for side in (-1,1):
            for corner in (-1,1):
                slab(f"{receptacle.name}_solder_{side}_{corner}",
                     (48.087,17.48+side*1.832,z+corner*(w*.5-.80)),1.03,.81,.694,
                     .12,receptacle,"solder",face="right",bevel=.055,segments=3)
    for receptacle,z in ((microphone,13.57),(remote,6.51)):
        for side in (-1,1):
            for corner in (-1,1):
                slab(f"{receptacle.name}_solder_{side}_{corner}",
                     (48.067,16.41+side*2.81,z+corner*1.12),1.44,.62,.646,.09,
                     receptacle,"solder",face="right",bevel=.052,segments=3)
    io_board = port_board("Z50II-08-005_io_daughterboard", collection)
    _annotate(io_board, "Z50II-08-005", "承载四种官方公布接口形态的窄型侧置子板，带独立封装和排线座。", "Narrow side daughterboard carrying the four published connector forms, with separate packages and flex socket.")

    antenna = _printed_antenna(collection)
    antenna["radioBands"] = "Wi-Fi/Bluetooth reference antenna"
    _annotate(antenna, "Z50II-08-006", "沿后部上缘布置的薄型折线天线和同轴端子参考件。", "Thin meander antenna and coax terminal routed along the upper rear edge.")

    top_flex = _flex_with_ends("Z50II-08-007_top_flex_cable", ((-43.0, 12.0, 31.8), (-34.0, 18.0, 31.5), (-28.0, 24.0, 31.0), (-28.0, 29.0, 18.0), (-22.0, 29.0, 8.0)), 2.4, collection, flex_mat, insulator)
    top_flex["shellPassThrough"] = "top-control service aperture"
    _annotate(top_flex, "Z50II-08-007", "从顶部控制板沿肩部折弯至后部连接区的五段排线。", "Five-segment flex routed from the top-control board around the shoulder to the rear connector zone.")
    rear_flex = _flex_with_ends("Z50II-08-008_rear_flex_cable", ((40.0, 32.0, 18.0), (35.0, 32.0, 20.0), (28.0, 31.8, 21.0), (19.0, 31.8, 20.0), (10.0, 31.5, 18.0)), 2.6, collection, flex_mat, insulator)
    _annotate(rear_flex, "Z50II-08-008", "绕过屏幕铰链并沿后壳内侧转折的控制排线。", "Rear-control flex bending around the LCD hinge and along the inner rear shell.")
    sensor_flex = _flex_with_ends("Z50II-08-009_sensor_flex_cable", ((18.0, 16.5, -10.0), (20.0, 16.5, -10.0), (20.0, 20.0, -14.0), (20.0, 29.5, -14.0), (19.0, 31.5, -12.0), (18.0, 31.5, -10.0)), 1.0, collection, flex_mat, insulator)
    _annotate(sensor_flex, "Z50II-08-009", "从固定式传感器载板后缘弯折至主板连接区的宽排线。", "Wide flex bending from the fixed sensor carrier edge to the main-board connector zone.")
    port_flex = _flex_with_ends("Z50II-08-010_port_flex_cable", ((47.0, 17.0, -19.84), (44.0, 21.0, -23.0), (38.0, 27.5, -26.0), (30.0, 28.0, -24.0), (18.0, 28.0, -22.0)), 2.2, collection, flex_mat, insulator)
    _annotate(port_flex, "Z50II-08-010", "从侧置接口板绕至后部连接器的四次转折排线。", "Port-board flex making four controlled bends to the rear connector bank.")

    screw_specs = (
        ("Z50II-08-011", "Z50II-08-011_upper_left_screw", (-48.0, 32.5, 34.5), (-90, 0, 0)),
        ("Z50II-08-012", "Z50II-08-012_upper_right_screw", (48.0, 32.5, 34.5), (-90, 0, 0)),
        ("Z50II-08-013", "Z50II-08-013_rear_left_screw", (-53.8, 34.35, -34.4), (-90, 0, 0)),
        ("Z50II-08-014", "Z50II-08-014_rear_right_screw", (48.0, 34.35, -34.4), (-90, 0, 0)),
        ("Z50II-08-015", "Z50II-08-015_bottom_left_screw", (-10.0, 14.0, -36.95), (180, 0, 0)),
        ("Z50II-08-016", "Z50II-08-016_bottom_right_screw", (12.0, 14.0, -36.95), (180, 0, 0)),
    )
    first_id, first_name, first_location, first_rotation = screw_specs[0]
    first_screw = fastener(first_name, first_location, first_rotation, collection, fastener_mat, head_mm=2.0, length_mm=5.2)
    first_screw["seatCenterMm"] = list(first_location)
    first_screw["removalAxis"] = list(PART_META[first_id][4])
    _annotate(first_screw, first_id, "机壳固定螺钉。放大可见锥形十字槽与八圈螺纹，螺距为教学估值。", "Body fastener with a recessed cross drive and eight turns of thread. The pitch is illustrative.")
    screws = [first_screw]
    for part_id, name, location, rotation in screw_specs[1:]:
        screw = first_screw.copy()
        screw.data = first_screw.data
        screw.name = name
        screw.location = tuple(mm(value) for value in location)
        screw.rotation_euler = tuple(radians(value) for value in rotation)
        collection.objects.link(screw)
        screw["seatCenterMm"] = list(location)
        screw["removalAxis"] = list(PART_META[part_id][4])
        _annotate(screw, part_id, "固定机壳的独立紧固件。螺钉带锥形十字槽与螺旋牙，螺距为教学估值。", "A separate cover screw with a tapered cruciform drive and a helical thread. The pitch is illustrative.")
        screws.append(screw)

    # Evaluate the linked shaft instances before binding world-space head and thread meshes.
    bpy.context.view_layer.update()
    for screw, (part_id, _name, location, rotation) in zip(screws, screw_specs):
        axis = PART_META[part_id][4]
        face = "rear" if axis[1] else "bottom"
        cap = tuple(location[i]+axis[i]*3.22 for i in range(3))
        recessed_head(screw.name+"_head",cap,screw,"button_black",face=face,radius=1.36,
                      height=.66,recess=.46,angle=(int(part_id[-2:])*23)%90)
        screw["threadPitchMm"] = .54
        screw["engagedTurns"] = 8
        u,v,w=basis(face)
        verts=[]
        for k in range(161):
            a=tau*k/20
            outward=u*cos(a)+v*sin(a)
            center=Vector(location)+w*(-2.20+.54*k/20)
            verts.extend((center+outward*.975+w*.10,center+outward*1.064,center+outward*.975-w*.10))
        mesh_part(screw.name+"_helix",verts,bridge_faces(3,161,cap=True),screw,
                  "dark_anodized",smooth=True)

    # Seat each washer under its screw head but slightly outside the shell
    # surface. This preserves the six true annuli and gives the selectable set
    # a collision-free rearward magnetic-tool service path.
    washer_locations = tuple(
        tuple(location[index] + PART_META[part_id][4][index] * (3.73 if part_id not in {"Z50II-08-015","Z50II-08-016"} else 3.58) for index in range(3))
        for part_id, _name, location, _rotation in screw_specs
    )
    washers = torus("Z50II-08-017_washer_set", 1.51, 0.145, washer_locations[0], (90, 0, 0), collection, fastener_mat)
    for index, (location, rotation) in enumerate(zip(washer_locations[1:], (spec[3] for spec in screw_specs[1:])), start=2):
        _parent(torus(f"Z50II_shell_washer_{index}", 1.51, 0.145, location, rotation, collection, fastener_mat), washers)
    washers["washerCount"] = 6
    _annotate(washers, "Z50II-08-017", "六枚与机壳螺钉座对应的独立环形垫圈组成一个选择组。", "Selectable set of six annular washers corresponding to the six shell-screw seats.")

    cable_clamp = rounded_box("Z50II-08-018_cable_clamp", (18.0, 0.65, 5.0), (20.0, 29.2, -14.0), 0.65, collection, fastener_mat)
    _parent(cylinder("Z50II_cable_clamp_left_bore", 1.1, 0.40, (13.5, 29.65, -14.0), (90, 0, 0), collection, insulator, vertices=24), cable_clamp)
    _parent(cylinder("Z50II_cable_clamp_right_bore", 1.1, 0.40, (26.5, 29.65, -14.0), (90, 0, 0), collection, insulator, vertices=24), cable_clamp)
    cable_clamp["clampedFlexIds"] = ["Z50II-08-007", "Z50II-08-008", "Z50II-08-009", "Z50II-08-010"]
    _annotate(cable_clamp, "Z50II-08-018", "跨越四条信号排线通道的金属压板，带两个实体紧固孔位。", "Metal clamp bridging the four signal-flex routes with two physical fastening locations.")

    return [usb, hdmi, microphone, remote, io_board, antenna, top_flex, rear_flex, sensor_flex, port_flex, *screws, washers, cable_clamp]


build = build_io_flex_fasteners
