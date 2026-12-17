"""Illustrative PCB artwork and packages, in millimetres on the XZ plane.

The laminate sits between -Y (component side) and +Y (connector side).
Copper routes and footprints illustrate the construction, not a Nikon netlist.
"""

from math import cos, hypot, pi, sin

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from .materials import get_material
from .precision import lettering, mesh_part


MOUNTS = ((-19, -20), (18, -18), (-18, 19), (17, 18))
SOCKETS = ((-16, -17), (-7, -17), (2, -18.5), (12, -17), (18, -2))
SPREADER_BORES = ((-9.3, 13.45), (7.25, 13.45))
# Package centre and contact-array half-extents, shared by lands and leads.
ARRAYS = ((-3, 18, 4, 4), (-15, 10, 3, 2), (9.5, 18, 3, 2))


def _circle(x, z, r, n):
    return [(x + r * cos(i * 2 * pi / n), z + r * sin(i * 2 * pi / n)) for i in range(n)]


def _rect(x, z, w, h, cut=0):
    a, b, l, u = x - w / 2, x + w / 2, z - h / 2, z + h / 2
    if not cut:
        return [(a, l), (b, l), (b, u), (a, u)]
    return [(a + cut, l), (b - cut, l), (b, l + cut), (b, u - cut),
            (b - cut, u), (a + cut, u), (a, u - cut), (a, l + cut)]


class _Batch:
    """Build many features in one mesh, with one draw group per finish."""

    def __init__(self, y, side):
        self.y, self.side = y, side
        self.vertices, self.faces, self.indices = [], [], []
        self.materials = {}

    def emit(self, name, parent=None, *, collection=None, origin=None):
        if not self.faces:
            return
        obj = mesh_part(name, self.vertices, self.faces, parent, None, collection=collection,
                        origin=origin if origin is not None else (0, self.y, 0))
        for role in self.materials:
            obj.data.materials.append(get_material(role))
        obj.data.polygons.foreach_set("material_index", self.indices)
        if "brushed_shield" in self.materials:
            # Continue the brushed-metal roughness across the sheet and ribs.
            uv = obj.data.uv_layers.new(name="UVMap")
            for loop in obj.data.loops:
                x, _, z = self.vertices[loop.vertex_index]
                uv.data[loop.index].uv = (x / 26, z / 26)
        return obj

    def loop(self, points, height):
        start = len(self.vertices)
        self.vertices.extend((x, self.y + self.side * height, z) for x, z in points)
        return tuple(range(start, len(self.vertices)))

    def face(self, indices, role):
        self.faces.append(tuple(indices) if self.side < 0 else tuple(reversed(indices)))
        self.indices.append(self.materials.setdefault(role, len(self.materials)))

    def join(self, lower, upper, role):
        for i in range(len(lower)):
            self.face((lower[i - 1], lower[i], upper[i], upper[i - 1]), role)

    def flat(self, points, height, role):
        self.face(self.loop(points, height), role)

    def ring(self, x, z, radius, bore, height, role, n=12):
        outer = self.loop(_circle(x, z, radius, n), height)
        inner = self.loop(_circle(x, z, bore, n), height)
        self.join(outer, inner, role)

    def block(self, x, z, w, h, bottom, top, role, *, cut=0, bevel=0):
        a = self.loop(_rect(x, z, w, h, cut), bottom)
        b = self.loop(_rect(x, z, w, h, cut), top - bevel)
        self.face(a[::-1], role)
        self.join(a, b, role)
        if bevel:
            c = self.loop(_rect(x, z, w - 2 * bevel, h - 2 * bevel, cut * .75), top)
            self.join(b, c, role)
            b = c
        self.face(b, role)


def profile_plate(name, outline, holes, origin, thickness, collection, *, board=False, metal="brushed_shield", flange=None):
    """Closed stamped sheet or copper-clad laminate, including real cut-outs.

    The perimeter is counterclockwise in XZ, with the openings wound in reverse.
    Share cap and wall vertices to avoid coincident faces at the plated bores.
    """
    contours = [list(outline)] + [loop[::-1] for loop in holes]
    profile = [point for loop in contours for point in loop]
    # Constrain the tessellation to every edge. A simple polygon fill can make
    # zero-area triangles along a row of collinear slot corners. CDT takes CCW
    # faces, then tags triangles in a cut-out with both the sheet and hole ID.
    boundaries = []
    start = 0
    for loop in contours:
        indices = tuple(range(start, start + len(loop)))
        boundaries.append(indices[::-1] if start else indices)
        start += len(loop)
    _, _, triangles, vertices, _, sources = delaunay_2d_cdt(
        [Vector(point) for point in profile], [], boundaries, 1, 1e-6
    )
    batch = _Batch(origin[1], -1)
    half = thickness / 2
    if board:
        layers = ((half - .09, "pcb_green"), (.035, "ceramic_tan"),
                  (-.035, "copper_metal"), (-half + .09, "ceramic_tan"), (-half, "pcb_green"))
    else:
        layers = ((-half, metal),)
    front = previous = batch.loop(profile, half)
    for depth, role in layers:
        following = batch.loop(profile, depth)
        start = 0
        for i, loop in enumerate(contours):
            stop = start + len(loop)
            wall = "contact_gold" if board and start else role
            lower = following[start:stop]
            if i == 1 and flange:
                # Single lathed load shoulder, welded to both faces with the
                # exact cap vertices. No coplanar discs or hidden mating walls.
                assert not board
                for radius, lift in flange:
                    ledge = batch.loop(_circle(0, 0, radius, len(loop))[::-1], lift)
                    batch.join(lower, ledge, wall)
                    lower = ledge
            batch.join(lower, previous[start:stop], wall)
            start = stop
        previous = following
    skin = "pcb_green" if board else metal
    for triangle, source in zip(triangles, sources):
        if source != [0]:
            continue
        indices = [vertices[i][0] for i in triangle]
        batch.face([front[i] for i in indices], skin)
        batch.face([following[i] for i in indices[::-1]], skin)
    return batch.emit(name, origin=origin, collection=collection)


