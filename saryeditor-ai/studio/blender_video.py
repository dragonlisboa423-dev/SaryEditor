"""Build and render the original forest scene from a bounded scene plan."""
import json
import math
import random
import sys
from pathlib import Path

import _cycles
import bpy
from mathutils import Vector


def material(name, color, roughness=.72):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    surface = mat.node_tree.nodes["Principled BSDF"]
    surface.inputs["Base Color"].default_value = (*color, 1)
    surface.inputs["Roughness"].default_value = roughness
    return mat


def finish(name, mat, parent=None):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    obj.parent = parent
    return obj


def ball(name, location, scale, mat, parent=None, smooth=True):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2)
    obj = finish(name, mat, parent)
    obj.location = location
    obj.scale = scale
    if smooth:
        for face in obj.data.polygons:
            face.use_smooth = True
    return obj


def pose_rod(obj, start, end, width):
    start, end = Vector(start), Vector(end)
    delta = end - start
    obj.location = (start + end) / 2
    obj.rotation_quaternion = delta.to_track_quat("Z", "Y")
    obj.scale = (width, width, delta.length / 2)


def rod(name, start, end, width, mat, parent=None, taper=.75, vertices=10):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=1, radius2=taper, depth=2)
    obj = finish(name, mat, parent)
    obj.rotation_mode = "QUATERNION"
    pose_rod(obj, start, end, width)
    return obj


