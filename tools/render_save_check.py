# Saving the final render (users: «the render is done but I cannot find the image anywhere").
#   python tools\render_save_check.py              the sources of the app (no Blender)
#   blender -b --factory-startup --python tools\render_save_check.py      also the engine
# 1. the save dialog of a render never opens in the last folder of something else (an example, a texture): Pictures
# 2. the window of the final render says the image is saved and where, «Mostra nella cartella» first, no «Salva…» first
# 3. engine: the finished image always lands in a file - another name next to it when the chosen one cannot be written
# Prints RENDERSAVE_OK or RENDERSAVE_FAIL with the reason.
import os, re, sys, tempfile, shutil
here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[-1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[-1]) else os.path.join(here, "..", "app", "Simpler")
engine = os.environ.get("SIMPLER_ENGINE") or os.path.join(here, "..", "engine")
bad, notes = [], []


def text(name):
    return open(os.path.join(src, name), encoding="utf-8").read()


def body(code, head):
    """The braces block that follows `head` in the code."""
    i = code.find(head)
    if i < 0:
        return ""
    j = code.find("{", i)
    if j < 0:
        return ""
    k, depth = j, 0
    while k < len(code):
        depth += {"{": 1, "}": -1}.get(code[k], 0)
        if depth == 0:
            return code[j:k + 1]
        k += 1
    return ""


cmds = text("MainWindow.Commands.cs")
m = re.search(r"internal string StartFolder\(string kind\)(.*?)\n        }\n", cmds, re.S)
sf = m.group(1) if m else ""
if not sf:
    bad.append("StartFolder(kind) not found")
elif not re.search(r'kind == "render".*?SpecialFolder\.MyPictures', sf, re.S):
    bad.append("a render never saved yet opens in the last folder used for anything (not in Pictures)")
fr = body(cmds, "async Task FinalRender()")
if 'StartFolder("render")' not in fr:
    bad.append("the save dialog of the final render does not use StartFolder(\"render\")")
if 'Remember(save.FileName, "render")' not in fr:
    bad.append("the folder of the render is not remembered for the next one")
srr = body(text("MainWindow.AiPanel.cs"), "void ShowRenderResult(string path")
if not re.search(r"\.SetSaved\(path\)", srr):
    bad.append("the window of the final render does not know the image is already saved (SetSaved)")
aiw = text("AiImageWindow.cs")
bb = body(aiw, "void BuildBar()")
ss = body(aiw, "public void SetSaved(string path)")
if not ss or "_hint.Text" not in ss or "{0}" not in ss and "path" not in ss:
    bad.append("the window does not say where the image is saved")
if not re.search(r'_savedPath != null\)\s*\{[^}]*L\.T\("Mostra nella cartella"\), Theme\.Kind\.Primary', bb, re.S):
    bad.append("no «Mostra nella cartella» as first button for a saved render")
if re.search(r'if \(_savedPath != null\)', bb) is None:
    bad.append("«Salva…» is the first button also for a render already saved")
if 'explorer.exe", "/select,' not in aiw:
    bad.append("«Mostra nella cartella» does not open Explorer on the file")

# 3. the engine (only inside Blender)
try:
    import bpy  # noqa: F401
    sys.path.insert(0, engine)
    from simpler import render
    tmp = tempfile.mkdtemp(prefix="rsave_")
    try:
        def job(name):
            d = tempfile.mkdtemp(prefix="out_", dir=tmp); p = os.path.join(d, name)
            open(p, "wb").write(b"PNG-DATA"); return p, d
        dst = os.path.join(tmp, "Kitchen.png")
        s, d = job("Kitchen.png")
        got = render._place_render(s, d, dst)
        if got != dst or open(dst, "rb").read() != b"PNG-DATA":
            bad.append("engine: the image did not land in the chosen file (%s)" % got)
        if os.path.isdir(d):
            bad.append("engine: the temporary folder of the render was left")
        os.remove(dst); os.makedirs(dst)              # the chosen file cannot be written (here: a folder has its name)
        s, d = job("Kitchen.png")
        got = render._place_render(s, d, dst)
        want = os.path.join(tmp, "Kitchen (2).png")
        if got != want or not os.path.isfile(want):
            bad.append("engine: with the chosen file not writable the image was not saved next to it (%s)" % got)
        for n in [""] + [" (%d)" % k for k in range(2, 10)]:
            os.makedirs(os.path.join(tmp, "Lost" + n + ".png"))
        s, d = job("Lost.png")
        try:
            got = render._place_render(s, d, os.path.join(tmp, "Lost.png"))
            bad.append("engine: no file could be written and no error was given (%s)" % got)
        except Exception as e:  # noqa: BLE001
            if "Lost" not in str(e):
                bad.append("engine: the error does not say which file: %s" % e)
        notes.append("engine checked")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
except ImportError:
    notes.append("engine not checked (run it with Blender)")

print(("RENDERSAVE_FAIL: " + "; ".join(bad)) if bad else "RENDERSAVE_OK: Pictures for the first render, the window says where it is saved, %s" % ", ".join(notes))
if __name__ == "__main__" and not hasattr(sys, "ps1"):
    try:
        import bpy  # noqa: F401
    except ImportError:
        sys.exit(1 if bad else 0)
