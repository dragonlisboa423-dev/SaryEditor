"""Render a validated scene plan with Blender primitives and local model files."""
import json
import math
import random
import sys
from pathlib import Path

import _cycles
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from blender_video import ball, light, material, pivot, rod  # noqa: E402

ENVIRONMENT_COLORS = {
    "forest": ((.12,.23,.22), (.19,.30,.10)),
    "underwater": ((.025,.28,.4), (.12,.36,.27)),
    "desert": ((.52,.42,.29), (.63,.36,.15)),
    "mountains": ((.3,.4,.55), (.23,.33,.2)),
    "city": ((.19,.21,.35), (.13,.16,.21)),
    "space": ((.022,.018,.08), None),
    "studio": ((.17,.23,.35), (.11,.16,.25)),
}


def shape(kind, name, position, scale, rotation, surface, parent=None):
    if kind == "sphere":
        obj = ball(name, position, scale, surface, parent)
    else:
        operators = {"box": bpy.ops.mesh.primitive_cube_add, "cone": bpy.ops.mesh.primitive_cone_add,
                     "cylinder": bpy.ops.mesh.primitive_cylinder_add, "ring": bpy.ops.mesh.primitive_torus_add}
        operators[kind]()
        obj = bpy.context.object
        obj.name, obj.parent, obj.location, obj.scale = name, parent, position, scale
        obj.data.materials.append(surface)
    obj.rotation_euler = [math.radians(angle) for angle in rotation]
    return obj


def environment(name, rng, scene):
    sky, floor = ENVIRONMENT_COLORS[name]
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*sky, 1)
    background.inputs["Strength"].default_value = .55
    if floor:
        shape("box", "Solo", (0,0,-.19), (65,65,.18), (0,0,0), material("Solo", floor))
    if name == "forest":
        bark = material("Troncos", (.18,.075,.036))
        canopy = [material("Folhas", tone) for tone in ((.12,.37,.12),(.18,.49,.13),(.08,.22,.13))]
        for _ in range(17):
            x, y, height = rng.uniform(-13,13), rng.uniform(2.6,13), rng.uniform(2.6,6.2)
            rod("Tronco", (x,y,0),(x+.15,y,height), .18, bark)
            for dx in (-.57,0,.57):
                ball("Copa", (x+dx,y,height+.22), (.95,1,1.32), rng.choice(canopy), smooth=False)
    elif name == "underwater":
        coral = [material("Corais", tone) for tone in ((.83,.27,.24),(.55,.19,.42),(.8,.51,.14))]
        rock = material("Rochas do recife", (.13,.25,.24))
        for _ in range(17):
            x, y = rng.uniform(-11,11), rng.uniform(2,11)
            ball("Rocha", (x,y,.09), (.86,.7,.42), rock, smooth=False)
            for branch in (-1,0,1):
                rod("Coral", (x,y,.25),(x+branch*.36,y+.15,.65+rng.uniform(.12,.85)),
                    .1, rng.choice(coral), taper=.65)
        bubbles = material("Bolhas", (.29,.65,.75), .25)
        for index in range(11):
            x, y, z = rng.uniform(-8,8), rng.uniform(1,6), rng.uniform(.1,3)
            size = rng.uniform(.04,.10)
            bubble = ball("Bolha", (x,y,z), (size,)*3, bubbles)
            bubble.keyframe_insert(data_path="location", frame=1)
            bubble.location.z += 1.4 + index*.08
            bubble.keyframe_insert(data_path="location", frame=scene.frame_end)
    elif name in ("desert", "mountains"):
        palette = ((.53,.32,.16),(.72,.49,.24)) if name == "desert" else ((.30,.36,.44),(.56,.62,.64))
        surfaces = [material("Relevo", tone) for tone in palette]
        for _ in range(15):
            x, y = rng.uniform(-17,17), rng.uniform(3,16)
            radius, height = rng.uniform(1.4,3.6), rng.uniform(.7,2.2)
            shape("sphere" if name == "desert" else "cone", "Relevo", (x,y,height*.48),
                  (radius,radius*.73,height), (0,0,rng.randrange(360)), rng.choice(surfaces))
    elif name == "city":
        buildings = [material("Fachada", tone) for tone in ((.30,.38,.51),(.29,.25,.36),(.4,.45,.52))]
        windows = material("Janelas", (.95,.63,.31))
        for x in range(-13,14,2):
            height = rng.uniform(1.5,5.6)
            shape("box","Edifício",(x,5,height/2),(.73,.83,height/2),(0,0,0),rng.choice(buildings))
            for z in range(1, int(height*2)):
                for offset in (-.29,.29):
                    shape("box","Janela",(x+offset,4.165,z*.46),(.115,.012,.105),(0,0,0),windows)
    elif name == "space":
        glow = material("Estrelas", (.7,.85,1))
        surface = glow.node_tree.nodes["Principled BSDF"]
        surface.inputs["Emission Color"].default_value = (.68,.8,1,1)
        surface.inputs["Emission Strength"].default_value = 4
        for _ in range(48):
            x, y, z = rng.uniform(-15,15), rng.uniform(5,13), rng.uniform(-1,10)
            size = rng.uniform(.018,.051)
            ball("Estrela",(x,y,z),(size,)*3,glow,smooth=False)
    else:
        accent = material("Pedestal", (.19,.34,.36))
        shape("cylinder","Pedestal",(0,0,-.06),(2.1,2.1,.075),(0,0,0),accent)


