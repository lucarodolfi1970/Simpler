"""Every format of «Import model» (engine/simpler/importer.py IMPORTERS) must also be read by the library import
wizards, «3D models» and «Vegetation» (engine/preview_job.py IMPORTERS, used by probe and import, and
engine/simpler/models.py IMPORT_FORMATS, checked by models/import). 01/12/2026: .skp was in the first and not in the
second, so the wizard refused every SketchUp file («formato non supportato: .skp»).
Static check (no Blender): prints IMPORT_FORMATS_OK or IMPORT_FORMATS_FAIL."""
import ast, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def keys(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "IMPORTERS" for t in node.targets):
            return {k.value for k in node.value.keys}
    raise SystemExit("IMPORT_FORMATS_FAIL no IMPORTERS in " + path)


def tuple_of(path, name):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):
            return {e.value for e in node.value.elts}
    raise SystemExit("IMPORT_FORMATS_FAIL no " + name + " in " + path)


scene = keys(os.path.join(ROOT, "engine", "simpler", "importer.py"))
wizard = keys(os.path.join(ROOT, "engine", "preview_job.py"))
# models/import and models/probe (both wizards: 3D models and Vegetation) refuse what is not in models.IMPORT_FORMATS
wizard &= tuple_of(os.path.join(ROOT, "engine", "simpler", "models.py"), "IMPORT_FORMATS")
missing = sorted(scene - wizard)
if missing:
    print("IMPORT_FORMATS_FAIL the library wizard does not read:", ", ".join(missing))
    sys.exit(1)
print("IMPORT_FORMATS_OK", len(scene), "formats")
