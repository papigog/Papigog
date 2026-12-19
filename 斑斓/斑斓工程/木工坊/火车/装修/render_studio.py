# -*- coding: utf-8 -*-
"""
Temporary Cycles studio for 桌子.blend (table2 + stool2).

The studio (floor, cove, camera, lights) is created in memory only.
The project .blend is opened read-only and never saved by this script.

Usage (from the project folder, where this file and 桌子.blend live):
    blender -b --python render_studio.py -- --shot scene
    blender -b --python render_studio.py -- --shot table --samples 64
    blender -b --python render_studio.py -- --shot stool --res 1600 1200
    blender -b --python render_studio.py -- --shot scene --dry-run

Options:
    --shot scene|table|stool   which shot (default scene = table + stool)
    --res W H                  resolution (default 1600 1200)
    --samples N                max adaptive Cycles samples (default 32)
    --device CPU|GPU           Cycles device (default CPU)
    --materials node|pbr       render with node pine (default) or texture pine
    --out PATH                 output PNG (default 渲染输出/<shot>_cycles.png)
                               (with --materials pbr: <shot>_pbr_cycles.png)
    --exposure VALUE           film exposure (default -0.95)
    --blend PATH               alternate .blend (default 桌子.blend beside this script)
    --dry-run                  build studio + print camera bounds, do not render

IMPORTANT: use Cycles.  Do not switch the engine to EEVEE.
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))

# shot -> camera location, look-at target, lens (mm), visible collections
SHOTS = {
    "scene": ((1.60, -2.90, 1.65), (0.00, -0.18, 0.42), 58.0, ("table2", "stool2")),
    "table": ((1.55, -2.28, 1.72), (0.00, 0.00, 0.44), 55.0, ("table2",)),
    "stool": ((0.85, -1.65, 0.82), (0.00, -0.60, 0.21), 60.0, ("stool2",)),
}

COVE_COLOR = (0.092, 0.090, 0.086, 1.0)
WORLD_COLOR = (0.035, 0.036, 0.038, 1.0)

# area lights: name, location, target, energy (W), size (m), colour
LIGHTS = [
    ("Key_Softbox", (-2.0, -2.2, 1.85), (0.0, 0.0, 0.50), 540.0, 1.9, (1.0, 0.975, 0.94)),
    ("Fill_Cool", (2.2, -1.4, 1.25), (0.0, 0.0, 0.42), 110.0, 2.8, (0.88, 0.93, 1.0)),
    ("Rim_Warm", (1.0, 2.0, 2.0), (0.0, 0.0, 0.55), 380.0, 1.7, (1.0, 0.94, 0.86)),
]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Temporary Cycles studio for 桌子.blend")
    p.add_argument("--shot", choices=sorted(SHOTS), default="scene")
    p.add_argument("--res", nargs=2, type=int, default=[1600, 1200], metavar=("W", "H"))
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--device", choices=("CPU", "GPU"), default="CPU")
    p.add_argument("--materials", choices=("node", "pbr"), default="node")
    p.add_argument("--out", default=None)
    p.add_argument("--exposure", type=float, default=-0.95)
    p.add_argument("--blend", default=os.path.join(HERE, "桌子.blend"))
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def make_light(collection, name, loc, target, energy, size, color):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.shape = 'DISK'
    ld.size = size
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def build_studio(scene):
    studio = bpy.data.collections.new("临时影棚_Studio")
    scene.collection.children.link(studio)

    # seamless floor + curved back wall (cove)
    profile = [(-9.0, 0.0), (-4.0, 0.0), (0.0, 0.0), (1.45, 0.0)]
    radius = 1.35
    for i in range(1, 25):
        a = (math.pi / 2) * i / 24.0
        profile.append((1.45 + radius * math.sin(a), radius - radius * math.cos(a)))
    profile.append((1.45 + radius, 8.0))
    n = len(profile)
    verts = []
    for x in (-14.0, 14.0):
        for y, z in profile:
            verts.append((x, y, z))
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    me = bpy.data.meshes.new("StudioCove_mesh")
    me.from_pydata(verts, [], faces)
    me.update()
    me.use_auto_smooth = True
    me.auto_smooth_angle = math.radians(35)
    for poly in me.polygons:
        poly.use_smooth = True
    cove = bpy.data.objects.new("StudioCove", me)
    studio.objects.link(cove)

    mat = bpy.data.materials.new("临时影棚_背景")
    mat.use_nodes = True
    bs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs["Base Color"].default_value = COVE_COLOR
    bs.inputs["Roughness"].default_value = 0.72
    bs.inputs["Specular"].default_value = 0.25
    cove.data.materials.append(mat)

    for name, loc, target, energy, size, color in LIGHTS:
        make_light(studio, name, loc, target, energy, size, color)

    world = bpy.data.worlds.new("临时影棚_World")
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = WORLD_COLOR
    bg.inputs["Strength"].default_value = 1.0
    scene.world = world

    cam_data = bpy.data.cameras.new("临时影棚_Camera")
    cam_data.sensor_width = 36.0
    cam = bpy.data.objects.new("临时影棚_Camera", cam_data)
    studio.objects.link(cam)
    scene.camera = cam
    return studio, cam


def set_camera(scene, cam, loc, target, lens):
    cam.data.lens = lens
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()


def camera_bounds(scene, cam, objects):
    xs, ys = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objects:
        eo = ob.evaluated_get(dg)
        me = eo.to_mesh()
        for v in me.vertices:
            p = world_to_camera_view(scene, cam, eo.matrix_world @ v.co)
            xs.append(p.x)
            ys.append(p.y)
        eo.to_mesh_clear()
    return min(xs), max(xs), min(ys), max(ys)


def configure_cycles(scene, args):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = args.device
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.adaptive_min_samples = 8
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2

    scene.render.resolution_x, scene.render.resolution_y = args.res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 15
    scene.render.film_transparent = False

    # Cycles + Filmic, as used for the approved preview render
    try:
        scene.view_settings.view_transform = 'Filmic'
    except Exception:
        pass
    try:
        scene.view_settings.look = 'Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = args.exposure
    scene.view_settings.gamma = 1.0


def main():
    args = parse_args()
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    scene = bpy.context.scene

    # sanity: required collections and materials
    for name in ("Table", "Stool", "table2", "stool2"):
        if name not in bpy.data.collections:
            raise RuntimeError("missing collection: " + name)
    for name in ("table2", "stool2"):
        if len(bpy.data.collections[name].objects) == 0:
            raise RuntimeError("collection is empty: " + name)
        bpy.data.collections[name].hide_viewport = False
        bpy.data.collections[name].hide_render = False
    # originals must stay hidden for every shot
    for name in ("Table", "Stool"):
        bpy.data.collections[name].hide_viewport = True
        bpy.data.collections[name].hide_render = True

    # optional: switch the whole new set to the packed-texture pine in memory
    if args.materials == "pbr":
        for cname in ("table2", "stool2"):
            for ob in bpy.data.collections[cname].objects:
                if ob.type != 'MESH':
                    continue
                axis = ob.get("木纹方向", "X")
                mat = bpy.data.materials.get("PineWood_%s_Grain" % axis)
                if mat is None:
                    raise RuntimeError("missing PBR material for axis " + str(axis))
                ob.data.materials.clear()
                ob.data.materials.append(mat)
                for poly in ob.data.polygons:
                    poly.material_index = 0

    loc, target, lens, visible = SHOTS[args.shot]
    for name in ("table2", "stool2"):
        for ob in bpy.data.collections[name].objects:
            ob.hide_render = name not in visible

    studio, cam = build_studio(scene)
    set_camera(scene, cam, loc, target, lens)
    configure_cycles(scene, args)

    out = args.out
    if out is None:
        suffix = "_cycles.png" if args.materials == "node" else "_pbr_cycles.png"
        out = os.path.join(HERE, "渲染输出", args.shot + suffix)
    elif not os.path.isabs(out):
        out = os.path.join(HERE, out)
    scene.render.filepath = out

    objects = [ob for n in visible for ob in bpy.data.collections[n].objects if ob.type == 'MESH']
    bounds = camera_bounds(scene, cam, objects)
    print("SHOT", args.shot, "engine", scene.render.engine, "device", scene.cycles.device,
          "materials", args.materials, "resolution", args.res, "max_samples", args.samples)
    print("CAMERA loc=%s target=%s lens=%.1fmm" % (loc, target, lens))
    print("FRAME_BOUNDS x=%.3f..%.3f y=%.3f..%.3f (0..1, should stay inside)" % bounds)
    print("OUT", out)

    if args.dry_run:
        print("DRY_RUN_DONE (nothing rendered, blend not saved)")
        return

    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print("RENDER_DONE", out)


if __name__ == "__main__":
    main()