def _array_points(spec):
    x, z, nx, nz = spec
    for i in range(-nx, nx + 1):
        for j in range(-nz, nz + 1):
            if abs(i) >= nx - 1 or abs(j) >= nz - 1:
                yield x + i, z + j


def _offsets(points):
    """Unit offsets of a polyline with mitred bends."""
    normals = []
    for (x, z), (xx, zz) in zip(points, points[1:]):
        length = hypot(xx - x, zz - z)
        normals.append(((z - zz) / length, (xx - x) / length))
    yield normals[0]
    for (a, b), (c, d) in zip(normals, normals[1:]):
        factor = 1 + a * c + b * d
        yield (a + c) / factor, (b + d) / factor
    yield normals[-1]


class _Board:
    def __init__(self, root, y, side, label):
        self.root, self.y, self.side, self.label = root, y, side, label
        self.traces = _Batch(y, side)
        self.pads = _Batch(y, side)
        self.silk = _Batch(y, side)
        self.components = _Batch(y, side)
        self.passives = _Batch(y, side)

    def emit(self):
        for name, group in (("routes", self.traces), ("lands", self.pads), ("registration", self.silk),
                            ("circuits", self.components), ("passives", self.passives)):
            group.emit(f"Z50II_{self.label}_{name}", self.root)

    def via(self, x, z, r=.19):
        # Tented via centres recessed below their exposed gold collars.
        self.pads.ring(x, z, r, r * .47, .016, "contact_gold", n=8)
        self.pads.flat(_circle(x, z, r * .47, 8), .012, "pcb_black")

    def bus(self, points, count, pitch=.42, width=.115, ends="both"):
        normals = list(_offsets(points))
        for lane in range(count):
            d = (lane - (count - 1) / 2) * pitch
            left, right = [], []
            for (x, z), (a, b) in zip(points, normals):
                x, z = x + a * d, z + b * d
                left.append((x + a * width / 2, z + b * width / 2))
                right.append((x - a * width / 2, z - b * width / 2))
            ll = self.traces.loop(left, .008)
            rr = self.traces.loop(right, .008)
            for i in range(1, len(points)):
                self.traces.face((rr[i - 1], rr[i], ll[i], ll[i - 1]), "pcb_trace")
            for i, end in ((0, "start"), (-1, "end")):
                if ends in ("both", end):
                    self.via((left[i][0] + right[i][0]) / 2, (left[i][1] + right[i][1]) / 2, pitch * .39)

    def frame(self, x, z, w, h):
        """Printed corner brackets and an asymmetric pin-one triangle."""
        for sx in (-1, 1):
            for sz in (-1, 1):
                a, b = x + sx * w / 2, z + sz * h / 2
                self.silk.flat(_rect(a - sx * .41, b, .92, .10), .019, "silk_white")
                self.silk.flat(_rect(a, b - sz * .41, .10, .72), .019, "silk_white")
        a, b = x - w / 2, z + h / 2
        self.silk.flat(((a + .17, b - .75), (a + .75, b - .17), (a + .17, b - .17)), .019, "silk_white")

    def strip(self, x, z, count, dx, dz, *, size=1, upright=False, resistor=False):
        """A row of two-terminal passives, with solder shoulders on both ends."""
        group = self.passives
        for i in range(count):
            cx, cz = x + dx * i, z + dz * i
            role = "pcb_black" if resistor else "ceramic_tan"
            top = (.28 if resistor else .46) * size
            # Profile from one plated end to the other. Share the two seams.
            last = None
            for j, t in enumerate((-.74, -.42, .42, .74)):
                section = ((-.36, .018), (.36, .018), (.36, top - .06),
                           (.29, top), (-.29, top), (-.36, top - .06))
                start = len(group.vertices)
                for across, height in section:
                    a, b = t * size, across * size
                    px, pz = (cx - b, cz + a) if upright else (cx + a, cz + b)
                    group.vertices.append((px, self.y + self.side * height, pz))
                current = tuple(range(start, start + len(section)))
                if j == 0:
                    group.face(current[::-1], "solder")
                else:
                    group.join(last, current, role if j == 2 else "solder")
                last = current
            group.face(current, "solder")
            for end in (-.62, .62):
                px, pz = (cx, cz + end * size) if upright else (cx + end * size, cz)
                w, h = (.82, .56) if upright else (.56, .82)
                self.pads.flat(_rect(px, pz, w * size, h * size), .016, "solder")

    def controller(self, x, z, width, height, pins_x, pins_z):
        """Moulded package, index dimple, exposed peripheral solder tabs."""
        self.frame(x, z, width + 1.35, height + 1.35)
        self.components.block(x, z, width, height, .10, .82, "pcb_black", cut=.24, bevel=.13)
        self.components.flat(_circle(x - width / 2 + .60, z + height / 2 - .60, .19, 12), .84, "silk_grey")
        for sign in (-1, 1):
            for i in range(pins_x):
                cx = x + (i - (pins_x - 1) / 2) * .52
                self.components.block(cx, z + sign * (height / 2 + .14), .26, .55, .018, .23, "solder")
            for i in range(pins_z):
                cz = z + (i - (pins_z - 1) / 2) * .52
                self.components.block(x + sign * (width / 2 + .14), cz, .55, .26, .018, .23, "solder")

    def mounts(self, points, radius=1.72):
        for x, z in points:
            self.pads.ring(x, z, radius, .96, .018, "contact_gold", n=24)
            self.silk.ring(x, z, radius + .23, radius + .14, .019, "silk_white", n=24)
            for i in range(8):
                t = 2 * pi * (i + .5) / 8
                self.pads.flat(_circle(x + 1.48 * cos(t), z + 1.48 * sin(t), .10, 8), .028, "copper_metal")

    def legend(self, text, x, z, width):
        lettering(f"Z50II_{self.label}_{text}_legend", text, (x, self.y + self.side * .020, z),
                  width, .71, self.root, face="front" if self.side < 0 else "rear")

    def ground_fence(self, x, z, count, pitch):
        """Ground stitching near the shield edge, interrupted at connectors."""
        self.traces.flat(_rect(x, z + (count - 1) * pitch / 2, .52, (count - 1) * pitch + .52, .16),
                         .008, "pcb_trace")
        for i in range(count):
            self.via(x, z + i * pitch, .165)


