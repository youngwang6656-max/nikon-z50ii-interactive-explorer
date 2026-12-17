"""Turned Z bayonet and non-reflecting DX optical tunnel, in millimetres.

The 55 mm opening, 16 mm flange distance and DX active area are reference
dimensions. Screws, contact locations and baffle contours are visual estimates.
"""
from math import cos, pi, radians, sin, sqrt

from .bodywork import cut
from .precision import bridge_faces, button, indexed_head, recessed_head, mesh_part, rect_ring, ring, slab, turn


def polar(r, deg, y):
    a = radians(deg)
    return (r*cos(a), y, r*sin(a))


def build_bayonet(collection):
    # Bearing datum at Y = -2.4, the image-plane datum is +13.6.
    steel = "mount_metal"
    ring_profile = ((27.50, 0.28), (27.65, 0.11), (32.32, 0.11), (32.74, 0.43),
                    (32.74, 1.86), (32.68, 2.06), (32.37, 2.37), (32.25, 2.40),
                    (27.75, 2.40), (27.50, 2.15))
    mount = turn("Z50II-03-001_mount_ring", ring_profile, (0, 0, 0), None, steel,
                 collection=collection, n=192, pivot=(0, -1.255, 0))
    mount["innerDiameterMm"] = 55.0
    mount["flangeDistanceMm"] = 16.0
    mount["datumYMm"] = -2.4
    # Fine concentric lathe marks at both changes in section.
    for i, r in enumerate((27.82, 27.95, 32.07, 32.21)):
        ring(f"Z50II_flange_toolpath_{i}", (0, -2.411, 0), r-.025, r+.025, .013,
             mount, "brushed_shield", n=160)
    for index, angle in enumerate((45, 135, 225, 315), 1):
        x, _, z = polar(30.0, angle, 0)
        # Coaxial through bore, 0.7 mm counterbore and entry chamfer.
        profile = ((.934, -.085),(.934, 1.70),(1.454,1.70),
                   (1.454,2.28),(1.586,2.412),(1.586,2.62))
        n=52
        cutter = mesh_part("Counterbore",
            [(x+r*cos(2*pi*i/n+.023),-d,z+r*sin(2*pi*i/n+.023))
             for r,d in profile for i in range(n)],
            bridge_faces(n,len(profile),cap=True), None, steel, collection=collection,
            origin=(x,-1.2,z))
        cut(mount,cutter)
        ring(f"Z50II_mount_fastening_land_{index}", (x, -1.716, z), .94, 1.436, .03,
             mount, "dark_anodized", n=48)
        button(f"Z50II_mount_shank_{index}",(x,-.963,z),.84,1.644,mount,steel,
               n=42, bevel=.079)
        recessed_head(f"Z50II_mount_JIS_{index}", (x,-2.365,z),mount,steel,
                      angle=angle*.66, height=.625, recess=.409)
    mount.data.set_sharp_from_angle(angle=radians(32))
    # The actual locking lugs extend toward the optical centre, below the
    # nominal flange, so the lens index and seat remain unobstructed.
    for index, (start, sweep) in enumerate(((7, 47), (91, 43), (185, 38), (263, 51)), 1):
        turn(f"Z50II_mount_bayonet_tab_{index}",
             ((25.76, .14), (28.2, .14), (28.2, 1.90), (27.25, 1.90),
              (25.62, 1.75), (25.48, 1.56), (25.48, .38)),
             (0, 0, 0), mount, "brushed_shield", n=32, start=start, sweep=sweep, bevel=.039)
    ring("Z50II_mount_lock_bore", (30, -2.429, .0), 1.04, 1.35, .065, mount, "dark_anodized", n=40)
    button("Z50II_mount_lock_pin", (30, -2.84, .0), .98, .91, mount, steel, n=40, bevel=.12)
    button("Z50II_mount_index_inlay", polar(30.12, 89, -2.43), .62, .08, mount, "stray_light_trap")
    button("Z50II_mount_stop_dowel", polar(29.9, 180, -2.50), .52, .20, mount, "dark_anodized")

    gasket = turn("Z50II-03-002_mount_gasket",
                  ((27.78, -.59), (28.03, -.76), (32.32, -.76), (32.66, -.45),
                   (32.66, -.14), (32.41, .02), (27.96, .02), (27.78, -.12)),
                  (0, 0, 0), None, "grip_rubber", n=128, collection=collection, pivot=(0,.37,0))
    ring("Z50II_mount_seal_ridge", (0, .19, 0), 32.68, 32.86, .22, gasket, "button_black", n=128)
    return mount, gasket


def build_contacts(collection):
    # Eleven spring contacts curve along the upper quadrant in the face-on view.
    carrier = turn("Z50II-03-003_contact_block",
                   ((20.4, -2.0), (24.85, -2.0), (25.05, -1.8), (25.05, -.33),
                    (24.46, .15), (20.7, .15), (20.25, -.25), (20.25, -1.85)),
                   (0, 0, 0), None, "button_black", n=50, collection=collection,
                   start=61, sweep=58, pivot=(0,.9,22.4), bevel=.055)
    turn("Z50II_mount_contact_block_key", ((21.25,-.15),(23.5,-.15),(23.5,.235),(21.25,.235)),
         (0,0,0), carrier, "dark_anodized", n=40, start=62, sweep=56)
    tips = [polar(22.4, 114.5 - i*4.9, -.335) for i in range(11)]
    for i, (x, y, z) in enumerate(tips):
        ring(f"Z50II_contact_insulator_{i+1:02d}", (x, -.252, z), .52, .765, .05, carrier,
             "stray_light_trap", n=20)
        tip = button(f"Z50II_mount_contact_pin_{i+1:02d}" if i else "Z50II-03-004_contact_pin_bank",
                     (x,y,z), .49, 1.05, pins if i else None, "contact_gold",
                     collection=collection, n=24, bevel=.2)
        if i == 0:
            pins = tip
    return carrier, pins


