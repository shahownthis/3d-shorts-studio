import bpy
import math

def _make_material(name, color, roughness=0.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def _add_part(name, shape, loc, scale, mat, parent, rot=(0, 0, 0)):
    if shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=loc)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, location=loc)
    else:
        bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    obj.parent = parent
    return obj

def create_character(
    name="Char",
    location=(0, 0, 0),
    rotation_z=0.0,
    skin_color=(0.85, 0.65, 0.52),
    shirt_color=(0.18, 0.38, 0.65),
    pants_color=(0.15, 0.16, 0.20),
    hair_color=(0.12, 0.09, 0.07)
):
    """Builds a clean, stylized 3D character parented to a root Empty."""
    root = bpy.data.objects.new(f"{name}_Root", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, math.radians(rotation_z))

    m_skin = _make_material(f"{name}_Skin", skin_color, 0.5)
    m_shirt = _make_material(f"{name}_Shirt", shirt_color, 0.6)
    m_pants = _make_material(f"{name}_Pants", pants_color, 0.7)
    m_hair = _make_material(f"{name}_Hair", hair_color, 0.55)
    m_eye = _make_material(f"{name}_Eye", (0.04, 0.04, 0.04), 0.1)

    # Torso & Head
    torso = _add_part(f"{name}_Torso", "cylinder", (0, 0, 1.15), (0.24, 0.16, 0.32), m_shirt, root)
    head = _add_part(f"{name}_Head", "sphere", (0, 0, 1.66), (0.19, 0.20, 0.22), m_skin, root)
    _add_part(f"{name}_Hair", "sphere", (0, 0.02, 1.72), (0.20, 0.20, 0.17), m_hair, root)
    _add_part(f"{name}_EyeL", "sphere", (-0.07, -0.17, 1.68), (0.025, 0.02, 0.025), m_eye, root)
    _add_part(f"{name}_EyeR", "sphere", (0.07, -0.17, 1.68), (0.025, 0.02, 0.025), m_eye, root)

    # Limbs (pivoted via simple empties for clean posing)
    def _limb(part_name, pivot_loc, offset_z, radius, length, mat):
        piv = bpy.data.objects.new(f"{name}_{part_name}_Piv", None)
        bpy.context.scene.collection.objects.link(piv)
        piv.location = pivot_loc
        piv.parent = root
        _add_part(f"{name}_{part_name}", "cylinder", (0, 0, offset_z), (radius, radius, length), mat, piv)
        return piv

    arm_l = _limb("ArmL", (-0.30, 0, 1.38), -0.26, 0.065, 0.28, m_shirt)
    arm_r = _limb("ArmR", (0.30, 0, 1.38), -0.26, 0.065, 0.28, m_shirt)
    leg_l = _limb("LegL", (-0.11, 0, 0.82), -0.40, 0.08, 0.42, m_pants)
    leg_r = _limb("LegR", (0.11, 0, 0.82), -0.40, 0.08, 0.42, m_pants)

    return {
        "root": root, "torso": torso, "head": head,
        "arm_l": arm_l, "arm_r": arm_r, "leg_l": leg_l, "leg_r": leg_r
    }

def set_pose(rig, pose="idle", frame=1):
    """Applies a keyframed pose preset: idle, running, shocked, pointing, lying_down."""
    r = math.radians
    poses = {
        "idle":       {"root": (0, 0, 0), "arm_l": (0, 5, 0), "arm_r": (0, -5, 0), "leg_l": (0, 0, 0), "leg_r": (0, 0, 0)},
        "running":    {"root": (12, 0, 0), "arm_l": (-45, 0, 0), "arm_r": (45, 0, 0), "leg_l": (35, 0, 0), "leg_r": (-35, 0, 0)},
        "shocked":    {"root": (-10, 0, 0), "arm_l": (-135, 15, 0), "arm_r": (-135, -15, 0), "leg_l": (-8, 0, 0), "leg_r": (-8, 0, 0)},
        "pointing":   {"root": (0, 0, 0), "arm_l": (0, 8, 0), "arm_r": (-90, 0, 0), "leg_l": (0, 0, 0), "leg_r": (0, 0, 0)},
        "lying_down": {"root": (-90, 0, 0), "arm_l": (0, 15, 0), "arm_r": (0, -15, 0), "leg_l": (0, 0, 0), "leg_r": (0, 0, 0)},
    }
    p = poses.get(pose, poses["idle"])
    for key, deg in p.items():
        obj = rig[key]
        if key == "root":
            obj.rotation_euler.x = r(deg[0])
            obj.rotation_euler.y = r(deg[1])
        else:
            obj.rotation_euler = (r(deg[0]), r(deg[1]), r(deg[2]))
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
