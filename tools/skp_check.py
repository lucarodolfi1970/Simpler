"""A SketchUp file (.skp) imported into the scene (skp.py, read with OpenSKP). The file is written here by the same
library: a block with a texture, a component placed three times, a pane of glass, a face painted red in front and blue
behind, a face painted only behind, a group on a tag switched off.
What must hold: the right size in metres with Z up; the three placements share one mesh; the texture travels inside the
scene; one surface per face (never two lying on each other: in the path tracing they fight, black and white triangles);
the face painted only behind takes that paint; what SketchUp hides stays out.
Run inside Blender: blender -b --factory-startup --python tools/skp_check.py
Prints SKP_OK or SKP_FAIL <why>."""
import os
import shutil
import struct
import sys
import tempfile
import zlib

import bpy
import numpy as np

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core, history, importer  # noqa: E402

bad = []
work = tempfile.mkdtemp(prefix="simpler_skp_check_")


def png(path, w=64, h=64):
    raw = b"".join(b"\x00" + b"".join((b"\xc8\x50\x30" if ((x // 8 + y // 8) & 1) else b"\xf0\xe0\xc0") for x in range(w)) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def box(target, sx, sy, sz, mat):
    P = [(0, 0, 0), (sx, 0, 0), (sx, sy, 0), (0, sy, 0), (0, 0, sz), (sx, 0, sz), (sx, sy, sz), (0, sy, sz)]
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        target.add_face([P[i] for i in f], material=mat)


try:
    if ".skp" not in importer.IMPORTERS:
        raise RuntimeError("the importer does not know .skp")
    from simpler import skp
    openskp = skp._library()
    png(os.path.join(work, "brick.png"))
    b = openskp.SkpBuilder()
    red = b.add_material("Rosso", (200, 40, 30, 255))
    blue = b.add_material("Blu", (30, 60, 200, 255))
    glass = b.add_material("Vetro", (120, 180, 220, 255), opacity=0.4)
    brick = b.add_texture_material("Mattoni", os.path.join(work, "brick.png"), applied_width=40.0, applied_height=40.0)
    off = b.add_layer("Spento", hidden=True)
    with b.add_component_definition("Sedia") as d:
        box(d, 20.0, 20.0, 20.0, red)
    with b.add_group("Finestra", translation=(0.0, 400.0, 0.0)) as g:
        g.add_face([(0, 0, 0), (100, 0, 0), (100, 0, 80), (0, 0, 80)], material=glass)
    with b.add_group("Due colori", translation=(0.0, 600.0, 0.0)) as g:
        g.add_face([(0, 0, 0), (100, 0, 0), (100, 0, 80), (0, 0, 80)], material=red, back_material=blue)
    with b.add_group("Rovescia", translation=(0.0, 800.0, 0.0)) as g:
        g.add_face([(0, 0, 0), (100, 0, 0), (100, 0, 80), (0, 0, 80)], back_material=blue)
    with b.add_group("Nascosto", translation=(0.0, 1000.0, 0.0), layer=off) as g:
        box(g, 30.0, 30.0, 30.0, red)
    box(b, 200.0, 100.0, 50.0, brick)                     # (inches: 5.08 x 2.54 x 1.27 m)
    for i in range(3):
        b.add_instance(d, name="Sedia %d" % (i + 1), translation=(300.0 + i * 40.0, 0.0, 0.0))
    path = os.path.join(work, "prova.skp")
    b.save(path)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    importer.import_model(path)
    bpy.context.view_layer.update()
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    by = {}
    for o in obs:
        by.setdefault(o.name.split(".")[0], []).append(o)

    def tris(o):
        return sum(len(p.vertices) - 2 for p in o.data.polygons)

    def paint(o):
        return [m.name.split(".")[0] if m else None for m in o.data.materials]

    def size(o):
        pts = np.array([o.matrix_world @ v.co for v in o.data.vertices])
        return (pts.max(axis=0) - pts.min(axis=0)).round(3).tolist()

    # the block: the only mesh with 12 triangles and the brick
    blocks = [o for o in obs if "Mattoni" in paint(o)]
    if len(blocks) != 1:
        bad.append("the block with the texture: %d objects" % len(blocks))
    else:
        s = size(blocks[0])
        if max(abs(s[0] - 5.08), abs(s[1] - 2.54), abs(s[2] - 1.27)) > 0.002:
            bad.append("the block is %s m, not 5.08 x 2.54 x 1.27 (metres, Z up)" % s)
        mat = [m for m in blocks[0].data.materials if m][0]
        imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
        if not imgs:
            bad.append("the material of the block has no picture")
        elif not imgs[0].packed_file and not os.path.isfile(bpy.path.abspath(imgs[0].filepath)):
            bad.append("the picture of the block is neither in the scene nor on the disk")
        uv = blocks[0].data.uv_layers.active
        co = np.array([d.uv[:] for d in uv.data]) if uv else np.zeros((1, 2))
        if np.ptp(co[:, 0]) < 1.0 or np.ptp(co[:, 1]) < 1.0:
            bad.append("the block has no UV for its texture")
    chairs = [o for o in obs if o.name.startswith("Sedia")]
    if len(chairs) != 3:
        bad.append("placements of the component: %d, not 3 (%s)" % (len(chairs), sorted(o.name for o in obs)))
    elif len({o.data.name for o in chairs}) != 1:
        bad.append("the three placements do not share one mesh")
    elif max(abs(v - 0.508) for v in size(chairs[0])) > 0.002:
        bad.append("a placement is %s m, not 0.508" % size(chairs[0]))
    elif abs((chairs[1].matrix_world.translation - chairs[0].matrix_world.translation).length - 1.016) > 0.002 or \
            abs(chairs[0].matrix_world.translation.z - chairs[1].matrix_world.translation.z) > 1e-4:
        bad.append("the placements are not 1.016 m apart on the ground")
    for name, want in (("Due colori", "Rosso"), ("Rovescia", "Blu")):
        o = (by.get(name) or [None])[0]
        if o is None or o.data is None:
            bad.append("«%s» is missing" % name)
        elif tris(o) != 2:
            bad.append("«%s»: %d triangles for one face, not 2 (two surfaces on each other)" % (name, tris(o)))
        elif paint(o) != [want]:
            bad.append("«%s» is painted %s, not %s" % (name, paint(o), want))
    o = (by.get("Finestra") or [None])[0]
    if o is None:
        bad.append("the pane of glass is missing")
    else:
        a = [m for m in o.data.materials if m][0].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value
        if abs(a - 0.4) > 0.02:
            bad.append("the glass has alpha %.2f, not 0.40" % a)
    if "Nascosto" in by or any(abs(v - 0.762) < 0.002 for o in obs for v in size(o)[:1]):
        bad.append("the group on the tag switched off was imported")
except Exception as exc:
    import traceback
    traceback.print_exc()
    bad.append(repr(exc))
finally:
    shutil.rmtree(work, ignore_errors=True)
print("SKP_FAIL " + "; ".join(bad) if bad else "SKP_OK")