def _assembly_side(front):
    # Memory A slides down along the left, the processor up and power to the
    # right. Keep all features in those paths below the contact-plane clearance.
    for x, z, nx, nz in ARRAYS:
        for px, pz in _array_points((x, z, nx, nz)):
            front.pads.flat(_circle(px, pz, .295, 12), .016, "contact_gold")
    front.frame(-3, 18, 11.65, 11.65)
    front.frame(-15, 10, 10.1, 7.65)
    front.frame(9.5, 18, 10.1, 7.65)
    front.frame(14, 0, 8.0, 6.95)
    for sign in (-1, 1):
        for i in range(-5, 6):
            front.pads.flat(_rect(14 + i * .54, sign * 2.98, .27, .77), .016, "contact_gold")
        for i in range(-4, 5):
            front.pads.flat(_rect(14 + sign * 3.48, i * .54, .77, .27), .016, "contact_gold")

    # Processor fanout, memory buses and the power-management region.
    front.bus([(-15.8, 6.1), (-15.8, -7.3), (-10.1, -13), (-8, -13)], 10)
    front.bus([(-11.8, 5.9), (-11.8, 3), (-10.8, 2), (-8.35, 2)], 6)
    front.bus([(-18.9, 5.9), (-18.9, -13.4), (-17.7, -14.6), (-17.7, -16.2)], 4)
    front.bus([(-12.3, 11.6), (-10.4, 11.6), (-7.8, 14.2), (-7, 14.2)], 5, ends="none")
    front.bus([(-4, 12.1), (-4, 10.5), (-5, 9.5), (-5, 4.55)], 9)
    front.bus([(.25, 12.1), (.25, 10.2), (3.5, 6.95), (3.5, 3.6), (1.2, 1.3), (.48, 1.3)], 5)
    front.bus([(9.5, 14.05), (9.5, 12.5), (12.5, 9.5), (12.5, 6.1)], 8)
    front.bus([(6, 14), (6, 10.5), (8.2, 8.3), (8.2, 5.6)], 5)
    front.bus([(14.8, 15.5), (15.9, 14.4), (18, 14.4), (18, 13.6)], 4)
    front.bus([(2.8, 18), (4.35, 18)], 8)
    front.bus([(-4, -3.45), (-4, -5), (-4.9, -5.9), (-4.9, -7.4)], 7)
    front.bus([(.55, -1.2), (1.9, -1.2), (4.1, -3.4), (4.1, -6.4)], 5)
    front.bus([(2.4, -14), (2.4, -16.6), (-.4, -19.4), (-.4, -23.5)], 7)
    front.bus([(13, -8), (13, -10.8), (9.4, -14.4), (9.4, -17.4)], 6)
    front.bus([(-9.3, .22), (-9.3, -4.85), (-7.9, -6.25), (-7.9, -9.2)], 4)
    front.bus([(4.8, -17.2), (4.8, -19.4), (8.9, -23.5), (14.7, -23.5)], 4)

    front.controller(-4, .6, 7.15, 6.25, 12, 10)
    front.controller(-4.5, -10.9, 5.2, 4.85, 8, 7)
    front.controller(2.5, -10.7, 4.15, 4.05, 6, 6)
    front.controller(18.6, 10.4, 4.2, 4.35, 6, 6)
    front.controller(-11.9, -19.2, 5.2, 4.6, 8, 6)
    front.controller(11.9, -19.5, 4.05, 3.45, 6, 5)
    # Small oscillator with a seam and a metal lid.
    front.components.block(-12.95, 19.1, 5.4, 3.35, .02, .48, "pcb_black", cut=.4)
    front.components.block(-12.95, 19.1, 5.1, 3.10, .48, .96, "solder", cut=.48, bevel=.15)
    front.components.block(-12.95, 19.1, 4.5, 2.52, .96, 1.04, "brushed_shield", cut=.41, bevel=.06)
    front.components.flat(_circle(-14.55, 19.7, .22, 12), 1.05, "pcb_black")
    for x in (-22.1, 22.6):
        # Keep the full +X removal corridor clear of the power capacitors.
        front.strip(x, 8.35, 7, 0, 1.14, size=.88)
        front.strip(x, 17.2, 3, 0, .92, size=.75, resistor=True)
    front.strip(-22.1, 4.45, 3, 0, 1.15, size=.94)
    front.strip(-22.1, -13.6, 8, 0, 1.18, size=1.10)
    front.strip(-21.9, -3.65, 6, 0, 1.25, size=.85, resistor=True)
    front.strip(-17.75, 15.3, 8, 1.12, 0, size=1, upright=True)
    front.strip(-14.85, 22.8, 5, 1.3, 0, size=1, upright=True, resistor=True)
    front.strip(5.15, 23.65, 9, 1.09, 0, size=.81, upright=True)
    front.strip(-8.22, 5.3, 6, 0, 1.1, size=.85)
    front.strip(-1.32, 5.3, 4, 0, 1, size=.85, resistor=True)
    front.strip(5.85, 1.3, 4, 0, 1.4, size=1.08)
    front.strip(5.45, -6.35, 6, 0, 1.02, size=.83, resistor=True)
    front.strip(-.7, -7.45, 4, 0, 1, size=.88)
    front.strip(-6.9, -15.45, 7, 1.03, 0, size=.82, upright=True)
    front.strip(-7.45, -21.7, 5, 0, 1.05, size=.86)
    front.strip(-4.35, -22.3, 3, 0, 1.6, size=1.42)
    front.strip(-13.9, -23.36, 8, 1.13, 0, size=.84, upright=True, resistor=True)
    front.strip(7.1, -14.5, 5, 0, 1.23, size=.91)
    front.strip(13.5, -15.5, 3, 0, 1.3, size=.93)
    front.strip(6.8, -19.1, 3, 0, .92, size=.75, resistor=True)
    front.strip(16, 6.75, 6, 1.15, 0, size=.82, upright=True)
    front.strip(21.5, -19.9, 4, 0, 1.06, size=.79)
    for i in range(6):
        front.pads.flat(_circle(-3.9 + i * 1.52, 24.65, .36, 12), .016, "contact_gold")
    front.ground_fence(-20.43, -15.4, 14, .91)
    front.ground_fence(-20.43, -.7, 7, .91)
    front.ground_fence(23.42, -3.8, 11, .98)
    front.ground_fence(14.58, -14.5, 7, .9)
    front.legend("PWR", 8.36, 1.86, 2.22)
    front.legend("GND", -18.9, -23.33, 2.28)
    for x, z in ((21.45, 4.75), (-13.05, -10.5), (-20.67, 16.51), (19.75, -22.55)):
        front.silk.ring(x, z, .68, .57, .019, "silk_white")
        front.pads.flat(_circle(x, z, .36, 12), .016, "contact_gold")
    for i in range(5):
        front.pads.flat(_rect(-13.45 + i * .65, -2.55, .32, .85), .016, "contact_gold")


