"""SketchUp files (.skp) read with OpenSKP (MIT, pure Python: no SketchUp and no SDK needed), from SketchUp 4 to today.

The library gives the model as SketchUp keeps it: every component once (a mesh), and its placements (a tree of
nodes with a matrix). Here it becomes the same thing in Blender: objects that share the mesh, materials with their
textures packed in the scene, in metres and with Z up.

A face of SketchUp has two sides, each with its own paint; a surface of Blender is one. Of every face only one side
is kept: the front, or the back when the front was never painted and the back was (faces drawn inside out)."""
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Matrix

from . import progress
from .core import ApiError, log
from .i18n import tr

LIBS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skplibs")
# (Y up of the library -> Z up of Blender: x, y, z -> x, -z, y)
AXES = np.array(((1.0, 0, 0, 0), (0, 0, -1.0, 0), (0, 1.0, 0, 0), (0, 0, 0, 1.0)))
MIME = {"image/png": ".png", "image/jpeg": ".jpg", "image/bmp": ".bmp", "image/tiff": ".tif", "image/gif": ".gif"}


def _library():
    """OpenSKP and what it needs (shapely, mapbox_earcut, defusedxml) live in engine\\skplibs, next to the engine."""
    try:
        import openskp
        return openskp
    except ImportError:
        pass
    for folder in (os.environ.get("SIMPLER_SKP_LIBS", ""), LIBS):
        if folder and os.path.isdir(folder) and folder not in sys.path:
            sys.path.append(folder)
    try:
        import openskp
        return openskp
    except Exception as exc:
        log("SIMPLER_SKP", "library not loaded:", repr(exc))
        raise ApiError(tr("Il lettore dei file SketchUp non è disponibile: {0}", str(exc)[:160])) from exc


def _listed(things):
    return list(things.values()) if isinstance(things, dict) else list(things or [])


def _say(text, i, n):
    """«... 3 di 40»: at most one message every 2% of the way."""
    step = max(1, n // 50)
    if i == 1 or i == n or i % step == 0:
        progress.update(tr("{0}: {1} di {2}", text, i, n))


def _images(scene):
    """The textures of the file, packed in the scene (the file of the model stays the only one needed)."""
    out = []
    textures = _listed(scene.textures)
    folder = tempfile.mkdtemp(prefix="simpler_skp_")
    for k, t in enumerate(textures):
        _say(tr("Texture"), k + 1, len(textures))
        name = os.path.basename(getattr(t, "filename", "") or "") or "texture%03d" % k
        ext = MIME.get(getattr(t, "mime_type", ""), os.path.splitext(name)[1] or ".png")
        path = os.path.join(folder, "%03d%s" % (k, ext))
        img = None
        try:
            with open(path, "wb") as f:
                f.write(t.data)
            img = bpy.data.images.load(path)
            img.name = name
            img.pack()
            if img.size[0] == 0 or img.size[1] == 0:   # (a format Blender does not read)
                bpy.data.images.remove(img)
                img = None
        except Exception as exc:
            log("SIMPLER_SKP", "texture not read:", name, repr(exc))
            img = None
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        out.append(img)
    try:
        os.rmdir(folder)
    except OSError:
        pass
    return out


def _average(img, cache={}):
    """The mean colour of a texture (linear), to bring a recoloured copy to its colour."""
    key = img.name_full
    if key not in cache:
        w, h = img.size
        px = np.empty(w * h * 4, "f")
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)[:: max(1, (w * h) // 4096)]
        cache[key] = [max(0.02, float(v)) for v in px[:, :3].mean(axis=0)]
    return cache[key]


def _linear(c):
    return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3]]


