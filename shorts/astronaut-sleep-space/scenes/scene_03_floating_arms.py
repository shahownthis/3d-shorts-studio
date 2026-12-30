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
    create_astronaut,
    build_iss_module,
    setup_track_camera,
    retarget_studio_lights,
)


def main():
    default_out = SCENES_DIR / "scene_03_floating_arms.mp4"
    output_path, duration_sec = parse_scene_args(default_out, default_duration=8.5)

    scene, cam_obj = setup_scene(fps=30, duration_sec=duration_sec, bg_color=(0.04, 0.06, 0.11, 1.0))
    total_frames = max(scene.frame_end, 30)
    r = math.radians

    f_start_lift = max(6, int(0.20 * total_frames))
    f_lifted = max(f_start_lift + 12, int(0.62 * total_frames))
    f_bob_1 = int(0.69 * total_frames)
    f_bob_2 = int(0.77 * total_frames)
    f_hold_end = max(f_lifted + 6, int(0.84 * total_frames))

    retarget_studio_lights(
        key_color=(0.94, 0.96, 1.0),
        key_energy=720,
        fill_color=(0.56, 0.72, 1.0),
        fill_energy=240,
        rim_color=(0.95, 0.80, 0.35),
        rim_energy=450,
    )

    build_iss_module(include_equipment_rack=False, include_sleep_pod=True, include_fan=False)
    rig = create_astronaut(
        name="Astro03",
        location=(0.0, 0.12, 0.05),
        rotation_z=0.0,
        eyes_closed=True,
        in_sleeping_bag=True,
    )
    set_pose(rig, "idle", frame=1)

    arm_l = rig["arm_l"]
    arm_r = rig["arm_r"]
    head = rig["head"]

    # Negative X rotation lifts arms forward toward -Y (in front of the astronaut's face)
    arm_l_keys = [
        (1, (0, 6, 0)),
        (f_start_lift, (-6, 8, -2)),
        (f_lifted, (-96, 10, -16)),
        (f_bob_1, (-102, 12, -20)),
        (f_bob_2, (-91, 9, -13)),
        (f_hold_end, (-96, 10, -16)),
        (total_frames, (-48, 18, -42)),
    ]
    arm_r_keys = [
        (1, (0, -6, 0)),
        (f_start_lift, (-4, -8, 2)),
        (f_lifted, (-99, -10, 16)),
        (f_bob_1, (-92, -12, 13)),
        (f_bob_2, (-103, -9, 20)),
        (f_hold_end, (-96, -10, 16)),
        (total_frames, (-48, -18, 42)),
    ]

    for frame, (rx, ry, rz) in arm_l_keys:
        arm_l.rotation_euler = (r(rx), r(ry), r(rz))
        arm_l.keyframe_insert(data_path="rotation_euler", frame=frame)
    for frame, (rx, ry, rz) in arm_r_keys:
        arm_r.rotation_euler = (r(rx), r(ry), r(rz))
        arm_r.keyframe_insert(data_path="rotation_euler", frame=frame)

    # Head relaxes gently back as arms float up
    head.rotation_euler = (0.0, 0.0, 0.0)
    head.keyframe_insert(data_path="rotation_euler", frame=1)
    head.rotation_euler = (r(-10), 0.0, 0.0)
    head.keyframe_insert(data_path="rotation_euler", frame=f_lifted)
    head.rotation_euler = (r(-6), 0.0, 0.0)
    head.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    # Orbit smoothly from front-left to dramatic 3/4 side profile to silhouette the floating arms
    setup_track_camera(cam_obj, target_loc=(0.0, -0.10, 1.45))
    cam_obj.location = (-1.60, -2.90, 1.55)
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.location = (-2.35, -2.10, 1.56)
    cam_obj.keyframe_insert(data_path="location", frame=f_lifted)
    cam_obj.location = (-2.55, -1.55, 1.55)
    cam_obj.keyframe_insert(data_path="location", frame=total_frames)

    bake_physics_and_render(output_path)


if __name__ == "__main__":
    main()
