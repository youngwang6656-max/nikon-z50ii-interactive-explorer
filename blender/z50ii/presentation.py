"""Shared presentation layout. Separate engineering extraction from spatial staging.

Offsets are displacements from the assembled part in Blender millimetres.
Each tuple belongs to a stable part number within its module. The ordered
disassembly and full spread use these positions in both Blender and WebGL.
"""
from mathutils import Vector

LAYOUT_MM = {
    # Body, lens-support webs and service rails.
    1: [
        (8,18,-6), (6,-14,4), (-21,4,52), (-3,-45,14),
        (16,62,-24), (13,26,-41), (23,12,-58), (-21,28,16),
    ],
    # Front shell is lifted out of the optical line. The upper shell and
    # controls retain their local horizontal arrangement on a separate tier.
    2: [
        (-104,-98,69), (-135,-109,52), (-9,-5,63), (31,17,-96),
        (119,54,-30), (-145,-9,112), (-110,-69,-123),
        (139,60,-24), (138,62,-30), (-39,-37,123), (-39,-37,105),
        (-116,-114,101), (-41,-25,93), (-33,-18,102), (-39,-19,113),
        (-105,-127,64), (-104,-124,64), (-66,-106,59),
        (144,59,-17), (-168,-12,97),
    ],
    # Concentric optical stack, from flange to fixed sensor PCB.
    3: [
        (-101,-236,11), (-86,-203,9), (-66,-176,29), (-77,-202,35),
        (-67,-167,3), (-51,-154,20), (-33,-129,16), (-55,-137,-7),
        (-6,-74,-24), (-22,-93,-13), (11,-52,-29), (-37,-113,-10),
    ],
    # Logic board and shielding.
    4: [
        (25,105,22), (-1,76,16), (6,96,-11), (-18,92,-4), (50,90,-26),
        (85,22,0), (61,143,-21), (16,74,40), (32,78,45),
        (33,101,4), (23,118,19), (68,126,-41),
    ],
    # Power and media below the grip.
    5: [
        (-98,-78,-98), (-20,-25,-102), (-73,-52,-84), (-63,-43,-85),
        (3,-25,-81), (-41,-93,-109), (-141,-69,-95), (-58,-17,-93),
    ],
    # Viewfinder optics, pop-up flash and shoe.
    6: [
        (21,43,60), (22,11,84), (28,78,66), (26,55,85),
        (0,8,108), (-1,5,90), (-5,-31,130), (-15,-36,107),
        (2,-15,82), (-14,2,31),
    ],
    # Back, vari-angle display and buttons.
    7: [
        (43,234,19), (30,264,50), (34,302,65), (36,336,79),
        (103,178,11), (106,190,4), (113,185,37),
        (12,229,21), (12,229,17), (3,179,74), (8,230,27), (-3,244,41),
    ],
    # Connector bank, flex harnesses, screws and retainers.
    8: [
        (88,38,-53), (88,38,-48), (89,38,-41), (89,38,-46),
        (68,31,-52), (24,98,47), (-7,60,29), (-15,89,-91),
        (28,39,-21), (30,33,-58),
        (22,209,51), (6,206,89), (91,241,-15), (63,218,-13),
        (15,0,-118), (22,6,-114), (-82,275,65), (53,53,-33),
    ],
}


def placement(part_id):
    _, module, number = part_id.split("-")
    return Vector(LAYOUT_MM[int(module)][int(number)-1]) * .001


# Optional turning points, in millimetres from each assembled origin.
# Each point defines the end of one stage of the post-extraction move.
VIA_MM = {
    "01-007": ((5,-5,-43),),
    "02-016": ((-3,-43,5),),
    "02-017": ((-4,-40,7),),
    "03-002": ((-11,-105,-3),),
    "03-005": ((-11,-109,-3),),
    "04-001": ((31,70,1),),
    "04-003": ((0,-3,-22), (0,-3,31), (-4,44,38),),
    "04-004": ((0,-5,0), (0,-5,21), (-9,31,23),),
    "04-006": ((0,0,53), (76,14,46),),
    "04-007": ((43,73,-17),),
    "05-002": ((0,0,-62), (-28,0,-79),),
    "05-003": ((0,0,-63),),
    "05-004": ((-44,-11,-36), (-58,-51,-40),),
    "05-006": ((-9,-8,-72),),
    "05-008": ((-32,45,-33),),
    "06-002": ((9,17,36),),
    "07-011": ((0,102,0), (-28,148,18),),
    "07-012": ((0,68,0), (-1,147,29),),
    "08-005": ((55,1,-40),),
    "08-017": ((0,51,0), (-41,151,31),),
}