def _materials(scene, images):
    out = []
    for m in scene.gltf_materials:
        pbr = m.get("pbrMetallicRoughness", {})
        col = list(pbr.get("baseColorFactor", (0.8, 0.8, 0.8, 1.0)))
        lin = _linear(col)
        mat = bpy.data.materials.new(m.get("name") or "SketchUp")
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
        bsdf.inputs["Roughness"].default_value = float(pbr.get("roughnessFactor", 0.8))
        bsdf.inputs["Metallic"].default_value = float(pbr.get("metallicFactor", 0.0))
        mat.diffuse_color = (lin[0], lin[1], lin[2], 1.0)
        ti = pbr.get("baseColorTexture", {}).get("index")
        img = images[ti] if ti is not None and 0 <= ti < len(images) else None
        alpha = float(col[3]) if len(col) > 3 else 1.0
        if img is not None:
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.location = (-520, 300)
            colour = tex.outputs["Color"]
            if (m.get("extras", {}).get("sketchup") or {}).get("colorized"):
                # a recoloured copy of a material shares its picture: the picture is brought to the new colour
                avg = _average(img)
                mix = nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.clamp_result = False
                mix.location = (-240, 300)
                mix.inputs[0].default_value = 1.0
                mix.inputs[7].default_value = tuple(min(4.0, lin[i] / avg[i]) for i in range(3)) + (1.0,)
                links.new(colour, mix.inputs[6])
                colour = mix.outputs[2]
            links.new(colour, bsdf.inputs["Base Color"])
            if alpha >= 0.999 and img.depth == 32 and m.get("alphaMode") in ("MASK", "BLEND"):
                links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if alpha < 0.999:
            bsdf.inputs["Alpha"].default_value = alpha
        out.append(mat)
    return out


def _one_side(resource, painted):
    """The triangles of a component, one side per face. -> (positions, uvs, normals, triangles, material of each)."""
    P, U, N, T, M = [], [], [], [], []
    base = 0
    back_parts = []
    for prim in resource.primitives:
        pos = np.asarray(prim.positions, dtype="f8").reshape(-1, 3)
        tri = np.asarray(prim.indices, dtype="i8").reshape(-1, 3)
        uv = np.asarray(prim.uvs, dtype="f8").reshape(-1, 2) if prim.uvs is not None and len(prim.uvs) == len(pos) * 2 else np.zeros((len(pos), 2))
        nor = np.asarray(prim.normals, dtype="f8").reshape(-1, 3) if prim.normals is not None and len(prim.normals) == len(pos) * 3 else np.zeros((len(pos), 3))
        back = np.zeros(len(tri), bool)
        if len(prim.back_triangles):
            back[np.asarray(prim.back_triangles, dtype="i8")] = True
        P.append(pos); U.append(uv); N.append(nor); T.append(tri + base)
        M.append(np.full(len(tri), prim.material_index if prim.material_index is not None else -1, "i8"))
        back_parts.append(back)
        base += len(pos)
    if not T:
        return None
    P, U, N, T, M = np.concatenate(P), np.concatenate(U), np.concatenate(N), np.concatenate(T), np.concatenate(M)
    back = np.concatenate(back_parts)
    keep = ~back
    if back.any():
        # every back triangle lies on its front one: the two are matched by their three points
        q = np.round(P * 2.0e4).astype("i8")                        # (20th of a millimetre)
        q = q[:, 0] * 73856093 ^ q[:, 1] * 19349663 ^ q[:, 2] * 83492791
        key = np.sort(q[T], axis=1)
        key = key[:, 0] * 1000003 ^ key[:, 1] * 10007 ^ key[:, 2]
        front_of = {}
        for i in np.nonzero(~back)[0]:
            front_of[int(key[i])] = int(i)
        ok = np.array([m >= 0 and painted[m] for m in M], bool) if len(painted) else np.zeros(len(M), bool)
        for i in np.nonzero(back)[0]:
            f = front_of.get(int(key[i]))
            if f is None:
                keep[i] = True                                     # (a back alone: it is the face)
            elif ok[i] and not ok[f]:
                keep[i] = True
                keep[f] = False
    T, M = T[keep], M[keep]
    used, inv = np.unique(T, return_inverse=True)
    return P[used], U[used], N[used], inv.reshape(-1, 3), M