def _connector_side(rear):
    for cx, cz in SOCKETS:
        for i in range(-6, 7):
            rear.pads.flat(_rect(cx + i * .50, cz + 1.48, .31, 1.05), .016, "contact_gold")
        rear.frame(cx, cz, 8.6, 3.1)
    rear.controller(-14, 9.4, 7, 6.25, 11, 10)
    rear.controller(11.4, 9.6, 6.4, 5.6, 10, 9)
    rear.controller(1.3, -2.3, 7.4, 7.4, 12, 12)
    rear.controller(-15.1, -6.3, 4.3, 4.2, 7, 6)
    rear.controller(10.55, -8.5, 4.05, 4.1, 6, 6)
    rear.bus([(-16, -15.5), (-16, -12.7), (-15, -11.7), (-15, -9.25)], 9, pitch=.50, ends="end")
    rear.bus([(-7, -15.5), (-7, -9.55), (-5.2, -7.75), (-5.2, -3.45), (-3.35, -1.6)], 7, pitch=.50, ends="end")
    rear.bus([(2, -17), (2, -13.5), (.25, -11.75), (.25, -6.9)], 7, pitch=.50, ends="end")
    rear.bus([(12, -15.5), (12, -14.1), (10.5, -12.6), (10.5, -11.32)], 7, pitch=.50, ends="end")
    rear.bus([(18, -.5), (18, 1.1), (14.5, 4.6), (12, 4.6), (11.1, 5.5)], 5, pitch=.50, ends="end")
    rear.bus([(-10, 10), (-6.6, 10), (-2.5, 5.9), (-2.5, 3.5)], 8)
    rear.bus([(7.5, 9.5), (5, 9.5), (2.8, 7.3), (2.8, 2.2)], 8)
    rear.bus([(-14, 5.3), (-14, 3.8), (-15, 2.8), (-15, -3.55)], 7)
    rear.bus([(-2.9, 12.8), (-.25, 10.15), (-.25, 2.4)], 4)
    rear.bus([(5.9, -1.3), (8.6, -1.3), (10.6, -3.3), (10.6, -5.7)], 6)
    rear.bus([(11.45, 13.25), (11.45, 16.6), (8.2, 19.85), (8.2, 23.5)], 6)
    rear.bus([(-14.25, 13.55), (-14.25, 15.5), (-11.7, 18.05), (-11.7, 21.55)], 6)
    rear.bus([(20.7, 1.7), (20.7, 4.1), (17.9, 6.9), (17.9, 13.55)], 6)
    rear.bus([(-19.7, -15.25), (-19.7, -3.25), (-21.8, -1.15), (-21.8, 3.9)], 4)
    rear.bus([(-9.75, -8.6), (-9.75, 1.85), (-8.25, 3.35), (-5.9, 3.35)], 5)
    rear.bus([(6.5, -15), (6.5, -8.8), (5.05, -7.35), (5.05, -6.36)], 4)
    # A bank of bypass capacitors on the reverse of the processor footprint.
    for x in (-7.8, -5.45, -3.1, -.75, 1.6):
        rear.strip(x, 14.2, 7, 0, 1.28, size=.94)
        for z in (13.24, 22.8):
            rear.via(x, z, .23)
    rear.frame(-3.1, 18, 11.2, 11.7)
    rear.strip(-21.45, 5.6, 8, 0, 1.09, size=.89)
    rear.strip(-19.25, 5.6, 8, 0, 1.09, size=.88, resistor=True)
    rear.strip(-11.85, -2.9, 7, 0, 1.1, size=.89)
    rear.strip(-7.5, 5.3, 3, 0, 1.07, size=.8)
    rear.strip(20.9, 8.25, 6, 0, 1.4, size=1.18)
    rear.strip(4.58, 13, 8, 0, 1.19, size=.92)
    rear.strip(13.8, 14.03, 8, 0, 1.1, size=.87, resistor=True)
    rear.strip(-9.4, -14.2, 5, 0, 1.09, size=.78)
    rear.strip(-3.4, -14.1, 6, 0, 1.22, size=1.04)
    rear.strip(-19, .8, 3, 1.12, 0, size=.86, upright=True)
    rear.strip(8.28, 1.26, 5, 1.06, 0, size=.88, upright=True)
    rear.strip(-14.5, -21.5, 10, 1.18, 0, size=1, upright=True)
    rear.strip(7.76, -21.5, 7, 1.05, 0, size=.85, upright=True, resistor=True)
    for i in range(10):
        rear.pads.flat(_circle(-5.6 + 1.17 * i, -23.93, .40, 12), .016, "contact_gold")
    for i in range(6):
        rear.pads.flat(_circle(-18.5 + 1.1 * i, 23.35, .34, 12), .016, "contact_gold")
    rear.ground_fence(22.54, 4.55, 14, .88)
    rear.ground_fence(-22.54, -15.18, 14, .88)
    rear.ground_fence(14.42, -13.7, 10, .83)
    rear.legend("FPC", 2.25, -21.42, 2.2)
    rear.legend("GND", 17.86, -21.66, 2.28)
    for x, z in ((-20.41, 15.64), (15.58, -21.62), (1.51, 24.67), (-17.6, -12.25)):
        rear.silk.ring(x, z, .68, .57, .019, "silk_white")
        rear.pads.flat(_circle(x, z, .36, 12), .016, "contact_gold")