def waypoints(part_id):
    return [Vector(v)*.001 for v in VIA_MM.get(part_id[6:],())]


def roots():
    import bpy
    return {o["partId"]:o for o in bpy.data.objects if o.get("partId")}


def apply_spread(fraction=1):
    import bpy
    for key,o in roots().items():
        pos = Vector(tuple(o["assembledMatrix"][i] for i in (3,7,11)))
        matrix = o.matrix_world.copy()
        matrix.translation = pos + placement(key)*fraction
        o.matrix_world = matrix
    bpy.context.view_layer.update()


STEP_TITLES=(
    "移出六枚机壳螺钉", "舱门与垫圈", "电池、存储卡与按键", "拨轮、肩带环与闪光灯外罩",
    "锁扣、目镜与灯组", "灯头转轴与屏幕盖板", "液晶显示层", "屏幕框架", "屏幕转轴",
    "分离内外铰臂", "后壳", "接口侧盖", "握柄侧盖", "底壳", "顶壳", "握柄蒙皮",
    "前壳与取景器内框", "取景器显示屏与压板", "拔出四组排线", "屏蔽罩与天线",
    "接口与散热组件", "控制板与导热垫", "主要封装与卡槽", "主板", "电池弹片", "托架",
    "电源排线", "电源板", "卡口与触针", "密封环与触点座", "遮光腔", "快门前帘", "快门后帘",
    "快门框架", "防尘框", "盖玻璃", "DX 感光元件", "传感器载板与支撑板", "内框与导轨", "主机架",
)
STEP_TITLES_EN = (
    "Remove six body screws", "Doors and washers", "Battery, SD card and buttons",
    "Dials, strap lugs and flash cover", "Latch, eyepiece and reflector",
    "Flash pivot and LCD cover glass", "LCD panel", "Display frame", "Hinge pin", "Hinge arms",
    "Rear housing", "Connector-side cover", "Grip-side cover", "Bottom plate", "Top shell", "Rubber grip",
    "Front shell and EVF housing", "EVF display and cable clamp", "Four ribbon cables", "Shields and antenna",
    "Ports and heat spreader", "Control boards and thermal pad", "IC packages and card slot", "Main board",
    "Battery contacts", "Battery holder", "Power ribbon", "Power board", "Z mount and contact pins",
    "Seal and contact carrier", "Mount baffle", "First shutter curtain", "Second shutter curtain",
    "Shutter frame", "Dust retainer", "Sensor cover glass", "DX image sensor",
    "Sensor board and supports", "Inner frames and rails", "Main chassis",
)
OPENING_POS = (.141,-.268,.109)
OPENING_TARGET = (-.0055,.001,.007)
OPENING_LENS = 69.
SPREAD_TARGET = (-.0306,.0693,-.0007)
SPREAD_DIR = (.72,-1.,.40)
SPREAD_LENS = 154.
SPREAD_W = .609
SPREAD_POS = Vector(SPREAD_TARGET) + Vector(SPREAD_DIR).normalized()*(SPREAD_W*SPREAD_LENS/36)
ARTICULATION = (("lcd","Z50II-07-007",("07-002","07-003","07-004","07-006")),
                ("flash","Z50II-06-009",("06-007","06-008")),
                ("ports","Z50II-02-008",("02-008","02-009")),
                ("battery","Z50II-02-007",("02-007",)))


def articulation_manifest():
    """Give both runtimes the same hinge locations and signed travel in world space."""
    catalog=roots()
    for key,axle_id,members in ARTICULATION:
        axle=catalog[axle_id]
        base=catalog["Z50II-"+members[0]]
        yield key,Vector(axle["pivotOriginMm"])*.001,Vector(axle["pivotAxis"]),float(base["openAngleDeg"]),members


def _key(owner, attr, value, frame):
    setattr(owner,attr,value)
    owner.keyframe_insert(data_path=attr,frame=frame)


