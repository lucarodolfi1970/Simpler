"""(1.79.3, from the DEV 1.80.47) Copies of a library model turned in any way keep the same key of their prototype
(core.proto_key): the place of a part inside the piece came back from the inverse of a turned matrix with -0.0 and noise
on its last digit, so every turned copy had a key - and a prototype for the real-time view, prepared again - of its own
(30 rocks poured: 29 prototypes, 262 s of «models for the view»). A part really moved inside a copy still changes it.
Prints PROTOKEYTURN_OK or PROTOKEYTURN_FAIL <why>."""
import math
import os
import random
import sys

import bpy
from mathutils import Euler, Vector

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from simpler import core  # noqa: E402

bad = []
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(7)
    me1 = bpy.data.meshes.new("rock"); me1.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], [], [(0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)])
    me2 = bpy.data.meshes.new("moss"); me2.from_pydata([(0, 0, 0), (0.3, 0, 0), (0, 0.3, 0)], [], [(0, 1, 2)])
    keys = []
    roots = []
    for k in range(30):
        root = bpy.data.objects.new(f"Rock {k}", None)
        bpy.context.scene.collection.objects.link(root)
        a = bpy.data.objects.new(f"rock {k}", me1); b = bpy.data.objects.new(f"moss {k}", me2)
        for o in (a, b):
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
        a.location = (0.137, -0.051, 0.2)
        b.location = (0.6, 0.25, 0.71)
        b.rotation_euler = (0.3, 0.1, 1.2)
        root.location = Vector((random.uniform(-50, 50), random.uniform(-50, 50), random.uniform(0, 5)))
        root.rotation_euler = Euler((random.uniform(-math.pi, math.pi), random.uniform(-math.pi, math.pi), random.uniform(-math.pi, math.pi)))
        root.scale = (1.7, 1.7, 1.7)
        roots.append((root, b))
    bpy.context.view_layer.update()
    keys = [core.proto_key(r) for r, _b in roots]
    print(f"PROTOKEYTURN 30 turned copies: {len(set(keys))} keys")
    if len(set(keys)) != 1:
        bad.append(f"30 copies of one model, only turned: {len(set(keys))} different prototypes")
    # a part really moved inside one copy: a key of its own
    roots[0][1].location.x += 0.05
    bpy.context.view_layer.update()
    if core.proto_key(roots[0][0]) == keys[1]:
        bad.append("a part moved inside a copy (5 cm) does not change its prototype")
except Exception as e:
    import traceback
    traceback.print_exc()
    bad.append(f"error: {e}")
print("PROTOKEYTURN_FAIL " + "; ".join(bad) if bad else "PROTOKEYTURN_OK copies turned in any way share one prototype; a part moved inside a copy gets its own")
