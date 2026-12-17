"""Rear-facing mouldings, screen layers and printed operating symbols, in mm."""
from __future__ import annotations

from math import cos, hypot, pi, sin, tau

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from z50ii.precision import (
    bridge_faces,
    indexed_head,
    lettering,
    mesh_part,
    rect_ring,
    slab,
    turn,
)


def _arc(x, z, radius, start, end, segments=6):
    return [(x + radius * cos(t), z + radius * sin(t))
            for i in range(segments + 1)
            for t in (start + (end - start) * i / segments,)]


def _plate(name, outline, y0, y1, parent, material, *, holes=(), bevel=0.10,
           center=None, collection=None):
    """Extrude an XZ moulding. Contours and holes arrive counterclockwise."""
    loops = [outline, *(list(reversed(loop)) for loop in holes)]
    points = [point for loop in loops for point in loop]
    n = len(points)
    vertices = [(x, y, z) for y in (y0, y1) for x, z in points]
    triangles = tessellate_polygon([[Vector((x, z, 0)) for x, z in loop] for loop in loops])
    faces = [*triangles, *(tuple(i + n for i in reversed(tri)) for tri in triangles)]
    start = 0
    for loop in loops:
        for i in range(start, start + len(loop)):
            j = start if i == start + len(loop) - 1 else i + 1
            faces.append((j, i, i + n, j + n))
        start += len(loop)
    x, z = center or (0, 0)
    return mesh_part(name, vertices, faces, parent, material, origin=(x, (y0 + y1) / 2, z),
                     bevel=bevel, collection=collection)


def _rect(name, center, size, radius, parent, material, *, opening=None, bevel=0.10, **options):
    x, z = center
    w, y0, y1, h = size
    pos = (x, (y0 + y1) * 0.5, z)
    if opening:
        return rect_ring(name, pos, (w, h, radius), opening, y1 - y0, parent, material,
                         face="rear", bevel=bevel, **options)
    return slab(name, pos, w, h, y1 - y0, radius, parent, material,
                face="rear", bevel=bevel, **options)


def _turned(name, x, z, profile, parent, material, *, annular=False,
            collection=None, segments=48):
    """Turn a profile given as pairs of radius and absolute Y coordinates."""
    ys = [y for _, y in profile]
    middle = (min(ys) + max(ys)) / 2
    center = (x, middle, z)
    if annular:
        return turn(name, [(r, y - middle) for r, y in profile], center, parent,
                    material, face="rear", n=segments, collection=collection)
    vertices = [(x - r * cos(i * tau / segments), y, z + r * sin(i * tau / segments))
                for r, y in profile for i in range(segments)]
    faces = bridge_faces(segments, len(profile), cap=True)
    obj = mesh_part(name, vertices, faces, parent, material, smooth=True,
                    collection=collection, origin=center)
    for cap in obj.data.polygons[-2:]:
        cap.use_smooth = False
    return obj


