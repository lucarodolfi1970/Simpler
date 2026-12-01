"""The pictures of a material whose node tree is left for later (matedit.apply_deferred: the terrain's) - (1.87.4,
Luca: «perché non ci sono le texture?», a terrain saved and opened again, all white in the view). Such a material
names its pictures only in its params: nothing uses them in Blender's eyes, and the cleaning that follows the opening
of a project (memory.purge) took them away. They must stay, and the real-time view must still get them.
Run inside Blender: blender -b --factory-startup --python tools/pending_images_check.py
Prints PENDINGIMG_OK or PENDINGIMG_FAIL <why>."""
import os
import sys

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import history, matedit, materials, memory  # noqa: E402

bad = []
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    im = bpy.data.images.new("prato_color", 64, 64)
    unused = bpy.data.images.new("nessuno", 64, 64)
    mat = bpy.data.materials.new("Terreno · Prato")
    mat.use_nodes = True
    me = bpy.data.meshes.new("t")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    ob = bpy.data.objects.new("Terreno", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    matedit.apply_deferred(mat, {"color": {"map": {"image": "prato_color"}}})
    if not mat.get(matedit.PENDING_KEY):
        bad.append("the material is not left for later (the case to check)")
    memory.purge()
    if bpy.data.images.get("prato_color") is None:
        bad.append("the picture of a material left for later was taken away by the cleaning")
    if bpy.data.images.get("nessuno") is not None:
        bad.append("a picture nothing uses stayed (the cleaning does not clean)")
    rp = materials.realtime_params(bpy.data.materials.get("Terreno · Prato"))
    if not ((rp.get("maps") or {}).get("color") or {}).get("image"):
        bad.append(f"the real-time view gets no picture for the material: {rp.get('maps')}")
except Exception as exc:                                   # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(repr(exc))
print("PENDINGIMG_FAIL " + "; ".join(bad) if bad else "PENDINGIMG_OK the pictures of a material left for later stay after the cleaning, and the view gets them")
