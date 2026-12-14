import argparse
import os
import random
import sys
from math import cos, pi, sin
from math import radians as rad
from pathlib import Path

import bpy
from mathutils import Vector

ap = argparse.ArgumentParser(
    description="Render a transparent still or a true 3D turntable, run with Blender."
)
ap.add_argument("directory", type=Path)
ap.add_argument("prop", choices=["flask", "carton", "closed", "file", "lens", "stamp", "key"])
ap.add_argument("--frames", type=int, default=1)
ap.add_argument("--samples", type=int, default=14)
ap.add_argument("--size", type=int, default=880)
ap.add_argument("--tag", default="")
ap.add_argument("--blue", default="1255da")
ap.add_argument("--orange", default="ff6506")
opt = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
assert opt.frames > 0 and opt.size >= 128 and opt.samples > 0
opt.directory.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = opt.samples
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 4
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 3
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.render.image_settings.compression = 15
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.world = bpy.data.worlds.new("Sky")
sc.world.use_nodes = True
sc.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.51, 0.57, 0.79, 1)
sc.world.node_tree.nodes.get("Background").inputs[1].default_value = 0.42


def color(h):
    return tuple(((int(h[i : i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in [0, 2, 4]) + (1,)


def mat(name, c, m=0, r=0.4, tex=0):
    a = bpy.data.materials.new(name)
    a.use_nodes = True
    nt = a.node_tree
    n = nt.nodes
    p = n.get("Principled BSDF")
    p.inputs["Base Color"].default_value = color(c)
    p.inputs["Metallic"].default_value = m
    p.inputs["Roughness"].default_value = r
    if tex:
        q = n.new("ShaderNodeTexNoise")
        q.inputs["Scale"].default_value = tex
        q.inputs["Detail"].default_value = 2
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = 0.15
        b.inputs["Distance"].default_value = 0.009
        nt.links.new(q.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return a


blue = mat("Ocean", opt.blue, 0.27, 0.33, 180)
navy = mat("Cap", "0a2246", 0.14, 0.31)
ink = mat("Inscription", "071627", 0.15, 0.42)
steel = mat("Steel", "dae2e6", 0.91, 0.24)
light = mat("Paper", "fafaf7", 0, 0.52)
alum = mat("nick", "eff1fa", 0.42, 0.25)
rubber = mat("Boot", "112d61", 0, 0.53)
mango = mat("Saffron", opt.orange, 0.08, 0.32, 130)
card = mat("box", "d29b62", 0, 0.65, 200)
label = mat("label", "ffb230")


def empty(parent=None):
    o = bpy.data.objects.new("assembly", None)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    return o


def finish(o, m, parent, bev=0, smooth=False):
    o.data.materials.append(m)
    o.parent = parent
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    if bev:
        b = o.modifiers.new("round", "BEVEL")
        b.width = bev
        b.segments = 4
        b.harden_normals = True
        w = o.modifiers.new("normals", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    return o


def box(loc, size, m, parent=None, r=0.03, angle=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler = angle
    return finish(o, m, parent, r)


def cyl(z, r, d, m, parent, b=0.015, x=0, y=0, rot=(0, 0, 0), n=112):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=n, radius=r, depth=d, location=(x, y, z), rotation=rot
    )
    return finish(bpy.context.object, m, parent, b, True)


def mesh(name, verts, faces, m, parent, bev=0, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    return finish(o, m, parent, bev, smooth)


def lathe(prof, m, parent):
    n = 144
    verts = [
        (r * sin(2 * pi * i / n), -r * cos(2 * pi * i / n), z) for z, r in prof for i in range(n)
    ]
    faces = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(len(prof) - 1)
        for i in range(n)
    ]
    return mesh("formed", verts, faces, m, parent, 0, True)


def wire(points, r, m, parent):
    cv = bpy.data.curves.new("line", "CURVE")
    cv.dimensions = "3D"
    cv.bevel_depth = r
    cv.bevel_resolution = 4
    cv.resolution_u = 4
    cv.use_fill_caps = True
    p = cv.splines.new("POLY")
    p.points.add(len(points) - 1)
    for e, t in zip(p.points, points):
        e.co = (*t, 1)
    o = bpy.data.objects.new("stroke", cv)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    o.data.materials.append(m)
    return o


fontfile = "/usr/share/fonts/truetype/artifacts/manrope/Manrope_700Bold.ttf"
font = (
    bpy.data.fonts.load(fontfile)
    if os.path.isfile(fontfile)
    else bpy.data.fonts.get("Bfont Regular")
)


def title(t, pos, size, m, parent, a=(pi / 2, 0, 0), spacing=1.14):
    cv = bpy.data.curves.new("label", "FONT")
    cv.body = t
    cv.align_x = "CENTER"
    cv.align_y = "CENTER"
    cv.size = size
    cv.font = font or cv.font
    cv.space_character = spacing
    cv.extrude = 0.0015
    cv.resolution_u = 8
    o = bpy.data.objects.new(t, cv)
    bpy.context.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = a
    o.parent = parent
    o.data.materials.append(m)
    return o


def flask():
    b = empty()
    cyl(-2.282, 0.946, 0.165, rubber, b, 0.07)
    lathe(
        [
            (-2.25, 0),
            (-2.25, 0.84),
            (-2.244, 0.90),
            (-2.222, 0.947),
            (-2.18, 0.98),
            (-2.12, 0.997),
            (-2.06, 1),
            (1.28, 1),
            (1.33, 0.998),
            (1.39, 0.985),
            (1.46, 0.95),
            (1.54, 0.885),
            (1.59, 0.837),
            (1.63, 0.823),
            (1.665, 0.82),
            (1.66, 0),
        ],
        blue,
        b,
    )
    cyl(1.70, 0.827, 0.14, steel, b, 0.02)
    cyl(1.8, 0.798, 0.1, ink, b)
    cyl(2.065, 0.865, 0.545, navy, b, 0.07)
    cyl(1.84, 0.875, 0.097, rubber, b, 0.02)
    cyl(2.34, 0.74, 0.02, rubber, b, 0.008)
    for i in range(84):
        u = 2 * pi * i / 84
        box(
            (0.86 * sin(u), -0.86 * cos(u), 2.095), (0.031, 0.035, 0.316), navy, b, 0.013, (0, 0, u)
        )
    # injection-moulded folding carry-loop
    h = empty(b)
    h.location.z = 2.06
    h.rotation_euler.x = rad(-20)
    path = [(-0.931, 0, -0.045), (-0.931, 0, 0.532)]
    for i in range(25):
        a = (1 - i / 24) * pi / 2
        path.append((-0.65 - 0.281 * sin(a), 0, 0.532 + 0.281 * cos(a)))
    for i in range(25):
        a = i / 24 * pi / 2
        path.append((0.65 + 0.281 * sin(a), 0, 0.532 + 0.281 * cos(a)))
    path.append((0.931, 0, -0.045))
    verts = []
    for i, (x, y, z) in enumerate(path):
        v = (Vector(path[min(len(path) - 1, i + 1)]) - Vector(path[max(0, i - 1)])).normalized()
        for w, d in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            verts.append((x + w * v.z * 0.063, d * 0.122, z - w * v.x * 0.063))
    mesh(
        "handle",
        verts,
        [
            (j * 4 + i, j * 4 + (i + 1) % 4, (j + 1) * 4 + (i + 1) % 4, (j + 1) * 4 + i)
            for j in range(len(path) - 1)
            for i in range(4)
        ],
        mango,
        h,
        0.025,
        True,
    )
    for s in [-1, 1]:
        cyl(2.064, 0.148, 0.135, mango, b, 0.022, s * 0.937, 0, (0, pi / 2, 0))
        cyl(2.064, 0.093, 0.017, steel, b, 0.007, s * 1.011, 0, (0, pi / 2, 0))
    for j in range(3):
        pts = []
        for i in range(41):
            x = -0.22 + 0.44 * i / 40
            pts.append(
                (sin(x) * 1.003, -cos(x) * 1.003, -1.37 + 0.079 * j + 0.034 * sin(2 * pi * i / 40))
            )
        wire(pts, 0.017, light, b)
    title(opt.tag, (0, -1.004, -1.575), 0.131, light, b)
    random.seed(52)
    for a, z, l, w in [
        (0.085, 0.21, 0.76, 0.023),
        (0.115, 0.125, 0.51, 0.008),
        (0.277, 0.327, 0.26, 0.009),
    ]:
        verts = []
        for i in range(36):
            p = i / 35 - 0.5
            t = a + l * p
            x = sin(t) * 1.002
            y = -cos(t) * 1.002
            zs = z + 0.46 * l * p + 0.024 * sin(p * 4) + 0.007 * random.uniform(-1, 1)
            wid = (1 - abs(p) * 1.96) * w * random.uniform(0.26, 1.24)
            verts.extend([(x, y, zs - wid), (x, y, zs + wid)])
        mesh(
            "scratch", verts, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(35)], alum, b
        )
    return b


def lamp(x, y, z, p, size, ylen, col=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=(x, y, z))
    o = bpy.context.object
    o.data.energy = p
    o.data.color = col
    o.data.shape = "RECTANGLE"
    o.data.size = size
    o.data.size_y = ylen
    o.rotation_euler = (Vector((0, 0, 0)) - o.location).to_track_quat("-Z", "Y").to_euler()


lamp(-4.3, -4.8, 5.6, 680, 3, 7, (1, 0.96, 0.89))
lamp(4, 1.75, 3.8, 880, 2.1, 6, (0.75, 0.88, 1))
lamp(-4, 2.8, 0.4, 520, 1.3, 5.2)
lamp(2, -5, 1.4, 116, 2, 5, (0.63, 0.79, 1))
lamp(0, 1.5, 7.6, 480, 4, 4)
bpy.ops.object.camera_add()
cam = bpy.context.object
sc.camera = cam
cam.data.type = "ORTHO"


def camera(z, scale, w, h, look=0.22):
    cam.location = (0, -16, z)
    cam.rotation_euler = (Vector((0, 0, look)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100


def sequence(root):
    sc.render.use_persistent_data = True
    sc.render.resolution_x = round(opt.size * sc.render.resolution_x / sc.render.resolution_y)
    sc.render.resolution_y = opt.size
    base = root.rotation_euler.z
    for i in range(opt.frames):
        u = i / max(opt.frames - 1, 1)
        root.rotation_euler.z = base + (
            rad(-33 + 66 * (u * u * (3 - 2 * u))) if opt.frames > 1 else 0
        )
        sc.render.filepath = str((opt.directory / ("%s_%04d.png" % (opt.prop, i))).resolve())
        bpy.ops.render.render(write_still=True)


if opt.prop == "flask":
    b = flask()
    camera(3.9, 5.92, 466, 940)
    b.rotation_euler.z = rad(-12)
    sequence(b)


def barcode(root, pos, w, h):
    rng = random.Random(12)
    x, y, z = pos
    i = 0
    while i < w - 0.026:
        d = min(w - i, rng.uniform(0.008, 0.04))
        box((x - w / 2 + i, y, z), (d, 0.006, h), ink, root, 0)
        i += d + rng.uniform(0.009, 0.032)


if opt.prop != "flask":

    def fresh():
        for o in list(sc.objects):
            if o.type not in ["LIGHT", "CAMERA"]:
                bpy.data.objects.remove(o, do_unlink=True)
        return empty()

    for op in [opt.prop]:
        p = fresh()
        if op == "carton" or op == "closed":
            w = 4.82
            d = 3.36
            h = 3.78
            for k in [-1, 1]:
                box((0, k * d / 2, 0), (w, 0.066, h), card, p, 0.013)
                box((k * w / 2, 0, 0), (0.066, d, h), card, p, 0.013)
                if op == "carton":
                    a = rad(56)
                    box(
                        (k * (w / 2 + 0.63 * sin(a)), 0, h / 2 + 0.63 * cos(a)),
                        (0.062, d, 1.26),
                        card,
                        p,
                        0.013,
                        (0, a * k, 0),
                    )
                    a = rad(85 if k < 0 else 32)
                    box(
                        (0, k * (d / 2 + 0.70 * sin(a)), h / 2 + 0.70 * cos(a)),
                        (w, 0.062, 1.40),
                        card,
                        p,
                        0.013,
                        (-a * k, 0, 0),
                    )
            box((0, 0, -h / 2), (w, d, 0.075), card, p)
            if op == "closed":
                box((0, 0, h / 2), (w, d, 0.074), card, p)
                box((0, 0, h / 2 + 0.04), (w + 0.02, 0.56, 0.018), mango, p)
                for k in [-1, 1]:
                    box((k * (w / 2 + 0.04), 0, h / 2 - 0.48), (0.022, 0.56, 1.0), mango, p)
            else:
                box((0, 0, 0.02), (w, 0.07, h), card, p, 0.01)
                for k in [-1, 1]:
                    box((k * 0.81, 0, 0.02), (0.065, d, h), card, p, 0.01)
                a = flask()
                a.parent = p
                a.scale = (0.727,) * 3
                a.location = (-1.59, -0.84, -0.04)
                for i, (x, y) in enumerate(
                    [(0, -0.84), (1.59, -0.84), (-1.59, 0.84), (0, 0.84), (1.59, 0.84)]
                ):
                    b = empty(p)
                    b.scale = (0.727,) * 3
                    b.location = (x, y, -0.04)
                    b.rotation_euler.z = rad([31, 18, 42, 27, 34][i])
                    for o in list(a.children):
                        copy = o.copy()
                        bpy.context.collection.objects.link(copy)
                        copy.parent = b
                        for c in list(o.children):
                            c2 = c.copy()
                            bpy.context.collection.objects.link(c2)
                            c2.parent = copy
            box((0.86, -d / 2 - 0.048, -0.55), (2.32, 0.028, 1.59), light, p, 0.011)
            title(opt.tag, (0.86, -d / 2 - 0.069, -0.186), 0.522, ink, p)
            barcode(p, (0.86, -d / 2 - 0.071, -0.86), 1.81, 0.564)
            for x in [-1.77, -1.23]:
                box((x, -d / 2 - 0.06, -0.73), (0.073, 0.021, 0.78), ink, p, 0)
                for k in [-1, 1]:
                    box(
                        (x + k * 0.095, -d / 2 - 0.06, -0.45),
                        (0.071, 0.021, 0.33),
                        ink,
                        p,
                        0,
                        (0, -k * pi / 4, 0),
                    )
            box((-1.5, -d / 2 - 0.06, -1.225), (1.09, 0.02, 0.08), ink, p, 0)
            p.rotation_euler.z = rad(-28)
            camera(10 if op == "closed" else 12, 9.3 if op == "carton" else 7.85, 970, 970, 0.21)
        if op == "file":
            box((0, 0.63, 0), (4, 0.16, 3.54), blue, p, 0.071)
            box((-1.11, 0.63, 1.87), (1.77, 0.16, 0.51), blue, p, 0.071)
            for i in range(7):
                box(
                    (0.06 * cos(i), 0.48 - 0.148 * i, 0.04 * sin(i) + 0.24),
                    (3.69, 0.13, 3.36),
                    light if i % 2 == 0 else rubber,
                    p,
                    0.036,
                    (0.035 * i, 0, 0),
                )
            box((0, -0.78, -0.22), (4.13, 0.19, 3.16), blue, p, 0.077, (0.28, 0, 0))
            box((-1.62, -1.22, 1.03), (0.42, 0.215, 0.73), mango, p, 0.087, (0.28, 0, 0))
            title(opt.tag, (-0.858, -0.681, -0.985), 0.495, light, p, (pi / 2 + 0.28, 0, 0))
            p.rotation_euler = (rad(5), rad(1), rad(-28))
            camera(6, 6.1, 830, 830, 0)
        if op == "lens":
            lathe(
                [(-0.18, 1.42), (-0.18, 1.65), (0.18, 1.65), (0.18, 1.42), (-0.18, 1.42)], navy, p
            )
            lathe([(-0.089, 1.64), (-0.089, 1.661), (0.095, 1.661), (0.095, 1.64)], steel, p)
            lathe(
                [(0.02, 1.391), (0.02, 1.43), (0.16, 1.43), (0.16, 1.391), (0.02, 1.391)], mango, p
            )
            for y, r, d, m in [
                (-1.84, 0.182, 0.55, steel),
                (-2.16, 0.27, 0.39, navy),
                (-3.23, 0.29, 2.1, blue),
                (-4.22, 0.303, 0.122, mango),
            ]:
                cyl(0, r, d, m, p, 0.044, 0, y, (pi / 2, 0, 0))
            p.rotation_euler = (rad(68), rad(-22), rad(6))
            p.location = (-0.61, 0, 1.08)
            camera(4, 6.42, 850, 850, 0)
        if op == "stamp":
            box((0, 0, -0.99), (3.62, 2.32, 0.31), navy, p, 0.12)
            box((0, 0, -1.16), (3.3, 2, 0.19), mango, p, 0.062)
            box((0, 0, -0.72), (3.54, 2.26, 0.42), blue, p, 0.152)
            lathe(
                [
                    (-0.51, 1.1),
                    (-0.42, 1.06),
                    (-0.26, 0.71),
                    (-0.21, 0.55),
                    (-0.20, 0.31),
                    (0.28, 0.29),
                    (0.34, 0.34),
                    (0.57, 0.72),
                    (0.68, 0.82),
                    (0.85, 0.89),
                    (1.06, 0.87),
                    (1.26, 0.72),
                    (1.35, 0.49),
                    (1.37, 0),
                ],
                mango,
                p,
            )
            cyl(-0.08, 0.361, 0.22, steel, p, 0.04)
            title(opt.tag, (0, -1.139, -0.702), 0.275, light, p)
            p.rotation_euler = (rad(-6), rad(-13), rad(-24))
            camera(6, 5.16, 760, 760, -0.03)
        if op == "key":
            box((0, 0, -0.23), (2.52, 1.16, 2.45), mango, p, 0.26)
            loop = [
                (1 * cos(pi * i / 48) * 0.82, 0, 0.89 + 0.82 * sin(pi * i / 48)) for i in range(49)
            ]
            wire(loop, 0.205, steel, p)
            for k in [-1, 1]:
                wire([(0.82 * k, 0, 0.73), (0.82 * k, 0, 0.9)], 0.204, steel, p)
            cyl(-0.064, 0.273, 0.099, ink, p, 0.02, 0, -0.56, (pi / 2, 0, 0))
            box((0, -0.58, -0.38), (0.255, 0.055, 0.59), ink, p)
            p.rotation_euler = (rad(6), rad(10), rad(-29))
            camera(4, 4.35, 740, 740, 0.2)
        sequence(p)
