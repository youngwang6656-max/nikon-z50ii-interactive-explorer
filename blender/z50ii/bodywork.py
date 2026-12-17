"""Exterior mouldings. Coordinates are mm, X negative is the photographer's grip."""
from math import cos, pi, radians, sin, atan2
import bpy
from mathutils import Vector

from .precision import (basis, bridge_faces, button, cross_recess, indexed_head, lettering,
                        mesh_part, rect_ring, ring, rounded_outline, slab, turn)


def cut(target, cutter):
    """Bake one exact opening and discard only its now-unused construction geometry."""
    bpy.context.view_layer.update()
    op = target.modifiers.new("Through cut", "BOOLEAN")
    op.solver = "EXACT"
    op.operation = "DIFFERENCE"
    op.object = cutter
    with bpy.context.temp_override(object=target, active_object=target,
                                   selected_editable_objects=[target]):
        bpy.ops.object.modifier_apply(modifier=op.name)
    data = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if not data.users:
        bpy.data.meshes.remove(data)


def finish(obj, amount=.13, smooth=True):
    if smooth:
        obj.data.polygons.foreach_set("use_smooth", [True]*len(obj.data.polygons))
        obj.data.set_sharp_from_angle(angle=radians(38))
    mod = obj.modifiers.new("Moulded edge", "BEVEL")
    mod.width = amount * .001
    mod.segments = 3
    mod.harden_normals = True
    mod.limit_method = "ANGLE"
    return obj


def perimeter(width, height, radius, samples=10, flats=16):
    points = rounded_outline(width, height, radius, samples)
    result = []
    for i, a in enumerate(points):
        b = points[(i+1) % len(points)]
        n = flats if (i+1) % (samples+1) == 0 else 1
        result.extend(((a[0]*(n-j)+b[0]*j)/n, (a[1]*(n-j)+b[1]*j)/n) for j in range(n))
    return result


def stacked(name, sections, parent, material, *, collection=None, pivot=(0,0,0), smooth=True,
            caps=True, wrap=False, bevel=0):
    n = len(sections[0])
    assert all(len(s) == n for s in sections)
    obj = mesh_part(name, [p for section in sections for p in section],
                    bridge_faces(n, len(sections), wrap=wrap, cap=caps), parent,
                    material, collection=collection, origin=pivot, smooth=smooth, bevel=bevel)
    if caps:
        obj.data.polygons[-1].use_smooth = obj.data.polygons[-2].use_smooth = False
    return obj


def deck(name, levels, parent, material, *, collection=None, bevel=0, smooth=True, pivot=None):
    sections = [[(cx+x, cy+y,z) for x,y in rounded_outline(w,h,r,10)]
                for z,cx,cy,w,h,r in levels]
    return stacked(name, sections, parent, material, collection=collection, smooth=smooth,
                   bevel=bevel, pivot=pivot or (levels[0][1],levels[0][2],(levels[0][0]+levels[-1][0])*.5))


