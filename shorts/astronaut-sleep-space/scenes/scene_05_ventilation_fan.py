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
    default_out = SCENES_DIR / "scene_05_ventilation_fan.mp4"
    output_path, duration_sec = parse_scene_args(default_out, default_duration=6.5)

    scene, cam_obj = setup_scene(fps=30, duration_sec=duration_sec, bg_color=(0.04, 0.06, 0.12, 1.0))
    total_frames = max(scene.frame_end, 30)
    r = math.radians

    f_fan_on = max(3, int(0.10 * total_frames))
    f_blow_start = max(f_fan_on + 2, int(0.18 * total_frames))
    f_blow_done = max(f_blow_start + 8, int(0.68 * total_frames))

    # Start with tense red-tinted lighting matching end of Scene 4, clearing back to calm blue-white
    retarget_studio_lights(
        key_color=(0.90, 0.90, 0.95),
        key_energy=640,
        fill_color=(0.82, 0.30, 0.25),
        fill_energy=250,
        rim_color=(1.0, 0.16, 0.12),
        rim_energy=760,
    )
    keyframe_light_color("RimLight", (1.0, 0.16, 0.12), 760, 1)
    keyframe_light_color("RimLight", (0.28, 0.80, 1.0), 520, f_blow_done)
    keyframe_light_color("RimLight", (0.24, 0.84, 1.0), 480, total_frames)
    keyframe_light_color("FillLight", (0.82, 0.30, 0.25), 250, 1)
    keyframe_light_color("FillLight", (0.45, 0.78, 1.0), 300, f_blow_done)

    refs = build_iss_module(include_equipment_rack=False, include_sleep_pod=True, include_fan=True)
    fan_rotor = refs["fan_rotor"]
    fan_led_mat = refs["fan_led_mat"]

    # Fan LED starts red/amber then clicks bright green when fan spins up
    if fan_led_mat is not None:
        set_bsdf_emission(fan_led_mat, (0.95, 0.14, 0.08), 2.2, 1)
        set_bsdf_emission(fan_led_mat, (0.12, 0.95, 0.35), 6.5, f_fan_on)
        set_bsdf_emission(fan_led_mat, (0.12, 0.95, 0.35), 5.0, total_frames)

    # Spin up fan rotor rapidly (~45 full rotations by end of scene)
    if fan_rotor is not None:
        fan_rotor.rotation_euler = (0.0, 0.0, 0.0)
        fan_rotor.keyframe_insert(data_path="rotation_euler", frame=1)
        fan_rotor.rotation_euler = (0.0, 0.0, 0.0)
        fan_rotor.keyframe_insert(data_path="rotation_euler", frame=f_fan_on)
        fan_rotor.rotation_euler = (0.0, 0.0, 45.0 * 2.0 * math.pi)
        fan_rotor.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    rig = create_astronaut(
        name="Astro05",
        location=(0.0, 0.12, 0.05),
        rotation_z=0.0,
        eyes_closed=True,
        in_sleeping_bag=True,
    )
    set_pose(rig, "idle", frame=1)
    rig["arm_l"].rotation_euler = (r(-48), r(18), r(-42))
    rig["arm_r"].rotation_euler = (r(-48), r(-18), r(42))
    rig["arm_l"].keyframe_insert(data_path="rotation_euler", frame=1)
    rig["arm_r"].keyframe_insert(data_path="rotation_euler", frame=1)

    # Existing dense red CO2 cloud around the head (same seed as Scene 4 for visual continuity)
    rng = random.Random(42)
    head_center = (0.0, -0.02, 1.66)

    for i in range(42):
        radius = rng.uniform(0.028, 0.060)
        m_co2 = make_mat(
            f"CO2_ClearMat_{i}",
            (0.96, 0.16, 0.12),
            roughness=0.35,
            emission=(0.98, 0.14, 0.10),
            emission_strength=3.0,
            alpha=0.80,
        )
        theta = rng.uniform(0.0, 2.0 * math.pi)
        phi = rng.uniform(-0.42, 0.42)
        dist = rng.uniform(0.11, 0.28)
        sx = head_center[0] + math.cos(theta) * dist * 1.15
        sy = head_center[1] + math.sin(theta) * dist * 0.92 - 0.06
        sz = head_center[2] + phi * dist * 0.65

        part = add_mesh(f"CO2_Clear_{i}", "sphere", (sx, sy, sz), scale=(radius, radius, radius), mat=m_co2)
        part.keyframe_insert(data_path="location", frame=1)
        part.keyframe_insert(data_path="scale", frame=1)

        stagger = int(rng.uniform(0.0, 0.18) * total_frames)
        f_start = min(total_frames - 4, f_blow_start + stagger)
        f_gone = min(total_frames, f_blow_done + stagger)

        part.keyframe_insert(data_path="location", frame=f_start)
        part.keyframe_insert(data_path="scale", frame=f_start)
        set_bsdf_alpha(m_co2, 0.80, f_start)

        # Swept rightward & slightly downward away from the face by fan airflow
        part.location = (sx + rng.uniform(0.95, 1.55), sy - rng.uniform(0.05, 0.22), sz - rng.uniform(0.12, 0.36))
        part.scale = (0.002, 0.002, 0.002)
        part.keyframe_insert(data_path="location", frame=f_gone)
        part.keyframe_insert(data_path="scale", frame=f_gone)
        set_bsdf_alpha(m_co2, 0.0, f_gone)

    # Red translucent CO2 halo shells shrink and dissolve as fresh air sweeps through
    for idx, (start_r, base_alpha, strength) in enumerate(((0.30, 0.24, 2.2), (0.39, 0.16, 1.5))):
        m_halo = make_mat(
            f"CO2_ClearHaloMat_{idx}",
            (0.95, 0.14, 0.10),
            roughness=0.45,
            emission=(0.98, 0.14, 0.10),
            emission_strength=strength,
            alpha=base_alpha,
        )
        halo = add_mesh(f"CO2_ClearHalo_{idx}", "sphere", head_center, scale=(start_r, start_r * 0.94, start_r), mat=m_halo)
        halo.keyframe_insert(data_path="location", frame=1)
        halo.keyframe_insert(data_path="scale", frame=1)
        set_bsdf_alpha(m_halo, base_alpha, 1)

        halo.keyframe_insert(data_path="location", frame=f_blow_start)
        halo.keyframe_insert(data_path="scale", frame=f_blow_start)
        set_bsdf_alpha(m_halo, base_alpha, f_blow_start)

        halo.location = (head_center[0] + 0.72, head_center[1] - 0.10, head_center[2] - 0.16)
        halo.scale = (0.01, 0.01, 0.01)
        halo.keyframe_insert(data_path="location", frame=f_blow_done)
        halo.keyframe_insert(data_path="scale", frame=f_blow_done)
        set_bsdf_alpha(m_halo, 0.0, f_blow_done)

    # 36 sleek stretched cyan/sky-blue O2 airflow streamlines shooting from fan across the face
    m_o2 = make_mat(
        "O2_StreamMat",
        (0.18, 0.82, 1.0),
        roughness=0.25,
        emission=(0.18, 0.86, 1.0),
        emission_strength=3.8,
        alpha=0.72,
    )
    rng_air = random.Random(99)
    wave_start = max(f_fan_on + 2, int(0.12 * total_frames))
    fan_out = (-0.48, 0.14, 1.70)
    stream_end = (0.95, -0.15, 1.55)

    for i in range(36):
        dy_off = rng_air.uniform(-0.16, 0.06)
        dz_off = rng_air.uniform(-0.14, 0.14)
        len_s = rng_air.uniform(0.08, 0.16)
        stream = add_mesh(
            f"O2_Stream_{i}",
            "sphere",
            (fan_out[0], fan_out[1] + dy_off, fan_out[2] + dz_off),
            scale=(0.002, 0.002, 0.002),
            rot=(0.0, r(6), r(-11)),
            mat=m_o2,
        )
        stream.keyframe_insert(data_path="location", frame=1)
        stream.keyframe_insert(data_path="scale", frame=1)

        # Continuous looping waves from wave_start -> total_frames
        period = 24
        phase = (i * 5) % period
        f = wave_start + phase
        while f < total_frames:
            f_end = min(total_frames, f + period - 2)
            f_mid = (f + f_end) // 2

            stream.location = (fan_out[0], fan_out[1] + dy_off, fan_out[2] + dz_off)
            stream.scale = (0.002, 0.002, 0.002)
            stream.keyframe_insert(data_path="location", frame=max(1, f - 1))
            stream.keyframe_insert(data_path="scale", frame=max(1, f - 1))

            stream.location = (fan_out[0] + 0.08, fan_out[1] + dy_off, fan_out[2] + dz_off)
            stream.scale = (len_s, 0.012, 0.012)
            stream.keyframe_insert(data_path="location", frame=f)
            stream.keyframe_insert(data_path="scale", frame=f)

            stream.location = (
                0.5 * (fan_out[0] + stream_end[0]),
                0.5 * (fan_out[1] + stream_end[1]) + dy_off * 1.15,
                0.5 * (fan_out[2] + stream_end[2]) + dz_off * 1.15,
            )
            stream.scale = (len_s * 1.15, 0.014, 0.014)
            stream.keyframe_insert(data_path="location", frame=f_mid)
            stream.keyframe_insert(data_path="scale", frame=f_mid)

            stream.location = (stream_end[0], stream_end[1] + dy_off * 1.4, stream_end[2] + dz_off * 1.4)
            stream.scale = (0.002, 0.002, 0.002)
            stream.keyframe_insert(data_path="location", frame=f_end)
            stream.keyframe_insert(data_path="scale", frame=f_end)

            f += period

    # Frame BOTH spinning ventilation fan (left) and astronaut's face (right)
    setup_track_camera(cam_obj, target_loc=(-0.12, 0.05, 1.66))
    cam_obj.location = (-0.25, -1.55, 1.70)
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.location = (0.15, -2.05, 1.68)
    cam_obj.keyframe_insert(data_path="location", frame=total_frames)

    bake_physics_and_render(output_path)


if __name__ == "__main__":
    main()