def stage_camera(scene):
    import bpy
    data=bpy.data.cameras.new("Studio_Reference_Camera")
    data.clip_start=.0001
    data.clip_end=10
    data.sensor_width=36
    camera=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(camera)
    scene.camera=camera
    camera.hide_select=True
    # Wider field for the clearance and exploded frames. The camera path and
    # focal length move together so framing remains tight at either end.
    stops=(
        (1, OPENING_POS,OPENING_TARGET,OPENING_LENS),
        (11,(.242,-.413,.166),(-.006,.004,-.007),66),
        (30,(.524,-.75,.311),(-.016,.049,-.023),64),
        (73,SPREAD_POS,SPREAD_TARGET,SPREAD_LENS),
        (1201,SPREAD_POS,SPREAD_TARGET,SPREAD_LENS),
        (1277,SPREAD_POS,SPREAD_TARGET,SPREAD_LENS),
        (1846,SPREAD_POS,SPREAD_TARGET,SPREAD_LENS),
        (1874,(.524,-.75,.311),(-.016,.049,-.023),64),
        (1901,OPENING_POS,OPENING_TARGET,OPENING_LENS),
        (1921,OPENING_POS,OPENING_TARGET,OPENING_LENS),
        (1972,(.211,-.335,.136),(.009,.023,.013),63),
        (2005,(.211,-.335,.136),(.009,.023,.013),63),
        (2050,(.27,-.204,.091),(.001,.002,.007),62),
        (2094,(.322,-.055,.051),(.001,.003,.007),63),
        (2130,(.322,-.055,.051),(.001,.003,.007),63),
        (2174,(.218,-.243,.065),(-.004,.004,.007),61),
        (2206,(.018,-.336,-.143),(-.006,.003,-.003),57),
        (2241,(-.084,-.145,-.355),(-.008,.005,-.018),61),
        (2271,(-.084,-.145,-.355),(-.008,.005,-.018),61),
        (2315,(.041,-.329,-.109),(-.005,.004,-.003),62),
        (2360,OPENING_POS,OPENING_TARGET,OPENING_LENS),
        (2581,OPENING_POS,OPENING_TARGET,OPENING_LENS),
        (2612,(.223,-.373,.148),(.013,.022,.009),58),
        (2641,(.213,-.394,.145),(.026,.021,.008),59),
        (2681,(.148,-.308,.324),(.026,.021,.006),60),
        (2702,(.207,-.365,.141),(.026,.021,.007),57),
        (2721,(.207,-.374,-.062),(.026,.021,.003),56),
        (2741,(.166,-.350,-.223),(.026,.021,.003),57),
        (2755,(.166,-.350,-.223),(.026,.021,.003),55),
        (2784,(.184,-.371,.079),(.026,.021,.008),54),
        (2821,(.126,-.391,.093),(.026,.021,.008),58),
        (2849,(.126,-.391,.093),(.026,.021,.008),58),
        (2891,(.184,-.371,.111),(.026,.021,.008),54),
        (2921,(.223,-.373,.148),(.013,.022,.009),55),
        (2951,OPENING_POS,OPENING_TARGET,OPENING_LENS),
    )
    for frame,pos,target,lens in stops:
        _key(camera,"location",pos,frame)
        _key(camera,"rotation_euler",(Vector(target)-Vector(pos)).to_track_quat("-Z","Y").to_euler(),frame)
        _key(data,"lens",lens,frame)
    for o in scene.objects:
        if not o.get("studioAsset") and o.type!="LIGHT":continue
        o.hide_select=True
        loc=o.location.copy()
        if o.type=="LIGHT":
            area=o.data
            energy,size,height=area.energy,area.size,area.size_y
        for frame,k in ((1,0),(20,.95),(28,1),(1886,1),(1901,0)):
            if o.type=="LIGHT":
                factor=1+k
                _key(o,"location",loc*factor,frame)
                _key(area,"energy",energy*factor*factor,frame)
                _key(area,"size",size*factor,frame)
                _key(area,"size_y",height*factor,frame)
            else:
                _key(o,"scale",(1+k*.8,1+k,1+k*.65),frame)
                _key(o,"location",(0,0,-.112*k),frame)
        # Sweep the infinity wall behind the moving camera. A lower key
        # illuminates the bottom plate only during the battery-door shot.
        if o.type!="LIGHT":
            for frame,delta,azimuth in ((1901,0.,0.),(2010,0.,0.),(2094,0.,1.18),(2130,0.,1.18),
                                        (2174,-.056,.44),(2206,-.138,0.),(2241,-.171,0.),
                                        (2271,-.171,0.),(2315,-.137,0.),(2360,0.,0.),
                                        (2681,0.,0.),(2701,-.014,0.),(2721,-.097,0.),
                                        (2741,-.16,0.),(2755,-.16,0.),(2784,-.065,0.),(2821,0.,0.)):
                _key(o,"location",(0,0,delta),frame)
                elevation={2206:.36,2241:1.10,2271:1.10,2315:.32,2721:.20,2741:.63,2755:.63,2784:.14}.get(frame,0.)
                _key(o,"rotation_euler",(elevation,0,azimuth),frame)
    data=bpy.data.lights.new("Studio_Access_Softbox", type="AREA")
    data.shape="RECTANGLE"
    data.size=.174
    data.size_y=.15
    light=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(light)
    light.visible_camera=False
    light.hide_select=True
    light.location=(-.173,-.144,-.205)
    light.rotation_euler=(-light.location).to_track_quat("-Z","Y").to_euler()
    light["studioRole"]="access"
    for frame,energy in ((1,0),(2174,0),(2226,27),(2284,27),(2355,0),(2700,0),(2741,14),(2755,14),(2784,0)):
        _key(data,"energy",energy,frame)
    return camera