def front_body(collection):
    # Build a continuous face. The old battery/connector service paths were
    # swept through the front surface as well as through the relevant edge.
    perimeter_points = [(u-.75, v-1.0) for u,v in perimeter(110.30,73.45,4.0,12,34)]
    rays = [atan2(z,x) for x,z in perimeter_points]
    sections = [
        [(x, .88, z) for x,z in perimeter_points],
        [(x, .28, z) for x,z in perimeter_points],
        [(x*.998, -.11, z*.998) for x,z in perimeter_points],
        [(x*.993, -.35, z*.993) for x,z in perimeter_points],
        [(x*.987, -.49, z*.986) for x,z in perimeter_points],
        [(x*.981, -.53, z*.98) for x,z in perimeter_points],
    ]
    for r,y in ((34.98,-.53),(34.68,-.65),(34.16,-1.03),(33.6,-1.23),(33.06,-1.23),(33.06,.88)):
        sections.append([(r*cos(a),y,r*sin(a)) for a in rays])
    front = stacked("Z50II-02-001_front_shell", sections, None, "grip_rubber", collection=collection,
                    caps=False, wrap=True)
    # The function keys follow the mount radius. Each bore cuts through the
    # shell at its own local rotation, rather than through the optical opening.
    buttons = []
    for pid,name,x,z,w,h,angle in (
        (16,"fn1",-37.45,-2.45,3.42,8.04,6),
        (17,"fn2",-31.82,-19.87,3.36,7.53,33),
        (18,"lens_release",38.83,.0,5.45,11.70,-2),
    ):
        cut(front, slab("Bore", (x,0,z),w+.19,h+.18,6,w*.46,None,"body_black",collection=collection,angle=angle))
        seat = rect_ring("Z50II_"+name+("_pill_seat" if pid!=18 else "_seat"),(x,-1.17,z),
                         (w+2.68,h+2.6,w*.59),(w+.20,h+.21,w*.45),1.70,front,"body_black",
                         angle=angle,bevel=.098)
        rect_ring("Z50II_"+name+"_shadow",(x,-2.024,z),
                  (w+1.32,h+1.32,w*.47),(w+.13,h+.13,w*.45),.085,front,"stray_light_trap",
                  angle=angle,bevel=.034)
        cap=slab(f"Z50II-02-{pid:03d}_{name}_button",(x,-1.55,z),w,h,2.85,w*.44,None,
                 "button_black", angle=angle,collection=collection, bevel=.46,segments=10)
        slab("Z50II_"+name+"_crown",(x,-3.01,z),w-.60,h-.65,.18,w*.4,cap,
             "release_satin" if pid==18 else "dial_black",angle=angle,bevel=.08)
        if pid==18:
            for i in range(3):
                slab(f"Z50II_release_rib_{i}",(x+i*.83-.83,-3.14,z),.21,7.6,.12,.10,cap,
                     "button_black",angle=angle,bevel=.045,segments=3)
        buttons.append(cap)
    finish(front,.10)

    # Separated raised pads carry the actual flange. Keep them under the return
    # lip so the silver bearing face is never duplicated by a second front ring.
    for i, a in enumerate((125,55,305,235),1):
        seat=slab("Z50II_mount_interface_lip" if i==1 else f"Z50II_mount_recessed_seat_{i}",
                  (36*cos(radians(a)),1.25,36*sin(radians(a))),3,5.1,.95,.56,front,
                  "body_black",angle=a,bevel=.14)
        seat["mountRole"]="recessed_seat"
        seat["continuousRing"]=False
    turn("Z50II_flange_body_bead",((33.01,.91),(34.93,.54),(34.56,.84),(33.88,1.53),(33.21,1.66),(33.01,1.55)),
         (0,0,0),front,"button_black",n=184)
    ring("Z50II_flange_outer_reveal",(0,-1.615,0),33.06,33.3,.16,front,"stray_light_trap",n=168)
    slab("Z50II_lens_registration_mark",(24.3,-1.875,24.87),.99,3.21,.48,.475,front,
         "silk_white",angle=-43,bevel=.135)
    # Slim sculpted escutcheon follows the two function switches.
    surround=turn("Z50II_Fn_surround",((34.08,.61),(38.9,.46),(39.08,.84),(38.72,1.32),(34.1,1.34)),
         (0,0,0),front,"body_black",start=177,sweep=46,n=52)
    for x,z,w,h,a in ((-37.45,-2.45,3.8,8.46,6),(-31.82,-19.87,3.7,7.94,33)):
        cut(surround,slab("Keyway",(x,0,z),w,h,5,w*.42,None,"body_black",collection=collection,angle=a))
    finish(surround,.065)
    for i,(x,z,ang) in enumerate(((-36.1,-9.02,15),(-34.48,-13.47,22)),1):
        lettering(f"Z50II_Fn{i}_legend",f"Fn{i}",(x,-1.53,z),3.68,1.56,front,angle=ang)
    slab("Z50II_Fn_tactile_separator",(-35.42,-1.59,-11.33),4.52,.73,.66,.33,front,
         "dial_black",angle=18,bevel=.18)

    # Edge returns have separate real service openings. The bottom edge remains
    # open at the grip for the battery and removable memory card.
    for name,w,x in (("index",14.21,-8.67),("port",43.55,31.52)):
        skirt=slab("Z50II_skirt_"+name,(x,16.12,-37.16),w,32.1,1.14,.52,front,"body_black",face="top")
        for cx in ((-10.,) if name=="index" else (12.,)):
            cut(skirt,button("Socket bore",(cx,14,-37),1.13,6,None,
                             "body_black",face="top",collection=collection))
        finish(skirt,.14)
    # Split the underside around the tripod socket. This bridge lies flush
    # on the removable sole and can drop past the insert before the front moves.
    slab("Z50II_chute_apron",(-34,1.21,-36.7),36,3.24,2.0,.75,front,"body_black",face="top",bevel=.24)
    slab("Z50II_chute_rear_lip",(-33.44,32.55,-37.17),34.23,1.34,1.17,.41,front,"body_black",
         face="top",bevel=.20)
    for n,z,h in (("upper",26.94,15.08),("lower",-30.14,14.3)):
        slab(f"Z50II_port_cheek_{n}",(53.82,16.72,z),32.67,h,.84,.38,front,"body_black",
             face="right",bevel=.14)
    slab("Z50II_display_hinge_pocket_reveal",(45.34,29.4,-4),5.0,22.0,1.12,.37,front,
         "body_black",face="right",bevel=.12)
    # Printed insert and TPE boundary strip below the upper housing.
    for x, side, w, sign in ((-32.78, "grip", 20.78, -1),(37.07, "port", 34.18, 1)):
        patch=slab("Z50II_shoulder_skin_"+side,(x,-.758,28.09),w,14.88,.62,1.21,front,
                   "body_black")
        cut(patch,button("Flange shoulder trim",(0,0,0),34.38,9,None,"body_black",collection=collection,n=128))
        finish(patch,.16)
    lettering("Z50II_Z_shadow","Z",(-31.66,-1.11,28.5),6.07,5.2,front,italic=True,material="stray_light_trap")
    lettering("Z50II_Z_outline","Z",(-31.66,-1.15,28.5),5.57,4.69,front,italic=True,material="silk_grey")
    lettering("Z50II_Z_insert","Z",(-31.66,-1.19,28.5),4.89,4.26,front,italic=True,material="dark_anodized")
    ring("Z50II_AF_recess",(-38.41,-1.22,28.61),1.52,2.20,.48,front,"button_black",n=48,bevel=.09)
    button("Z50II_AF_assist",(-38.41,-1.39,28.61),1.51,.53,front,"display_glass",bevel=.23)
    ring("Z50II_AF_fresnel",(-38.41,-1.649,28.61),.86,.94,.032,front,"dark_anodized",n=36)
    slab("Z50II_REC_window",(43.45,-1.126,33.04),1.85,4.8,.282,.89,front,"silk_grey",bevel=.12)
    return front, *buttons


# z, centre X, front and rear Y, half-width, roundness exponent.
GRIP_STATIONS = (
    (-39.96,-55.91,-28.41,1.02,12.53,3.12),
    (-39.44,-56.13,-29.33,1.09,13.44,3.12),
    (-38.27,-56.25,-30.02,1.14,13.87,3.09),
    (-36.62,-56.39,-30.33,1.17,13.96,3.05),
    (-31,-56.53,-30.79,1.33,13.99,3.03),
    (-22,-56.74,-31.32,1.45,13.96,2.94),
    (-12,-56.86,-31.64,1.62,13.87,2.93),
    (-2,-57.02,-31.8,1.80,13.74,2.88),
    (4,-57.07,-31.91,1.93,13.67,2.80),
    (10,-57.05,-32.12,2.06,13.64,2.67),
    (15,-56.74,-32.15,2.16,13.84,2.68),
    (18,-56.42,-31.58,2.29,13.98,2.7),
    (19.48,-56.20,-30.83,2.38,14.03,2.74),
    (20.7,-56.09,-29.15,2.44,14.0,2.79),
    (21.57,-56.02,-28.71,2.48,13.83,2.81),
    (22.52,-55.94,-28.62,2.51,13.78,2.80),
    (27,-55.51,-28.47,2.52,13.47,2.72),
    (30,-55.37,-28.45,2.53,13.16,2.66),
    (32,-55.23,-28.34,2.55,12.86,2.62),
)