def _mesh(name, data, materials):
    P, U, N, T, M = data
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", (P @ AXES[:3, :3].T).astype("f4").ravel())
    me.loops.add(len(T) * 3)
    me.loops.foreach_set("vertex_index", T.astype("i4").ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set("loop_start", np.arange(0, len(T) * 3, 3, dtype="i4"))
    me.polygons.foreach_set("loop_total", np.full(len(T), 3, "i4"))
    slots = []
    for mi in M:
        if mi not in slots:
            slots.append(int(mi))
    order = {mi: k for k, mi in enumerate(slots)}
    for mi in slots:
        me.materials.append(materials[mi] if 0 <= mi < len(materials) else None)
    me.polygons.foreach_set("material_index", np.array([order[int(mi)] for mi in M], "i4"))
    uv = me.uv_layers.new(name="UVMap")
    loops = U[T.ravel()].copy()
    loops[:, 1] = 1.0 - loops[:, 1]                                  # (the library counts V from the top)
    uv.data.foreach_set("uv", loops.astype("f4").ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    nor = N @ AXES[:3, :3].T
    length = np.linalg.norm(nor, axis=1)
    if len(nor) == len(me.vertices) and (length > 1e-6).all():
        try:
            me.normals_split_custom_set_from_vertices((nor / length[:, None]).tolist())
        except Exception as exc:
            log("SIMPLER_SKP", "normals not set:", name, repr(exc))
    return me


def load(path):
    """Adds the model of the file to the scene. The objects are new ones: the importer takes them from there."""
    openskp = _library()
    progress.update(tr("Lettura del file SketchUp"))
    try:
        scene = openskp.SkpFile.open(path).build_instanced_scene(original_textures=True)
    except Exception as exc:
        log("SIMPLER_SKP", "not read:", path, repr(exc))
        raise ApiError(tr("File SketchUp non leggibile: {0}", str(exc)[:200])) from exc
    images = _images(scene)
    materials = _materials(scene, images)
    painted = [bool(m.get("name")) for m in scene.gltf_materials]
    hidden = {name for name, off in (getattr(scene, "layer_hidden", None) or {}).items() if off}

    resources = scene.mesh_resources
    resources = resources if isinstance(resources, dict) else {getattr(r, "id", k): r for k, r in enumerate(resources)}
    meshes = {}
    for k, (rid, r) in enumerate(resources.items()):
        _say(tr("Forme"), k + 1, len(resources))
        data = _one_side(r, painted)
        if data is not None and len(data[3]):
            meshes[rid] = _mesh(getattr(r, "definition_name", "") or "SketchUp", data, materials)

    def count(node):
        return 1 + sum(count(c) for c in node.children)

    roots = scene.scene_hierarchy if isinstance(scene.scene_hierarchy, (list, tuple)) else [scene.scene_hierarchy]
    total = sum(count(r) for r in roots)
    made = [0, 0]
    inv = np.linalg.inv(AXES)
    where = bpy.context.scene.collection

    def add(node, parent):
        made[0] += 1
        _say(tr("Oggetti"), made[0], total)
        if getattr(node, "layer", None) in hidden:
            return None                                             # (a tag switched off in SketchUp)
        ob = bpy.data.objects.new(node.name or node.definition_name or "Gruppo", meshes.get(node.mesh_resource_id))
        where.objects.link(ob)
        ob.parent = parent
        if node.matrix is not None:
            m = np.asarray(node.matrix, dtype="f8").reshape(4, 4).T
            ob.matrix_basis = Matrix((AXES @ m @ inv).tolist())
        kids = [add(c, ob) for c in node.children]
        if ob.data is None and not any(k is not None for k in kids):
            bpy.data.objects.remove(ob)                             # (an empty group: nothing to show)
            return None
        made[1] += 1
        return ob

    for r in roots:
        m = None if r.matrix is None else np.asarray(r.matrix, dtype="f8").reshape(4, 4)
        if r.mesh_resource_id is None and (m is None or np.allclose(m, np.eye(4), atol=1e-9)) and getattr(r, "layer", None) not in hidden:
            made[0] += 1                                            # (the root of the file: only a container)
            for c in r.children:
                add(c, None)
        else:
            add(r, None)
    for me in list(meshes.values()):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    if not made[1]:
        raise ApiError(tr("Il file SketchUp non contiene modelli"))
    bpy.context.view_layer.update()
    log("SIMPLER_SKP", os.path.basename(path), "objects", made[1], "meshes", len(meshes), "materials", len(materials),
        "textures", sum(i is not None for i in images), "of", len(images))
    return {"FINISHED"}
