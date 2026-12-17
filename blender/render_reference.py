"""Render the assembled, exploded and articulated teaching views in Cycles."""

from __future__ import annotations

from pathlib import Path
import os
import sys
from time import perf_counter

import bpy


ROOT = Path(__file__).resolve().parent.parent
BLENDER_ROOT = Path(__file__).resolve().parent
if str(BLENDER_ROOT) not in sys.path:
    sys.path.insert(0, str(BLENDER_ROOT))



HDR = ROOT / "public" / "assets" / "environment" / "studio-neutral-1k.hdr"
OUTPUT_DIR = ROOT / "artifacts" / "renders"


def configure_world(scene: bpy.types.Scene) -> None:
    world = scene.world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputWorld")
    background = nodes.new("ShaderNodeBackground")
    environment = nodes.new("ShaderNodeTexEnvironment")
    environment.image = bpy.data.images.load(str(HDR), check_existing=False)
    environment.interpolation = "Linear"
    background.inputs["Strength"].default_value = 0.24
    world.node_tree.links.new(environment.outputs["Color"], background.inputs["Color"])
    world.node_tree.links.new(background.outputs["Background"], output.inputs["Surface"])


def configure_render(scene: bpy.types.Scene) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(os.environ.get("Z50II_RENDER_SAMPLES", "128"))
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = int(os.environ.get("Z50II_RENDER_PERCENT", "100"))
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = float(os.environ.get("Z50II_RENDER_EXPOSURE", "-4.36"))
    scene.render.use_file_extension = True
    scene.render.use_overwrite = True
    scene.render.image_settings.color_management = "FOLLOW_SCENE"


def render(scene: bpy.types.Scene, filename: str) -> float:
    suffix = os.environ.get("Z50II_RENDER_SUFFIX", "")
    if suffix:
        filename = filename.replace(".png", f"-{suffix}.png")
    scene.render.filepath = str(OUTPUT_DIR / filename)
    started = perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = perf_counter() - started
    print(f"Rendered {filename}: {elapsed:.2f}s, {scene.render.resolution_x * scene.render.resolution_percentage//100}x{scene.render.resolution_y * scene.render.resolution_percentage//100}, {scene.cycles.samples} Cycles samples, denoising, exposure {scene.view_settings.exposure:+.1f} EV")
    return elapsed


if __name__ == "__main__":
    assert HDR.is_file(), f"Run render_environment.py first: {HDR}"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    configure_world(scene)
    configure_render(scene)
    assert scene.camera is not None and scene.frame_end >= 2360
    hidden_name = os.environ.get("Z50II_DIAGNOSTIC_HIDE", "")
    if hidden_name and bpy.data.objects.get(hidden_name):
        bpy.data.objects[hidden_name].hide_render = True
    mode = os.environ.get("Z50II_RENDER_MODE", "all")
    shots = {
        "assembled": (1, "assembled-studio.png"),
        "exploded": (1201, "exploded-studio.png"),
        "articulated": (1981, "articulated-studio.png"),
        "ports": (2110, "ports-studio.png"),
        "battery": (2250, "battery-studio.png"),
        "exposure": (2467, "exposure-studio.png"),
        "selfie": (2641, "selfie-studio.png"),
        "tilt": (2681, "tilt-studio.png"),
    }
    if mode not in (*shots, "both", "access", "screen", "all", "body"):
        raise ValueError(f"Unknown render mode {mode}")
    try:
        for name, (frame, filename) in shots.items():
            if (mode in (name, "all") or (mode == "both" and name in ("assembled","exploded"))
                    or (mode == "body" and name in ("assembled","exploded","articulated","ports","battery","selfie","tilt"))
                    or (mode == "screen" and name in ("selfie","tilt"))
                    or (mode == "access" and name in ("ports","battery"))):
                scene.frame_set(frame)
                render(scene, filename)
    finally:
        scene.frame_set(1)
    print("Source camera and animated studio restored to frame 1.")