def grip_shape(station, angle, inset=0):
    z,cx,ya,yb,rx,p = station
    cy,ry=(ya+yb)*.5,(yb-ya)*.5
    c,s=cos(angle),sin(angle)
    r=(abs(c)**p+abs(s)**p)**(-1/p)
    return Vector((cx+c*r*(rx-inset),cy+s*r*(ry-inset),z))


def sculpt_grip(collection):
    # Move smoothly around the grip in the XY plane. A return on the finger
    # side and a shorter palm return leave a cavity for the cast skeleton.
    n = 96
    def loop(station, inset):
        return [grip_shape(station,2*pi*i/n,inset) for i in range(n)]
    skin = GRIP_STATIONS[3:]
    sections=[loop(s,0) for s in skin]+[loop(s,1.52) for s in reversed(skin)]
    grip=stacked("Z50II-02-002_grip_rubber",sections,None,"grip_rubber",caps=False,wrap=True,
                 collection=collection,pivot=(-56.25,-14.5,-2.0))
    # The inner bridge slides past the grip skeleton.
    cut(grip,slab("Cage return slot",(-56.5,4,-3),18.8,56,24,1.4,
                  None,"body_black",collection=collection))
    cut(grip,slab("Grip wheel slot",(-53.33,-28.24,26.65),17.45,4.57,14.21,1.45,None,
                  "body_black",collection=collection))
    finish(grip,.085)
    # Separate base trim and cap are part of the grip's removable skin.
    shoe = ((-40.13,-55.84,-28.25,1.,12.20,3.14), *GRIP_STATIONS[:3],
            (-36.76,-56.36,-30.29,1.15,13.91,3.06))
    stacked("Z50II_grip_heel", [loop(s,0) for s in shoe],
            grip,"body_black",bevel=.092,pivot=(-56.15,-14.0,-38.5))
    # A recessed lip lies behind the seam. It does not coincide with either
    # skin, even when viewed straight on or from below at maximum zoom.
    lip = [loop((z,*GRIP_STATIONS[3][1:]), r)
           for z,r in ((-36.88,.24),(-36.54,.24),(-36.54,1.26),(-36.88,1.26))]
    stacked("Z50II_heel_reveal",lip,grip,"stray_light_trap",wrap=True,caps=False,
            pivot=(-56.35,-14.53,-36.70))
    # Pressure ridge and overhanging control shroud taper into the handgrip.
    shroud = deck("Z50II_grip_control_shroud",(
        (20.33,-55.52,-13.54,28.58,33.23,10.4),
        (21.17,-55.42,-13.81,29.41,34.26,10.15),
        (22.56,-55.42,-14.17,29.63,35.51,10.43),
        (25.42,-55.38,-14.49,29.34,36.08,10.86),
        (28.57,-55.17,-14.50,28.58,36.11,11.24),
        (31.04,-54.91,-14.31,27.87,35.51,11.33),
        (32.63,-54.55,-14.13,27.41,34.65,11.29),
        (34.44,-54.27,-13.91,26.91,33.97,10.96),
        (35.66,-54.08,-13.65,26.42,33.30,10.67),
        (36.16,-54.01,-13.43,25.94,32.89,10.53),
        (36.31,-54.01,-13.43,25.11,32.19,10.38)),
        grip,"body_black")
    cut(shroud,slab("Command wheel pocket",(-53.33,-26.44,26.65),18.15,5.55,22.57,1.48,
                    None,"body_black",collection=collection))
    cut(shroud,button("Switch pocket",(-53.52,-19.13,36.51),8.62,3.04,None,"body_black",
                      face="top",collection=collection,n=72))
    finish(shroud,.15)
    slab("Z50II_front_wheel_liner",(-53.33,-15.46,26.65),18.41,5.69,.70,1.75,grip,
         "stray_light_trap",bevel=.1)
    ring("Z50II_shutter_power_receiving_seat",(-53.52,-19.13,35.50),4.44,8.57,.97,grip,
         "dark_anodized",face="top",n=88,bevel=.12)
    button("Z50II_shutter_power_seat_floor",(-53.52,-19.13,35.39),4.42,.75,grip,
           "stray_light_trap",face="top")
    # The red accent is a curved insert that wraps around the rounded outer
    # shoulder, rising toward the command wheel and tapering at both ends.
    stripe=[]
    for i in range(35):
        f=i/34
        a=radians(179+91*f)
        x=-59.65+10.77*cos(a)
        y=-21.31+10.70*sin(a)
        z=21.80+.77*sin(f*pi)-.34*f
        h=(.07+1.24*sin(pi*f)**.69)*(1.0-.28*f)
        stripe.append([(x-.35*cos(a),y-.35*sin(a),z-h),(x-.30*cos(a),y-.30*sin(a),z+h),
                       (x+.14*cos(a),y+.14*sin(a),z+.99*h),(x+.22*cos(a),y+.22*sin(a),z-.98*h)])
    stacked("Z50II_grip_red_inlay",stripe,grip,"red_accent",bevel=.036)
    # Unbroken inner finger groove. Grip-to-shell joints are hidden beneath it.
    slab("Z50II_finger_channel",(-46.75,-.59,-6),9.6,58.98,4.3,2.08,grip,
         "grip_rubber",bevel=.71)
    return grip


def ridged_wheel(name, center, radius, depth, teeth, collection, *, diamonds=False):
    x,y,z=center
    n=teeth*(2 if diamonds else 4)
    levels=8 if diamonds else 1
    sections=[]
    for k in range(levels+1):
        row=[]
        for i in range(n):
            a=2*pi*i/n
            offset=(.24 if (i+k)%2 else -.11) if diamonds else ((.03,.26,.26,.03)[i%4])
            r=radius+offset
            row.append((x+r*cos(a),y+r*sin(a),z+depth*(k/levels-.5)))
        sections.append(row)
    wheel=stacked(name,sections,None,"dial_black",collection=collection,smooth=False,pivot=center)
    if diamonds:
        # Split the alternating grid along the tooth ridges for crisp
        # cross-hatched diamond facets wrapping the circular control.
        import bmesh
        m=bmesh.new()
        m.from_mesh(wheel.data)
        bmesh.ops.triangulate(m,faces=[f for f in m.faces if len(f.verts)==4],quad_method='SHORT_EDGE')
        m.to_mesh(wheel.data)
        m.free()
    else:
        finish(wheel,.031,False)
    wheel["knurlCount"]=teeth
    return wheel