def pivot(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


def forest(rng):
    bark = material("Casca de árvore", (.23, .083, .035))
    ridge = material("Sulcos da casca", (.095, .032, .017))
    moss = material("Musgo", (.15, .29, .075))
    leaves = [material("Folhagem " + str(i), color) for i, color in enumerate(
        [(.085, .29, .095), (.19, .42, .115), (.32, .49, .12), (.085, .24, .16)])]
    ground = material("Solo da mata", (.23, .29, .13))
    distant = material("Troncos de fundo", (.18, .26, .16))
    bpy.ops.mesh.primitive_plane_add(size=60)
    finish("Solo", ground)
    rod("Tronco", (0, .1, -.2), (.2, .16, 5.8), .64, bark, taper=.54, vertices=15)
    for index in range(11):
        theta = index * math.tau / 11
        low = (.61 * math.cos(theta), .1 + .61 * math.sin(theta), -.07)
        high = (.2 + .37 * math.cos(theta), .15 + .37 * math.sin(theta), 5.25)
        rod("Veio da casca", low, high, rng.uniform(.018, .045), ridge)
    for theta in (1.2, 2.5, 3.55, 4.55, 5.55):
        rod("Raiz", (1.03*math.cos(theta), .2+1.03*math.sin(theta), .03),
            (.25*math.cos(theta), .2+.25*math.sin(theta), .58), .19, bark)
    branches = [
        ((.06, .13, 3.24), (1.84, -.13, 3.55), .18),
        ((.04, .15, 4.18), (-1.72, .28, 4.95), .24),
        ((.12, .15, 4.76), (1.61, .62, 5.53), .23),
        ((.16, .22, 5.31), (-.47, .25, 6.08), .24),
        ((1.27, -.08, 3.45), (2.1, -.19, 3.96), .075),
    ]
    for base, tip, width in branches:
        rod("Galho", base, tip, width, bark, taper=.33)
    for center in [(-1.7,.43,5.14),(-.85,.7,5.49),(-.36,.44,6.06),(1.35,.75,5.62),(2.02,.57,4.18)]:
        for _ in range(5):
            point = tuple(axis + rng.uniform(-.45,.45) for axis in center)
            size = rng.uniform(.39, .7)
            ball("Copa", point, (size, size*.64, size*.62), rng.choice(leaves), smooth=False)
    for index in range(16):
        x = rng.uniform(-12, 12)
        y = rng.uniform(3.4, 13)
        height = rng.uniform(3.4, 8.4)
        rod("Floresta de fundo", (x,y,-.1), (x+.2,y,height), rng.uniform(.1,.24), distant, vertices=7)
        ball("Copa ao fundo", (x,y,height-.3), (1.3,1,1.2), rng.choice(leaves), smooth=False)
    for _ in range(31):
        x, y = rng.uniform(-5, 5), rng.uniform(-2, 4)
        if abs(x) + abs(y) < .9:
            continue
        radius = rng.uniform(.11, .34)
        ball("Vegetação rasteira", (x,y,.11), (radius*1.45,radius,.13), rng.choice(leaves), smooth=False)
    for z, x in ((.5,.27),(1.29,-.31),(2.73,.29),(3.65,-.29)):
        ball("Musgo na casca", (x,-.37,z), (.17,.12,.13), moss, smooth=False)


def animate_spider(frame_count):
    abdomen = material("Abdômen violeta", (.12, .057, .2), .44)
    legs = material("Pernas ameixa", (.15, .076, .2))
    markings = material("Marcas cobre", (.81,.27,.083))
    white = material("Reflexo dos olhos", (.95,.85,.64))
    black = material("Olhos", (.01,.009,.018), .24)
    spider = pivot("Aranha", (0,0,0))
    ball("Abdômen", (0,-.11,-.155), (.223,.165,.264), abdomen, spider)
    ball("Cefalotórax", (0,-.092,.106), (.17,.145,.179), legs, spider)
    for side in (-1,1):
        ball("Marca", (side*.105,-.254,-.218), (.045,.019,.077), markings, spider)
        ball("Olho", (side*.074,-.216,.188), (.047,.029,.055), black, spider)
        ball("Brilho do olho", (side*.075,-.243,.204), (.014,.008,.016), white, spider)
    limbs = []
    for side in (-1, 1):
        for number in range(4):
            joints = [rod("Segmento da perna", (0,0,0), (0,0,1), .037, legs, spider) for _ in range(3)]
            limbs.append((side, number, joints))
    for frame in range(1, frame_count + 1):
        time = (frame-1)/(frame_count-1)
        phase = (frame-1) * .51
        spider.location = (.08+.12*math.sin(time*math.tau), -.59, .64+3.03*time+.025*math.sin(2*phase))
        spider.rotation_euler.y = .14*math.sin(time*math.tau)
        spider.keyframe_insert(data_path="location", frame=frame)
        spider.keyframe_insert(data_path="rotation_euler", frame=frame)
        for side, number, joints in limbs:
            stride = phase + number * math.pi + (0 if side>0 else math.pi)
            anchor = (side*.122, -.064, .135-number*.085)
            knee = (side*(.32+number*.023), -.165, .255-number*.162 + .075*math.cos(stride))
            ankle = (side*(.50+number*.026), -.13, .29-number*.235 + .115*math.sin(stride))
            foot = (side*(.57+number*.023), .067+.09*max(0, math.cos(stride)), .23-number*.245+.135*math.sin(stride))
            for joint, start, end, radius in zip(joints, (anchor,knee,ankle), (knee,ankle,foot), (.038,.03,.022)):
                pose_rod(joint, start, end, radius)
                for channel in ("location", "rotation_quaternion", "scale"):
                    joint.keyframe_insert(data_path=channel, frame=frame)


def animate_bird(frame_count):
    gold = material("Penas douradas", (.72,.35,.071))
    light = material("Peito creme", (.98,.68,.3))
    wing = material("Asas azul petróleo", (.064,.26,.28))
    beak = material("Bico", (.89,.35,.052))
    black = material("Pupilas do pássaro", (.018,.009,.007), .25)
    bird = pivot("Passarinho", (1.45,-.22,3.58))
    ball("Corpo", (0,0,.2), (.29,.21,.27), gold, bird)
    ball("Peito", (-.09,-.13,.16), (.21,.126,.19), light, bird)
    for side in (-1,1):
        ball("Asa", (.09,side*.164,.218), (.22,.098,.152), wing, bird)
        rod("Garras", (side*.087,0,.04), (side*.095,-.09,-.075), .027, beak, bird)
        ball("Pena da cauda", (.33,side*.045,.13), (.24,.066,.073), wing, bird)
    head = pivot("Cabeça do passarinho", (-.12,-.01,.36), bird)
    ball("Cabeça", (-.044,-.015,.08), (.2,.188,.198), gold, head)
    rod("Bico", (-.163,-.015,.075), (-.31,-.02,.054), .067, beak, head, taper=.02)
    for side in (-1,1):
        ball("Olho do pássaro", (-.105,side*.156,.118), (.043,.024,.047), black, head)
        ball("Reflexo", (-.118,side*.177,.129), (.013,.008,.014), light, head)
    for frame in range(1, frame_count+1):
        t = (frame-1)/(frame_count-1)
        head.rotation_euler = (.04*math.sin(t*math.tau), -.27*(1-t), -.16+.21*math.sin(t*4.5))
        head.keyframe_insert(data_path="rotation_euler", frame=frame)


def light(name, position, target, power, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.color, data.size = power, color, size
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def main(plan):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    count = plan["fps"] * plan["seconds"]
    forest(random.Random(plan["seed"]))
    animate_spider(count)
    if plan["bird"]:
        animate_bird(count)
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.27,.38,.43,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .56
    light("Luz de copa", (-4,-4,7), (0,0,2), 950, (1,.82,.61), 5)
    light("Preenchimento", (4,-1,5.6), (0,0,2), 550, (.56,.8,1), 4)
    camera = bpy.data.objects.new("Câmera", bpy.data.cameras.new("Câmera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 6.8
    for frame, position, target in [(1,(3.2,-10,4.5),(.40,0,2.32)),(count,(2,-9.5,4.25),(.46,0,2.7))]:
        camera.location = position
        camera.rotation_euler = (Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.keyframe_insert(data_path="location", frame=frame)
        camera.keyframe_insert(data_path="rotation_euler", frame=frame)
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = bool(_cycles.with_openimagedenoise)
    scene.cycles.samples = 4 if scene.cycles.use_denoising else 8
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.render.use_persistent_data = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 360
    scene.render.resolution_percentage = 100
    scene.render.fps = plan["fps"]
    scene.frame_start, scene.frame_end = 1, count
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = plan["frames"]
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[sys.argv.index("--")+1]).read_text(encoding="utf-8")))