def _thumb_rest(shell):
    # Cross-sections follow the curved thumb hook above the selector and
    # taper to the narrow leather return beside the two lower button rows.
    sections = (
        (-36.7, -61.5, -59.5, 0.58), (-36.2, -63.0, -58.5, 1.00),
        (-34.2, -64.4, -58.2, 1.45), (-28.0, -65.4, -58.1, 1.70),
        (-19.0, -65.9, -58.1, 1.83), (-11.0, -66.0, -57.6, 1.95),
        (-5.0, -66.0, -57.4, 2.30), (-1.2, -66.0, -56.2, 2.65),
        (1.4, -66.2, -54.3, 3.15), (3.5, -66.6, -51.6, 3.85),
        (5.0, -67.2, -48.7, 4.35), (6.6, -67.7, -47.4, 4.74),
        (9.2, -67.8, -46.9, 5.10), (13.8, -67.3, -46.8, 5.55),
        (17.8, -66.1, -46.8, 5.95), (21.1, -64.2, -46.9, 6.05),
        (23.4, -62.5, -47.1, 5.75), (25.0, -60.8, -47.6, 5.18),
        (26.5, -59.4, -48.5, 4.45), (27.5, -57.8, -50.0, 3.35),
        (27.95, -56.6, -51.4, 2.10), (28.15, -55.4, -52.4, 0.54),
    )
    cross = ((0.00, -0.10), (0.00, 0.09), (0.04, 0.39), (0.12, 0.72),
             (0.21, 0.94), (0.30, 1.00), (0.40, 0.96), (0.55, 0.82),
             (0.71, 0.60), (0.86, 0.39), (0.96, 0.28), (0.995, 0.15),
             (1.00, 0.04), (1.00, -0.10))
    n = len(cross)
    vertices = [(left + (right - left) * u, 36.5 + v * height, z)
                for z, left, right, height in sections for u, v in cross]
    faces = []
    for ring in range(len(sections) - 1):
        for i in range(n):
            a, b = ring * n + i, ring * n + (i + 1) % n
            faces.append((a, a + n, b + n, b))
    faces.extend((tuple(range(n)), tuple(reversed(range(len(vertices) - n, len(vertices))))))
    obj = mesh_part("Z50II_rear_thumb_rest", vertices, faces, shell, "grip_rubber",
                    origin=(-58, 36.5, -4), smooth=True)
    # Unwrap the grain around the outside edge by arc length. Flat XZ
    # projection otherwise stretches the finish vertically on the rolled lip.
    coords = []
    for start in range(0, len(vertices), n):
        line = vertices[start:start + n]
        u = line[0][0]
        for i, (x, y, z) in enumerate(line):
            if i:
                u += hypot(x - line[i - 1][0], y - line[i - 1][1])
            coords.append((u / 24, z / 24))
    uv = obj.data.uv_layers.new(name="UVMap")
    for loop in obj.data.loops:
        uv.data[loop.index].uv = coords[loop.vertex_index]
    obj["metricUV"] = True
    return obj


def _heel_clearance(shell):
    """Roll the inner face around the sole's raised rear lip."""
    mesh = bmesh.new()
    try:
        mesh.from_mesh(shell.data)
        for level in (-35.64, -37.04):
            bmesh.ops.bisect_plane(mesh, geom=[*mesh.verts, *mesh.edges, *mesh.faces],
                                   plane_co=(0, 0, level * 0.001 - shell.location.z),
                                   plane_no=(0, 0, 1), dist=1e-7)
        for point in mesh.verts:
            v = point.co + shell.location
            if v.z < -0.03703 and v.y < 0.034:
                point.co.y = 0.03496 - shell.location.y
        mesh.normal_update()
        mesh.to_mesh(shell.data)
    finally:
        mesh.free()


def _edge_returns(shell):
    # The two long fitted returns bridge the difference between the rounded
    # cavity in the side panels and the flatter switch-bearing rear surface.
    front = [(-57.90, -37.08), (-64.41, -37.08), (-66.41, -36.59), (-67.42, -34.50),
             (-68.02, -29.00), (-68.35, 14.00), (-68.35, 24.00), (-68.02, 28.52),
             (-67.62, 30.90), (-66.91, 32.24), (-65.42, 32.92), (-62.0, 32.92),
             (-51.45, 32.92), (-51.45, 30.10), (-57.90, 28.46)]
    rear = [(-57.90, -37.01), (-63.74, -37.01), (-64.70, -36.13), (-65.22, -34.30),
            (-65.77, -28.00), (-66.20, 14.00), (-65.50, 19.00), (-63.90, 23.17),
            (-62.12, 26.22), (-60.30, 28.35), (-58.03, 29.91), (-54.01, 30.90),
            (-51.45, 31.0), (-51.45, 30.10), (-57.90, 28.46)]
    levels = [(30.64, 0), (31.42, 0.06), (32.71, 0.38), (33.75, 0.84), (34.38, 1)]
    points = [(a + (c - a) * t, y, b + (d - b) * t)
              for y, t in levels for (a, b), (c, d) in zip(front, rear)]
    obj = mesh_part("Z50II_rear_grip_return", points,
                    bridge_faces(len(front), len(levels), cap=True), shell,
                    "body_black", origin=(-62, 32, -3), bevel=0.12, smooth=True)
    obj.data.set_sharp_from_angle(angle=pi / 4)
    _plate("Z50II_rear_port_return",
           [(52.9, -34.7), (55.24, -35.3), (55.24, 24.8), (54.8, 28.3),
            (53.2, 30.05), (53.05, 27.90), (53.05, -22.3)],
           33.16, 34.40, shell, "body_black", bevel=0.26)
    _rect("Z50II_rear_port_lip", (55.06, -1.8), (1.38, 32.24, 34.15, 66.60),
          0.66, shell, "body_black", bevel=0.21)


