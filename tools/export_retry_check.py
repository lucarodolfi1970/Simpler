"""(1.79.3, from the DEV 1.88.40) The export of the real-time view tries a second time when the export Blender fails by itself, and when it
fails twice the app is told why on one line. Once, opening a project, the export Blender stopped while loading Blender's
own glTF exporter (a SyntaxError in a file of Blender that is fine); the next export went well, but the app said in red
«Could not prepare the view:» with nothing after it (the last lines were «Location: …», «Blender quit»).

A stand-in for the export Blender (SIMPLER_RENDER_EXE): it fails the first time and writes the file the second; then one
that always fails. Prints EXPORTRETRY_OK or EXPORTRETRY_FAIL <why>."""
import os
import stat
import sys
import tempfile

import bpy

here = os.path.dirname(os.path.abspath(__file__))
engine = os.environ.get("SIMPLER_ENGINE") or os.path.join(here, "..", "engine")
sys.path.insert(0, engine)
from simpler import render, history   # noqa: E402

bad = []
work = tempfile.mkdtemp(prefix="simpler_export_retry_")
FAIL = """echo '  File "io_scene_gltf2/io/com/gltf2_io.py", line 825'
echo '    extensions = from_union([lambda x: x], x)'
echo 'SyntaxError: invalid syntax'
echo 'Location: export_job.py:251'
echo 'Blender quit'
exit 1"""


def fake(name, body):
    path = os.path.join(work, name)
    with open(path, "w") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return path


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    history.reset()
    bpy.ops.mesh.primitive_cube_add()
    count = os.path.join(work, "count")
    once = fake("once.sh", f"""n=$(cat {count} 2>/dev/null || echo 0); n=$((n+1)); echo $n > {count}
if [ $n -eq 1 ]; then
{FAIL}
fi
while [ "$1" != "--" ]; do shift; done; shift
printf 'glTF' > "$1"; exit 0""")
    os.environ["SIMPLER_RENDER_EXE"] = once
    try:
        out = render.export_preview({"wait": True, "noCache": True})
    except Exception as e:
        out = {"state": "error", "error": str(e)}
    tries = int(open(count).read().strip()) if os.path.isfile(count) else 0
    print(f"EXPORTRETRY failed once: {out.get('state')} after {tries} tries")
    if out.get("state") != "done":
        bad.append(f"a first failure is not tried again: {out.get('state')} {out.get('error', '')[:120]}")
    if tries != 2:
        bad.append(f"the export Blender ran {tries} times, not 2")
    always = fake("always.sh", FAIL)
    os.environ["SIMPLER_RENDER_EXE"] = always
    try:
        render.export_preview({"wait": True, "noCache": True})
        err = render.preview_status().get("error", "")
    except Exception as e:
        err = str(e)
    print(f"EXPORTRETRY always failing: {err!r}")
    if "SyntaxError" not in err or "\n" in err:
        bad.append(f"the app is not told why on one line: {err!r}")
except Exception as e:
    import traceback
    traceback.print_exc()
    bad.append(f"error: {e}")

print("EXPORTRETRY_FAIL " + "; ".join(bad) if bad else "EXPORTRETRY_OK the export of the view is tried again once; failing twice it says why on one line")
