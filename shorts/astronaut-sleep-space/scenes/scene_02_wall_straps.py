import sys
import math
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
    set_bsdf_emission,
    create_astronaut,
    build_iss_module,
    retarget_studio_lights,
)


def main():
    default_out = SCENES_DIR / "scene_02_wall_straps.mp4"
    output_path, duration_sec = parse_scene_args(default_out, default_duration=8.5)

    scene, cam_obj = setup_scene(fps=30, duration_sec=duration_sec, bg_color=(0.04, 0.06, 0.12, 1.0))
    total_frames = max(scene.frame_end, 30)

    f_strap_snap = max(6, int(0.22 * total_frames))
    f_strap_done = max(12, int(0.35 * total_frames))
    f_roll_mid = max(f_strap_done + 6, int(0.68 * total_frames))

    retarget_studio_lights(
        key_color=(0.90, 0.96, 1.0),
        key_energy=740,
        fill_color=(0.40, 0.68, 1.0),
        fill_energy=280,
        rim_color=(0.24, 0.72, 1.0),
        rim_energy=480,
    )

    build_iss_module(include_equipment_rack=False, include_sleep_pod=True, include_fan=False)
    rig = create_astronaut(
        name="Astro02",
        location=(0.0, 0.12, 0.05),
        rotation_z=0.0,
        eyes_closed=True,
        in_sleeping_bag=True,
    )
    set_pose(rig, "idle", frame=1)

    # Relaxed slight zero-G bob inside the strapped sleeping bag
    root = rig["root"]
    root.keyframe_insert(data_path="location", frame=1)
    root.location = (0.0, 0.11, 0.075)
    root.keyframe_insert(data_path="location", frame=int(0.55 * total_frames))
    root.location = (0.0, 0.12, 0.05)
    root.keyframe_insert(data_path="location", frame=total_frames)

    # Tighten chest & waist straps cleanly onto the bag
    for strap_key in ("strap_upper", "strap_lower"):
        strap = rig.get(strap_key)
        if strap is not None:
            base_s = strap.scale.copy()
            strap.scale = (base_s.x * 1.12, base_s.y * 1.14, base_s.z)
            strap.keyframe_insert(data_path="scale", frame=1)
            strap.scale = (base_s.x * 0.97, base_s.y * 0.96, base_s.z)
            strap.keyframe_insert(data_path="scale", frame=f_strap_snap)
            strap.scale = base_s
            strap.keyframe_insert(data_path="scale", frame=f_strap_done)

    # Cyan-blue snap highlight on carabiner clips
    for m_clip in rig["clip_mats"]:
        set_bsdf_emission(m_clip, (0.20, 0.65, 1.0), 0.15, 1)
        set_bsdf_emission(m_clip, (0.18, 0.85, 1.0), 4.5, f_strap_snap)
        set_bsdf_emission(m_clip, (0.20, 0.65, 1.0), 0.8, f_strap_done)

    # CRITICAL: No TRACK_TO constraint here so pure 180-deg roll around +Y viewing axis works cleanly.
    # Rx(90 deg) aims camera -Z along +Y; Ry(roll_deg) rolls smoothly around world +Y.
    cam_obj.rotation_mode = "XYZ"
    roll_keyframes = [
        (1, -2.80, 0.0),
        (f_strap_done, -3.05, 0.0),
        (f_roll_mid, -3.72, 90.0),
        (total_frames, -4.20, 180.0),
    ]
    for frame, y_pos, roll_deg in roll_keyframes:
        cam_obj.location = (0.0, y_pos, 1.18)
        cam_obj.rotation_euler = (math.radians(90.0), math.radians(roll_deg), 0.0)
        cam_obj.keyframe_insert(data_path="location", frame=frame)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=frame)

    bake_physics_and_render(output_path)


if __name__ == "__main__":
    main()
