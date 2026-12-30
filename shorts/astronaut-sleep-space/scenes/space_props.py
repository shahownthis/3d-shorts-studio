import os
import sys
import math
import argparse
from pathlib import Path

import bpy

SCENES_DIR = Path(__file__).resolve().parent
SHORT_DIR = SCENES_DIR.parent
REPO_ROOT = SHORT_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from templates.character_rig import create_character, set_pose  # noqa: E402


def parse_scene_args(default_output, default_duration=8.5):
    """Parses --output and --duration after Blender's '--' separator."""
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--output", default=str(default_output))
    parser.add_argument("--duration", type=float, default=float(default_duration))
    args, _ = parser.parse_known_args(argv)

    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    return str(out_path), float(args.duration)


def make_mat(
    name,
    color,
    roughness=0.45,
    metallic=0.0,
    emission=None,
    emission_strength=0.0,
    alpha=1.0,
):
    """Blender 4.2+ EEVEE Next safe Principled BSDF material helper."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if emission is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def add_mesh(
    name,
    kind,
    loc,
    scale=(1.0, 1.0, 1.0),
    rot=(0.0, 0.0, 0.0),
    mat=None,
    parent=None,
    smooth=True,
):
    """Creates a clean primitive mesh with optional material and parent."""
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1.0, depth=2.0, location=loc)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=loc)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(
            major_segments=28,
            minor_segments=12,
            major_radius=1.0,
            minor_radius=0.14,
            location=loc,
        )
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=1.0, radius2=0.0, depth=2.0, location=loc)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)

    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if smooth:
        bpy.ops.object.shade_smooth()
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def set_bsdf_emission(mat, color, strength, frame):
    """Keyframes Principled BSDF emission color and strength safely."""
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if not bsdf:
        return
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Color"].keyframe_insert(data_path="default_value", frame=frame)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = strength
        bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=frame)


def set_bsdf_alpha(mat, alpha, frame):
    """Keyframes Principled BSDF alpha safely."""
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if not bsdf or "Alpha" not in bsdf.inputs:
        return
    bsdf.inputs["Alpha"].default_value = alpha
    bsdf.inputs["Alpha"].keyframe_insert(data_path="default_value", frame=frame)


def create_astronaut(
    name="Astro",
    location=(0.0, 0.0, 0.0),
    rotation_z=0.0,
    eyes_closed=True,
    in_sleeping_bag=False,
):
    """Builds a stylized NASA astronaut extending templates.character_rig.create_character."""
    rig = create_character(
        name=name,
        location=location,
        rotation_z=rotation_z,
        skin_color=(0.86, 0.66, 0.53),
        shirt_color=(0.10, 0.24, 0.56),
        pants_color=(0.09, 0.20, 0.48),
        hair_color=(0.14, 0.10, 0.08),
    )
    root = rig["root"]

    m_skin = make_mat(f"{name}_HandSkin", (0.86, 0.66, 0.53), roughness=0.48)
    m_cuff = make_mat(f"{name}_CuffWhite", (0.86, 0.89, 0.94), roughness=0.55)
    m_patch_blue = make_mat(f"{name}_PatchBlue", (0.06, 0.22, 0.72), roughness=0.40)
    m_patch_red = make_mat(f"{name}_PatchRed", (0.86, 0.15, 0.14), roughness=0.40)
    m_lid = make_mat(f"{name}_Eyelid", (0.16, 0.11, 0.09), roughness=0.55)
    m_sock = make_mat(f"{name}_Sock", (0.80, 0.83, 0.88), roughness=0.75)

    # White collar ring + mission patch on flight suit
    add_mesh(
        f"{name}_Collar",
        "torus",
        (0.0, 0.0, 1.46),
        scale=(0.115, 0.115, 0.14),
        mat=m_cuff,
        parent=root,
    )
    add_mesh(
        f"{name}_PatchBase",
        "cylinder",
        (0.11, -0.155, 1.28),
        scale=(0.048, 0.048, 0.008),
        rot=(math.radians(90), 0.0, 0.0),
        mat=m_patch_blue,
        parent=root,
    )
    add_mesh(
        f"{name}_PatchVector",
        "cone",
        (0.11, -0.162, 1.285),
        scale=(0.018, 0.010, 0.036),
        rot=(0.0, math.radians(-22), 0.0),
        mat=m_patch_red,
        parent=root,
    )

    # Subtle nose & mouth for clearer head silhouette / CO2 spawn reference
    add_mesh(
        f"{name}_Nose",
        "sphere",
        (0.0, -0.198, 1.64),
        scale=(0.022, 0.028, 0.030),
        mat=m_skin,
        parent=root,
    )
    add_mesh(
        f"{name}_Mouth",
        "cube",
        (0.0, -0.184, 1.565),
        scale=(0.068, 0.016, 0.010),
        mat=m_lid,
        parent=root,
    )

    # Stylized wrist cuffs and hands parented to arm pivots
    for side, piv in (("L", rig["arm_l"]), ("R", rig["arm_r"])):
        add_mesh(
            f"{name}_Cuff{side}",
            "cylinder",
            (0.0, 0.0, -0.50),
            scale=(0.072, 0.072, 0.035),
            mat=m_cuff,
            parent=piv,
        )
        add_mesh(
            f"{name}_Hand{side}",
            "sphere",
            (0.0, 0.0, -0.57),
            scale=(0.062, 0.052, 0.070),
            mat=m_skin,
            parent=piv,
        )

    # Crew socks on feet
    for side, piv in (("L", rig["leg_l"]), ("R", rig["leg_r"])):
        add_mesh(
            f"{name}_Foot{side}",
            "sphere",
            (0.0, -0.04, -0.82),
            scale=(0.072, 0.115, 0.052),
            mat=m_sock,
            parent=piv,
        )

    # Sleeping closed eyelids
    if eyes_closed:
        for eye_name in (f"{name}_EyeL", f"{name}_EyeR"):
            eye_obj = bpy.data.objects.get(eye_name)
            if eye_obj:
                eye_obj.scale = (0.018, 0.008, 0.006)
        add_mesh(
            f"{name}_LidL",
            "cube",
            (-0.07, -0.188, 1.675),
            scale=(0.056, 0.014, 0.010),
            rot=(0.0, math.radians(-8), 0.0),
            mat=m_lid,
            parent=root,
        )
        add_mesh(
            f"{name}_LidR",
            "cube",
            (0.07, -0.188, 1.675),
            scale=(0.056, 0.014, 0.010),
            rot=(0.0, math.radians(8), 0.0),
            mat=m_lid,
            parent=root,
        )

    rig["strap_upper"] = None
    rig["strap_lower"] = None
    rig["clip_mats"] = []
    rig["bag_body"] = None

    if in_sleeping_bag:
        m_bag = make_mat(f"{name}_BagFabric", (0.76, 0.80, 0.86), roughness=0.72)
        m_bag_navy = make_mat(f"{name}_BagTrim", (0.11, 0.17, 0.30), roughness=0.68)
        m_zipper = make_mat(f"{name}_BagZipper", (0.18, 0.20, 0.24), roughness=0.35, metallic=0.75)
        m_strap = make_mat(f"{name}_StrapYellow", (0.95, 0.72, 0.10), roughness=0.58)
        m_strap_dark = make_mat(f"{name}_StrapCharcoal", (0.14, 0.16, 0.20), roughness=0.55)
        m_clip = make_mat(
            f"{name}_Carabiner",
            (0.68, 0.76, 0.88),
            roughness=0.22,
            metallic=0.90,
            emission=(0.20, 0.65, 1.0),
            emission_strength=0.1,
        )

        # Quilted cocoon wrapping lower legs and torso (leaves shoulder arms free)
        bag_body = add_mesh(
            f"{name}_SleepingBag",
            "cylinder",
            (0.0, 0.02, 0.72),
            scale=(0.30, 0.22, 0.68),
            mat=m_bag,
            parent=root,
        )
        add_mesh(
            f"{name}_BagFootCap",
            "sphere",
            (0.0, 0.02, 0.08),
            scale=(0.28, 0.21, 0.16),
            mat=m_bag_navy,
            parent=root,
        )
        # Quilted horizontal baffles
        for z_baf in (0.34, 0.56, 0.78, 1.00, 1.22):
            add_mesh(
                f"{name}_BagBaffle_{z_baf:.2f}",
                "torus",
                (0.0, 0.02, z_baf),
                scale=(0.295, 0.215, 0.16),
                mat=m_bag_navy if z_baf > 1.15 else m_bag,
                parent=root,
            )
        # Front zipper seam
        add_mesh(
            f"{name}_BagZipper",
            "cube",
            (0.0, -0.205, 0.76),
            scale=(0.024, 0.024, 1.22),
            mat=m_zipper,
            parent=root,
        )

        # Chest & waist restraint straps anchored back to the sleep pod wall
        strap_upper = add_mesh(
            f"{name}_StrapUpper",
            "torus",
            (0.0, 0.02, 1.08),
            scale=(0.315, 0.238, 0.20),
            mat=m_strap,
            parent=root,
        )
        strap_lower = add_mesh(
            f"{name}_StrapLower",
            "torus",
            (0.0, 0.02, 0.62),
            scale=(0.315, 0.238, 0.20),
            mat=m_strap_dark,
            parent=root,
        )

        # Tether cords + carabiner clips tying bag sides to wall anchors
        for label, z_pos in (("Upper", 1.08), ("Lower", 0.62)):
            for side, x_dir in (("L", -1.0), ("R", 1.0)):
                add_mesh(
                    f"{name}_Tether_{label}_{side}",
                    "cylinder",
                    (x_dir * 0.36, 0.13, z_pos),
                    scale=(0.016, 0.016, 0.16),
                    rot=(math.radians(72), 0.0, math.radians(x_dir * 22)),
                    mat=m_strap_dark,
                    parent=root,
                )
                add_mesh(
                    f"{name}_Clip_{label}_{side}",
                    "torus",
                    (x_dir * 0.42, 0.25, z_pos),
                    scale=(0.042, 0.042, 0.042),
                    rot=(0.0, math.radians(90), 0.0),
                    mat=m_clip,
                    parent=root,
                )

        # Hide legs inside cocoon so they never poke through the sleeping bag
        for leg_obj in (rig["leg_l"], rig["leg_r"]):
            for child in leg_obj.children:
                child.hide_render = True
                child.hide_viewport = True

        rig["strap_upper"] = strap_upper
        rig["strap_lower"] = strap_lower
        rig["clip_mats"].append(m_clip)
        rig["bag_body"] = bag_body

    return rig


def build_iss_module(
    include_equipment_rack=True,
    include_sleep_pod=False,
    include_fan=False,
):
    """Builds a stylized ISS cabin interior with optional rack, sleep pod, and ventilation fan."""
    refs = {
        "module_root": None,
        "warning_leds": [],
        "warning_led_mats": [],
        "fan_rotor": None,
        "fan_led_mat": None,
        "rack_root": None,
        "pod_root": None,
        "anchor_rings": [],
    }

    mod_root = bpy.data.objects.new("ISS_Module_Root", None)
    bpy.context.scene.collection.objects.link(mod_root)
    refs["module_root"] = mod_root

    m_hull = make_mat("ISS_HullWhite", (0.20, 0.23, 0.29), roughness=0.58, metallic=0.25)
    m_panel = make_mat("ISS_PanelLight", (0.64, 0.68, 0.74), roughness=0.48, metallic=0.22)
    m_panel_dark = make_mat("ISS_PanelDark", (0.14, 0.16, 0.21), roughness=0.52, metallic=0.35)
    m_rib = make_mat("ISS_AlumRib", (0.48, 0.53, 0.60), roughness=0.32, metallic=0.78)
    m_rail_blue = make_mat("ISS_HandrailBlue", (0.10, 0.44, 0.88), roughness=0.35, metallic=0.25)
    m_rail_yellow = make_mat("ISS_HandrailYellow", (0.94, 0.74, 0.12), roughness=0.38, metallic=0.20)
    m_led_white = make_mat(
        "ISS_OverheadLED",
        (0.95, 0.98, 1.0),
        roughness=0.2,
        emission=(0.82, 0.92, 1.0),
        emission_strength=3.6,
    )
    m_led_cyan = make_mat(
        "ISS_AccentCyan",
        (0.25, 0.78, 1.0),
        roughness=0.25,
        emission=(0.18, 0.70, 1.0),
        emission_strength=2.2,
    )

    # Back cabin bulkhead & floor/ceiling envelope
    add_mesh("ISS_BackWall", "cube", (0.0, 1.15, 1.2), scale=(4.6, 0.16, 4.4), mat=m_hull, parent=mod_root, smooth=False)
    add_mesh("ISS_LeftWall", "cube", (-2.2, -0.8, 1.2), scale=(0.16, 4.6, 4.4), mat=m_panel_dark, parent=mod_root, smooth=False)
    add_mesh("ISS_RightWall", "cube", (2.2, -0.8, 1.2), scale=(0.16, 4.6, 4.4), mat=m_panel_dark, parent=mod_root, smooth=False)
    add_mesh("ISS_Floor", "cube", (0.0, -0.8, -0.55), scale=(4.6, 4.6, 0.16), mat=m_panel_dark, parent=mod_root, smooth=False)
    add_mesh("ISS_Ceiling", "cube", (0.0, -0.8, 2.95), scale=(4.6, 4.6, 0.16), mat=m_hull, parent=mod_root, smooth=False)

    # Structural aluminum ribs along back bulkhead
    for x_rib in (-1.65, -0.85, 0.85, 1.65):
        add_mesh(
            f"ISS_Rib_{x_rib:.2f}",
            "cube",
            (x_rib, 1.02, 1.2),
            scale=(0.10, 0.14, 3.8),
            mat=m_rib,
            parent=mod_root,
            smooth=False,
        )
    # Horizontal ceiling & floor conduit trims
    add_mesh("ISS_ConduitTop", "cylinder", (0.0, 0.96, 2.68), scale=(0.06, 0.06, 2.2), rot=(0.0, math.radians(90), 0.0), mat=m_rib, parent=mod_root)
    add_mesh("ISS_ConduitLow", "cylinder", (0.0, 0.96, -0.25), scale=(0.06, 0.06, 2.2), rot=(0.0, math.radians(90), 0.0), mat=m_rib, parent=mod_root)

    # Overhead LED light bars
    for x_led in (-0.95, 0.95):
        add_mesh(
            f"ISS_LightBar_{x_led:.2f}",
            "cube",
            (x_led, 0.10, 2.82),
            scale=(0.16, 1.9, 0.05),
            mat=m_led_white,
            parent=mod_root,
            smooth=False,
        )

    # Iconic blue/yellow ISS grab handrails
    add_mesh("ISS_RailBackL", "cylinder", (-1.18, 0.94, 1.15), scale=(0.026, 0.026, 0.42), mat=m_rail_blue, parent=mod_root)
    add_mesh("ISS_RailBackR", "cylinder", (1.18, 0.94, 1.15), scale=(0.026, 0.026, 0.42), mat=m_rail_blue, parent=mod_root)
    add_mesh("ISS_RailTopY", "cylinder", (0.0, 0.94, 2.38), scale=(0.026, 0.026, 0.55), rot=(0.0, math.radians(90), 0.0), mat=m_rail_yellow, parent=mod_root)

    # Side storage drawers & soft paneling
    for z_pan in (0.15, 0.95, 1.75):
        add_mesh(
            f"ISS_LeftBay_{z_pan:.2f}",
            "cube",
            (-1.50, 1.00, z_pan),
            scale=(0.82, 0.09, 0.64),
            mat=m_panel,
            parent=mod_root,
            smooth=False,
        )

    # Equipment rack on right side (used in Scene 1 collision beat)
    if include_equipment_rack:
        rack_root = bpy.data.objects.new("ISS_EquipmentRack", None)
        bpy.context.scene.collection.objects.link(rack_root)
        rack_root.location = (1.35, -0.05, 0.0)
        rack_root.parent = mod_root
        refs["rack_root"] = rack_root

        add_mesh("Rack_Chassis", "cube", (0.0, 0.0, 1.20), scale=(0.74, 0.88, 2.85), mat=m_panel_dark, parent=rack_root, smooth=False)
        add_mesh("Rack_FrontTrim", "cube", (-0.37, 0.0, 1.20), scale=(0.04, 0.90, 2.88), mat=m_rib, parent=rack_root, smooth=False)

        # Telemetry display screen
        m_screen = make_mat(
            "Rack_Screen",
            (0.06, 0.24, 0.34),
            roughness=0.15,
            emission=(0.12, 0.68, 0.92),
            emission_strength=1.8,
        )
        add_mesh("Rack_Display", "cube", (-0.395, -0.02, 1.62), scale=(0.02, 0.62, 0.38), mat=m_screen, parent=rack_root, smooth=False)

        # Recessed bay panels & toggle switches
        for z_bay in (0.45, 0.95, 2.15):
            add_mesh(f"Rack_Bay_{z_bay:.2f}", "cube", (-0.39, 0.0, z_bay), scale=(0.03, 0.72, 0.36), mat=m_panel, parent=rack_root, smooth=False)
        for i, y_sw in enumerate((-0.24, -0.12, 0.0, 0.12, 0.24)):
            add_mesh(
                f"Rack_Switch_{i}",
                "cylinder",
                (-0.425, y_sw, 1.02),
                scale=(0.014, 0.014, 0.04),
                rot=(0.0, math.radians(78), 0.0),
                mat=m_rib,
                parent=rack_root,
            )

        # Warning LED bank that flashes red on impact
        for idx, z_led in enumerate((1.30, 1.94, 2.38)):
            m_led = make_mat(
                f"Rack_WarnLED_Mat_{idx}",
                (0.18, 0.88, 0.42),
                roughness=0.2,
                emission=(0.12, 0.92, 0.40),
                emission_strength=1.6,
            )
            led_obj = add_mesh(
                f"Rack_WarnLED_{idx}",
                "sphere",
                (-0.41, -0.26, z_led),
                scale=(0.042, 0.042, 0.042),
                mat=m_led,
                parent=rack_root,
            )
            refs["warning_leds"].append(led_obj)
            refs["warning_led_mats"].append(m_led)

    # Crew sleep station (padded cabin pod behind astronaut)
    if include_sleep_pod:
        pod_root = bpy.data.objects.new("ISS_SleepPod", None)
        bpy.context.scene.collection.objects.link(pod_root)
        pod_root.location = (0.0, 0.35, 0.0)
        pod_root.parent = mod_root
        refs["pod_root"] = pod_root

        m_pad = make_mat("Pod_PaddingWhite", (0.72, 0.76, 0.82), roughness=0.78)
        m_pad_accent = make_mat("Pod_Slate", (0.22, 0.27, 0.36), roughness=0.62)
        m_velcro = make_mat("Pod_Velcro", (0.10, 0.11, 0.14), roughness=0.92)

        # Back cushion & acoustic side walls
        add_mesh("Pod_BackWall", "cube", (0.0, 0.16, 1.15), scale=(1.42, 0.14, 2.55), mat=m_pad, parent=pod_root, smooth=False)
        add_mesh("Pod_SideL", "cube", (-0.74, -0.18, 1.15), scale=(0.12, 0.82, 2.55), mat=m_pad_accent, parent=pod_root, smooth=False)
        add_mesh("Pod_SideR", "cube", (0.74, -0.18, 1.15), scale=(0.12, 0.82, 2.55), mat=m_pad_accent, parent=pod_root, smooth=False)
        add_mesh("Pod_TopCap", "cube", (0.0, -0.18, 2.40), scale=(1.58, 0.84, 0.12), mat=m_pad_accent, parent=pod_root, smooth=False)
        add_mesh("Pod_BottomCap", "cube", (0.0, -0.18, -0.10), scale=(1.58, 0.84, 0.12), mat=m_pad_accent, parent=pod_root, smooth=False)

        # Interior soft cyan strip lights along side walls
        add_mesh("Pod_StripL", "cube", (-0.66, 0.08, 1.15), scale=(0.03, 0.03, 2.15), mat=m_led_cyan, parent=pod_root, smooth=False)
        add_mesh("Pod_StripR", "cube", (0.66, 0.08, 1.15), scale=(0.03, 0.03, 2.15), mat=m_led_cyan, parent=pod_root, smooth=False)

        # Velcro strips & wall D-ring anchors matching sleeping bag tethers
        for x_v in (-0.42, 0.42):
            add_mesh(f"Pod_Velcro_{x_v:.2f}", "cube", (x_v, 0.08, 1.12), scale=(0.10, 0.02, 1.55), mat=m_velcro, parent=pod_root, smooth=False)
        for label, z_pos in (("Upper", 1.13), ("Lower", 0.67)):
            for side, x_pos in (("L", -0.44), ("R", 0.44)):
                ring = add_mesh(
                    f"Pod_AnchorRing_{label}_{side}",
                    "torus",
                    (x_pos, 0.04, z_pos),
                    scale=(0.052, 0.052, 0.052),
                    rot=(math.radians(90), 0.0, 0.0),
                    mat=m_rib,
                    parent=pod_root,
                )
                refs["anchor_rings"].append(ring)

        # Small padded headrest pillow
        add_mesh(
            "Pod_Pillow",
            "cube",
            (0.0, 0.02, 1.66),
            scale=(0.50, 0.14, 0.28),
            mat=make_mat("Pod_PillowMat", (0.30, 0.42, 0.58), roughness=0.80),
            parent=pod_root,
        )

    # Wall-mounted ventilation fan (upper-left of astronaut's head)
    if include_fan:
        fan_root = bpy.data.objects.new("ISS_VentFan_Root", None)
        bpy.context.scene.collection.objects.link(fan_root)
        fan_root.location = (-0.52, 0.18, 1.72)
        fan_root.rotation_euler = (math.radians(8), math.radians(86), math.radians(-12))
        fan_root.parent = mod_root

        m_bezel = make_mat("Fan_Bezel", (0.12, 0.14, 0.18), roughness=0.35, metallic=0.65)
        m_blade = make_mat("Fan_Blade", (0.28, 0.34, 0.42), roughness=0.28, metallic=0.78)
        m_grille = make_mat("Fan_Grille", (0.62, 0.67, 0.74), roughness=0.30, metallic=0.88)
        m_fan_led = make_mat(
            "Fan_StatusLED",
            (0.95, 0.48, 0.12),
            roughness=0.20,
            emission=(0.95, 0.40, 0.08),
            emission_strength=1.2,
        )
        refs["fan_led_mat"] = m_fan_led

        # Duct housing & mounting flange
        add_mesh("Fan_Housing", "cylinder", (0.0, 0.0, 0.0), scale=(0.18, 0.18, 0.085), mat=m_bezel, parent=fan_root)
        add_mesh("Fan_FrontRing", "torus", (0.0, 0.0, 0.085), scale=(0.175, 0.175, 0.16), mat=m_rib, parent=fan_root)
        add_mesh("Fan_StatusLED", "sphere", (0.0, 0.21, 0.045), scale=(0.024, 0.024, 0.024), mat=m_fan_led, parent=fan_root)

        # Protective metallic grille rings
        for r_g in (0.055, 0.105, 0.150):
            add_mesh(f"Fan_Grille_{r_g:.3f}", "torus", (0.0, 0.0, 0.095), scale=(r_g, r_g, 0.05), mat=m_grille, parent=fan_root)
        for ang in (0, 90):
            add_mesh(
                f"Fan_CrossBar_{ang}",
                "cube",
                (0.0, 0.0, 0.095),
                scale=(0.32, 0.010, 0.010),
                rot=(0.0, 0.0, math.radians(ang)),
                mat=m_grille,
                parent=fan_root,
                smooth=False,
            )

        # Rotating hub + 6 pitched blades
        rotor = bpy.data.objects.new("FanRotor", None)
        bpy.context.scene.collection.objects.link(rotor)
        rotor.location = (0.0, 0.0, 0.02)
        rotor.parent = fan_root
        refs["fan_rotor"] = rotor

        add_mesh("Fan_Hub", "cylinder", (0.0, 0.0, 0.0), scale=(0.045, 0.045, 0.040), mat=m_blade, parent=rotor)
        for i in range(6):
            angle = i * (2.0 * math.pi / 6.0)
            bx = math.cos(angle) * 0.095
            by = math.sin(angle) * 0.095
            add_mesh(
                f"Fan_Blade_{i}",
                "cube",
                (bx, by, 0.0),
                scale=(0.115, 0.042, 0.008),
                rot=(math.radians(28), 0.0, angle),
                mat=m_blade,
                parent=rotor,
                smooth=False,
            )

    return refs


def setup_track_camera(cam_obj, target_loc=(0.0, 0.0, 1.3)):
    """Creates a CamTarget Empty and attaches a clean TRACK_TO constraint."""
    target = bpy.data.objects.new("CamTarget", None)
    bpy.context.scene.collection.objects.link(target)
    target.location = target_loc

    cns = cam_obj.constraints.new(type="TRACK_TO")
    cns.target = target
    cns.track_axis = "TRACK_NEGATIVE_Z"
    cns.up_axis = "UP_Y"
    return target


def retarget_studio_lights(
    key_color=(0.92, 0.96, 1.0),
    key_energy=700,
    fill_color=(0.55, 0.72, 1.0),
    fill_energy=240,
    rim_color=(0.40, 0.78, 1.0),
    rim_energy=420,
):
    """Adjusts KeyLight, FillLight, and RimLight created by templates.blender_base.setup_scene."""
    settings = {
        "KeyLight": (key_color, key_energy, (2.6, -3.4, 3.2)),
        "FillLight": (fill_color, fill_energy, (-2.8, -2.8, 2.2)),
        "RimLight": (rim_color, rim_energy, (0.0, 0.95, 2.75)),
    }
    for lname, (col, eng, loc) in settings.items():
        lobj = bpy.data.objects.get(lname)
        if lobj and lobj.type == "LIGHT":
            lobj.location = loc
            lobj.data.color = col
            lobj.data.energy = eng
            # Point light gently toward center of cabin (0, 0, 1.25)
            dx = 0.0 - loc[0]
            dy = 0.0 - loc[1]
            dz = 1.25 - loc[2]
            horiz = math.sqrt(dx * dx + dy * dy)
            lobj.rotation_euler = (
                math.atan2(horiz, -dz),
                0.0,
                math.atan2(dy, dx) + math.pi / 2.0,
            )


def keyframe_light_color(light_name, color, energy, frame):
    """Keyframes light color and energy for mood shifts (e.g. CO2 danger red)."""
    lobj = bpy.data.objects.get(light_name)
    if not lobj or lobj.type != "LIGHT":
        return
    lobj.data.color = color
    lobj.data.keyframe_insert(data_path="color", frame=frame)
    lobj.data.energy = energy
    lobj.data.keyframe_insert(data_path="energy", frame=frame)
