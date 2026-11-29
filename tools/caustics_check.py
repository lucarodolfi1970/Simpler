"""(1.79.3) The light of glass and metal followed from the sun (glasscaustics.py + refcaustics.py), on small scenes made
here. Each case failed once on Luca's kitchen (archinteriors48_7, 27-28/11):
- TABLE: the light a vase throws on a table must not show on the seat of a chair under the table (the images are
  projected along an axis: a layer of depths that held both surfaces lit both);
- WINDOW: a caster behind a pane made see-through with Alpha gets the sun, also after the pane's material has been
  wrapped by the reflected caustics (it was taken for a wall: no caustics at all behind the window);
- ROW: a glass in the shadow of another glass is not lit a second time as if the first were not there.
- KEEP: the light made at each quality (view, final render, Express) is kept: going back to it without changes to the
  scene (the view after a final render, a second final render, the camera moved) takes it again, no rays traced; a
  glass moved traces again, and so does any change of the scene for the final render and Express, also one the key
  does not see (a shape changed near the glass); a final render traced 32 s of rays every time before;
- SERVER: which commands count as a change of the scene (all that change the picture or the project, opening, a new
  scene) and which do not (moving the view, the settings of the view);
- EXPRESS: the final render «Express» traces the light of the glasses with fewer rays than the final render (more
  than the view), as its own quality (not the final render's light);
- PROGRESS: the busy screen of the final render says «Caustiche del vetro» while that light is made (it said nothing).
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


def case_shade():
    """(1.79.3, Luca's video of 29/11: the light of the red bottle, which stands still, goes off in one frame) What stands
    between the light and a glass decides if the glass has light at all: it must be among the pieces the rays see
    whatever the budget of triangles - in Luca's kitchen 154 pieces were left out (heavier or farther than others
    that do not matter), a bottle in the shade threw its light as if it were in the sun, and when a vase moved the
    list of the pieces changed and the light went off."""
    import bmesh as _bm
    sc, sun, white = new_scene(sun_tilt=35.0)
    vessel("Vase", (0, 0, 0.125), mat("glass", (0.9, 0.1, 0.1), glass=True))
    open_air = rays_of()
    # something near that shades nothing (it uses the budget up) ...
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=0.1, location=(0.5, -0.6, 0.1))
    bpy.context.object.name = "Near"
    bpy.context.object.data.materials.append(white)
    # ... and a wall of many faces 3 m away towards the sun, wide and tall enough to shade the whole vase
    to_sun = (sun.matrix_world.to_quaternion() @ Vector((0.0, 0.0, 1.0))).normalized()
    me = bpy.data.meshes.new("Wall")
    g = _bm.new()
    _bm.ops.create_grid(g, x_segments=30, y_segments=30, size=1.5)
    g.to_mesh(me); g.free()
    wall = bpy.data.objects.new("Wall", me)
    sc.collection.objects.link(wall)
    wall.location = Vector((0, 0, 0.125)) + to_sun * 3.0
    wall.rotation_mode = "QUATERNION"
    wall.rotation_quaternion = to_sun.to_track_quat("Z", "Y")
    me.materials.append(white)
    bpy.context.view_layer.update()
    orig = rc._blockers_box
    seen = {}

    def tight(lo, hi, max_tris=4_000_000, skip=(), **kw):
        vase_tris = len(bpy.data.objects["Vase"].data.polygons) * 2
        near_tris = len(bpy.data.objects["Near"].data.polygons) * 2
        r = orig(lo, hi, vase_tris + near_tris + 200, skip, **kw)       # (room for the vase, the floor, the sphere: not the wall)
        seen["owners"] = [o.name for o in r[1]]
        return r
    rc._blockers_box = tight
    try:
        shaded = rays_of()
    finally:
        rc._blockers_box = orig
    if open_air <= 0:
        bad.append("shade: no rays from the vase in the open")
    if "Wall" not in seen.get("owners", []):
        bad.append(f"shade: the wall between the sun and the glass is not among the pieces the rays see ({seen.get('owners')})")
    if shaded > 0.05 * max(1, open_air):
        bad.append(f"shade: a glass in the shade of a wall throws its light as in the sun ({shaded} rays, {open_air} in the open)")
    return open_air, shaded, seen.get("owners")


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

def case_keep():
    sc, sun, white = new_scene(sun_tilt=35.0)
    v = vessel("Vase", (0, 0, 0.125), mat("glass", (0.2, 0.9, 0.3), glass=True))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.location = (1.5, -1.5, 1.0)
    sc.camera = cam
    traced = []
    orig = gc.trace

    def counting(*a, **k):
        traced.append(a[2] if len(a) > 2 else k.get("final", False))
        return orig(*a, **k)
    gc.trace = counting
    log = []
    try:
        def ens(q, what):
            n = len(traced)
            bpy.context.view_layer.update()
            render.STATE.epoch = object()
            rc.ensure(final=q)
            log.append((what, len(traced) - n))
            return len(traced) - n
        if ens(False, "view") != 1:
            bad.append("keep: the view did not trace its light")
        if ens(True, "final") != 1:
            bad.append("keep: the final render did not trace its light")
        if ens(False, "view after the final render") != 0:
            bad.append("keep: after the final render the view traced its light again (scene unchanged)")
        else:
            g = rc._group()
            used = [g.nodes[f"img{k}"].image for k in range(rc.SLOTS) if g.nodes[f"img{k}"].image is not None]
            if not used:
                bad.append("keep: the view's light taken again has no images")
            elif any(not os.path.isfile(bpy.path.abspath(im.filepath)) for im in used):
                bad.append("keep: an image of the light taken again has no file")
        cam.location = (-2.0, -1.0, 1.4)
        cam.rotation_euler = (1.1, 0, -0.8)
        if ens(True, "final after the camera moved") != 0:
            bad.append("keep: with only the camera moved the final render traced its light again")
        # a change the key does not see (the shape of something near the glass, same faces): counted by the server
        floor = bpy.data.objects["Floor"]
        floor.data.vertices[0].co.z += 0.05
        floor.data.update()
        getattr(rc, "scene_changed", lambda: None)()
        if ens(True, "final after a change of shape near the glass") != 1:
            bad.append("keep: after a change of the scene the final render took its old light again")
        if ens("express", "express after it") != 1:
            bad.append("keep: after a change of the scene Express took its old light again")
        if ens(True, "final again, nothing changed") != 0:
            bad.append("keep: a second final render with nothing changed traced its light again")
        v.location.x += 0.1
        getattr(rc, "scene_changed", lambda: None)()
        if ens(True, "final after the vase moved") != 1:
            bad.append("keep: with the vase moved the final render did not trace its light again")
        if ens(False, "view after the vase moved") != 1:
            bad.append("keep: with the vase moved the view took its old light again")
    finally:
        gc.trace = orig
    return log


def case_server_rule():
    """Which commands count as a change of the scene for the light kept (server._caustics_scene)."""
    from simpler import server

    class J:
        def __init__(self, key, data):
            self.key, self.data = key, data
    out = {}
    for key, data, img, want in (("POST /api/camera", {"action": "orbit"}, True, False),
                                 ("POST /api/camera", {"action": "set"}, True, False),
                                 ("POST /api/camera", {}, True, False),
                                 ("POST /api/settings", {"live": True}, True, False),
                                 ("POST /api/camera", {"action": "lens", "lens": 35}, True, True),
                                 ("POST /api/material/edit", {"id": "x", "params": {"ior": 1.4}}, True, True),
                                 ("POST /api/translate", {"id": "x"}, False, True),
                                 ("POST /api/light", {"id": "x"}, False, True),
                                 ("POST /api/undo", {}, True, True),
                                 ("POST /api/open", {"path": "x"}, True, True),
                                 ("POST /api/new", {}, True, True),
                                 ("POST /api/settings", {"caustics": True}, True, True)):
        n = rc.SCENE["n"]
        server._caustics_scene(J(key, data), img)
        got = rc.SCENE["n"] != n
        out[f"{key[10:]} {sorted(data)}"] = got
        if got != want:
            bad.append(f"server: {key} {data} {'counts' if got else 'does not count'} as a change of the scene")
    src = open(server.__file__, encoding="utf-8").read()
    if "_caustics_scene(job, changes_image)" not in src:
        bad.append("server: the commands do not tell the light kept that the scene changed")
    return out


def case_express():
    sc, sun, white = new_scene(sun_tilt=35.0)
    for i in range(3):
        vessel(f"Vase {i}", (0.3 * i, 0, 0.125), mat(f"glass {i}", (0.9, 0.6, 0.2), glass=True))
    bpy.context.view_layer.update()
    g = list(gc.casters()); s = list(rc._suns())
    rays = {}
    for q, name in ((False, "view"), ("express", "express"), (True, "final")):
        r = gc.trace(g, s, q)
        rays[name] = 0 if r is None else int(r[1])
    if not (rays["view"] < rays["express"] < rays["final"]):
        bad.append(f"express: its rays are not between the view's and the final render's ({rays})")
    # its own quality: after the final render's light, Express traces its own
    traced = []
    orig = gc.trace
    gc.trace = lambda *a, **k: (traced.append(a[2] if len(a) > 2 else k.get("final")), orig(*a, **k))[1]
    try:
        render.STATE.epoch = object(); rc.ensure(final=True)
        n = len(traced)
        render.STATE.epoch = object(); rc.ensure(final="express")
        if len(traced) == n:
            bad.append("express: it took the final render's light instead of its own")
    finally:
        gc.trace = orig
    src = open(render.__file__, encoding="utf-8").read()
    if 'safe_ensure("express" if data.get("quality") == "express" else True)' not in src:
        bad.append("express: the final render «Express» does not ask for the Express light")
    return rays


def case_progress():
    from simpler import progress
    sc, sun, white = new_scene(sun_tilt=35.0)
    vessel("Vase", (0, 0, 0.125), mat("glass", (0.9, 0.9, 0.9), glass=True))
    bpy.context.view_layer.update()
    seen = []
    orig = getattr(progress, "render_phase", None)
    if orig is None:
        bad.append("progress: the final render has no phase of its own for the light of the glasses")
        return seen

    def rec(*a, **k):
        orig(*a, **k)
        sn = progress.snapshot()
        seen.append((sn.get("phase"), sn.get("fraction")))
    progress.render_phase = rec
    progress.begin("render", "start")
    try:
        render.STATE.epoch = object()
        rc.ensure(final=True)
    finally:
        progress.render_phase = orig
        progress.end()
    names = {p for p, _f in seen}
    if not any(p and p.startswith(("Caustiche del vetro", "Glass caustics")) for p in names):
        bad.append(f"progress: the busy screen of the final render did not say «Caustiche del vetro» ({sorted(map(str, names))[:4]})")
    if not any(f is not None and 0 < f < 1 for _p, f in seen):
        bad.append("progress: no progress of the rays shown")
    # outside a final render nothing (the view has its own)
    progress.render_phase("x")
    if progress.snapshot().get("active"):
        bad.append("progress: a phase turned the busy screen on outside a final render")
    src = open(render.__file__, encoding="utf-8").read()
    fr = src[src.index("def final_render("):src.index("def final_texture_px(")]
    if fr.find('begin("render"') < 0 or fr.find('begin("render"') > fr.find("_final_render(path"):
        bad.append("progress: the busy screen of the final render starts after the light of the glasses")
    return sorted(map(str, names))


try:
    print("CAUSTICS keep", case_keep(), flush=True)
    print("CAUSTICS server", case_server_rule(), flush=True)
    print("CAUSTICS express", case_express(), flush=True)
    print("CAUSTICS progress", case_progress(), flush=True)
    print("CAUSTICS table", case_table(), flush=True)
    print("CAUSTICS window", case_window(), flush=True)
    print("CAUSTICS row", case_row(), flush=True)
    print("CAUSTICS shade", case_shade(), flush=True)
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(f"error: {exc}")
print("CAUSTICS_FAIL " + "; ".join(bad) if bad else "CAUSTICS_OK", flush=True)
