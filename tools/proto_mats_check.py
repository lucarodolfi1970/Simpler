"""(1.88.12) The materials of Simpler a prototype of a distribution sends to the real-time view (paint._proto_mats):
one whose channel names a picture the view cannot find is not sent - the prototype keeps the material of its export,
with its textures. Before, it was sent without the picture and the view drew it plain: the birches of «archmodel
palazzi 229 v2» all white in the real-time view, green in the path tracing.
Run inside Blender: blender -b --factory-startup --python tools/proto_mats_check.py
Prints PROTOMATS_OK or PROTOMATS_FAIL <why>."""
import json
import os
import sys

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core, materials, matedit, paint  # noqa: E402

bad = []
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_plane_add(size=1.0); leaf = bpy.context.object; leaf.name = "Foglia"
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2, 0, 0)); bark = bpy.context.object; bark.name = "Tronco"
    bark.parent = leaf
    imgs = {}
    for nm in ("Birch_Leaf", "Birch_Bark"):
        im = bpy.data.images.new(nm, 8, 8); im.pixels = [0.2, 0.6, 0.1, 1.0] * 64; im.pack(); imgs[nm] = im
    mats = {}
    for ob, nm in ((leaf, "Birch_Leaf"), (bark, "Birch_Bark")):
        m = bpy.data.materials.new("M_" + nm)
        p = json.loads(json.dumps(matedit.DEFAULTS))
        p["color"]["map"]["image"] = nm
        matedit.apply(m, p, keep_original=False)
        ob.data.materials.append(m); mats[nm] = m
    # the leaf: its picture gone from the scene under that name (the channel names a picture the scene has not)
    for n in mats["Birch_Leaf"].node_tree.nodes:
        if n.type == "TEX_IMAGE":
            n.image = None
    bpy.data.images.remove(imgs["Birch_Leaf"])
    for o in (leaf, bark):
        core.ensure_id(o)
    out = paint._proto_mats(leaf)
    rp_leaf = materials.realtime_params(mats["Birch_Leaf"])
    print("PROTOMATS sent", sorted(out), "| leaf colour map for the view:", (rp_leaf.get("maps") or {}).get("color"))
    if "M_Birch_Leaf" in out:
        bad.append("a material whose picture the view cannot find is sent to the prototype (the view draws it plain, white)")
    if "M_Birch_Bark" not in out or not (out["M_Birch_Bark"].get("maps") or {}).get("color"):
        bad.append("a material with its picture is no longer sent with it")
except Exception as exc:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append("error " + repr(exc))
print("PROTOMATS_FAIL " + "; ".join(bad) if bad else "PROTOMATS_OK a material without its picture keeps the one of the export; the others are sent with theirs", flush=True)