def grip_controls(grip, collection):
    key=(-53.52,-19.13)
    shutter=button("Z50II-02-010_shutter_button",(*key,37.9),4.97,2.12,None,"release_satin",
                   face="top",n=80,collection=collection,bevel=.63)
    button("Z50II_shutter_crown",(*key,38.93),4.12,.19,shutter,"release_satin",
           face="top",n=72,bevel=.088)
    collar=turn("Z50II-02-011_power_collar",((5.04,.0),(8.33,.0),(8.41,.09),(8.41,.72),(8.16,1.2),
                (6.16,1.74),(5.35,1.78),(5.04,1.52)), (*key,36.07),None,"dial_black",
                face="top",collection=collection,n=88, pivot=(*key,36.93))
    ring("Z50II_power_gloss_lip",(*key,37.79),5.05,5.57,.23,collar,"stray_light_trap",
         n=80,face="top",bevel=.08)
    slab("Z50II_power_collar_lever",(-53.66,-27.37,37.58),4.14,4.52,1.87,.64,collar,
         "button_black",face="top",bevel=.34)
    for i in range(4):
        slab(f"Z50II_lever_grip_{i}",(-54.89+i*.82,-27.63,38.51),.383,3.35,.40,.17,collar,
             "dial_black",face="top",bevel=.125,segments=3)
    for t,ang in (("OFF",89),("ON",127)):
        a=radians(ang)
        lettering("Z50II_power_"+t,t,(key[0]+7.40*cos(a),key[1]+7.40*sin(a),37.625),
                  3.42 if t=="OFF" else 2.40,1.17,collar,face="top",angle=ang+90)
    slab("Z50II_switch_index",(-59.48,-14.73,37.62),.23,1.27,.082,.09,collar,
         "silk_white",face="top",angle=53,bevel=.025)
    slab("Z50II_power_mark",(-61.46,-13.08,36.4),.51,1.57,.18,.18,grip,
         "silk_white",face="top",angle=53,bevel=.04)
    # The vertical-axis wheel is exposed along the downward-sloping front face.
    wheel=ridged_wheel("Z50II-02-012_front_command_dial",(-53.33,-24.50,26.65),8.2,3.63,68,collection)
    ring("Z50II_front_dial_end",(-53.33,-24.50,28.47),7.38,8.22,.31,wheel,
         "dark_anodized",face="top",n=76,bevel=.08)
    for index,(x,label) in enumerate(((-62.42,"comp"),(-53.93,"ISO"),(-45.79,"REC"))):
        y=-6.91
        ring(f"Z50II_{label}_rim",(x,y,36.49),2.78,3.49,.58,grip,"dark_anodized",face="top",
             n=52,bevel=.19)
        button(f"Z50II_{label}_button",(x,y,36.91),2.70,1.46,grip,"button_black",face="top",bevel=.45)
        if label=="REC":
            button("Z50II_REC_dot",(x,y,37.679),.93,.112,grip,"red_accent",face="top",bevel=.045)
            ring("Z50II_REC_edge",(x,y,37.68),.90,1.05,.06,grip,"silk_grey",face="top")
        elif label=="ISO":
            lettering("Z50II_Decal_ISO","ISO",(x,y,37.69),3.79,1.53,grip,face="top",angle=180)
        else:
            rect_ring("Z50II_comp_box",(x,y,37.68),(2.97,2.68,.23),(2.61,2.31,.14),.045,grip,
                      "silk_white",face="top",segments=3)
            slab("Z50II_comp_diagonal",(x,y,37.685),3.64,.17,.043,.045,grip,
                 "silk_white",face="top",angle=41,segments=2)
            for i,t in enumerate(("+","−")):
                lettering(f"Z50II_comp_{i}",t,(x+.59-i*1.20,y-.51+i*1.05,37.69),.94,
                          .90 if i==0 else .18,grip,face="top")
    return shutter, collar, wheel


def _flash_release(shell):
    # Surface tangent of the right-hand flank of the prism moulding. The
    # recessed slot and lightning mark stay with the fixed saddle on opening.
    u=Vector((-.057,1.,0)).normalized()
    v=Vector((-.567,-.0323,1.)).normalized()
    w=u.cross(v).normalized()
    uv=(u,v)
    c=Vector((19.67,16.06,42.42))
    slab("Z50II_flash_slide_channel",c+w*.015,10.46,3.74,.46,1.74,shell,
         "stray_light_trap",face=uv,bevel=.095)
    rect_ring("Z50II_flash_slide_rim",c+w*.046,(10.94,4.15,1.975),(10.23,3.41,1.61),
              .50,shell,"body_black",face=uv,bevel=.085)
    slider=c+u*.91+w*.519
    slab("Z50II_flash_release",slider,7.84,2.93,.70,1.39,shell,"button_black",face=uv,bevel=.18)
    for i in range(5):
        slab(f"Z50II_flash_rib_{i}",slider+u*(.39+.61*i)+w*.43,.33,2.26,.382,.154,
             shell,"dark_anodized",face=uv,segments=4,bevel=.085)
    # Triangle pressed into the nose of the slide, pointing forwards.
    slab("Z50II_flash_direction",slider-u*2.38+w*.365,1,1,.065,0,shell,"silk_grey",
         face=uv,outline=[(-.56,0),(.40,-.61),(.40,.61)])
    # The symbol follows the steeper part of the crown near the eyepiece.
    face=((-.136,1,0),(-.54,-.0734,1))
    ref=Vector((19.12,23.72,42.43))
    ux,vx,n=basis(face)
    slab("Z50II_flash_mark",ref+n*.145,1.92,2.51,.072,0,shell,"silk_white",face=face,
         outline=[(-.32,1.14),(-1,-.11),(-.04,-.11),(-.56,-1.31),
                  (.95,.32),(-.19,.32),(.61,1.14)])
    for i,a in enumerate((-47,0,47)):
        slab(f"Z50II_flash_ray_{i}",ref+ux*(1.27+.27*cos(radians(a)))+vx*(1.05*sin(radians(a)))+n*.145,
             .695,.20,.065,.085,shell,"silk_white",face=face,angle=a,segments=2)


