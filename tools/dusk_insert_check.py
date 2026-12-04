"""A library model with lights «dal tramonto all'alba», saved by day (lamps and emissive materials off), put in a night
scene: lit at once; in a day scene: off. (1.88.6, models.follow_dusk)
Run inside Blender: blender -b --factory-startup --python tools/dusk_insert_check.py
Prints DUSKINSERT_OK or DUSKINSERT_FAIL <why>."""
import json
import os
import shutil
import sys
import tempfile

import bpy

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core, dusk, history, matedit, models, server  # noqa: E402

bad = []
work = tempfile.mkdtemp(prefix="duskins_")


def call(key, **data):
    job = server._Job(key, data)
    server._run_job(job)
    if job.error:
        raise RuntimeError(f"{key}: {job.error}")
    return job.result


try:
    # the model of the library: a box with a small emissive sphere (dusk) and a lamp (dusk), saved by day
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1.0); box = bpy.context.object; box.name = "Lanterna"
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.01, location=(0, 0, 0.6)); sp = bpy.context.object; sp.name = "luce"
    sp.parent = box
    mat = bpy.data.materials.new("luce")
    p = json.loads(json.dumps(matedit.DEFAULTS))
    p["emission"].update(nits=20000.0, dusk=True)
    matedit.apply(mat, p, keep_original=False)
    sp.data.materials.append(mat)
    dusk.apply_material(mat, dark=False)
    lamp = bpy.data.objects.new("lampada", bpy.data.lights.new("lampada", "POINT"))
    bpy.context.scene.collection.objects.link(lamp)
    lamp.parent = box; lamp.data.energy = 3.0; lamp[dusk.DUSK_KEY] = 1
    dusk.apply_lamp(lamp, dark=False)
    lib = os.path.join(work, "lib"); os.makedirs(os.path.join(lib, "m_test"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(lib, "m_test", "model.blend"))
    with open(os.path.join(lib, "m_test.json"), "w", encoding="utf-8") as f:
        json.dump({"id": "m_test", "name": "Lanterna", "folder": "", "rev": "1", "version": 1, "sizeCm": [100, 100, 100],
                   "tops": ["Lanterna"], "objects": ["Lanterna", "luce", "lampada"]}, f)
    models.user_dir = lambda: lib
    for hour, want in ((23.0, True), (12.0, False)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        history.reset()
        call("POST /api/ambience", sun={"hour": hour})
        dark = dusk.is_dark()
        r = call("POST /api/models/insert", id="m_test", location=[0, 0, 0])
        root = core.find(r["id"])
        sp_ = next(o for o in root.children_recursive if o.name.startswith("luce"))
        lp = next(o for o in root.children_recursive if o.type == "LIGHT")
        m = sp_.material_slots[0].material
        strength = next(n.inputs["Emission Strength"].default_value for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        print(f"DUSKINSERT hour {hour} dark {dark}: sphere {strength:.1f}, lamp {lp.data.energy:.1f} W")
        if dark != want:
            bad.append(f"the scene at {hour}:00 is {'dark' if dark else 'light'} (the test expects the other)")
        if (strength > 0) != want or (lp.data.energy > 0) != want:
            bad.append(f"put in the scene at {hour}:00 the lights are {'on' if strength > 0 else 'off'} / {'on' if lp.data.energy > 0 else 'off'}")
except Exception as exc:                                   # noqa: BLE001
    import traceback
    traceback.print_exc()
    bad.append(repr(exc))
finally:
    shutil.rmtree(work, ignore_errors=True)
print("DUSKINSERT_FAIL " + "; ".join(bad) if bad else "DUSKINSERT_OK a model put in a night scene has its dusk lights on at once, by day off")
