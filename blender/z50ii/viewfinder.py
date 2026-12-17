"""Finder optics, resilient eyecup, accessory shoe and hinged built-in flash."""
from math import cos, sin, radians
import bpy
from mathutils import Vector

from .bodywork import deck, stacked
from .precision import (bridge_faces, button, indexed_head, lettering, mesh_part,
                        rect_ring, ring, rounded_outline, slab, turn)


def rear_eyepiece(collection):
    eye=slab("Z50II-06-003_evf_eyepiece_lens",(0,36.02,41.96),15.82,10.33,1.62,2.48,
             None,"eyepiece_coat",face="rear",collection=collection,bevel=.48)
    eye["layerIndex"]=4
    rect_ring("Z50II_evf_eyepiece_mask",(0,34.66,41.64),(26.92,19.6,4.1),(14.66,9.34,1.51),
              3.11,eye,"stray_light_trap",face="rear",bevel=.40)
    rect_ring("Z50II_evf_inner_frame",(0,36.95,41.94),(19.94,14.23,2.53),(15.86,10.67,2.48),
              .98,eye,"button_black",face="rear",bevel=.18)
    # Round-over on the outer rim, soft inner bevel and a keyed lower rim.
    loops=[]
    for y,z,w,h,r in (
        (33.19,40.47,35.30,25.50,5.58),(33.72,40.42,36.47,26.29,5.92),
        (35.22,40.38,37.01,26.35,6.21),(39.30,40.34,36.79,26.30,6.68),
        (41.01,40.27,36.51,25.92,6.62),(41.88,40.22,35.70,25.28,6.33),
        (42.15,40.21,34.14,24.11,6.20),(42.16,40.18,31.76,21.72,5.60),
        (41.86,40.2,30.52,20.85,5.02),(41.11,40.23,29.83,20.39,4.56),
        (38.12,40.38,28.75,19.71,4.07),(33.19,40.65,27.22,18.80,3.86)):
        loops.append([(-u,y,z+v) for u,v in rounded_outline(w,h,r,11)])
    stacked("Z50II_eyecup_rubber",loops,eye,"eyecup_rubber",wrap=True,caps=False)
    rect_ring("Z50II_eyecup_shadow",(0,38.51,40.24),(30.59,21.77,4.59),(27.66,18.97,3.97),
              .85,eye,"button_black",face="rear",bevel=.21)
    rect_ring("Z50II_finder_backplate",(0,36.83,40.40),(29.86,21.24,4.65),(16.20,11.42,2.01),
              1.35,eye,"body_black",face="rear",bevel=.28)
    slab("Z50II_eye_sensor_window",(0,37.75,33.24),6.04,2.94,.46,.39,eye,"display_glass",
         face="rear",bevel=.13)
    button("Z50II_eye_sensor_IR",(1.19,38.01,33.25),.75,.13,eye,"eyepiece_coat",
           face="rear",n=24,bevel=.054)
    # Small dark diopter control projects to camera right, beside the eye.
    wheel = button("Z50II-06-004_diopter_wheel",(-20.40,29.01,44.03),4.08,2.73,None,
                   "button_black",face="left",collection=collection,n=56,bevel=.20)
    button("Z50II_diopter_end",(-21.79,29.01,44.03),3.34,.23,wheel,"dial_black",
           face="left",bevel=.075)
    wheel["rotationAxis"]=[1.,0.,0.]
    for i in range(25):
        a=radians(i*360/25)
        slab(f"Z50II_diopter_knurl_{i+1:02d}",(-20.43,29.01+4.11*cos(a),44.03+4.11*sin(a)),
             .54,.42,2.51,.102,wheel,"dial_black",face="left",angle=180-i*360/25,
             bevel=.065,segments=2)
    lettering("Z50II_diopter_plus","+",(-21.95,29.01,45.76),1.64,1.65,wheel,face="left",material="silk_grey")
    slab("Z50II_diopter_minus",(-21.93,29.01,42.28),1.63,.28,.073,.1,wheel,"silk_grey",face="left")
    return eye,wheel