def top_assembly(collection):
    # Recessed central saddle. The control PCB sits under the shoulder, with
    # two separate landing surfaces on either side of the finder.
    shell=deck("Z50II-02-003_top_shell",(
        (33.52,-42.92,16.20,49.11,33.35,4.43),
        (34.26,-42.84,16.20,48.79,33.34,4.72),
        (36.78,-42.50,16.20,47.82,32.92,4.92),
        (37.34,-42.39,16.20,47.01,32.15,5.04)),None,"body_black",collection=collection)
    cut(shell, slab("Grip joint",(-54.24,-1.355,35),28.88,10.01,8.84,3.48,None,
                    "body_black",face="top",collection=collection))
    cut(shell,button("Upper drive relief",(-48,31,34.5),1.13,9,None,"body_black",collection=collection))
    # A thin crown bridges the joint, remaining clear of the raised controls.
    # It leaves the top cover before the grip is pulled towards the front.
    slab("Z50II_top_shoulder_joint",(-53.60,2.16,36.843),28.90,4.39,.961,1.32,
         shell,"body_black",face="top",bevel=.224)
    lh=deck("Z50II_LH_shoulder",(
        (33.14,36.42,16.13,35.85,33.64,4.43),
        (34.63,36.36,16.13,35.54,33.61,4.65),
        (36.92,36.21,16.13,34.88,33.12,4.90),
        (37.33,36.21,16.13,34.20,32.56,4.99)),shell,"body_black")
    cut(lh,button("Upper drive relief",(48,31,34.5),1.13,9,None,"body_black",collection=collection))
    # A fixed brow shades the mount and supports the stowed pop-up flash.
    deck("Z50II_prism_brow",(
        (33.47,.0,-.47,45.21,4.74,1.96),
        (34.93,.0,-1.22,44.86,6.74,2.21),
        (36.44,.0,-2.6,43.15,10.08,2.37),
        (37.71,.0,-3.99,41.88,13.19,2.45),
        (38.35,.0,-4.03,40.68,13.12,2.52)),shell,"body_black",bevel=.18)
    slab("Z50II_finder_pan",(.0,6.33,37.15),40.43,13.33,1.87,2.43,shell,
         "body_black",face="top",bevel=.32)
    # The crown is a hollow smooth arch with a flat upper deck. Width changes
    # continuously along Y. Its inner wall clears the independently moving EVF.
    def section(y,width,top):
        pts=[]
        for sign in (-1,1):
            coords=[]
            for i in range(30):
                t=i/29
                x=width*.5 - (width*.5-14.236)*(.94*t+.06*t*t)
                z=37.37+(top-37.37-2.85)*t
                coords.append((sign*x,y,z))
            for i in range(1,17):
                a=radians(30+60*i/16)
                coords.append((sign*(9.30+5.70*cos(a)),y,top-5.7+5.7*sin(a)))
            coords.extend([(sign*x,y,top) for x in (9,7,5,3,1)])
            pts.extend(coords if sign<0 else reversed(coords))
        inner=[(x*.935,y,z-1.66*(1-.48*max(0,(abs(x)-10)/11))) for x,_,z in pts]
        # A clockwise XZ perimeter faces +Y.
        return pts+list(reversed(inner))
    sections=[section(*q) for q in ((8.92,45.28,54.18),(9.62,45.32,54.29),(12.5,45.31,54.54),
                                    (19.0,44.64,54.81),(26.0,42.4,54.65),(31.6,40.77,54.36),
                                    (32.84,40.12,54.23))]
    evf=stacked("Z50II_evf_housing",sections,shell,"body_black",bevel=.132)
    evf["hollowArch"]=True
    evf["wallThicknessMm"]=1.7
    _flash_release(shell)
    slab("Z50II_lamp_well_back",(.0,9.90,45.1),31.8,17.5,1.28,2.0,shell,
         "stray_light_trap",bevel=.29)
    slab("Z50II_hot_shoe_land",(0,21.2,54.22),23.91,21.53,2.12,1.39,shell,
         "body_black",face="top",bevel=.32)
    rect_ring("Z50II_shoe_gasket",(0,21.4,55.32),(22.84,20.45,1.1),(19.11,17.5,.65),
              .28,shell,"stray_light_trap",face="top",bevel=.08)

    # Daylight gap at the rear under the optical tunnel, with clearances for
    # both the upper antenna route and the rotating display assembly.
    slab("Z50II_finder_low_wall",(0,31.82,31.16),40.1,8.09,1.38,.72,shell,"button_black",bevel=.22)
    for s in (-1,1):
        slab(f"Z50II_finder_saddle_{s}",(s*19.92,20.30,35.51),6.14,25.31,3.18,1.15,
             shell,"body_black",face="top",bevel=.33)
    # Two separate stereo microphone inlets sit ahead of the prism flanks.
    for side in (-1,1):
        x=side*23.85
        for k in range(3):
            y=5.04+.86*k
            cut(shell if side<0 else lh,
                button("Mic bore",(x,y,37.4),.302,1.22,None,"body_black",
                       face="top",collection=collection,n=16))
            button(f"Z50II_mic_port_{side}_{k}",(x,y,36.972),.298,.073,shell,
                   "stray_light_trap",face="top",n=16)
            ring(f"Z50II_mic_rim_{side}_{k}",(x,y,37.31),.29,.397,.089,shell,
                 "dark_anodized",face="top",n=20,bevel=.023)
    finish(shell,.16)
    finish(lh,.14)
    # Speaker grille, top model badge and focal-plane symbol.
    for i,(dx,dy) in enumerate([(0.,0.)]+[(1.64*cos(a*pi/3),1.64*sin(a*pi/3)) for a in range(6)]):
        x,y=42.52+dx,14.15+dy
        ring(f"Z50II_speaker_bevel_{i}",(x,y,37.35),.374,.49,.079,shell,"button_black",face="top",n=24)
        button(f"Z50II_speaker_port_{i}",(x,y,37.375),.37,.067,shell,"stray_light_trap",face="top",n=24)
    ring("Z50II_focal_symbol",(42.52,8.22,37.38),.76,1.01,.07,shell,"stray_light_trap",face="top",n=32)
    slab("Z50II_focal_line",(42.52,8.22,37.39),4.23,.21,.068,.064,shell,"stray_light_trap",face="top",segments=2)
    lettering("Z50II_shoulder_Z","Z",(45.26,21.95,37.398),4.68,3.82,shell,face="top",
              angle=180,bold=False,italic=True)
    lettering("Z50II_Decal_Z50II","50II",(39.14,22.42,37.398),6.68,2.27,shell,face="top",angle=180,bold=False)
    slab("Z50II_record_tally_light",(43.45,2.92,37.40),1.79,4.2,.21,.86,shell,"silk_grey",face="top",bevel=.081)
    return shell


