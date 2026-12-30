import sys
import math
import random
from pathlib import Path

SCENES_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCENES_DIR.parent.parent
for p in (str(REPO_ROOT), str(SCENES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from templates.blender_base import setup_scene, bake_physics_and_render  # noqa: E402
from templates.character_rig import set_pose  # noqa: E402
from space_props import (  # noqa: E402
    parse_scene_args,
    make_mat,
    add_mesh,
    set_bsdf_emission,
    set_bsdf_alpha,
    create_astronaut,
    build_iss_module,
    setup_track_camera,
    retarget_studio_lights,
    keyframe_light_color,
)


def main():
    default_out = SCENES_DIR / "scene_04_co2_bubble.mp4"
    output_path, duration_sec = parse_scene_args(default_out, default_duration=8.5)

    scene, cam_obj = setup_scene(fps=30, duration_sec=duration_sec, bg_color=(0.05, 0.04, 0.08, 1.0))
    total_frames = max(scene.frame_end, 30)
    r = math.radians

    retarget_studio_lights(
        key_color=(0.88, 0.90, 0.96),
        key_energy=580,
        fill_color=(0.45, 0.56, 0.85),
        fill_energy=210,
        rim_color=(0.35, 0.72, 1.0),
        rim_energy=360,
    )

    refs = build_iss_module(include_equipment_rack=False, include_sleep_pod=True, include_fan=True)
    # Keep fan stationary with dim amber/red status LED in Scene 4
    if refs["fan_led_mat"] is not None:
        set_bsdf_emission(refs["fan_led_mat"], (0.95, 0.25, 0.08), 1.4, 1)
        set_bsdf_emission(refs["fan_led_mat"], (0.95, 0.12, 0.08), 2.4, total_frames)

    rig = create_astronaut(
        name="Astro04",
        location=(0.0, 0.12, 0.05),
        rotation_z=0.0,
        eyes_closed=True,
        in_sleeping_bag=True,
    )
    set_pose(rig, "idle", frame=1)
    # Arms calmly tucked across chest
    rig["arm_l"].rotation_euler = (r(-48), r(18), r(-42))
    rig["arm_r"].rotation_euler = (r(-48), r(-18), r(42))
    rig["arm_l"].keyframe_insert(data_path="rotation_euler", frame=1)
    rig["arm_r"].keyframe_insert(data_path="rotation_euler", frame=1)

    # Shift lighting subtly from cool blue to tense danger red-orange
    keyframe_light_color("RimLight", (0.35, 0.72, 1.0), 360, 1)
    keyframe_light_color("RimLight", (1.0, 0.22, 0.14), 680, int(0.65 * total_frames))
    keyframe_light_color("RimLight", (1.0, 0.14, 0.10), 820, total_frames)
    keyframe_light_color("FillLight", (0.45, 0.56, 0.85), 210, 1)
    keyframe_light_color("FillLight", (0.85, 0.28, 0.24), 260, total_frames)

    # Keyframed 3D CO2 particle cloud (42 spheres hovering tightly around head without rising)
    rng = random.Random(42)
    mouth_pos = (0.0, -0.09, 1.62)
    head_center = (0.0, -0.02, 1.66)

    for i in range(42):
        radius = rng.uniform(0.025, 0.055)
        m_co2 = make_mat(
            f"CO2_Mat_{i}",
            (0.88, 0.90, 0.16),
            roughness=0.35,
            emission=(0.85, 0.90, 0.15),
            emission_strength=1.5,
            alpha=0.78,
        )
        part = add_mesh(f"CO2_Part_{i}", "sphere", mouth_pos, scale=(0.005, 0.005, 0.005), mat=m_co2)

        spawn_f = max(1, int(rng.uniform(0.02, 0.52) * total_frames))
        drift_f = min(total_frames - 1, spawn_f + int(0.24 * total_frames))

        # Tight shell around head (0.10 - 0.28m) with near-zero net vertical buoyancy
        theta = rng.uniform(0.0, 2.0 * math.pi)
        phi = rng.uniform(-0.42, 0.42)
        dist = rng.uniform(0.11, 0.28)
        target_x = head_center[0] + math.cos(theta) * dist * 1.15
        target_y = head_center[1] + math.sin(theta) * dist * 0.92 - 0.06
        target_z = head_center[2] + phi * dist * 0.65

        part.location = mouth_pos
        part.scale = (0.005, 0.005, 0.005)
        part.keyframe_insert(data_path="location", frame=1)
        part.keyframe_insert(data_path="scale", frame=1)
        part.keyframe_insert(data_path="location", frame=spawn_f)
        part.keyframe_insert(data_path="scale", frame=spawn_f)
        set_bsdf_emission(m_co2, (0.85, 0.90, 0.15), 1.6, spawn_f)

        part.location = (target_x, target_y, target_z)
        part.scale = (radius, radius, radius)
        part.keyframe_insert(data_path="location", frame=drift_f)
        part.keyframe_insert(data_path="scale", frame=drift_f)
        set_bsdf_emission(m_co2, (0.98, 0.18, 0.12), 2.8, drift_f)

        # Gentle stagnant hovering around head (no convection rise)
        end_x = target_x + rng.uniform(-0.04, 0.04)
        end_y = target_y + rng.uniform(-0.03, 0.03)
        end_z = target_z + rng.uniform(-0.025, 0.025)
        part.location = (end_x, end_y, end_z)
        part.scale = (radius * 1.12, radius * 1.12, radius * 1.12)
        part.keyframe_insert(data_path="location", frame=total_frames)
        part.keyframe_insert(data_path="scale", frame=total_frames)
        set_bsdf_emission(m_co2, (0.98, 0.12, 0.10), 3.4, total_frames)

    # Nested translucent crimson danger halo shells around the head
    for idx, (max_r, base_alpha, strength) in enumerate(((0.30, 0.24, 2.2), (0.39, 0.16, 1.5))):
        m_halo = make_mat(
            f"CO2_HaloMat_{idx}",
            (0.95, 0.14, 0.10),
            roughness=0.45,
            emission=(0.98, 0.14, 0.10),
            emission_strength=strength,
            alpha=0.0,
        )
        halo = add_mesh(f"CO2_Halo_{idx}", "sphere", head_center, scale=(0.02, 0.02, 0.02), mat=m_halo)
        halo.keyframe_insert(data_path="scale", frame=1)
        set_bsdf_alpha(m_halo, 0.0, 1)

        f_grow = int(0.32 * total_frames)
        halo.scale = (max_r * 0.55, max_r * 0.52, max_r * 0.55)
        halo.keyframe_insert(data_path="scale", frame=f_grow)
        set_bsdf_alpha(m_halo, base_alpha * 0.65, f_grow)

        # Subtle pulsing danger pocket through end of scene
        f_pulse = int(0.72 * total_frames)
        halo.scale = (max_r * 1.05, max_r * 0.96, max_r * 1.02)
        halo.keyframe_insert(data_path="scale", frame=f_pulse)
        set_bsdf_alpha(m_halo, base_alpha * 1.15, f_pulse)

        halo.scale = (max_r, max_r * 0.94, max_r)
        halo.keyframe_insert(data_path="scale", frame=total_frames)
        set_bsdf_alpha(m_halo, base_alpha, total_frames)

    # Tight dramatic close-up push-in toward the trapped CO2 bubble
    setup_track_camera(cam_obj, target_loc=(0.0, 0.0, 1.65))
    cam_obj.location = (0.55, -1.95, 1.72)
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.location = (0.30, -1.42, 1.68)
    cam_obj.keyframe_insert(data_path="location", frame=total_frames)

    bake_physics_and_render(output_path)


if __name__ == "__main__":
    main()