def main_board(name, outline, collection):
    holes = [_circle(x, z, .96, 24) for x, z in MOUNTS]
    root = profile_plate(name, outline, holes, (0, 22.5, 0), 1, collection, board=True)
    front = _Board(root, 22, -1, "main_front")
    rear = _Board(root, 23, 1, "main_rear")
    for face in (front, rear):
        face.mounts(MOUNTS)
    _assembly_side(front)
    _connector_side(rear)
    front.emit()
    rear.emit()
    return root


def _fold_board(root, center, rotation):
    """Build in unrolled board coordinates, then orient the whole rigid stack."""
    from mathutils import Matrix
    import bpy
    bpy.context.view_layer.update()
    root.matrix_world = Matrix.Translation(Vector(center)*.001) @ rotation.to_4x4()
    bpy.context.view_layer.update()
    return root


def _small_laminate(name, outline, thickness, mounts, collection, label):
    holes = [_circle(x,z,.69,24) for x,z in mounts]
    board = profile_plate(name,outline,holes,(0,0,0),thickness,collection,board=True)
    board["boardThicknessMm"] = thickness
    board["platedMounts"] = len(holes)
    sides = []
    for face, side in (("a",-1),("b",1)):
        layer = _Board(board, thickness*side*.5, side, label+"_"+face)
        for x,z in mounts:
            layer.pads.ring(x,z,1.103,.693,.019,"contact_gold",n=24)
            layer.silk.ring(x,z,1.251,1.181,.018,"silk_white",n=24)
        sides.append(layer)
    return board, *sides


def _zif(layer, x, z, width, pins):
    """FPC socket body, locking tongue, end tabs and individual exposed fingers."""
    layer.components.block(x,z,width,1.76,.018,.68,"ceramic_tan",cut=.19,bevel=.081)
    layer.components.block(x,z-.19,width-.68,.87,.678,.96,"pcb_black",cut=.09,bevel=.07)
    for i in range(pins):
        u=x+(i-(pins-1)*.5)*(width-1.38)/(pins-1)
        layer.components.block(u,z+1.006,.18,.46,.018,.23,"contact_gold")
        layer.components.block(u,z-.803,.18,.19,.674,.726,"contact_gold")
    for sign in (-1,1):
        layer.components.block(x+sign*width*.5,z,.38,1.01,.018,.25,"solder",bevel=.04)


def port_board(name,collection):
    """Teaching layout for the four sockets, ESD protection and a folded link."""
    from mathutils import Matrix
    outline=[(-9,-17.81),(-7.81,-19),(7.96,-19),(9,-17.96),
             (9,15.8),(7.6,17.2),(7.6,18.55),(7.15,19),(-7.5,19),(-9,17.5)]
    root,a,b=_small_laminate(name, outline, .96, ((-7.28,-17.2),(7.21,-17.17),(-7.26,17.18)),
                             collection,"ports")
    a.ground_fence(-8.08,-14.2,28,1.08)
    a.ground_fence(8.06,-14.16,27,1.14)
    # Outer face. Circular footprints of the audio jacks, staggered mounting
    # tabs, shields and the high-density rows underneath HDMI and USB-C.
    for j,z in enumerate((15.67,8.61)):
        a.pads.ring(-.59,z,2.65,2.28,.015,"solder",n=36)
        a.silk.ring(-.59,z,2.92,2.83,.019,"silk_white",n=36)
        for sign in (-1,1):
            for offset in (-1.12,1.12):
                a.pads.flat(_rect(-.59+sign*3.21,z+offset,.72,.95,.09),.020,"contact_gold")
        a.bus([(-3.74,z-.33),(-4.75,z-.33),(-5.54,z-1.12),(-5.54,z-3.41)],3,pitch=.31,width=.114)
        a.bus([(2.52,z+.24),(3.33,z+.24),(4.42,z-.85),(6.63,z-.85)],3,pitch=.34)
        a.strip(5.15,z+1.47,3,.84,0,size=.76,upright=True)
        a.legend(("MIC","OUT")[j],5.14,z-2.06,2.6)
    for row,(z,h,n,pitch) in enumerate(((-3.63,6.32,10,.49),(-12,8.69,12,.50))):
        a.frame(.48,z,4.21,h+.43)
        for sign in (-1,1):
            for i in range(n):
                w=z+(i-(n-1)/2)*pitch
                a.pads.flat(_rect(.48+sign*1.03,w,1.17,.234,.06),.023,"contact_gold")
            for offset in (-1,1):
                a.pads.flat(_rect(.48+sign*2.13,z+offset*(h*.5-.80),.94,1.31,.17),.019,"solder")
        a.bus([(-1.00,z),(-2.31,z),(-4.0,z+1.69),(-6.95,z+1.69)],5,pitch=.31,width=.115)
        a.bus([(2.04,z),(3.11,z),(4.52,z-1.41),(6.89,z-1.41)],4,pitch=.35)
        a.strip(3.78,z+2,4,.84,0,size=.72,upright=True,resistor=True)
        a.legend(("HDMI","USB")[row],-4.8,z-1.24,3.17)
    a.bus([(-4.26,3.24),(2.18,3.24),(3.36,4.42),(6.89,4.42)],4,pitch=.33)
    a.strip(-4.94,1.4,6,.82,0,size=.71,upright=True)
    for i in range(11):
        a.pads.flat(_rect(-3.5+.70*i,-17.63,.47,1.18,.06),.024,"contact_gold")
    # Back face. Small controllers, passive filters and solder mask test points.
    b.ground_fence(8.04,-14.42,23,1.29)
    for x,z in ((-4.61,9.11),(4.52,11.12),(-4.57,-.39),(4.52,-11.78)):
        b.controller(x,z,3.61,3.84,6,6)
        b.strip(x-1.47,z-3.06,5,.75,0,size=.63,upright=True)
        b.strip(x-1.47,z+3.08,5,.75,0,size=.63,upright=True,resistor=True)
    b.bus([(1.18,-14.26),(1.18,5.90),(-1.15,8.23),(-1.15,15.61)],5,pitch=.352,width=.117)
    b.bus([(-1.99,4.27),(-1.99,-6.55),(-4.97,-9.53),(-4.97,-13.05)],4,pitch=.31)
    b.bus([(2.94,-14.86),(2.94,-10.66),(5.15,-8.45),(6.76,-8.45)],4,pitch=.32)
    b.strip(3.98,-4.54,4,.81,0,size=.65,upright=True,resistor=True)
    b.legend("I/O",-4.62,14.36,2.27)
    _zif(b,0,-17.21,8,16)
    a.emit()
    b.emit()
    return _fold_board(root,(47.23,17,-2.1),Matrix.Rotation(pi/2,3,"Z"))


