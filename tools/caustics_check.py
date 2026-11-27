"""(1.79.3) The light of glass and metal followed from the sun (glasscaustics.py + refcaustics.py), on small scenes made
here. Each case failed once on Luca's kitchen (archinteriors48_7, 27-28/11):
- TABLE: the light a vase throws on a table must not show on the seat of a chair under the table (the images are
  projected along an axis: a layer of depths that held both surfaces lit both);
- WINDOW: a caster behind a pane made see-through with Alpha gets the sun, also after the pane's material has been
  wrapped by the reflected caustics (it was taken for a wall: no caustics at all behind the window);
- ROW: a glass in the shadow of another glass is not lit a second time as if the first were not there.
Run inside Blender: blender -b --factory-startup --python tools/caustics_check.py   Prints CAUSTICS_OK or
CAUSTICS_FAIL <why>."""
import math
import os
import sys
import tempfile

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import render, refcaustics as rc, glasscaustics as gc          # noqa: E402

bad = []


def mat(name, col, glass=False, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    if glass:
        b.inputs["Transmission Weight"].default_value = 1.0
        b.inputs["Roughness"].default_value = 0.0
        b.inputs["IOR"].default_value = 1.5
    b.inputs["Alpha"].default_value = alpha
    return m


def vessel(name, loc, m, r=0.05, h=0.25):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=48, location=loc)
    o = bpy.context.object
    o.name = name
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context="FACES")
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.003)
    bm.to_mesh(o.data)
    bm.free()
    o.data.materials.append(m)
    return o


