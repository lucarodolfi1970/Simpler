"""The temporary folders left in %TEMP% (tempdirs.sweep, at every start of the engine). (1.87.2 / 1.79.3, Luca: «perché
lasciare sporcizia?») Blender makes a folder of its own for every process («blender_a01556», the number is the process
id) and removes it only when it closes: the engines and jobs Simpler ends left one each (50 on Luca's computer).
Checks, in a temporary folder used as %TEMP%: an empty folder of a Blender that is gone and old is removed; the folder
of this process, a new one, one with files inside and a folder not named by Blender stay.
Runs with any Python: python tools/tempdirs_check.py  -> TEMPDIRS_OK / TEMPDIRS_FAIL <why>"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.environ.get("SIMPLER_ENGINE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("tempdirs", os.path.join(sys.path[0], "simpler", "tempdirs.py"))
tempdirs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tempdirs)

bad = []
base = tempfile.mkdtemp(prefix="tempdirs_check_")
keep_tmp = tempfile.tempdir
try:
    tempfile.tempdir = base
    old = time.time() - 3 * 3600
    dead = 99990                                   # (a process id that is not running here)
    while tempdirs._alive(dead):
        dead -= 1

    def make(name, age, files=False):
        d = os.path.join(base, name)
        os.makedirs(d)
        if files:
            open(os.path.join(d, "x.tmp"), "w").close()
        os.utime(d, (age, age))
        return d
    gone = make(f"blender_a{dead:05d}", old)
    mine = make(f"blender_a{os.getpid() % 100000:05d}", old) if os.getpid() < 100000 else None
    young = make(f"blender_a{dead - 1:05d}", time.time())
    full = make(f"blender_a{dead - 2:05d}", old, files=True)
    other = make("blender_cache", old)
    tempdirs.sweep()
    if os.path.isdir(gone):
        bad.append("the empty folder of a Blender that is gone was left")
    for d, why in ((mine, "of this process"), (young, "made less than an hour ago"), (full, "with files inside"), (other, "not named by Blender")):
        if d and not os.path.isdir(d):
            bad.append(f"a folder {why} was removed")
finally:
    tempfile.tempdir = keep_tmp
    shutil.rmtree(base, ignore_errors=True)
print("TEMPDIRS_FAIL " + "; ".join(bad) if bad else "TEMPDIRS_OK the empty folders of Blenders that are gone are removed; the others stay")
