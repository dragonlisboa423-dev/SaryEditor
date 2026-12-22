"""Cria e renderiza uma tartaruga procedural usando Blender 4.3."""
import argparse
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def material(name, color, roughness=.48):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    return result


def sphere(name, center, scale, surface, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = center
    obj.scale = scale
    obj.data.materials.append(surface)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def joint(name, center, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = center
    return obj


def arc(name, points, radius, surface, parent=None):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 3
    spline = data.splines.new("POLY")
    spline.points.add(len(points)-1)
    for target, point in zip(spline.points, points):
        target.co = (*point, 1)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    data.materials.append(surface)
    return obj


def shell(parent, base, seam, plates):
    def point(phi, angle, offset=0):
        return ((1.16+offset)*math.sin(phi)*math.cos(angle),
                (.81+offset)*math.sin(phi)*math.sin(angle),
                1.06+(.57+offset)*math.cos(phi))

    for row, (start, end, count) in enumerate(((.005,.48,1),(.48,1.02,7),(1.02,math.pi/2,10))):
        for column in range(count):
            begin = math.tau*(column+.25*row)/count
            finish = begin+math.tau/count
            vertices = [point(start+(end-start)*p/7, begin+(finish-begin)*q/28)
                        for p in range(8) for q in range(29)]
            faces = [(p*29+q,(p+1)*29+q,(p+1)*29+q+1,p*29+q+1)
                     for p in range(7) for q in range(28)]
            name = f"Placa do casco {row+1}.{column+1}"
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vertices, [], faces)
            mesh.update()
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.collection.objects.link(obj)
            obj.parent = parent
            mesh.materials.append(plates[(column*3+row)%len(plates)])
            for poly in mesh.polygons:
                poly.use_smooth = True
            if count > 1:
                arc("Divisão radial", [point(start+(end-start)*i/14,begin,.003) for i in range(15)],
                    .013,seam,parent)
        arc("Anel do casco", [point(end,math.tau*i/100,.003) for i in range(101)],
            .018 if row<2 else .027,seam if row<2 else base,parent)


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def area(name, position, target, power, size, color):
    light = bpy.data.lights.new(name,"AREA")
    light.energy, light.shape, light.size, light.color = power,"DISK",size,color
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    aim(obj,target)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 3
    scene.render.resolution_x, scene.render.resolution_y = 640,360
    scene.render.resolution_percentage = 100
    scene.render.fps = 12
    scene.frame_start,scene.frame_end = 1,48
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Luz ambiente")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (.17,.28,.29,1)
    scene.world.node_tree.nodes.get("Background").inputs[1].default_value = .68

    skin = material("Verde jade",(.23,.49,.21))
    light_skin = material("Verde folha",(.43,.65,.25))
    sole = material("Marfim quente",(.73,.62,.38))
    rim = material("Borda dourada",(.48,.29,.105))
    seam = material("Juntas do casco",(.105,.12,.037))
    eye = material("Pupila",(.015,.033,.024),.16)
    ivory = material("Branco dos olhos",(.91,.83,.60),.27)
    plates = [material(f"Casco {i+1}", color) for i,color in enumerate(
        [(.44,.29,.08),(.34,.24,.071),(.49,.36,.105),(.30,.28,.09),(.39,.34,.11)])]
    sand = material("Piso verde-mar",(.20,.37,.36),.84)
    stone = material("Seixos",(.34,.46,.41),.83)
    seaweed = material("Folhagem",(.12,.32,.22),.78)

    root = joint("Tartaruga · movimento global",(0,0,0))
    sphere("Plastrão",(0,0,.84),(1.04,.73,.26),sole,root)
    sphere("Borda do casco",(0,0,1.045),(1.17,.82,.12),rim,root)
    shell(root,rim,seam,plates)
    sphere("Pescoço",(.9,0,.83),(.52,.29,.25),skin,root)
    tail = sphere("Cauda",(-1.05,0,.65),(.32,.115,.13),skin,root)
    tail.rotation_euler.y = -.24

    head = joint("Cabeça · inclinação",(1.24,0,.86),root)
    sphere("Cabeça",(.13,0,.09),(.44,.33,.34),skin,head)
    sphere("Focinho",(.36,0,-.005),(.25,.275,.19),light_skin,head)
    for side in (-1,1):
        sphere("Olho",(.22,.286*side,.20),(.127,.074,.134),ivory,head)
        sphere("Pupila",(.26,.345*side,.21),(.068,.037,.082),eye,head)
        sphere("Reflexo",(.279,.369*side,.234),(.022,.013,.024),ivory,head)
        sphere("Narina",(.55,.10*side,.053),(.028,.022,.018),seam,head)
        arc("Boca",[(.56,.14*side,-.056),(.51,.217*side,-.087),(.44,.256*side,-.096),
                    (.36,.274*side,-.057)],.011,seam,head)

    feet = []
    for x in (-.68,.65):
        for side in (-1,1):
            leg = joint("Pata · passada",(x,.53*side,.57),root)
            arm = sphere("Perna",(0,.125*side,-.08),(.25,.33,.30),skin,leg)
            arm.rotation_euler.x = -.43*side
            sphere("Pé",(.055,.31*side,-.455),(.265,.194,.11),light_skin,leg)
            for toe in (-1,0,1):
                sphere("Unha",(.257,(.31+toe*.085)*side,-.48),(.077,.033,.033),sole,leg)
            feet.append((leg, x*side>0))
    for frame in range(1,49):
        t = (frame-1)/47
        phase = math.tau*(frame-1)/17
        root.location = (-1.3+2.6*t,0,.018+.017*math.cos(2*phase))
        root.rotation_euler.x = .025*math.sin(phase)
        root.keyframe_insert("location",frame=frame)
        root.keyframe_insert("rotation_euler",frame=frame)
        head.rotation_euler = (.02*math.cos(phase),.075*math.sin(phase+.4),-.13+.10*math.sin(t*math.tau))
        head.keyframe_insert("rotation_euler",frame=frame)
        tail.rotation_euler.z = .13*math.sin(phase-.5)
        tail.keyframe_insert("rotation_euler",frame=frame)
        for leg, opposite in feet:
            step = phase+(math.pi if opposite else 0)
            leg.rotation_euler.y = .22*math.sin(step)
            leg.location.z = .57+.10*max(0,math.cos(step))
            leg.keyframe_insert("rotation_euler", frame=frame)
            leg.keyframe_insert("location", frame=frame)

    bpy.ops.mesh.primitive_plane_add(size=200)
    ground = bpy.context.object
    ground.name = "Estúdio · fundo contínuo"
    ground.data.materials.append(sand)
    rng = random.Random(10)
    for n in range(26):
        x = rng.uniform(-6,6)
        y = rng.choice((-1,1))*rng.uniform(1.65,5.5)
        radius = rng.uniform(.046,.23)
        rock = sphere(f"Seixo {n+1}",(x,y,.021),(radius,radius*.72,radius*.38),stone)
        rock.rotation_euler.z = rng.random()*math.tau
    for x,y in ((-3.5,1.6),(-2.7,2.8),(2.4,2.5),(4.2,-1.6)):
        for n in range(6):
            spread = rng.uniform(-.33,.33)
            rise = rng.uniform(.28,.92)
            arc("Junco",[(x+n*.035,y,0),(x+spread*.2,y,rise*.45),
                        (x+spread*.54,y+.12,rise*.79),(x+spread,y+.19,rise)],
                .016,seaweed)
    area("Principal quente",(1,-4,7),(0,0,.6),1050,5.2,(1,.87,.64))
    area("Recorte do casco",(-1,4,5),(0,0,.9),1250,4,(.65,.90,1))
    area("Preenchimento",(5,-1,3),(0,0,.75),320,3,(.87,1,.91))

    camera = bpy.data.objects.new("Câmera",bpy.data.cameras.new("Lente"))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 5.45
    for frame, x in ((1,-1.3),(48,1.3)):
        camera.location = (5.8+x*.78,-8,4.35)
        aim(camera,(x*.78+.15,0,.72))
        camera.keyframe_insert("location",frame=frame)
        camera.keyframe_insert("rotation_euler",frame=frame)
    scene.frame_set(24)
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene = build()
    args.output.mkdir(parents=True,exist_ok=True)
    scene.render.filepath = "//frames/"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str((args.output/"tartaruga.blend").resolve()))
    if args.frames:
        args.frames.mkdir(parents=True,exist_ok=True)
        scene.render.filepath = str(args.frames.resolve())+"/"
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