def top_controls(shell, collection):
    # Transform the printed legends by 180° for reading from behind the body.
    mx,my=-34.88,16.64
    ring("Z50II_mode_dial_step",(mx,my,37.83),5.92,10.11,.95,shell,"button_black",face="top",n=88,bevel=.24)
    mode=ridged_wheel("Z50II-02-014_mode_dial",(mx,my,40.61),9.98,4.47,68,collection,diamonds=True)
    button("Z50II_mode_dial_face",(mx,my,42.94),9.74,.32,mode,"dial_black",face="top",n=104,bevel=.12)
    ring("Z50II_mode_dial_groove",(mx,my,43.14),4.5,5.0,.14,mode,"stray_light_trap",face="top",n=72,bevel=.04)
    button("Z50II_mode_dial_center",(mx,my,43.18),4.51,.35,mode,"button_black",face="top",n=68,bevel=.15)
    slab("Z50II_mode_index_hand",(mx+2.01,my,43.39),3.45,.31,.08,.12,mode,"silk_white",face="top",segments=4)
    for i,(label,deg) in enumerate((("AUTO",0),("P",-39),("S",-78),("A",-117),("M",-156),
                                     ("U3",-196),("U2",-236),("U1",-276),("SCN",-317))):
        r=7.44
        x,y=mx+r*cos(radians(deg)),my+r*sin(radians(deg))
        width=1.86 if len(label)==1 else (3.08 if len(label)==2 else 4.21)
        height=1.97 if len(label)==1 else 1.39
        lettering("Z50II_Decal_MODE" if i==0 else "Z50II_dial_legend_"+label,label,(x,y,43.155),
                  width,height,mode,face="top",angle=(180 if i==0 else deg+90),
                  material="mode_green" if not i else "silk_white")
    # A narrow fixed index belongs to the top plate and stays when the dial lifts off.
    slab("Z50II_mode_pointer",(-23.89,my,37.88),1.12,2.15,1.52,.28,shell,"stray_light_trap",
         face="top",bevel=.14)
    slab("Z50II_mode_pointer_line",(-23.89,my,38.67),.81,.28,.07,.08,shell,"silk_grey",face="top")
    x,y=-58.26,23.81
    rear=ridged_wheel("Z50II-02-013_rear_command_dial",(x,y,38.49),8.43,2.25,76,collection)
    ring("Z50II_main_command_shroud",(x,y,37.44),5.4,8.89,.41,shell,"button_black",face="top",n=80,bevel=.17)
    button("Z50II_rear_dial_disk",(x,y,39.74),7.89,.56,rear,"dark_anodized",face="top",n=76,bevel=.18)
    selector=slab("Z50II-02-015_photo_video_selector",(-47.51,16.6,38.17),4.04,3.96,1.26,.77,None,
                  "button_black",face="top",collection=collection,bevel=.21)
    slab("Z50II_photo_video_selector_lever",(-47.48,16.61,39.08),3.88,2.25,.94,.43,selector,
         "dial_black",face="top",bevel=.14)
    slab("Z50II_photo_video_indicator",(-47.56,16.61,39.57),3.05,.41,.08,.10,selector,"silk_grey",face="top")
    rect_ring("Z50II_photo_icon",(-51.65,16.69,37.407),(2.76,1.93,.34),(1.51,1.32,.64),.10,shell,
              "silk_white",face="top",segments=5)
    slab("Z50II_camera_icon_prism",(-51.65,15.63,37.4),1.39,.67,.09,.22,shell,"silk_white",face="top",segments=3)
    slab("Z50II_video_icon",(-49.06,24.12,37.41),1.75,1.4,.12,.19,shell,"silk_white",face="top")
    slab("Z50II_video_lens",(-47.7,24.12,37.41),.7,1.32,.12,.13,shell,"silk_white",face="top")
    px,py=-51.2,8.02
    ring("Z50II_Picture_Control_rim",(px,py,37.58),3.39,4.18,.68,shell,"button_black",face="top",bevel=.19,n=60)
    button("Z50II_Picture_Control_key",(px,py,37.97),3.27,1.17,shell,"dial_black",face="top",bevel=.36)
    rect_ring("Z50II_Picture_Control_icon",(px,py,38.59),(3.56,2.53,.32),(3.12,2.09,.24),
              .044,shell,"silk_white",face="top")
    for i in range(3):
        slab(f"Z50II_Picture_Control_line_{i}",(px+i*.78-.78,py+.27-i*.11,38.59),
             .35,1.26-i*.21,.05,.11,shell,"silk_white",face="top",segments=2)
    return rear, mode, selector