def _fastener_seats(shell):
    for x in (-53.8, 48):
        _turned(f"Z50II_rear_screw_boss_{x}", x, -34.4,
                [(2.07, 36.45), (2.07, 36.73), (1.91, 37.10), (1.68, 37.13),
                 (1.54, 37.13), (1.43, 36.98), (1.43, 36.69), (1.18, 36.69),
                 (1.18, 36.45)], shell, "button_black", annular=True)
    for x in (-48, 48):
        _turned(f"Z50II_upper_screw_boss_{x}", x, 34.5,
                [(2.19, 33.32), (2.19, 33.57), (1.18, 33.57), (1.18, 33.32)],
                shell, "body_black", annular=True)
        # The positive-X upper seat has a C-shaped wall. Its break leaves the
        # full pin radius clear as the pin is drawn past the top of the body.
        turn(f"Z50II_upper_screw_cup_{x}",
             [(2.19, -1.34), (2.19, 0.87), (1.95, 1.15), (1.51, 1.15), (1.51, -1.34)],
             (x, 34.90, 34.5), shell, "body_black", face="rear", n=44,
             start=-85 if x > 0 else 0, sweep=170 if x > 0 else 360, bevel=0.08)


def housing(collection):
    # Single U-shaped casting. Its open side accommodates the actual pin's
    # upward extraction path. The two Ø2.4 through bores clear the rear screws.
    perimeter = [
        (-61.6, -39.3), (51.3, -39.3), *_arc(51.3, -35.3, 4.0, -pi/2 + pi/12, 0, 5),
        (55.3, 25), (54.95, 27.6), (54.25, 29.6), (53.2, 30.8), (51.4, 31.35),
        (51.4, 15.45), (53.0, 15.45), (53.0, -19.45), (43.6, -19.45),
        *_arc(41.0, -34.6, 2.6, 0, -pi/2), *_arc(-32.6, -34.6, 2.6, -pi/2, -pi),
        *_arc(-32.6, 18.8, 2.6, pi, pi/2), *_arc(41.0, 18.8, 2.6, pi/2, 0),
        (43.6, 15.45), (47.8, 15.45), (47.8, 31.35), (45.8, 31.48),
        (44.8, 32.52), (44.58, 33.88), (43.6, 34.57), (38.2, 35.18),
        (28.0, 35.5), (19.0, 35.5), *_arc(12.8, 33.15, 6.20, 0, -pi/2, 10),
        *_arc(-12.8, 33.15, 6.20, -pi/2, -pi, 10),
        (-19.0, 35.5), (-28.0, 35.5), (-39.5, 34.88), (-43.6, 34.54),
        (-44.6, 34.05), (-44.94, 32.7), (-45.9, 31.6), (-54.0, 31.3),
        (-58.0, 30.4), (-60.4, 29.0), (-62.6, 26.7), (-64.6, 23.4),
        (-65.9, 19.4), (-66.4, 14.7), (-66.4, -23.0), (-66.0, -32.0),
        (-65.6, -35.5), (-64.9, -37.8), (-63.5, -38.9),
    ]
    bores = [_arc(x, -34.4, 1.20, 0, tau, 36)[:-1] for x in (-53.8, 48)]
    bores.extend(_arc(x, z, r, 0, tau, 24)[:-1] for _, x, z, r in _stem_layout())
    shell = _plate("Z50II-07-001_rear_shell", perimeter, 33.64, 36.50, None, "body_black",
                   holes=bores,
                   bevel=0.30, center=(-5.55, -3.5), collection=collection)
    shell["isHollow"] = True
    shell["lcdOpeningMm"] = [78.8, 58.6]
    _heel_clearance(shell)

    # All three hinge knuckles separate without piercing the recess. The
    # stationary fork slides left after the cover, panel, frame and pin exit.
    floor = [(-35.6, -37.07), (45.0, -37.07), (45.0, -19.8), (47.8, -19.8),
             (47.8, -17.55), (21.6, -17.55), (21.6, 13.55), (47.8, 13.55),
             (47.8, 16.0), (45.0, 16.0), (45.0, 21.8), (-35.6, 21.8)]
    _plate("Z50II_rear_lcd_recess", floor, 33.59, 34.28, shell, "body_black", bevel=0.14)
    _rect("Z50II_rear_well_lower_seal", (4.15, -37.07), (78.15, 34.96, 35.24, 0.56),
          0.20, shell, "grip_rubber", bevel=0.06)
    _rect("Z50II_rear_hinge_recess", (37.28, -2), (31.8, 31.96, 32.08, 31.42),
          0.23, shell, "body_black", bevel=0.04)
    _rect("Z50II_rear_hinge_support", (43.06, -2), (2.16, 32.04, 34.25, 9.45),
          0.55, shell, "body_black", bevel=0.18)
    for name, center, size in (
        ("inboard", (21.29, -2), (0.62, 31.96, 34.24, 31.85)),
        ("upper", (34.4, 13.85), (26.8, 31.96, 34.24, 0.60)),
        ("lower", (34.4, -17.85), (26.8, 31.96, 34.24, 0.60)),
        ("pin_top", (50.0, 22.33), (5.95, 33.27, 33.57, 18.18)),
        ("pin_lower", (50.0, -18.51), (6.1, 33.29, 33.55, 2.31)),
        ("bearing_top", (49.65, 22.29), (6.90, 36.85, 37.44, 18.18)),
        ("bearing_lower", (49.65, -18.56), (6.90, 36.85, 37.44, 2.72)),
    ):
        _rect("Z50II_rear_hinge_" + name, center, size, 0.18, shell,
              "body_black", bevel=0.065)

    # Positive closing stops yield on the first degree of outward rotation.
    for side in (-28, 30):
        _turned("Z50II_rear_lcd_stop_" + str(side), side, -32.3,
                [(1.73, 34.24), (1.60, 35.10), (1.45, 35.31), (1.24, 35.40)],
                shell, "grip_rubber", segments=32)
    _rect("Z50II_rear_label_recess", (-8.2, -19.8), (37.5, 34.23, 34.53, 11.8),
          1.15, shell, "stray_light_trap")
    lettering("Z50II_rear_inner_brand", "Nikon", (0.45, 34.575, -18.8),
              13.4, 3.35, shell, face="rear", italic=True, material="silk_grey")
    lettering("Z50II_rear_inner_model", "Z50II", (-16.3, 34.575, -18.8),
              9.5, 2.85, shell, face="rear", material="silk_grey")
    _rect("Z50II_rear_label_rule", (-7.6, -22.65), (28, 34.547, 34.575, 0.11),
          0.042, shell, "silk_grey", bevel=0)
    _thumb_rest(shell)
    _switch_mats(shell)
    _edge_returns(shell)
    _fastener_seats(shell)
    return shell