def dial_board(name, collection):
    """Illustrative rotary encoder with an annular wiper pattern under the dial."""
    from mathutils import Matrix
    outline=[(-11,-4.55),(-9.55,-6),(10.24,-6),(11,-5.24),(11,4.93),(9.93,6),(-10.18,6),(-11,5.18)]
    root,a,b=_small_laminate(name,outline,.60,((-9.1,4.18),(9.14,-4.11)),collection,"rotary")
    a.pads.ring(-.92,1.66,1.74,1.48,.018,"contact_gold",n=44)
    a.pads.flat(_circle(-.92,1.66,.61,32),.019,"contact_gold")
    for arc in range(16):
        a0=2*pi*arc/16+.03
        if arc in (2,8,14):
            continue
        a1=a0+2*pi/16-.06
        points=[(-.92+r*cos(t),1.66+r*sin(t))
                for r,start,end in ((3.56,a0,a1),(2.38,a1,a0))
                for t in (start,(2*start+end)/3,(start+2*end)/3,end)]
        a.pads.flat(points,.018,"contact_gold")
        a.via(-.92+1.99*cos(a0),1.66+1.99*sin(a0),.138)
    a.bus([(-9.81,-3.67),(-6.16,-3.67),(-3.69,-1.2),(-3.69,1.03)],4,pitch=.308)
    a.bus([(-4.11,-4.31),(1.45,-4.31),(5.05,-.71),(8.55,-.71)],4,pitch=.352)
    for i in range(5):
        a.pads.flat(_rect(3.89+.86*i,2.51,.45,1.17,.08),.017,"contact_gold")
    a.ground_fence(9.91,-1.24,5,1.36)
    a.legend("SW1",5.79,4.53,3.04)
    b.controller(-1.07,-.55,3.95,3.72,6,6)
    b.controller(5.24,1.66,3.63,3.15,6,5)
    b.bus([(-8.44,-3.24),(-5.65,-3.24),(-3.61,-1.2),(-3.61,1.47)],5,pitch=.36)
    b.bus([(-4.85,4.44),(2.32,4.44),(3.72,3.04),(7.26,3.04)],3,pitch=.31)
    b.strip(-3.34,-4.2,8,1.01,0,size=.84,upright=True)
    b.strip(5.31,-2.06,3,.96,0,size=.85,upright=True,resistor=True)
    _zif(b,-7.77,.30,5.28,10)
    a.emit()
    b.emit()
    return _fold_board(root,(-34,12,33),Matrix.Rotation(-pi/2,3,"X"))


def sensor_board_detail(board):
    """Show the exposed solder lands and the controller-side fan-out."""
    a=_Board(board,14.7,-1,"imager_a")
    b=_Board(board,15.7,1,"imager_b")
    for side in (-1,1):
        for x in range(-11,12):
            a.pads.flat(_rect(x,side*7.18,.54,1.02,.072),.016,"contact_gold")
            a.via(x,side*6.20)
        for z in range(-5,6):
            a.pads.flat(_rect(side*11.7,z,.88,.51,.071),.016,"contact_gold")
        for i in range(5):
            sign=side
            a.bus([(sign*(i+.94),5.39),(sign*(i+.94),3.18-i*.18),
                   (sign*(4.12+i),-i*.18),(sign*(4.12+i),-5.24)],3,pitch=.245,width=.09)
        b.ground_fence(side*14.44,-7.33,14,1.07)
        b.bus([(side*3.40,4.6),(side*7.12,4.6),(side*10.72,1),(side*10.72,-6.2)],5,pitch=.39)
        b.strip(side*6.16,-4.2,6,0,.97,size=.74)
        b.strip(side*12.96,1.82,6,0,.96,size=.77,resistor=True)
    b.bus([(-3.24,-6.35),(-3.24,-3.52),(-.44,-.72),(-.44,2.40)],5,pitch=.41)
    b.legend("DX",4.27,-5.9,2.4)
    a.emit()
    b.emit()


def _bead(batch, x, z, width, height, lift, *, radius=.40):
    """An embossed rib with a radiused shoulder and a flat crest."""
    border = min(.32, min(width, height) * .30)
    base = batch.loop(_rect(x, z, width, height, radius), 0)
    ledge = batch.loop(_rect(x, z, width - border, height - border, radius * .72), lift * .76)
    crown = batch.loop(_rect(x, z, width - 2 * border, height - 2 * border, radius * .46), lift)
    batch.join(base, ledge, "brushed_shield")
    batch.join(ledge, crown, "solder")
    batch.face(crown, "brushed_shield")