def side_covers(collection):
    # The right cover is a curved sidewall with returns on its front and rear.
    # Its inner edge stops before the power board removal corridor.
    sections=[]
    for y,delta in ((1.52,.06),(2.1,0),(4.3,-.07),(12,-.1),(21,.03),(28,.28),(30.13,.58)):
        pts=[(-68.56,-37.6),(-68.87,-37.6),(-69.03,-37.33),(-69.16,-36.33),(-69.23,-34.51),
             (-69.24,-30),(-69.37,-17),(-69.42,-3),(-69.59,12),(-69.54,20),
             (-69.39,25),(-69.12,28.84),(-68.63,31.2),(-67.92,32.32),(-66.9,32.72),
             (-65.55,32.91),(-63.2,32.91),(-57.0,32.91),(-54.2,32.91)]
        outline=[(x+delta,y,z) for x,z in pts]+[(x+delta+1.12,y,z-(1.29 if z>31 else -1.29 if z<-31 else 0))
            for x,z in reversed(pts)]
        sections.append(outline)
    right=stacked("Z50II-02-006_right_grip_cover",sections,None,"grip_rubber",collection=collection,
                  pivot=(-66,15,0),bevel=.19)
    slab("Z50II_grip_spine",(-68.28,.72,-4.84),7.04,63.70,2.80,1.23,right,"grip_rubber",
         face="left",bevel=.96)
    slab("Z50II_grip_upper_welt",(-67.45,15.62,27.61),28.49,10.51,3.82,2.37,right,"body_black",
         face="left",bevel=.81)
    slab("Z50II_grip_underside_lip",(-67.81,16.31,-36.91),1.35,28.41,1.5,.68,right,"body_black",
         face="top",bevel=.41)
    # Separate support membrane, visible after removing the external rubber skin.
    slab("Z50II_grip_return_web",(-61.96,1.26,-2.69),14.05,69.75,1.54,2.40,right,"grip_rubber",bevel=.44)
    left=slab("Z50II-02-005_left_side_cover",(55.17,15.9,-2.12),32.44,69.40,1.70,
              3.71,None,"body_black",face="right",collection=collection)
    for z,h in ((10,16.44),(-10.32,17.17)):
        cut(left,slab("Door opening",(55.2,16.4,z),14.82,h,8,.91,None,"body_black",
                      face="right",collection=collection))
    finish(left,.25)
    # Rounded front quarter and under-door stepped lip. The bores remain
    # open, providing access to the independent I/O board and connectors.
    slab("Z50II_connector_cheek",(54.06,.54,-1.5),3.84,68.62,2.67,1.26,left,
         "grip_rubber",face="right",bevel=.52)
    for k,(y,w,z,h) in enumerate(((4.75,7.91,-8.1,55.55),(27.43,7.16,-8.18,55.49),
                                   (16.26,18.0,-27.74,15.79))):
        slab(f"Z50II_side_TPE_{k}",(56.05,y,z),w,h,.51,1.21,left,"grip_rubber",face="right",bevel=.23)
    slab("Z50II_upper_shoulder_cap",(55.55,15.80,27.85),30.86,14.75,1.81,3.06,left,
         "body_black",face="right",bevel=.51)
    # Inner escutcheons close the gap to the edge PCB. Each connector has
    # its own cut-through aperture. The gasket clears the extraction axis.
    for tag,z,h in (("audio",10.,16.63),("data",-10.32,17.36)):
        shield=slab("Z50II_recess_"+tag,(55.404,16.4,z),15.0,h,.294,.897,left,
                    "button_black",face="right")
        if tag=="audio":
            for zc in (13.57,6.51):
                cut(shield,button("Audio aperture",(55.4,16.41,zc),3.10,2.,None,
                                  "button_black",face="right",collection=collection,n=44))
                ring(f"Z50II_recess_bead_{zc}",(55.51,16.41,zc),3.10,3.43,.122,
                     left,"dark_anodized",face="right",n=40,bevel=.029)
            lettering("Z50II_audio_MIC","MIC",(55.568,21.2,13.54),2.27,1.17,
                      left,face="right",material="silk_grey",bold=False)
            lettering("Z50II_audio_OUT","OUT",(55.568,21.2,6.55),2.27,1.17,
                      left,face="right",material="silk_grey",bold=False)
        else:
            for zc,w,height,r in ((-5.73,3.15,6.61,.46),(-14.1,3.89,8.90,1.80)):
                cut(shield,slab("Data aperture",(55.4,17.48,zc),w,height,2.,r,
                                None,"button_black",face="right",collection=collection))
            cut(shield,button("Charge lamp window",(55.4,20.15,-9.32),.61,2.,None,
                              "button_black",face="right",collection=collection,n=24))
            for zc,txt in ((-5.61,"HDMI"),(-14.0,"USB")):
                lettering("Z50II_port_id_"+txt,txt,(55.567,21.27,zc),4.33,1.08,
                          left,face="right",angle=90,material="silk_grey",bold=False)
        finish(shield,.047)
    doors=[]
    for pid,name,z,h in ((8,"upper",10.,16.04),(9,"lower",-10.32,16.74)):
        door=slab(f"Z50II-02-{pid:03}_{name}_port_door",(56.36,16.40,z),14.35,h,1.46,
                  1.26,None,"button_black",face="right",collection=collection,bevel=.30,
                  pivot=(56.77,9.18,z))
        door["pivotOriginMm"]=[56.77,9.18,z]
        door["pivotAxis"]=[0,0,1]
        door["openAngleDeg"]=-110.0
        slab(f"Z50II_{name}_port_hinge",(56.79,9.71,z),1.53,10.7,.924,.73,door,
             "button_black",face="right",bevel=.25)
        slab(f"Z50II_{name}_port_tab",(57.06,22.63,z),1.43,5.81,.70,.63,door,
             "body_black",face="right",bevel=.21)
        for i in range(4):
            slab(f"Z50II_{name}_tab_groove_{i}",(57.443,22.62,z-1.55+i*1.04),.99,.23,.13,.068,
                 door,"button_black",face="right",bevel=.049,segments=3)
        rect_ring(f"Z50II_{name}_rubber_seal",(55.79,16.4,z),(13.91,h-.32,.98),
                  (12.66,h-1.57,.71),.374,door,"eyecup_rubber",face="right",bevel=.048)
        doors.append(door)
    lugs=[]
    for i,(s,x,y,phase,base,tag) in enumerate(((1,59.30,11,27.29,56.59,"left"),
                                                (-1,-72.76,20.92,22.40,-69.08,"right"))):
        lug=ring(f"Z50II-02-{19+i:03}_{tag}_strap_lug",(x,y,phase),1.81,3.30,2.91,
                 None,"brushed_shield",collection=collection,bevel=.27,n=60)
        ring(f"Z50II_{tag}_eyelet_liner",(x,y,phase),1.83,2.22,3.03,lug,"dark_anodized",n=60,bevel=.10)
        slab(f"Z50II_{tag}_anchor",(base,y,phase),3.8,7.29,4.42,1.17,lug,"dark_anodized",bevel=.64)
        lugs.append(lug)
    return left,right,*doors,*lugs