def display_stack(collection):
    center = (4.15, -7.9)
    frame = _rect("Z50II-07-002_lcd_frame", center, (78.05, 35.55, 36.54, 57.80),
                  2.35, None, "body_black", collection=collection, bevel=0.34)
    _rect("Z50II_lcd_frame_surround", center, (78.05, 36.42, 38.49, 57.80),
          2.35, frame, "body_black", opening=(68.45, 45.90, 0.9), bevel=0.25)
    _rect("Z50II_lcd_frame_mask", center, (75.95, 38.42, 38.59, 55.65),
          1.58, frame, "button_black", opening=(68.25, 45.64, 0.84), bevel=0.055)
    _rect("Z50II_lcd_frame_inlay", center, (68.89, 38.53, 38.64, 46.24),
          1.12, frame, "stray_light_trap", opening=(68.22, 45.58, 0.81), bevel=0.045)
    lettering("Z50II_rear_ink_Nikon", "Nikon", (4.15, 38.638, -33.16),
              10.9, 2.43, frame, italic=True, face="rear", material="silk_grey")
    # Textured reverse face exposed when the screen pivots outward.
    _rect("Z50II_lcd_frame_back_plate", center, (75.6, 35.36, 35.64, 55.34),
          1.60, frame, "button_black", bevel=0.10)
    for z in (-8.3, 4.3):
        _rect(f"Z50II_lcd_frame_hinge_shroud_{z}", (43.76, z), (1.61, 35.92, 38.23, 8.14),
              0.48, frame, "body_black", bevel=0.24)
        indexed_head(f"Z50II_lcd_hinge_shoulder_{z}", (43.77, 38.26, z), .55,
                     frame, face="rear", angle=z*8, material="dark_anodized")
    for x in (-31.7, 40.2):
        for z in (-33.3, 17.5):
            indexed_head(f"Z50II_lcd_case_insert_{x}_{z}", (x, 35.30, z), 0.72,
                         frame, face="front", angle=x + z, material="dark_anodized")
    frame["closedPosition"] = True
    frame["screenDiagonalInches"] = 3.2

    panel = _rect("Z50II-07-003_lcd_panel", center, (67.89, 37.15, 37.90, 45.34),
                  0.63, None, "display_glass", collection=collection, bevel=0.16)
    _rect("Z50II_lcd_panel_driver", (4.15, -28.18), (35.6, 36.70, 37.24, 3.55),
          0.30, panel, "pcb_black", bevel=0.10)
    _rect("Z50II_lcd_panel_connector", (4.15, -28.18), (12.5, 36.64, 36.73, 1.25),
          0.22, panel, "flex_amber", bevel=0.04)
    panel["layerIndex"] = 1
    glass = _rect("Z50II-07-004_lcd_cover_glass", center, (67.64, 38.06, 38.63, 45.10),
                  0.65, None, "display_glass", collection=collection, bevel=0.135)
    glass["layerIndex"] = 2
    return frame, panel, glass