def _set_workspace(camera):
    import bpy
    # Keep stage assets renderable while leaving the orbiting modelling view
    # uncluttered. Open in the animated camera and allow ordinary MMB orbit.
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.context.scene.objects:
        if o.get("studioAsset") or o.type=="LIGHT":
            o.hide_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!="VIEW_3D":continue
            space=area.spaces.active
            space.clip_start=.0001
            space.clip_end=10
            space.camera=camera
            space.overlay.show_overlays=False
            space.shading.type="SOLID"
            space.shading.color_type="MATERIAL"
            space.shading.light="STUDIO"
            space.shading.show_cavity=True
            space.shading.cavity_type="BOTH"
            space.shading.curvature_ridge_factor=1.35
            space.shading.curvature_valley_factor=1.15
            space.shading.show_shadows=True
            space.shading.show_specular_highlight=True
            space.region_3d.view_location=OPENING_TARGET
            space.region_3d.view_distance=.325
            space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
            space.region_3d.view_camera_zoom=17.
            space.region_3d.view_perspective="CAMERA"


def configure_source(scene):
    """Self-contained Blender playback. There is no handler or script to trust on open."""
    import bpy
    from math import radians
    from mathutils import Matrix
    from pathlib import Path
    hdr = Path(__file__).resolve().parents[2]/"public/assets/environment/studio-neutral-1k.hdr"
    if hdr.is_file():
        tree = scene.world.node_tree
        bg = tree.nodes["Background"]
        env = tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdr), check_existing=True)
        env.image.pack()
        env.image.filepath = "//environment/"+hdr.name
        env.location = (-650, 250)
        tree.links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = scene["referenceWorldStrength"]
    scene.frame_start=1
    scene.frame_end=2360
    scene.render.fps=24
    scene.render.resolution_x=1600
    scene.render.resolution_y=1200
    scene.render.resolution_percentage=100
    scene.render.engine="CYCLES"
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.filepath="//renders/Z50II-"
    scene.cycles.samples=128
    scene.cycles.preview_samples=24
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.018
    scene.cycles.use_denoising=True
    scene.unit_settings.length_unit="MILLIMETERS"
    scene.timeline_markers.clear()
    for i,title in enumerate(STEP_TITLES):
        scene.timeline_markers.new(f"{i+1:02}  {title}",frame=i*30+1)
    for frame,label in ((1201,"完整爆炸图"),(1277,"逆序复装"),(1901,"装配完成"),
                        (1921,"翻转屏与内置闪光灯"),(1981,"开屏与闪光灯"),
                        (2110,"音频与数据接口"),(2250,"电池与存储卡舱"),(2360,"闭合")):
        scene.timeline_markers.new(label,frame=frame)
    bpy.context.view_layer.update()
    parts=roots()
    for key,o in parts.items():
        # A closed pivot is a pure translation cancelled by matrix_parent_inverse.
        if o.parent:
            assert (o.parent.matrix_world @ o.matrix_parent_inverse).is_identity
        base=o.location.copy()
        released=Vector(o["explodeAxis"])*o["explodeDistance"]
        end=placement(key)
        o["presentationOffset"]=list(end)
        start=1+30*(o["step"]-1)
        back=1277+15*(40-o["step"])
        path = [released, *waypoints(key), end]
        _key(o,"location",base,start)
        for i,offset in enumerate(path):
            t = i / (len(path)-1)
            _key(o,"location",base+offset,start+12+18*t)
            _key(o,"location",base+offset,back+9*(1-t))
        _key(o,"location",base,back+15)
    # The LCD pivots as one group. The pop-up reflector revolves around the
    # metal axle with its cap, remaining independently selectable.
    lcd=bpy.data.objects["Z50II_LCD_SCREEN_PIVOT"]
    hood=parts["Z50II-06-007"]
    reflector=parts["Z50II-06-008"]
    pivot=hood.location.copy()
    arm=reflector.location.copy()-pivot
    for frame,factor in ((1921,0),(1970,1),(2005,1),(2050,0)):
        _key(lcd,"rotation_euler",(0,0,radians(-105*factor)),frame)
    for frame in list(range(1946,1971))+list(range(2005,2030)):
        x=(frame-1946)/24 if frame<2005 else (2029-frame)/24
        angle=radians(-72*x*x*(3-2*x))
        _key(hood,"rotation_euler",(angle,0,0),frame)
        _key(reflector,"rotation_euler",(angle,0,0),frame)
        _key(reflector,"location",pivot+Matrix.Rotation(angle,3,"X")@arm,frame)
    for code, start, full, hold, end in (("02-008",2050,2085,2130,2165),
                                          ("02-009",2058,2093,2138,2173),
                                          ("02-007",2194,2237,2274,2317)):
        obj=parts["Z50II-"+code]
        axis=Vector(obj["pivotAxis"])
        turn=radians(obj["openAngleDeg"])
        for frame,factor in ((start,0),(full,1),(hold,1),(end,0)):
            _key(obj,"rotation_euler",axis*(turn*factor),frame)
    from .shutter import key_shutter, FIRST
    camera=stage_camera(scene)
    key_shutter(scene, parts, camera)
    # The transverse shaft is a child of the moving sleeve. It cannot turn
    # during lateral opening or while returning to the monitor cradle.
    tilt=bpy.data.objects["Z50II_LCD_TILT_PIVOT"]
    for frame,angle in ((2581,0),(2641,-180),(2896,-180),(2951,0)):
        _key(lcd,"rotation_euler",(0,0,radians(angle)),frame)
    for frame,angle in ((2641,0),(2681,90),(2693,90),(2741,-90),(2755,-90),
                        (2821,180),(2849,180),(2891,0)):
        _key(tilt,"rotation_euler",(radians(angle),0,0),frame)
    scene.frame_end=2975
    for frame,label in ((2581,"双轴屏幕 · 侧开"),(2641,"侧开到位 · 自拍朝前"),(2681,"低机位 · 屏幕向上"),
                        (2741,"高机位 · 屏幕向下"),(2821,"屏幕朝后"),(2891,"俯仰复位"),(2951,"收回屏幕")):
        scene.timeline_markers.new(label,frame=frame)
    for owner in [*scene.objects, camera.data, *[o.data for o in scene.objects if o.type=="LIGHT"]]:
        if not owner.animation_data or not owner.animation_data.action:continue
        for curve in owner.animation_data.action.fcurves:
            for pt in curve.keyframe_points:
                if pt.co.x >= FIRST and curve.data_path=="location":
                    pt.interpolation="LINEAR"
                    continue
                pt.interpolation="BEZIER"
                if owner.get("partId") and curve.data_path=="location" and pt.co.x < 1921:
                    # Zero tangents on both sides keep the clearance segment
                    # exactly axial. One-third handles give cubic smooth-step.
                    pt.handle_left_type="FREE"
                    pt.handle_right_type="FREE"
                    keys = curve.keyframe_points
                    index = next(i for i,k in enumerate(keys) if k.co.x == pt.co.x)
                    prior = keys[max(0,index-1)].co.x
                    following = keys[min(len(keys)-1,index+1)].co.x
                    pt.handle_left = (pt.co.x-(pt.co.x-prior)/3,pt.co.y)
                    pt.handle_right = (pt.co.x+(following-pt.co.x)/3,pt.co.y)
                else:
                    pt.handle_left_type="AUTO_CLAMPED"
                    pt.handle_right_type="AUTO_CLAMPED"
            curve.update()
    scene.frame_set(1)
    _set_workspace(camera)
    guide=bpy.data.texts.new("使用说明 · Nikon Z50II")
    guide.write("Nikon Z50II · 教学用参考重建\n\n"
                "空格播放，时间轴拖动，数字键盘 0 进出摄影机视图。按 F12 渲染当前帧。\n"
                "1–1201 帧分 40 步拆解。1201 帧为完整爆炸图。1277 帧开始逆序装回。\n"
                "1901 帧完成复装。1981 帧查看开屏与弹起的闪光灯。\n"
                "2110 帧查看侧面接口。2250 帧查看电池与存储卡舱。2360 帧回到闭合姿态。\n"
                "2401–2557 帧切到焦平面快门微距慢动作。2467 帧为曝光狭缝，2558 帧回到整机。\n"
                "2581–2951 帧演示双轴翻转屏。2641 帧朝前，2681 帧朝上，2741 帧朝下，2821 帧朝后。\n"
                "快门运动仅用于说明机械原理，帘片数量、导向结构与运转时序均为教学近似。\n"
                "零件先沿各自的取出轴移动，再移入教学展示位置。展示位移不代表真实拆机行程。\n"
                "所有贴图已嵌入。内部机构及走线为工程推定。保留 Z 卡口原点，当前版本不含镜头。\n")
    return scene