def underside(collection):
    bottom=slab("Z50II-02-004_bottom_shell",(-6.37,16.32,-39.15),122.27,34.05,2.04,4.61,
                None,"body_black",face="top",collection=collection)
    cut(bottom,slab("Grip heel return",(-57.40,-2,-39),30.4,9.60,7.0,2.65,None,
                    "body_black",face="top",collection=collection))
    cut(bottom,slab("Power door opening",(-45.42,17.53,-39),42.47,27.42,6.0,1.15,None,
                    "body_black",face="top",collection=collection))
    cut(bottom,button("Tripod bore",(4,15,-39),5.18,6,None,"body_black",face="top",collection=collection))
    for x in (-10.,12.):
        cut(bottom,button("Fixing",(x,14,-39),1.13,6,None,"body_black",face="top",collection=collection))
    finish(bottom,.28)
    ring("Z50II_tripod_seat",(4,15,-38.05),5.19,5.52,1.42,bottom,
         "button_black",face="bottom",n=64,bevel=.065)
    slab("Z50II_base_front_lip",(5.43,.48,-38.34),95.41,2.46,3.21,.93,bottom,"body_black",
         face="top",bevel=.43)
    slab("Z50II_base_side_lip",(55.01,16.37,-38.59),32.14,2.91,2.31,.95,bottom,"body_black",
         face="right",bevel=.47)
    slab("Z50II_rear_sole_edge",(-7.81,33.91,-38.59),122.91,1.84,2.80,.82,bottom,"body_black",
         face="top",bevel=.41)
    rect_ring("Z50II_battery_bay_reveal",(-45.42,17.53,-38.24),(43.63,28.46,2.42),
              (42.31,27.26,1.24),.59,bottom,"button_black",face="top",bevel=.15)
    door=slab("Z50II-02-007_battery_door",(-45.54,17.53,-39.34),41.78,26.97,1.6,2.32,None,
              "body_black",face="top",collection=collection,bevel=.29,
              pivot=(-25.62,17.30,-39.34))
    door["pivotOriginMm"]=[-25.62,17.30,-39.34]
    door["pivotAxis"]=[0,1,0]
    door["openAngleDeg"]=-96.0
    button("Z50II_battery_door_hinge",(-25.62,17.30,-39.34),.922,18.78,door,"dark_anodized",bevel=.08)
    rect_ring("Z50II_battery_door_weather_lip",(-45.44,17.55,-38.311),
              (38.46,24.79,1.78),(37.35,23.68,1.24),.515,door,"eyecup_rubber",
              face="top",bevel=.115)
    slab("Z50II_card_bay_foam",(-39.01,27.43,-38.195),21.73,2.82,.74,.72,
         door,"grip_rubber",face="top",bevel=.17)
    for i in range(3):
        slab(f"Z50II_door_inner_web_{i}",(-46.91,10.04+4.45*i,-38.28),31.38,
             .64,.626,.298,door,"dial_black",face="top",bevel=.123)
    for i,x in enumerate((-61.56,-31.43)):
        button(f"Z50II_door_locator_{i}",(x,22.63,-38.071),1.59,1.05,door,
               "dial_black",face="top",bevel=.18,n=24)
        button(f"Z50II_door_locator_pad_{i}",(x,22.63,-37.17),1.31,.828,door,
               "eyecup_rubber",face="top",bevel=.081,n=24)
    slab("Z50II_lock_recess",(-60.31,23.32,-40.203),4.02,12.55,.32,.99,door,"stray_light_trap",
         face="bottom",bevel=.11)
    slab("Z50II_lock_slider",(-60.31,24.56,-40.36),3.49,6.84,.41,.62,door,
         "dial_black",face="bottom",bevel=.16)
    for i in range(5):
        slab(f"Z50II_lock_knurl_{i}",(-60.31,23.04+i*.76,-40.60),2.71,.32,.19,.11,door,
             "dark_anodized",face="bottom",bevel=.075,segments=2)
    lettering("Z50II_open_label","OPEN",(-55.14,21.68,-40.21),5,1.27,door,
              face="bottom",angle=90,material="silk_grey")
    for k in range(7):
        slab(f"Z50II_base_rib_{k}",(1.41,23.20+k*1.12,-40.21),15.73,.48,.17,.17,
             bottom,"button_black",face="bottom",bevel=.13,segments=4)
    rect_ring("Z50II_bottom_plate_recess",(35.82,16.44,-40.245),(26,17.6,1.44),
              (25.33,16.91,1.0),.23,bottom,"button_black",face="bottom",bevel=.075)
    lettering("Z50II_underside_model","Nikon Z50II",(35.82,14.31,-40.245),17.86,2.69,bottom,
              face="bottom",material="silk_grey")
    lettering("Z50II_underside_type","DIGITAL CAMERA",(35.82,19.0,-40.245),16.01,1.32,
              bottom,face="bottom",material="silk_grey",bold=False)
    for x in (49.74, -19.93):
        for y in (4.41,27.64):
            indexed_head(f"Z50II_underside_socket_{x}_{y}",(x,y,-40.26),1.05,bottom,face="bottom",
                         material="dark_anodized",angle=17 if x>0 else 42)
    return bottom,door