# Control positions are approximated from Nikon's Camera body illustration.
# They live in world X,Z. From behind the camera, positive X is to the left.
BUTTONS = {
    "delete": (40.7, 27.3, 2.80), "drive": (30.7, 27.3, 2.80),
    "monitor": (-23.15, 27.3, 2.78), "disp": (-31.5, 27.3, 2.85),
    "ae_lock": (-41.3, 22.5, 3.22), "info": (-41.3, 8.5, 3.20),
    "zoom_in": (-41.65, -19.6, 2.92), "menu": (-53.9, -19.6, 2.95),
    "zoom_out": (-41.65, -28.3, 2.82), "playback": (-53.9, -28.3, 2.82),
}
PAD = (-47.5, -5.82)
DIRECTIONS = (("up", 0, 1), ("right", -1, 0), ("down", 0, -1), ("left", 1, 0))
CAP_HEIGHT = 38.30
INK = CAP_HEIGHT + 0.05


def _stem_layout():
    for role, (x, z, _) in BUTTONS.items():
        yield role, x, z, 1.26
    x, z = PAD
    yield "ok", x, z, 1.26
    for label, dx, dz in DIRECTIONS:
        yield label, x + 5.5 * dx, z + 5.5 * dz, 1.06


def _switch_mats(shell):
    # Thin switch flexes are visible inside the lifted rear housing. Their
    # footprints are a reference reconstruction, clear of the two lower screw bosses.
    outline = [(-56.7, -31.28), (-38.65, -31.28), (-38.65, 3.0), (-38.95, 6.1),
               (-38.95, 24.75), (-20.95, 24.75), (-20.95, 29.9), (-43.95, 29.9),
               (-43.95, 4.2), (-55.8, 0.1), (-55.8, -13.8), (-56.7, -16.0)]
    _plate("Z50II_rear_selector_flex", outline, 33.37, 33.67, shell, "flex_amber",
           bevel=0.06)
    _rect("Z50II_rear_drive_flex", (34.1, 27.3), (18.75, 33.37, 33.67, 5.16),
          0.66, shell, "flex_amber", bevel=0.055)
    for role, x, z, radius in _stem_layout():
        _turned(f"Z50II_rear_{role}_switch", x, z,
                [(1.33, 33.16), (1.59, 33.26), (1.59, 33.41),
                 (radius - 0.12, 33.62), (radius - 0.19, 33.84)],
                shell, "pcb_black", segments=24)
        _turned(f"Z50II_rear_{role}_contact", x, z,
                [(0.84, 33.11), (1.07, 33.17)], shell, "solder", segments=20)
    for i in range(8):
        _rect(f"Z50II_rear_contact_finger_{i}", (-43.15 + i * 0.49, 16.65),
              (0.28, 33.30, 33.38, 3.3), 0.10, shell, "contact_gold", bevel=0)
    for i in range(5):
        _rect(f"Z50II_drive_contact_finger_{i}", (26.35, 26.10 + 0.6 * i),
              (2.44, 33.30, 33.38, 0.33), 0.11, shell, "contact_gold", bevel=0)
    _switch_tracks(shell)


