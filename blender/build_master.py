"""Build the Z50II master scene and optionally render inspection silhouettes."""

from pathlib import Path
import os
import sys

import bpy
from mathutils import Vector


BLENDER_ROOT = Path(__file__).resolve().parent
if str(BLENDER_ROOT) not in sys.path:
    sys.path.insert(0, str(BLENDER_ROOT))

from z50ii.scene import build_scene


SILHOUETTE_VIEWS = {
    "front": (0,-1,0),
    "rear": (0,1,0),
    "left": (-1,0,0),
    "right": (1,0,0),
    "top": (0,0,1),
    "bottom": (0,0,-1),
    "three-quarter": (.64,-1,.47),
}

FINAL_MODULE_COUNTS = {
    "01_chassis_front": 8,
    "02_outer_shell_controls": 20,
    "03_mount_shutter_sensor": 12,
    "04_mainboard_thermal": 12,
    "05_power_storage": 8,
    "06_evf_top_flash": 10,
    "07_rear_lcd_controls": 12,
    "08_io_flex_fasteners": 18,
}


def verify_final_catalog() -> None:
    """Fail a master build unless every release module has its exact count."""
    for module_id, expected_count in FINAL_MODULE_COUNTS.items():
        actual_count = sum(
            obj.get("moduleId") == module_id and bool(obj.get("partId"))
            for obj in bpy.data.objects
        )
        assert actual_count == expected_count, (
            f"{module_id} produced {actual_count} selectable parts; "
            f"expected {expected_count}"
        )
    part_ids = [obj["partId"] for obj in bpy.data.objects if obj.get("partId")]
    assert len(part_ids) == len(set(part_ids)) == 100, (
        f"expected 100 unique selectable parts, got {len(part_ids)} objects and "
        f"{len(set(part_ids))} IDs"
    )


# Compatibility name used by the Task-6 save/build assertions.
verify_core_internal_catalog = verify_final_catalog


def render_silhouette_views(output_dir: Path) -> None:
    """Orthographic reference on a transparent ground. Use in a disposable process."""
    from mathutils import Quaternion
    from math import pi
    scene = bpy.context.scene
    scene.frame_set(1)
    for marker in scene.timeline_markers:
        marker.camera = None
    for obj in scene.objects:
        if obj.get("studioAsset"):
            obj.hide_render = True
        if obj.type == "LIGHT":
            obj.animation_data_clear()
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(os.getenv("Z50II_ORTHO_SAMPLES", "32"))
    scene.cycles.use_denoising = True
    scene.cycles.adaptive_threshold = .035
    scene.render.resolution_x = scene.render.resolution_y = int(os.getenv("Z50II_ORTHO_SIZE", "1080"))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.exposure = -4.12
    data = bpy.data.cameras.new("Z50II_Silhouette_Camera")
    data.type = "ORTHO"
    data.ortho_scale = .157
    data.clip_start = .0001
    data.clip_end = 5
    camera = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    output_dir.mkdir(parents=True, exist_ok=True)
    target = Vector((-.00673,.0048,.00891))
    lights = [(o, o.location.copy()) for o in scene.objects if o.type=="LIGHT"]
    for name, direction in SILHOUETTE_VIEWS.items():
        view = Vector(direction).normalized()
        camera.location = target + view * .45
        if name in ('top', 'bottom'):
            rotation = Quaternion((1,0,0), 0 if name == 'top' else pi)
        else:
            rotation = (-view).to_track_quat('-Z','Y')
        camera.rotation_euler = rotation.to_euler()
        # Keep the light relative to the camera's right and up vectors.
        for light, pos in lights:
            light.location = target + rotation @ Vector((pos.x,pos.z,-pos.y))
            light.rotation_euler = (target-light.location).to_track_quat("-Z","Y").to_euler()
        data.ortho_scale = .165 if name == "three-quarter" else .157
        scene.render.filepath = str(output_dir / f"{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    output_path = root / "artifacts" / "z50ii_master.blend"
    bpy.context.preferences.filepaths.save_version = 0
    build_scene(output_path, validator=verify_final_catalog)
    if os.environ.get("Z50II_RENDER_SILHOUETTES") == "1":
        render_silhouette_views(root / "artifacts" / "renders" / "silhouette")