def import_meshes(path):
    ext = Path(path).suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise ValueError("Formato de recurso indisponível para animação.")


def actor_from_plan(spec, target, index):
    group = pivot(spec["name"], (0,0,0))
    geometry = pivot("Geometria", (0,0,0), group)
    before = set(bpy.context.scene.objects)
    if spec.get("file"):
        import_meshes(spec["file"])
        objects = set(bpy.context.scene.objects) - before
        for obj in objects:
            if obj.parent not in objects:
                obj.parent = geometry
            if obj.animation_data and len(obj.animation_data.nla_tracks) > 1:
                for track in list(obj.animation_data.nla_tracks)[1:]:
                    track.mute = True
    else:
        for part in spec["parts"]:
            color = tuple(int(part["color"][i:i+2],16)/255 for i in (1,3,5))
            shape(part["shape"], spec["name"], part["position"], part["scale"], part["rotation"],
                  material(spec["name"], color), geometry)
        objects = set(bpy.context.scene.objects) - before
    bpy.context.view_layer.update()
    bounds = [obj.matrix_world @ Vector(corner)
              for obj in objects if obj.type == "MESH" for corner in obj.bound_box]
    if not bounds:
        raise ValueError("O modelo não contém geometria visível.")
    low = Vector([min(v[i] for v in bounds) for i in range(3)])
    high = Vector([max(v[i] for v in bounds) for i in range(3)])
    center = (low + high) / 2
    scale = spec["size"] / max(.01, max(high-low))
    geometry.scale = (scale,)*3
    geometry.location = (-center.x*scale,-center.y*scale,-low.z*scale)
    if not spec.get("file"):
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects | {group, geometry}:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = group
        bpy.ops.export_scene.gltf(filepath=str(target / f"model-{index}.glb"), export_format="GLB",
                                  use_selection=True, export_animations=False)
    return group


def animate(obj, spec, count, index):
    origin = Vector(spec["position"])
    motion = spec["motion"]
    for frame in range(1, count+1):
        t = (frame-1)/(count-1)
        angle = t*math.tau
        location = origin.copy()
        obj.rotation_euler = (0,0,0)
        if motion in ("move","swim","fly"):
            location.x += (t-.5)*3
            if motion in ("swim","fly"):
                location.z += .32*math.sin(angle + index*.65)
                obj.rotation_euler.y = .12*math.cos(angle)
            else:
                location.z += .06*abs(math.sin(angle*4))
        elif motion == "bounce":
            location.z += .8*abs(math.sin(angle))
        elif motion == "spin":
            obj.rotation_euler.z = angle
        obj.location = location
        obj.keyframe_insert(data_path="location",frame=frame)
        obj.keyframe_insert(data_path="rotation_euler",frame=frame)


def main(plan):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    count = plan["fps"]*plan["seconds"]
    scene.frame_start, scene.frame_end = 1,count
    environment(plan["environment"], random.Random(plan["seed"]), scene)
    actors = plan["actors"]
    for index, spec in enumerate(plan.get("decor", [])):
        obj = actor_from_plan(spec, Path(plan["frames"]).parent, index)
        obj.location = spec["position"]
    for index, spec in enumerate(actors):
        obj = actor_from_plan(spec, Path(plan["frames"]).parent, index)
        animate(obj, spec, count, index)
    light("Luz principal",(-3,-5,7),(0,0,1),1800,(1,.84,.66),5)
    light("Luz de recorte",(4,1,5.2),(0,0,1),850,(.45,.75,1),4)
    camera = bpy.data.objects.new("Câmera", bpy.data.cameras.new("Câmera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    average = sum((Vector(spec["position"]) for spec in actors),Vector()) / max(1,len(actors))
    focus = average + Vector((0,0,1.2)) if actors else Vector((0,1,1.2))
    if actors:
        extent = max((Vector(spec["position"])-average).length+spec["size"]*.5 for spec in actors)
    else:
        extent = 1
    for frame, t in [(1,0),(count,1)]:
        p = plan["camera"]
        angle = -.27 + (.55*t if p=="orbit" else 0)
        camera.location = focus + Vector((9*math.sin(angle),-9*math.cos(angle),3.4))
        camera.rotation_euler = (focus-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.keyframe_insert(data_path="location",frame=frame)
        camera.keyframe_insert(data_path="rotation_euler",frame=frame)
        camera.data.ortho_scale = max(7,extent*4+2) * (1-.18*t if p=="dolly" else 1)
        camera.data.keyframe_insert(data_path="ortho_scale",frame=frame)
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = bool(_cycles.with_openimagedenoise)
    scene.cycles.samples = 4 if scene.cycles.use_denoising else 8
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.render.use_persistent_data = True
    scene.render.resolution_x, scene.render.resolution_y = 640,360
    scene.render.resolution_percentage = 100
    scene.render.fps = plan["fps"]
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = plan["frames"]
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[sys.argv.index("--")+1]).read_text(encoding="utf-8")))
