"""Legends must export as correctly wound, host-bound meshes in metric scale."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from z50ii.precision import lettering
from z50ii.materials import get_material

parent = bpy.context.scene.objects["Cube"]
parent.location = (0.003, -0.002, 0.07)
parent.rotation_euler = (0.04, -0.15, 0.9)
bpy.context.view_layer.update()
for face, expected in [("front", (0, -1, 0)), ("rear", (0, 1, 0)), ("top", (0, 0, 1))]:
    label = lettering("LensMark_" + face, "Nikon", (0, 5, 7), 20, 4, parent, face=face, italic=True)
    bpy.context.view_layer.update()
    assert label.parent == parent and label.type == "MESH"
    assert label.active_material == get_material("silk_white")
    assert label.active_material.name == "silk_white"
    points = [label.matrix_world @ v.co for v in label.data.vertices]
    minimum = Vector([min(p[i] for p in points) for i in range(3)])
    maximum = Vector([max(p[i] for p in points) for i in range(3)])
    assert ((minimum + maximum) / 2 - Vector((0, 0.005, 0.007))).length < 1e-7
    assert abs((maximum - minimum).x - 0.02) < 1e-7
    assert abs((maximum - minimum)[1 if face == "top" else 2] - 0.004) < 1e-7
    assert len(label.data.polygons) > 45
    for poly in label.data.polygons:
        n = label.matrix_world.to_3x3() @ poly.normal
        assert n.dot(Vector(expected)) > 0.999, (poly.index, n)
print("Precision lettering passes on front, top and rear")