def _switch_tracks(shell):
    """Representative etched tracks with mitred bends on the two rear flexes."""
    routes = [
        [(-43.15, 15.1), (-43.15, 3.36), (-54.92, -0.96), (-54.92, -17.50),
         (-53.90, -18.52), (-53.90, -28.3)],
        [(-42.66, 15.1), (-42.66, 3.02), (-53.0, -0.78), (-53.0, -5.82)],
        [(-42.17, 15.1), (-42.17, 8.5)],
        [(-41.68, 15.1), (-41.68, 1.56), (-43.56, -0.32), (-47.5, -0.32)],
        [(-41.19, 15.1), (-41.19, 8.5)],
        [(-40.70, 15.1), (-40.70, -4.52), (-42.0, -5.82)],
        [(-40.21, 15.1), (-40.21, -18.16), (-41.65, -19.6)],
        [(-39.72, 15.1), (-39.72, -26.37), (-41.65, -28.3)],
        [(-43.15, 18.25), (-43.15, 26.9), (-41.15, 28.9), (-31.5, 28.9),
         (-29.9, 27.3), (-23.15, 27.3)],
        [(-42.17, 18.25), (-42.17, 22.5)],
        [(-41.19, 18.25), (-41.19, 22.5)],
        [(-39.72, 18.25), (-39.72, 25.46), (-37.88, 27.3), (-31.5, 27.3)],
        [(-53.0, -5.82), (-42.0, -5.82)],
        [(-47.5, -0.32), (-47.5, -14.48), (-42.38, -19.6)],
        [(-53.9, -19.6), (-50.2, -19.6), (-48.4, -21.4), (-45.15, -21.4),
         (-43.35, -19.6), (-41.65, -19.6)],
        [(27.45, 26.7), (28.75, 26.7), (29.65, 27.6), (30.7, 27.6)],
        [(27.45, 27.3), (30.7, 27.3)],
        [(27.45, 28.5), (28.02, 28.5), (28.7, 29.18), (38.82, 29.18), (40.7, 27.3)],
        [(27.45, 26.1), (28.10, 26.1), (28.87, 25.33), (38.73, 25.33), (40.7, 27.3)],
    ]
    vertices, faces = [], []
    for route in routes:
        start = len(vertices)
        centers = [Vector(p) for p in route]
        normals = [(b - a).orthogonal().normalized() for a, b in zip(centers, centers[1:])]
        for index, point in enumerate(centers):
            incoming = normals[max(index - 1, 0)]
            outgoing = normals[min(index, len(normals) - 1)]
            half = (incoming + outgoing) * (0.078 / (1 + incoming.dot(outgoing)))
            for y, sign in ((33.32, -1), (33.38, -1), (33.38, 1), (33.32, 1)):
                x, z = point + half * sign
                vertices.append((x, y, z))
        faces.extend(tuple(start + i for i in face)
                     for face in bridge_faces(4, len(centers), cap=True))
    mesh_part("Z50II_rear_switch_tracks", vertices, faces, shell, "copper_metal",
              origin=(-6.0, 33.35, 0.0))