def box(name, loc, size, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    o.data.materials.append(m)
    return o


def new_scene(sun_tilt=35.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    render.STATE.caustics = True
    render.STATE.epoch = object()
    gc.STATE.update(epoch=None, failed=False)
    sc = bpy.context.scene
    sd = bpy.data.lights.new("sun", "SUN")
    sd.energy = 3
    sd.angle = math.radians(0.53)
    sun = bpy.data.objects.new("sun", sd)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(sun_tilt), 0, math.radians(180))     # (light going -y and down)
    white = mat("white", (0.8, 0.8, 0.8))
    bpy.ops.mesh.primitive_plane_add(size=6)
    bpy.context.object.name = "Floor"
    bpy.context.object.data.materials.append(white)
    return sc, sun, white


def rays_of(names=None):
    """How many rays of light the casters (all, or the named ones) send on."""
    bpy.context.view_layer.update()
    render.STATE.epoch = object()
    g = [o for o in gc.casters() if names is None or o.name in names]
    r = gc.trace(g, list(rc._suns()), False)
    return 0 if r is None else int(r[1])


def caustics_only():
    """The caustics made, then the sun and the sky off: what a render shows is their light alone."""
    sc = bpy.context.scene
    render.refresh_caustics(force=True)
    rc.ensure(final=False)
    if os.environ.get("CAUSTICS_DEBUG"):
        g = rc._group()
        print("LAYERS +Z", [(round(g.nodes[f"lo{k}"].inputs[1].default_value, 3), round(g.nodes[f"hi{k}"].inputs[1].default_value, 3),
                             g.nodes[f"tol{k}"].inputs[1].default_value) for k in range(16, 20) if g.nodes[f"on{k}"].inputs[1].default_value > 0], flush=True)
    for o in sc.objects:
        if o.type == "LIGHT":
            o.data.energy = 0.0
    w = bpy.data.worlds.new("black")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    sc.world = w
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 8
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 64
    sc.render.image_settings.file_format = "OPEN_EXR"


def shot(cam_loc, look_at, ortho):
    """Mean of the picture of an orthographic camera (after caustics_only)."""
    sc = bpy.context.scene
    cam = bpy.data.objects.new("check cam", bpy.data.cameras.new("check cam"))
    sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho
    cam.data.clip_start = 0.001
    cam.location = cam_loc
    cam.rotation_euler = (Vector(look_at) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    path = os.path.join(tempfile.gettempdir(), "simpler_caustics_check.exr")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = list(im.pixels)
    bpy.data.images.remove(im)
    n = len(px) // 4
    return sum(px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2] for i in range(n)) / (3.0 * n)


def case_table():
    sc, sun, white = new_scene(sun_tilt=25.0)
    green = mat("green", (0.1, 0.9, 0.2), glass=True)
    # a table top (4 cm thick, top at 0.75), a seat right under it (top at 0.55) and vases on three levels so that the
    # light lands at many heights close to each other: one layer of depths holds them all
    box("Table", (0, 0, 0.73), (1.2, 1.2, 0.04), white)
    box("Seat", (0, 0, 0.54), (0.4, 0.4, 0.02), white)
    box("Stool A", (1.0, -0.3, 0.30), (0.3, 1.0, 0.60), white)
    box("Stool B", (1.5, -0.3, 0.24), (0.3, 1.0, 0.48), white)
    vessel("Vase", (0, 0, 0.75 + 0.125), green)
    vessel("Vase A", (1.0, 0, 0.60 + 0.125), green)
    vessel("Vase B", (1.5, 0, 0.48 + 0.125), green)
    caustics_only()
    lit = shot((0, 0, 1.6), (0, 0, 0.75), 1.0)
    # from between the table and the seat, looking down at the seat (the table top is behind the camera)
    under = shot((0, 0, 0.66), (0, 0, 0.55), 0.38)
    if lit <= 1e-4:
        bad.append(f"table: no caustic light on the table top at all ({lit:.5f})")
    if under > 0.02 * max(lit, 1e-6) and under > 1e-4:
        bad.append(f"table: the light of the vase shows on the seat under the table ({under:.5f}, on the table {lit:.5f})")
    return lit, under


def case_window():
    sc, sun, white = new_scene(sun_tilt=45.0)
    vessel("Vase", (0, 0, 0.125), mat("glass", (1, 1, 1), glass=True))
    free = rays_of()
    # a pane across the sun, see-through with Alpha only (no transmission), as the windows of many models
    pane_m = mat("pane", (0.9, 0.9, 0.9), alpha=0.4)
    pane = box("Pane", (0, 0.6, 1.0), (3.0, 0.01, 3.0), pane_m)
    behind = rays_of()
    rc._wrap(pane_m)                      # (as after a pass in which the pane received some reflected light)
    wrapped = rays_of()
    wall_m = mat("wall", (0.9, 0.9, 0.9))
    pane.data.materials.clear()
    pane.data.materials.append(wall_m)
    wall = rays_of()
    if free <= 0:
        bad.append("window: no rays from a vase in the open")
    if behind < 0.8 * free:
        bad.append(f"window: behind an Alpha pane the vase sends {behind} rays, {free} in the open")
    if wrapped < 0.8 * free:
        bad.append(f"window: with the pane's material wrapped, {wrapped} rays ({free} in the open)")
    if wall != 0:
        bad.append(f"window: behind an opaque wall the vase still sends {wall} rays")
    return free, behind, wrapped, wall


def case_row():
    sc, sun, white = new_scene(sun_tilt=72.0)                  # (a low sun: the second vase in the shadow of the first)
    vessel("Back", (0, 0, 0.125), mat("yellow", (1.0, 0.75, 0.05), glass=True))
    alone = rays_of()
    vessel("Front", (0, 0.13, 0.125), mat("blue", (0.05, 0.2, 1.0), glass=True))
    both = rays_of()
    if alone <= 0:
        bad.append("row: no rays from a vase alone")
    # (the rays are shared between the pieces: two vases in the open send about as many as one alone; with the one
    # behind in the shadow of the other, its share is mostly not sent - it was, as if the first were not there)
    if both > 0.8 * alone:
        bad.append(f"row: a vase in the shadow of another one is lit again by the sun ({both} rays for the two, {alone} for one)")
    return alone, both

try:
    print("CAUSTICS table", case_table(), flush=True)
    print("CAUSTICS window", case_window(), flush=True)
    print("CAUSTICS row", case_row(), flush=True)
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {exc}")
print("CAUSTICS_FAIL " + "; ".join(bad) if bad else "CAUSTICS_OK", flush=True)
