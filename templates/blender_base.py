import bpy
import math
import random

def setup_scene(fps=30, duration_sec=3.0, bg_color=(0.08, 0.08, 0.1, 1.0)):
    """Clears the scene and sets up 9:16 (1080x1920) EEVEE Next defaults."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Render Engine (EEVEE Next for fast Colab GPU rendering)
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.eevee.taa_render_samples = 32
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = int(fps * duration_sec)

    # Output format (MP4 H.264)
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'

    # World Background
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = bg_color
        bg.inputs[1].default_value = 0.8

    # Default Vertical Camera
    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = 35
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_obj.location = (0, -6, 1.8)
    cam_obj.rotation_euler = (math.radians(82), 0, 0)

    # Clean 3-Point Studio Lighting
    _add_light("KeyLight", 'AREA', (4, -4, 5), energy=600, size=3.0)
    _add_light("FillLight", 'AREA', (-4, -3, 3), energy=200, size=4.0)
    _add_light("RimLight", 'AREA', (0, 4, 4), energy=350, size=2.5)

    return scene, cam_obj

def _add_light(name, light_type, loc, energy=300, size=2.0):
    ldata = bpy.data.lights.new(name=name, type=light_type)
    ldata.energy = energy
    if light_type == 'AREA':
        ldata.size = size
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    bpy.context.scene.collection.objects.link(lobj)
    lobj.location = loc
    return lobj

def add_passive_floor(size=20.0, thickness=1.0, z=0.0):
    """Creates a thick passive Rigid Body floor so falling props never tunnel."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z - thickness / 2))
    floor = bpy.context.active_object
    floor.name = "GroundFloor"
    floor.scale = (size, size, thickness)
    bpy.ops.rigidbody.object_add(type='PASSIVE')
    floor.rigid_body.collision_shape = 'BOX'
    floor.rigid_body.friction = 0.8
    return floor

def add_camera_shake(cam_obj, start_frame, duration=6, intensity=0.12):
    """Applies a fast decaying sine-wave impact shake to the camera."""
    base_loc = cam_obj.location.copy()
    for i in range(duration):
        frame = start_frame + i
        decay = 1.0 - (i / duration)
        cam_obj.location.x = base_loc.x + math.sin(i * 2.5) * intensity * decay
        cam_obj.location.z = base_loc.z + math.cos(i * 3.1) * intensity * decay
        cam_obj.keyframe_insert(data_path="location", frame=frame)
    cam_obj.location = base_loc
    cam_obj.keyframe_insert(data_path="location", frame=start_frame + duration)

def bake_physics_and_render(output_path):
    """Mandatory: bakes all Rigid Body physics before rendering to MP4."""
    scene = bpy.context.scene
    if scene.rigidbody_world:
        scene.rigidbody_world.point_cache.frame_start = scene.frame_start
        scene.rigidbody_world.point_cache.frame_end = scene.frame_end
        bpy.ops.ptcache.bake_all(bake=True)
    scene.render.filepath = output_path
    bpy.ops.render.render(animation=True)