def light_baffle(collection):
    spacer = turn("Z50II-03-005_mount_spacer",
                  ((25.22, -2.93), (31.40, -2.93), (31.69, -2.59),
                   (31.69, -.92), (31.50, -.84), (26.07, -.84), (25.22, -1.83)),
                  (0,0,0), None, "stray_light_trap", n=144, pivot=(0,1.91,0), collection=collection)
    for index, a in enumerate((0, 90, 180, 270), 1):
        ring(f"Z50II_mount_spacer_boss_{index}", polar(29.2, a, .87),
             .68, 1.48, .12, spacer, "button_black", n=28)
    # Tapered optical throat, ending in the native 3:2 gate. The superellipse
    # smooths the corners without cropping the active DX sensor at oblique views.
    count = 144
    profiles = ((25.72,25.72,2,2.32), (25.0,25.0,2,2.4), (23.7,23.7,2,2.47),
                (19.5,17.9,3.5,2.85), (15.5,11.65,12,3.08), (14.45,10.55,22,3.14),
                (14.10,10.35,22,3.58), (13.25,9.43,24,7.85), (14.35,10.55,20,7.85),
                (15.04,11.2,18,4.34), (18.2,14.4,5,4.21), (25.55,25.55,2,2.92))
    verts = []
    for a,b,power,y in profiles:
        for i in range(count):
            theta = 2*pi*i/count
            u, v = cos(theta), sin(theta)
            scale = (abs(u/a)**power + abs(v/b)**power)**(-1/power)
            verts.append((u*scale, y, v*scale))
    hood = mesh_part("Z50II_DX_light_baffle", verts, bridge_faces(count, len(profiles), wrap=True),
                     spacer, "stray_light_trap", smooth=True, origin=(0,2.92,0))
    hood["opticalRole"] = "DX aperture"
    for i in range(4):
        r = 24.7 - .45*i
        ring(f"Z50II_baffle_trap_{i}", (0, 2.515+i*.063, 0), r-.15, r, .20,
             spacer, "button_black", n=96)
    for i in range(5):
        d = .32*i
        rect_ring(f"Z50II_gate_light_ridge_{i}", (0, 3.70+i*.88, 0),
                  (28.64-d,21-d,1.22), (27.96-d,20.29-d,1.06), .18, spacer,
                  "button_black", bevel=.036, segments=4)
    return spacer


def sensor_perimeter(dust, sensor, pcb, shutter):
    rect_ring("Z50II_dx_mask", (0,11.8,0), (28.68,21.05,1.54), (23.62,15.82,.38),
              .43, dust, "stray_light_trap", bevel=.05)
    rect_ring("Z50II_dx_retainer", (0,11.53,0), (25.5,17.74,.93), (24.16,16.36,.59),
              .12, dust, "dark_anodized", bevel=.025)
    rect_ring("Z50II_package_ceramic", (0,13.62,0), (27.55,19.09,.97), (23.42,15.61,.22),
              .98, sensor, "pcb_black", bevel=.09)
    rect_ring("Z50II_package_bond_ring", (0,13.08,0), (26.48,18.05,.47), (26.04,17.61,.39),
              .08, sensor, "contact_gold", bevel=.02)
    for x in (-13.25,13.25):
        for z in (-9.40,9.40):
            indexed_head(f"Z50II_dust_screw_{x}_{z}", (x,11.385,z), .52, dust, material="dark_anodized")
    for x in (-12.5, 12.5):
        for i in range(11):
            slab(f"Z50II_bond_{x}_{i}", (x,13.095,-7.25+1.45*i), .65,.24,.057,.05, sensor,
                 "contact_gold", segments=2)
    # Black retaining land over the front of the FR-4 and the lower die bond.
    rect_ring("Z50II_sensor_matte_border", (0,14.55,0), (29.65,20.82,.97),
              (25.2,16.1,.36), .19, pcb, "stray_light_trap", bevel=.037)
    for i in range(16):
        x = (i-7.5)*.99
        slab(f"Z50II_sensor_land_{i}", (x, 15.762, 8.52), .59, 1.54, .10,.06, pcb, "solder", segments=2)
    for i, x in enumerate((-16.1,16.1)):
        slab(f"Z50II_shutter_guide_chassis_{i}", (x,10.68,0), 2.95, 22.98,.58,.65,
             shutter,"shutter_blade",bevel=.07)
        for k, z in enumerate((-10.63, 10.63)):
            indexed_head(f"Z50II_shutter_rivet_{i}_{k}", (x,10.34,z), .65, shutter)
    button("Z50II_shutter_motor_disk", (19,8.3,-6), 2.54, .13, shutter, "brushed_shield", n=36)
    button("Z50II_shutter_motor_spindle", (19,8.08,-6), .92, .37, shutter, "dark_anodized", n=24)