def pressed_shield(name, outline, y, collection, *, rear=False):
    """Pierced tinplate with stamped openings, drawn beads and folded returns."""
    if rear:
        holes = MOUNTS
        slots = [(x, z, 3.48) for x in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5) for z in (13.2, 15.1)]
        ribs = ((0, 19.8, 27, 1.15), (-19.5, 0, 1.15, 31), (19.5, 5.4, 1.15, 14.6),
                (-1, -20.5, 29, 1.15), (12.6, -10, 1.15, 10))
        returns = ((0, 23.23, 30, .47), (0, -23.23, 32, .47),
                   (-22.23, 0, .47, 31), (22.23, 5.3, .47, 17.9))
    else:
        holes = ((-10.5, -12.9), (10.5, -12.9), *SPREADER_BORES)
        slots = [(x, z, 2.82) for x in (-8, -4, 0, 4, 8) for z in (8.7, 10.38)]
        ribs = ((-1, 13.67, 11.8, 1.14), (-13, -.4, 1.12, 19),
                (13, -.4, 1.12, 19), (0, -3.36, 17.7, 1.06))
        returns = ((-.95, 15.75, 19, .44), (-15.75, -1.5, .44, 16),
                   (15.75, -1.5, .44, 16), (-7.27, -10.3, .46, 9), (7.27, -10.3, .46, 9))
    cuts = [_rect(x, z, width, .88, .35) for x, z, width in slots]
    cuts += [_circle(x, z, 1.01, 20) for x, z in holes]
    root = profile_plate(name, outline, cuts, (0, y, 0), .42, collection)
    inner = _Batch(y - .21, -1)
    for x, z, w, h in returns:
        inner.block(x, z, w, h, -.02, .58, "brushed_shield", cut=.13, bevel=.065)
    for x, z, w, h in ribs:
        _bead(inner, x, z, w, h, .615)
    outer = _Batch(y + .21, 1) if rear else inner
    if rear:
        # A broad shallow pressing is visible from the LCD side of the body.
        for spec in ((0, 9.5, 29, 1.35), (-15, -2.2, 1.4, 20.8),
                     (-1.8, -14.1, 24.6, 1.35), (11.3, -2.3, 1.4, 20.7)):
            _bead(outer, *spec, .215)
        _bead(outer, -1.8, -2.3, 18.5, 14, .14, radius=1.8)
        inner.emit(name + "_returns", root)
    else:
        _bead(outer, 0, 2.05, 17.2, 6.0, .205, radius=1.25)
    for x, z in holes:
        lip = outer.loop(_circle(x, z, 1.61, 20), 0)
        top = outer.loop(_circle(x, z, 1.41, 20), .14)
        bore = outer.loop(_circle(x, z, 1.01, 20), .14)
        outer.join(lip, top, "brushed_shield")
        outer.join(top, bore, "solder")
        outer.join(bore, outer.loop(_circle(x, z, 1.01, 20), 0), "brushed_shield")
    outer.emit(name + "_stampings", root)
    return root


def heat_spreader(name, collection):
    # The main thermal contact is left flat for the separate compliant pad.
    # The edge window and pilot bores stay outside its entire footprint.
    outline = _rect(-1, 18.55, 20, 14.9, 1.42)
    cuts = [_circle(x, z, .98, 20) for x, z in SPREADER_BORES]
    cuts += [_circle(x, 24.33, .58, 16) for x, _ in SPREADER_BORES]
    cuts.append(_rect(6.48, 19.25, 2.55, 7.45, .65))
    plate = profile_plate(name, outline, cuts, (-3, 18.75, 18), .58, collection, metal="copper_metal")
    face = _Batch(18.46, -1)
    for x, z in SPREADER_BORES:
        face.ring(x, z, 1.34, .98, .014, "solder", n=20)
        face.ring(x, 24.33, .89, .58, .014, "solder", n=16)
    # A thin graphite contact patch on the shield side.
    face.flat(_rect(-2.56, 18.95, 11.22, 9.55, .83), .018, "pcb_black")
    face.emit("Z50II_spreader_contact_patch", plate)
    return plate


def rf_can(name, collection):
    """Open-bottom stamped cap with a rolled lip and solder tabs."""
    shell = _Batch(23.22, 1)
    # Follow the sheet continuously, from the inner ceiling around its skirt
    # and back across the roof. The lip clears the reverse-side grounding vias.
    sections = ((9.46, 11.46, 1.40), (9.46, 11.46, 0), (10, 12, 0),
                (10, 12, 1.48), (9.75, 11.75, 1.69), (9.46, 11.46, 1.755))
    previous = None
    for w, h, lift in sections:
        profile = shell.loop(_rect(30, 7, w, h, .5), lift)
        if previous:
            shell.join(previous, profile, "brushed_shield")
        else:
            shell.face(profile[::-1], "brushed_shield")
        previous = profile
    shell.face(previous, "brushed_shield")
    root = shell.emit(name, collection=collection, origin=(30, 24.4, 7))
    clips = _Batch(23.22, 1)
    for x in (25, 35):
        for z in (2.8, 7.0, 11.2):
            clips.block(x, z, .34, 1.15, .01, 1.15, "solder", cut=.095, bevel=.08)
    for x in (26.2, 33.8):
        for z in (2.3, 11.7):
            clips.flat(_circle(x, z, .32, 12), 1.771, "solder")
    rim = _Batch(24.975, 1)
    _bead(rim, 30, 7, 7.25, 8.05, .14, radius=.75)
    rim.emit("Z50II_rf_can_pressing", root)
    clips.emit("Z50II_rf_can_retaining_tabs", root)
    return root


def package_detail(root, location, size, array_index):
    """Keep terminals with their removable package and lands on the PCB."""
    x, y, z = location
    width, thickness, height = size
    terminals = _Batch(22, -1)
    stack = _Batch(22, -1)
    top = 22 - y + thickness / 2
    if array_index is not None:
        stack.block(x, z, width + .10, height + .10, .049, .235, "pcb_green", cut=.32, bevel=.045)
        for cx, cz in _array_points(ARRAYS[array_index]):
            # The flattened seating face stands 0.010 mm off its matching land.
            seat = terminals.loop(_circle(cx, cz, .196, 8), .026)
            shoulder = terminals.loop(_circle(cx, cz, .252, 8), .069)
            terminals.face(seat[::-1], "solder")
            terminals.join(seat, shoulder, "solder")
    else:
        for sign in (-1, 1):
            for i in range(-5, 6):
                terminals.block(x + i * .54, z + sign * 2.98, .245, .64, .026, .32, "solder", bevel=.065)
            for i in range(-4, 5):
                terminals.block(x + sign * 3.48, z + i * .54, .64, .245, .026, .32, "solder", bevel=.065)
    terminals.emit(f"{root.name}_lead_contacts", root)
    px, pz = x - width / 2 + .82, z + height / 2 - .82
    stack.flat(_circle(px, pz, .265, 16), top + .014, "silk_grey")
    stack.ring(px, pz, .35, .29, top + .012, "brushed_shield")
    if array_index == 0:
        # A copper rim shows around the cap's dark contact surface.
        stack.flat(_rect(x, z, 7.28, 7.28, .33), 2.010, "pcb_black")
        lettering("Z50II_processor_legend", "EXPEED 7", (x, 19.978, z), 6.18, .91, root,
                  italic=True, material="silk_grey")
    elif array_index is not None:
        # Bare moulding witness marks, no fabricated supplier or part codes.
        for sign in (-1, 1):
            stack.flat(_circle(x + sign * 3.72, z - 2.48, .28, 12), top + .012, "body_black")
        stack.flat(_rect(x, z, 6.55, 4.12, .4), top + .010, "body_black")
    stack.emit(f"{root.name}_substrate", root)