def accessory_shoe(collection):
    rails = slab("Z50II-06-005_hot_shoe_rails",(0,21.40,55.60),22.16,19.84,.63,.76,
                 None,"dark_anodized",face="top",collection=collection)
    from .bodywork import cut, finish
    cut(rails,slab("Terminal clearance",(0,22.55,55.59),10.84,17.21,4.4,.79,
                   None,"dark_anodized",face="top",collection=collection))
    finish(rails,.08)
    rails["shoeStandard"]="ISO 518 reference geometry"
    for s in (-1,1):
        slab(f"Z50II_shoe_upright_{s}",(s*10.10,21.44,56.84),1.42,19.61,3.02,.36,
             rails,"dark_anodized",face="top",bevel=.115)
        slab("Z50II_hot_shoe_left_return" if s<0 else "Z50II_hot_shoe_right_return",
             (s*8.17,21.54,58.07),4.94,17.17,.91,.47,rails,
             "brushed_shield",face="top",bevel=.103)
        # Bowed conductive retention springs in the two dovetail channels.
        coords=[(13.65,56.57),(15.58,56.48),(18.72,56.91),(24.28,56.95),(27.35,56.45),(29.49,56.63)]
        sections=[]
        for y,z in coords:
            x=8.09*s
            sections.append([(x-1.50,y,z-.1),(x-1.50,y,z+.1),(x+1.50,y,z+.1),(x+1.50,y,z-.1)])
        stacked(f"Z50II_shoe_leaf_{s}",sections,rails,"mount_metal",bevel=.035)
    slab("Z50II_hot_shoe_front_bridge",(0,12.52,56.96),20.20,2.05,2.74,.35,rails,
         "dark_anodized",face="top",bevel=.24)
    plate=slab("Z50II-06-006_hot_shoe_contact_plate",(0,22.55,56.18),10.51,16.95,.44,.74,
               None,"pcb_black",face="top",collection=collection,bevel=.108)
    for i,(x,y,r) in enumerate(((0.,22.1,1.78),(-2.58,17.12,.84),(2.58,17.12,.84),
                                 (-2.79,26.97,.74),(2.79,26.97,.74)),1):
        ring(f"Z50II_shoe_insulator_{i}",(x,y,56.44),r,r+.39,.18,plate,"stray_light_trap",face="top",n=40)
        button(f"Z50II_hot_shoe_contact_{i}",(x,y,56.56),r,.36,plate,"brushed_shield" if i==1 else
               "solder",face="top",bevel=.13,n=36)
    for i,y in enumerate((15.85,29.33)):
        indexed_head(f"Z50II_shoe_screw_{i}",(0,y,56.52),.83,plate,face="top",material="dark_anodized")
    return rails,plate


def flash_unit(collection):
    # X-axis hinge and a sloping front surface. The logo sits on the actual
    # moving cap so it follows both the service trajectory and the opening arc.
    pivot=(0.,8.035,53.53)
    # Each outer profile has a matching return hem. The far edge stops before
    # the rear deck, leaving a clean split line on the folded flash.
    def profile(z,width,front,back,r):
        return [(x,(front+back)/2+y,z) for x,y in rounded_outline(width,back-front,r,10)]
    sections=[profile(*args) for args in (
        (38.71,39.13,-10.31,8.6,2.29),
        (39.06,39.40,-10.61,8.73,2.27),
        (40.21,38.48,-10.36,8.73,2.14),
        (46.27,33.60,-8.52,8.73,1.87),
        (52.21,28.96,-6.72,8.73,1.75),
        (53.33,28.02,-6.28,8.69,1.66),
        (53.93,26.63,-5.55,8.49,1.62),
        (54.20,25.14,-4.87,8.17,1.58),
        (54.22,24.26,-4.38,7.93,1.39),
        (52.65,23.91,-4.32,7.65,1.33),
        (52.34,25.41,-5.05,7.44,1.27),
        (45.74,30.29,-7.10,7.44,1.22),
        (39.49,35.02,-8.88,7.44,1.22),
        (38.71,35.89,-8.95,7.44,1.25))]
    # The top cap uses closed outer and inner decks. The annular wall connects
    # at the open lower edge, leaving the stowed reflector visible underneath.
    sections=sections[9:]+sections[:9]
    head=stacked("Z50II-06-007_flash_outer_head",sections,None,"body_black",pivot=pivot,collection=collection)
    head["pivotOriginMm"]=list(pivot)
    head["pivotAxis"]=[1.,0.,0.]
    head["closedAngleDeg"]=0.
    head["openAngleDeg"]=-72.
    lettering("Z50II_Decal_Nikon","Nikon",(0,-8.674,46.0),23.12,4.99,head,
              face=((1,0,0),(0,.3034,1)),italic=True)
    # Short hinge barrels stay inside the lid envelope and clear the finder cap.
    hinge=button("Z50II-06-009_flash_hinge",pivot,.704,30.72,None,"brushed_shield",face="right",
                 n=40,collection=collection,bevel=.10)
    for s in (-1,1):
        button(f"Z50II_flash_hinge_bearing_{s}",(s*15.04,pivot[1],pivot[2]),.75,1.69,hinge,
               "button_black",face="right",n=28,bevel=.12)
    hinge["pivotOriginMm"]=list(pivot)
    hinge["pivotAxis"]=[1.,0.,0.]
    # Lens normal points down in storage. At -72 degrees it faces the subject.
    lamp=slab("Z50II-06-008_flash_reflector",(0,-.37,41.28),27.54,11.24,3.11,1.34,
              None,"brushed_shield",face="bottom",collection=collection,bevel=.62)
    rect_ring("Z50II_flash_window_surround",(0,-.36,39.53),(28.31,11.74,1.53),
              (24.65,8.71,.92),1.39,lamp,"button_black",face="bottom",bevel=.32)
    slab("Z50II_flash_diffuser",(0,-.36,39.16),24.24,8.47,.54,.84,lamp,
         "flash_diffuser",face="bottom",bevel=.19)
    for i in range(14):
        slab(f"Z50II_fresnel_lens_{i}",(0,-3.88+i*.54,38.92),23.44,.34,.19,.13,lamp,
             "flash_diffuser",face="bottom",bevel=.058,segments=2)
    button("Z50II_flash_tube",(0,-.36,40.15),.64,20.75,lamp,"flash_diffuser",face="right",n=28)
    lamp["opticalAxis"]=[0.,0.,-1.]
    return head,lamp,hinge