def _symbols(parent, role, x, z, *, y=INK):
    """Solid ink silhouettes in the tangent plane; no camera-facing sprites."""
    vertices, faces = [], []

    def polygon(points):
        count = len(points)
        indices = tuple(range(len(vertices), len(vertices) + count))
        vertices.extend([(x - a, y, z + b) for a, b in points])
        area = sum(a * d - b * c for (a, b), (c, d) in zip(points, points[1:] + points[:1]))
        faces.append(indices if area > 0 else tuple(reversed(indices)))

    def stroke(a, b, weight=0.18):
        (u, v), (p, q) = a, b
        dx, dy = p - u, q - v
        k = weight * 0.5 / (dx * dx + dy * dy) ** 0.5
        m, n = -dy * k, dx * k
        polygon(((u + m, v + n), (u - m, v - n), (p - m, q - n), (p + m, q + n)))

    def ring(cx, cz, radius, width=0.19):
        outer = _arc(cx, cz, radius, 0, tau, 32)
        inner = _arc(cx, cz, radius - width, 0, tau, 32)
        for i in range(32):
            polygon((outer[i], outer[i + 1], inner[i + 1], inner[i]))

    def box(u, v, w, h, t=0.18):
        for s in (-1, 1):
            m, n = u + s * (w - t) / 2, v + s * h / 2
            stroke((m, v - h / 2), (m, v + h / 2), t)
            stroke((u - w / 2, n), (u + w / 2, n), t)

    if role == "playback":
        box(0, 0, 3.65, 2.46, 0.24)
        polygon(((-0.55, -0.81), (0.94, 0), (-0.55, 0.81)))
    elif role == "delete":
        polygon(((-1.07, 0.77), (-0.89, -1.53), (0.89, -1.53), (1.07, 0.77),
                 (0.86, 0.77), (0.68, -1.29), (-0.68, -1.29), (-0.86, 0.77)))
        for i in (-0.37, 0, 0.37):
            stroke((i, 0.59), (i, -1.08), 0.17)
        stroke((-1.32, 1.03), (1.32, 1.03), 0.28)
        stroke((-0.52, 1.39), (0.52, 1.39), 0.27)
    elif role == "drive":
        box(-1.02, -0.22, 1.65, 1.12)
        stroke((-1.43, 0.72), (0.04, 0.72))
        stroke((0.03, 0.79), (0.03, -0.43))
        stroke((-1.09, 1.07), (0.38, 1.07))
        stroke((0.37, 1.15), (0.37, 0.50))
        ring(1.07, -0.15, 0.94)
        stroke((1.07, -0.15), (1.61, 0.23))
        stroke((0.83, 0.98), (1.28, 0.98))
    elif role == "monitor":
        box(0, 0, 2.48, 1.58, 0.21)
        for s in (-1, 1):
            stroke((1.74 * s, 1.02), (2.04 * s, 0))
            stroke((2.04 * s, 0), (1.74 * s, -1.02))
    elif role == "zoom_in":
        ring(-0.28, 0.28, 1.32, 0.25)
        stroke((0.58, -0.61), (1.52, -1.60), 0.39)
        stroke((-0.28, -0.46), (-0.28, 1.0), 0.19)
        stroke((-1.03, 0.28), (0.46, 0.28), 0.19)
    elif role == "zoom_out":
        ring(0.83, 0.15, 0.98, 0.19)
        stroke((1.40, -0.46), (2.01, -1.10), 0.28)
        stroke((0.33, 0.15), (1.31, 0.15), 0.20)
        for cx in (-1.77, -1.04, -0.31):
            for v in (-0.77, -0.06, 0.65):
                if cx < -0.40 or v < -0.65:
                    stroke((cx - 0.24, v), (cx + 0.24, v), 0.47)
    elif role == "key":
        ring(-0.88, 0, 0.67)
        stroke((-0.3, 0), (1.62, 0), 0.22)
        stroke((1.40, 0.02), (1.40, -0.56), 0.23)
        stroke((0.93, 0.02), (0.93, -0.43), 0.23)
    if role in BUTTONS:
        # Keep the corners of rectangular pictograms on the flat crown.
        edge = max(hypot(a - x, b - z) for a, _, b in vertices)
        scale = min(1, (BUTTONS[role][2] - 0.76) / edge)
        vertices = [(x + (a - x) * scale, y, z + (b - z) * scale) for a, _, b in vertices]
    return mesh_part("Z50II_rear_ink_" + role, vertices, faces, parent, "silk_white",
                     origin=(x, y, z))


def _seat(shell, role, x, z, radius):
    # The lip sits outside the entire removal envelope, including the cap skirt.
    _turned("Z50II_rear_" + role + "_seat", x, z,
            [(radius + 0.91, 36.40), (radius + 0.86, 36.67), (radius + 0.67, 36.91),
             (radius + 0.43, 37.00), (radius + 0.26, 36.95), (radius + 0.18, 36.75),
             (radius + 0.18, 36.40)], shell, "button_black", annular=True)
    bore = 7.04 if role == "dpad" else 1.23
    _turned("Z50II_rear_" + role + "_bore", x, z,
            [(radius + 0.3, 36.43), (radius + 0.3, 36.555), (bore, 36.555),
             (bore, 36.43)], shell, "stray_light_trap", annular=True, segments=36)


