import sys
import math
from pathlib import Path

SCENES_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCENES_DIR.parent.parent
for p in (str(REPO_ROOT), str(SCENES_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from templates.blender_base import setup_scene, add_camera_shake, bake_physics_and_render  # noqa: E402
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
)


def main():
    default_out = SCENES_DIR / "scene_01_floating_drift.mp4"
    output_path, duration_sec = parse_scene_args(default_out, default_duration=8.5)

    scene, cam_obj = setup_scene(fps=30, duration_sec=duration_sec, bg_color=(0.04, 0.06, 0.11, 1.0))
    total_frames = max(scene.frame_end, 30)
    impact_f = max(10, int(0.72 * total_frames))

    retarget_studio_lights(
        key_color=(0.90, 0.95, 1.0),
        key_energy=760,
        fill_color=(0.45, 0.65, 1.0),
        fill_energy=250,
        rim_color=(0.32, 0.72, 1.0),
        rim_energy=420,
    )

    refs = build_iss_module(include_equipment_rack=True, include_sleep_pod=False, include_fan=False)
    rig = create_astronaut(
        name="Astro01",
        location=(-0.85, -0.20, 0.45),
        rotation_z=12.0,
        eyes_closed=True,
        in_sleeping_bag=False,
    )
    root = rig["root"]
    set_pose(rig, "idle", frame=1)

    # Override root tilt into loose zero-G floating drift posture
    r = math.radians
    root.location = (-0.85, -0.20, 0.45)
    root.rotation_euler = (r(-24), r(-58), r(16))
    root.keyframe_insert(data_path="location", frame=1)
    root.keyframe_insert(data_path="rotation_euler", frame=1)

    # Mid-drift lazy tumble pushed by subtle breathing
    mid_f = int(0.40 * total_frames)
    root.location = (-0.08, -0.14, 0.56)
    root.rotation_euler = (r(-18), r(-66), r(24))
    root.keyframe_insert(data_path="location", frame=mid_f)
    root.keyframe_insert(data_path="rotation_euler", frame=mid_f)

    # Arms gently drift outward while loose
    rig["arm_l"].rotation_euler = (r(-38), r(22), r(-12))
    rig["arm_r"].rotation_euler = (r(-46), r(-28), r(14))
    rig["arm_l"].keyframe_insert(data_path="rotation_euler", frame=mid_f)
    rig["arm_r"].keyframe_insert(data_path="rotation_euler", frame=mid_f)
    rig["leg_l"].rotation_euler = (r(16), r(8), 0.0)
    rig["leg_r"].rotation_euler = (r(-12), r(-6), 0.0)
    rig["leg_l"].keyframe_insert(data_path="rotation_euler", frame=mid_f)
    rig["leg_r"].keyframe_insert(data_path="rotation_euler", frame=mid_f)

    # Subtle chest breathing scale pulse
    torso = rig["torso"]
    base_torso_scale = torso.scale.copy()
    for cycle in range(3):
        f_in = min(total_frames, int((0.12 + cycle * 0.28) * total_frames))
        f_out = min(total_frames, int((0.26 + cycle * 0.28) * total_frames))
        torso.scale = (base_torso_scale.x * 1.06, base_torso_scale.y * 1.12, base_torso_scale.z)
        torso.keyframe_insert(data_path="scale", frame=f_in)
        torso.scale = base_torso_scale
        torso.keyframe_insert(data_path="scale", frame=f_out)

    # Faint white exhaled breath puffs pushing astronaut rightward
    for i in range(6):
        m_puff = make_mat(
            f"BreathPuffMat_{i}",
            (0.92, 0.96, 1.0),
            roughness=0.8,
            emission=(0.75, 0.88, 1.0),
            emission_strength=0.6,
            alpha=0.0,
        )
        puff = add_mesh(
            f"BreathPuff_{i}",
            "sphere",
            (-0.45, -0.35, 1.65),
            scale=(0.01, 0.01, 0.01),
            mat=m_puff,
        )
        start_f = max(2, int((0.08 + i * 0.10) * total_frames))
        peak_f = min(total_frames, start_f + 16)
        end_f = min(total_frames, start_f + 36)
        x_base = -0.60 + i * 0.22

        puff.location = (x_base, -0.38, 1.56)
        puff.scale = (0.01, 0.01, 0.01)
        puff.keyframe_insert(data_path="location", frame=start_f)
        puff.keyframe_insert(data_path="scale", frame=start_f)
        set_bsdf_alpha(m_puff, 0.0, start_f)

        puff.location = (x_base - 0.18, -0.52, 1.62)
        puff.scale = (0.075, 0.075, 0.075)
        puff.keyframe_insert(data_path="location", frame=peak_f)
        puff.keyframe_insert(data_path="scale", frame=peak_f)
        set_bsdf_alpha(m_puff, 0.26, peak_f)

        puff.location = (x_base - 0.34, -0.60, 1.64)
        puff.scale = (0.14, 0.14, 0.14)
        puff.keyframe_insert(data_path="location", frame=end_f)
        puff.keyframe_insert(data_path="scale", frame=end_f)
        set_bsdf_alpha(m_puff, 0.0, end_f)

    # Collision into equipment rack at impact_f
    root.location = (0.68, -0.10, 0.62)
    root.rotation_euler = (r(-12), r(-72), r(30))
    root.keyframe_insert(data_path="location", frame=impact_f)
    root.keyframe_insert(data_path="rotation_euler", frame=impact_f)

    # Slow rebound tumble after hitting the rack
    root.location = (0.38, -0.22, 0.50)
    root.rotation_euler = (r(-28), r(-48), r(8))
    root.keyframe_insert(data_path="location", frame=total_frames)
    root.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    # Loose floating clipboard + stylus near the rack that spin away on impact
    m_board = make_mat("Prop_Clipboard", (0.28, 0.32, 0.38), roughness=0.45, metallic=0.4)
    m_paper = make_mat("Prop_Paper", (0.90, 0.92, 0.95), roughness=0.8)
    m_stylus = make_mat("Prop_Stylus", (0.96, 0.72, 0.14), roughness=0.35, metallic=0.3)

    clip_root = add_mesh("FloatingClipboard", "cube", (0.72, -0.45, 1.38), scale=(0.24, 0.018, 0.32), rot=(r(18), r(-12), r(14)), mat=m_board)
    add_mesh("FloatingPaper", "cube", (0.0, -0.60, 0.0), scale=(0.86, 0.25, 0.84), mat=m_paper, parent=clip_root, smooth=False)
    stylus = add_mesh("FloatingStylus", "cylinder", (0.86, -0.50, 1.24), scale=(0.012, 0.012, 0.14), rot=(r(42), r(24), r(-16)), mat=m_stylus)

    clip_root.keyframe_insert(data_path="location", frame=1)
    clip_root.keyframe_insert(data_path="rotation_euler", frame=1)
    clip_root.location = (0.74, -0.44, 1.44)
    clip_root.rotation_euler = (r(24), r(-18), r(22))
    clip_root.keyframe_insert(data_path="location", frame=impact_f)
    clip_root.keyframe_insert(data_path="rotation_euler", frame=impact_f)
    clip_root.location = (0.12, -0.82, 1.92)
    clip_root.rotation_euler = (r(215), r(140), r(-110))
    clip_root.keyframe_insert(data_path="location", frame=total_frames)
    clip_root.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    stylus.keyframe_insert(data_path="location", frame=1)
    stylus.keyframe_insert(data_path="rotation_euler", frame=1)
    stylus.location = (0.84, -0.52, 1.29)
    stylus.keyframe_insert(data_path="location", frame=impact_f)
    stylus.keyframe_insert(data_path="rotation_euler", frame=impact_f)
    stylus.location = (0.28, -0.96, 1.05)
    stylus.rotation_euler = (r(380), r(-210), r(175))
    stylus.keyframe_insert(data_path="location", frame=total_frames)
    stylus.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    # Flash equipment rack warning LEDs bright red at impact
    for m_led in refs["warning_led_mats"]:
        set_bsdf_emission(m_led, (0.12, 0.92, 0.40), 1.6, 1)
        set_bsdf_emission(m_led, (0.12, 0.92, 0.40), 1.6, max(1, impact_f - 2))
        set_bsdf_emission(m_led, (1.0, 0.08, 0.08), 8.5, impact_f)
        blink_mid = min(total_frames, impact_f + 12)
        blink_hi = min(total_frames, impact_f + 24)
        set_bsdf_emission(m_led, (1.0, 0.08, 0.08), 1.2, blink_mid)
        set_bsdf_emission(m_led, (1.0, 0.08, 0.08), 9.0, blink_hi)

    # Tracking camera smoothly dollying in toward collision
    target = setup_track_camera(cam_obj, target_loc=(-0.25, -0.15, 1.38))
    target.keyframe_insert(data_path="location", frame=1)
    target.location = (0.62, -0.05, 1.48)
    target.keyframe_insert(data_path="location", frame=impact_f)
    target.location = (0.45, -0.12, 1.42)
    target.keyframe_insert(data_path="location", frame=total_frames)

    cam_obj.location = (-0.40, -4.80, 1.45)
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.location = (0.35, -3.60, 1.45)
    cam_obj.keyframe_insert(data_path="location", frame=impact_f)
    add_camera_shake(cam_obj, impact_f, duration=10, intensity=0.14)
    cam_obj.location = (0.28, -3.75, 1.44)
    cam_obj.keyframe_insert(data_path="location", frame=total_frames)

    bake_physics_and_render(output_path)


if __name__ == "__main__":
    main()
