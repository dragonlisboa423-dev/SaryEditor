"""SaryEditor-owned Blender entry point for a still from cached provider resources."""
import json
import sys
from pathlib import Path

import _cycles
import bpy
from mathutils import Vector


def meshes(path):
    before = set(bpy.data.objects)
    if not path:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24)
    else:
        suffix = Path(path).suffix.lower()
        if suffix in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        elif suffix == ".fbx":
            bpy.ops.import_scene.fbx(filepath=path)
        elif suffix == ".obj":
            bpy.ops.wm.obj_import(filepath=path)
        elif suffix == ".blend":
            with bpy.data.libraries.load(path) as (source, target):
                target.objects = source.objects
            for obj in target.objects:
                if obj and obj.type in {"MESH", "EMPTY", "ARMATURE"}:
                    bpy.context.scene.collection.objects.link(obj)
    return [obj for obj in bpy.data.objects if obj not in before and obj.type == "MESH"]


def material(paths):
    value = bpy.data.materials.new("SaryEditor PBR")
    value.use_nodes = True
    nodes = value.node_tree.nodes
    links = value.node_tree.links
    surface = nodes.get("Principled BSDF")
    inputs = {"base": "Base Color", "roughness": "Roughness", "metallic": "Metallic", "normal": "Normal"}
    for channel, path in paths.items():
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(path, check_existing=True)
        if channel != "base":
            image.image.colorspace_settings.name = "Non-Color"
        output = image.outputs["Color"]
        if channel == "normal":
            normal = nodes.new("ShaderNodeNormalMap")
            links.new(output, normal.inputs["Color"])
            output = normal.outputs["Normal"]
        links.new(output, surface.inputs[inputs[channel]])
    return value


def main(config):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    objects = meshes(config["model"])
    if not objects:
        raise ValueError("O modelo não contém malhas.")
    bpy.context.view_layer.update()
    bounds = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    low = Vector(tuple(min(point[axis] for point in bounds) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in bounds) for axis in range(3)))
    center = (low + high) / 2
    scale = max((high - low).length, 0.1)
    if config["maps"]:
        surface = material(config["maps"])
        for obj in objects:
            obj.data.materials.clear()
            obj.data.materials.append(surface)
    world = bpy.data.worlds.new("SaryEditor Environment")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.19, 0.23, 0.31, 1)
    if config["hdri"]:
        environment = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        environment.image = bpy.data.images.load(config["hdri"])
        world.node_tree.links.new(environment.outputs["Color"], background.inputs["Color"])
    else:
        light = bpy.data.lights.new("Key", "AREA")
        light.energy = 850 * scale ** 2
        light.size = scale
        lamp = bpy.data.objects.new("Key", light)
        scene.collection.objects.link(lamp)
        lamp.location = center + Vector((1, -1, 2)) * scale
        lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    camera.location = center + Vector((1.15, -1.45, 0.85)) * scale
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.clip_end = max(scale * 10, 100)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = bool(_cycles.with_openimagedenoise)
    scene.cycles.samples = 8 if scene.cycles.use_denoising else 24
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = config["output"]
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8")))