def _button(name, x, z, radius, parent, collection):
    r = radius
    return _turned(name, x, z,
                   [(0.85, 33.95), (1.01, 34.12), (1.01, 36.57),
                    (r - 0.13, 36.59), (r, 36.71), (r, 37.43), (r - 0.06, 37.77),
                    (r - 0.23, 38.04), (r - 0.46, 38.22), (r - 0.73, CAP_HEIGHT)],
                   parent, "dial_black", collection=collection)


def _selector(shell, collection):
    x, z = PAD
    _seat(shell, "dpad", x, z, 7.71)
    pad = _turned("Z50II-07-011_direction_pad", x, z,
                  [(7.57, 36.60), (7.71, 36.83), (7.71, 37.57), (7.59, 38.06),
                   (7.36, 38.34), (7.04, 38.46), (6.43, 38.35), (5.56, 38.12),
                   (4.92, 37.94), (4.23, 37.80), (3.70, 37.75), (3.43, 37.61),
                   (3.31, 37.39), (3.31, 36.60)],
                  None, "dial_black", collection=collection, annular=True, segments=72)
    pad["seatObject"] = "Z50II_rear_dpad_seat"
    for label, dx, dz in DIRECTIONS:
        _turned(f"Z50II_rear_pad_stem_{label}", x + 5.5 * dx, z + 5.5 * dz,
                [(0.66, 33.95), (0.85, 34.12), (0.85, 36.80)], pad,
                "button_black", segments=24)
        # The raised arrows follow the selector's shallow, concave front face.
        pts = [(x + r * dx - t * dz, 38.14 + (r - 5.55) * 0.26 + lift,
                z + r * dz + t * dx) for lift in (-0.10, 0.16)
               for r, t in ((6.77, 0), (5.27, 0.95), (5.27, -0.95))]
        faces = [(0, 1, 2), (5, 4, 3), (1, 0, 3, 4), (2, 1, 4, 5), (0, 2, 5, 3)]
        mesh_part("Z50II_direction_pad_" + label, pts, faces, pad, "dark_anodized",
                  origin=(x + 5.9 * dx, 38.25, z + 5.9 * dz), bevel=0.075)
    ok = _button("Z50II-07-012_ok_button", x, z, 2.96, None, collection)
    lettering("Z50II_rear_ink_OK", "OK", (x, INK, z), 3.13, 1.54, ok, face="rear")
    return pad, ok


def controls(shell, collection):
    independent = {"menu": "008", "playback": "009", "delete": "010"}
    buttons = {}
    for role, (x, z, radius) in BUTTONS.items():
        _seat(shell, role, x, z, radius)
        prefix = f"Z50II-07-{independent[role]}" if role in independent else "Z50II_rear"
        obj = _button(f"{prefix}_{role}_button", x, z, radius,
                      None if role in independent else shell, collection)
        obj["seatObject"] = f"Z50II_rear_{role}_seat"
        buttons[role] = obj
        if role in ("menu", "disp"):
            text = role.upper()
            lettering("Z50II_rear_ink_" + text, text, (x, INK, z),
                      4.18 if role == "menu" else 3.87, 1.13, obj, face="rear")
        elif role == "ae_lock":
            for text, dz in (("AE-L", 0.66), ("AF-L", -0.66)):
                lettering("Z50II_rear_ink_" + text, text, (x, INK, z + dz),
                          3.55, 1.04, obj, face="rear")
            _symbols(shell, "key", x, z + 6.4, y=36.55)
        elif role == "info":
            lettering("Z50II_rear_ink_i", "i", (x, INK, z), 1.08, 3.25,
                      obj, face="rear", italic=True)
        else:
            _symbols(obj, role, x, z)
    lettering("Z50II_rear_ink_help", "?", (-45.1, 36.55, -32.85), 1.72, 2.34,
              shell, face="rear")
    _turned("Z50II_rear_access_lamp_rim", -37.6, -13.5,
            [(0.87, 36.47), (0.72, 36.65)], shell, "stray_light_trap", segments=24)
    _turned("Z50II_rear_access_lamp", -37.6, -13.5,
            [(0.50, 36.61), (0.41, 36.75), (0.29, 36.81)], shell, "display_glass",
            segments=24)
    pad, ok = _selector(shell, collection)
    return buttons["menu"], buttons["playback"], buttons["delete"], pad, ok