def power_components(root):
    cluster = _Batch(22, -1)
    for x, z, size in ((8.75, -5.18, 3.14), (12.55, -5.72, 3.34), (20.7, -2.18, 3.13)):
        # Moulded ferrite frame with a recessed round winding window.
        cluster.block(x, z, size, size, .07, 1.12, "pcb_black", cut=.36, bevel=.13)
        for sign in (-1, 1):
            cluster.block(x + sign * (size / 2 - .19), z, .68, size - 1.22, .03, .61, "solder", bevel=.09)
        for r in (.59, .77, .95):
            cluster.ring(x, z, r + .12, r, 1.14, "copper_metal", n=20)
        core = cluster.loop(_circle(x, z, .52, 16), 1.12)
        top = cluster.loop(_circle(x, z, .46, 16), 1.22)
        cluster.join(core, top, "body_black")
        cluster.face(top, "body_black")
    for x in (9.4, 12.12, 14.84, 17.56, 20.28):
        cluster.block(x, 4.63, 1.21, 1.44, .07, 1.04, "ceramic_tan", cut=.08, bevel=.08)
        for sign in (-1, 1):
            cluster.block(x, 4.63 + sign * .91, 1.22, .39, .03, 1.06, "solder", bevel=.08)
    cluster.emit("Z50II_power_cluster_inductors_and_capacitors", root)


def socket_contacts(bank):
    """Rear-facing spring contacts, bent solder tails and retention clips."""
    contacts = _Batch(23, 1)
    for cx, cz in SOCKETS:
        contacts.block(cx, cz - .77, 6.55, .78, .46, 1.24, "pcb_black", bevel=.07)
        for i in range(-6, 7):
            x = cx + i * .5
            contacts.block(x, cz - .76, .246, .76, 1.232, 1.32, "contact_gold", bevel=.04)
            contacts.block(x, cz + 1.41, .26, .86, .027, .22, "solder", bevel=.055)
            contacts.block(x, cz + 1.1, .26, .27, .2, .93, "solder", bevel=.06)
        for sign in (-1, 1):
            x = cx + sign * 3.67
            contacts.block(x, cz - .55, .6, 1.4, .44, 1.61, "silk_white", bevel=.08)
            contacts.block(x + sign * .23, cz + .15, .38, 1.02, .03, 1.14, "solder", bevel=.07)
            contacts.block(x, cz, .66, .42, 1.43, 1.67, "pcb_black", bevel=.08)
    contacts.emit("Z50II_flex_socket_contacts", bank)


def secondary_board(name, collection):
    outline = ((24.35, -15.2), (36, -15.2), (38.2, -12), (38.2, 12), (35, 15.2), (24.35, 15.2))
    mounts = ((34.7, -12.2),)
    root = profile_plate(name, outline, [_circle(x, z, .96, 24) for x, z in mounts],
                         (30, 22.7, 0), .9, collection, board=True)
    front = _Board(root, 22.25, -1, "control_front")
    rear = _Board(root, 23.15, 1, "control_rear")
    for face in (front, rear):
        face.mounts(mounts)
    front.controller(29.55, 6.8, 5.4, 5.4, 8, 8)
    front.controller(29.35, -5.55, 4.2, 4.1, 6, 6)
    front.bus([(29.35, -2.65), (29.35, -.35), (30.45, .75), (30.45, 3.38)], 8)
    front.bus([(32.18, -5.55), (33.1, -5.55), (34.75, -3.9), (34.75, 4.6)], 4)
    front.bus([(29.6, 10.25), (29.6, 11.05), (31.4, 12.85), (31.4, 14.25)], 6)
    front.strip(25.57, -9.75, 8, 0, 1.18, size=.82)
    front.strip(25.64, .22, 3, 0, 1.19, size=.84, resistor=True)
    front.strip(36.84, -8, 8, 0, 1.03, size=.8)
    front.strip(36.84, 1.4, 7, 0, 1.05, size=.84, resistor=True)
    front.strip(26, -12.3, 6, 1.13, 0, size=1.04, upright=True)
    front.strip(34.2, 7, 5, 0, 1.1, size=.88)
    front.strip(26.1, 12.39, 3, 1.1, 0, size=.85, upright=True)
    rear.controller(29.42, -6.1, 4.7, 4.3, 7, 6)
    rear.bus([(28, -2.85), (28, 1.8), (30.05, 3.85), (30.05, 6.6)], 6)
    rear.bus([(32.64, -6.25), (34.5, -4.39), (34.5, 7.56), (32.52, 9.54)], 4)
    rear.bus([(31.7, 12.1), (31.7, 10.75), (29.5, 8.55), (27, 8.55)], 5)
    rear.strip(36.6, -7.9, 9, 0, 1.54, size=1.14)
    rear.strip(36.6, 7.2, 4, 0, 1.2, size=.9, resistor=True)
    rear.strip(25.72, -9, 7, 0, 1.2, size=.76)
    rear.strip(26.55, -10.4, 6, .96, 0, size=.84, upright=True)
    rear.legend("RF", 29.92, 14.2, 1.4)
    for i in range(6):
        rear.pads.flat(_circle(26 + 1.08 * i, -13.28, .38, 12), .016, "contact_gold")
    for x in (26.02, 33.95):
        for i in range(10):
            rear.via(x, 1.4 + i * 1.24, .25)
    front.emit()
    rear.emit()
    return root
