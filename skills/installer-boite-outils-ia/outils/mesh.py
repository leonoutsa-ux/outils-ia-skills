#!/usr/bin/env python3
"""Atelier 3D pour Roblox : contrôler, alléger, déplier et convertir un modèle (.glb .gltf .fbx .obj .stl .ply).

  bash oia mesh info modele.glb                 fiche : triangles (limite Roblox : 20 000 par objet), textures, taille, squelette
  bash oia mesh info dossier/                   la même fiche pour tous les modèles d'un dossier
  bash oia mesh alleger modele.glb              ramène chaque objet sous la limite, garde textures et dépliage, mesure l'écart de forme
  bash oia mesh alleger modele.glb --triangles 5000 --sortie leger.fbx
  bash oia mesh alleger modele.glb --niveaux 3  fabrique aussi des versions de loin (moitié, quart, huitième)
  bash oia mesh deplier modele.obj              pose un dépliage UV sur un modèle qui n'en a pas (pour pouvoir le texturer)
  bash oia mesh convertir modele.glb modele.fbx
  bash oia mesh textures modele.glb             sort les 4 images d'un SurfaceAppearance : couleur, relief, brillance, métal

Moteur : Blender (GPL, gratuit), piloté sans fenêtre. Roblox Studio importe .fbx, .obj, .gltf et .glb.
"""
import argparse
import contextlib
import json
import math
import os
import sys

BLENDER_PY = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/venv-blender/bin/python"
try:
    import bpy
except ImportError:
    if os.path.exists(BLENDER_PY) and not os.environ.get("OIA_BLENDER"):
        os.environ["OIA_BLENDER"] = "1"
        os.execv(BLENDER_PY, [BLENDER_PY, os.path.abspath(__file__)] + sys.argv[1:])
    sys.exit("Blender n'est pas installé sur cette machine : lancer  bash installer.sh")

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LIMITE = 20000  # documentation Roblox : « Individual meshes can not exceed 20,000 triangles »
FORMATS = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".ply")


@contextlib.contextmanager
def silence():
    """Blender écrit beaucoup dans le terminal : on le fait taire pendant ses opérations."""
    sys.stdout.flush()
    sys.stderr.flush()
    sauv = os.dup(1), os.dup(2)
    nul = os.open(os.devnull, os.O_WRONLY)
    os.dup2(nul, 1)
    os.dup2(nul, 2)
    try:
        yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(sauv[0], 1)
        os.dup2(sauv[1], 2)
        for f in (nul, *sauv):
            os.close(f)


def charger(chemin):
    ext = os.path.splitext(chemin)[1].lower()
    if ext not in FORMATS:
        sys.exit("Format non pris en charge : %s. Formats lus : %s" % (ext, " ".join(FORMATS)))
    if not os.path.exists(chemin):
        sys.exit("Fichier introuvable : " + chemin)
    with silence():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=chemin)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=chemin)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=chemin)
        elif ext == ".stl":
            bpy.ops.wm.stl_import(filepath=chemin)
        elif ext == ".ply":
            bpy.ops.wm.ply_import(filepath=chemin)
    if not objets():
        sys.exit("Aucun objet 3D dans ce fichier : " + chemin)


def enregistrer(chemin):
    ext = os.path.splitext(chemin)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    with silence():
        if ext == ".glb":
            bpy.ops.export_scene.gltf(filepath=chemin, export_format="GLB")
        elif ext == ".gltf":
            bpy.ops.export_scene.gltf(filepath=chemin, export_format="GLTF_SEPARATE")
        elif ext == ".fbx":
            bpy.ops.export_scene.fbx(filepath=chemin, path_mode="COPY", embed_textures=True, add_leaf_bones=False)
        elif ext == ".obj":
            bpy.ops.wm.obj_export(filepath=chemin, path_mode="COPY")
        elif ext == ".stl":
            bpy.ops.wm.stl_export(filepath=chemin)
        elif ext == ".ply":
            bpy.ops.wm.ply_export(filepath=chemin)
        else:
            raise SystemExit("Format de sortie non pris en charge : " + ext)


def objets():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def triangles(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def boite():
    pts = [o.matrix_world @ Vector(c) for o in objets() for c in o.bound_box]
    mini = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    maxi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mini, maxi


def fiche(chemin):
    charger(chemin)
    obs = objets()
    mini, maxi = boite()
    d = maxi - mini
    images = [(im.name, im.size[0], im.size[1]) for im in bpy.data.images if im.size[0] > 0]
    arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    f = dict(fichier=chemin, poids_mo=round(os.path.getsize(chemin) / 1e6, 2),
             objets=[dict(nom=o.name, triangles=triangles(o), sommets=len(o.data.vertices), depliage=len(o.data.uv_layers) > 0,
                          matieres=len(o.material_slots)) for o in obs],
             taille=[round(d.x, 3), round(d.y, 3), round(d.z, 3)], textures=images,
             os=sum(len(a.data.bones) for a in arm), animations=len(bpy.data.actions))
    f["triangles"] = sum(o["triangles"] for o in f["objets"])
    f["plus_gros"] = max(o["triangles"] for o in f["objets"])
    f["passe"] = f["plus_gros"] <= LIMITE
    return f


def dire_fiche(f, court=False):
    gros = [o for o in f["objets"] if o["triangles"] > LIMITE]
    verdict = "PASSE dans Roblox" if f["passe"] else "TROP LOURD pour Roblox (%d objet(s) au-dessus de 20 000 triangles)" % len(gros)
    if court:
        print("  %-34s %8d triangles  %2d objet(s)  plus gros : %7d  %s" % (os.path.basename(f["fichier"])[:34], f["triangles"], len(f["objets"]), f["plus_gros"], "ok" if f["passe"] else "TROP LOURD"))
        return
    print("%s : %s" % (os.path.basename(f["fichier"]), verdict))
    print("  %d objet(s), %d triangles en tout, %s Mo" % (len(f["objets"]), f["triangles"], str(f["poids_mo"]).replace(".", ",")))
    for o in sorted(f["objets"], key=lambda o: -o["triangles"])[:8]:
        print("    %-28s %7d triangles%s%s" % (o["nom"][:28], o["triangles"], "" if o["depliage"] else "  (pas de dépliage UV : impossible à texturer tel quel)",
                                               "  AU-DESSUS DE LA LIMITE" if o["triangles"] > LIMITE else ""))
    print("  taille : %s x %s x %s (unités du fichier)" % tuple(str(v).replace(".", ",") for v in f["taille"]))
    if f["textures"]:
        print("  textures : " + ", ".join("%dx%d" % (w, h) for _, w, h in f["textures"][:6]) + (" ..." if len(f["textures"]) > 6 else ""))
        if any(max(w, h) > 4096 for _, w, h in f["textures"]):
            print("    une texture dépasse 4096 pixels, le maximum de Roblox : à réduire")
    else:
        print("  textures : aucune")
    if f["os"]:
        print("  squelette : %d os, %d animation(s)" % (f["os"], f["animations"]))


def nuage(obs, maxi=40000):
    """Sommets et triangles de tous les objets, dans le repère du monde."""
    sommets, faces = [], []
    for o in obs:
        base = len(sommets)
        m = o.matrix_world
        sommets += [tuple(m @ v.co) for v in o.data.vertices]
        o.data.calc_loop_triangles()
        faces += [tuple(base + i for i in t.vertices) for t in o.data.loop_triangles]
    return sommets, faces


def ecart(avant, apres, diag):
    """Écart de forme entre deux versions, dans les deux sens, en % de la taille du modèle."""
    def vers(src, dst):
        arbre = BVHTree.FromPolygons(dst[0], dst[1])
        pts = src[0]
        if len(pts) > 30000:
            pas = len(pts) // 30000 + 1
            pts = pts[::pas]
        d = np.array([arbre.find_nearest(Vector(p))[3] or 0.0 for p in pts])
        return d
    d = np.concatenate([vers(avant, apres), vers(apres, avant)])
    return float(d.mean() / diag * 100), float(np.percentile(d, 99) / diag * 100)


def souder(o):
    """Recolle les bords des morceaux de dépliage : sans cela, alléger ouvre des fentes le long des coutures."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    d = max(o.dimensions) or 1.0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d * 1e-6)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def lisser(o, angle=50):
    """Ombrage propre après réduction : lisse partout, arêtes vives gardées au-dessus de « angle » degrés."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=(max(o.dimensions) or 1.0) * 1e-7)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    me = o.data
    for nom in ("custom_normal",):
        if nom in me.attributes:
            me.attributes.remove(me.attributes[nom])
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle))
    me.update()


def reduire(o, cible):
    """Réduit un objet à environ « cible » triangles en gardant dépliage UV et matières."""
    if triangles(o) > cible:
        souder(o)
    for _ in range(4):
        n = triangles(o)
        if n <= cible:
            return
        bpy.context.view_layer.objects.active = o
        mod = o.modifiers.new("oia", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(0.002, cible / n * 0.98)
        mod.use_collapse_triangulate = True
        with silence():
            bpy.ops.object.modifier_apply(modifier=mod.name)
        lisser(o)


def photo(chemin, taille=512):
    """Rendu de contrôle (Cycles, sans carte graphique), toujours sous le même angle."""
    sc = bpy.context.scene
    mini, maxi = boite()
    centre, rayon = (mini + maxi) / 2, max((maxi - mini).length / 2, 1e-6)
    cam_d = bpy.data.cameras.new("oia_cam")
    cam = bpy.data.objects.new("oia_cam", cam_d)
    sc.collection.objects.link(cam)
    direction = Vector((1.0, -1.25, 0.65)).normalized()
    cam_d.lens = 50
    cam.location = centre + direction * rayon * 3.1
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.clip_start, cam_d.clip_end = rayon / 100, rayon * 20
    sol_d = bpy.data.lights.new("oia_sol", "SUN")
    sol_d.energy = 3.0
    sol = bpy.data.objects.new("oia_sol", sol_d)
    sol.rotation_euler = (math.radians(50), 0, math.radians(35))
    sc.collection.objects.link(sol)
    monde = bpy.data.worlds.new("oia_monde")
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        monde.use_nodes = True
    fond = monde.node_tree.nodes.get("Background")
    if fond:
        fond.inputs[0].default_value = (0.62, 0.66, 0.72, 1)
        fond.inputs[1].default_value = 1.0
    ancien = sc.world
    sc.world, sc.camera = monde, cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.render.resolution_x = sc.render.resolution_y = taille
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = chemin
    with silence():
        bpy.ops.render.render(write_still=True)
    for ob, da in ((cam, cam_d), (sol, sol_d)):
        bpy.data.objects.remove(ob)
    bpy.data.cameras.remove(cam_d)
    bpy.data.lights.remove(sol_d)
    sc.world = ancien
    bpy.data.worlds.remove(monde)


def ecart_image(a, b):
    """Différence visible entre les deux rendus, sur les pixels du modèle : 0 = identiques."""
    from PIL import Image, ImageFilter
    ia = np.asarray(Image.open(a).convert("RGB").filter(ImageFilter.GaussianBlur(1.2)), dtype=float)
    ib = np.asarray(Image.open(b).convert("RGB").filter(ImageFilter.GaussianBlur(1.2)), dtype=float)
    fond = ia[2, 2]
    masque = (np.abs(ia - fond).sum(2) > 24) | (np.abs(ib - fond).sum(2) > 24)
    if not masque.any():
        return 0.0
    return float(np.abs(ia - ib).mean(2)[masque].mean() / 255 * 100)


def cote_a_cote(a, b, titre_a, titre_b, sortie):
    from PIL import Image, ImageDraw, ImageFont
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    try:
        police = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    except OSError:
        police = ImageFont.load_default()
    w, h = ia.size
    im = Image.new("RGB", (w * 2 + 8, h + 34), (20, 22, 26))
    im.paste(ia, (0, 34))
    im.paste(ib, (w + 8, 34))
    dr = ImageDraw.Draw(im)
    dr.text((8, 6), titre_a, fill=(255, 255, 255), font=police)
    dr.text((w + 16, 6), titre_b, fill=(255, 255, 255), font=police)
    im.save(sortie)
    for f in (a, b):
        os.remove(f)


def sortie_par_defaut(chemin, suffixe, ext=None):
    base, e = os.path.splitext(chemin)
    e = (ext or e).lower()
    if e in (".stl", ".ply", ".gltf"):
        e = ".glb"
    return base + suffixe + e


def cmd_info(a):
    chemins = [a.chemin]
    if os.path.isdir(a.chemin):
        chemins = sorted(os.path.join(r, n) for r, _, ns in os.walk(a.chemin) for n in ns if n.lower().endswith(FORMATS))
        if not chemins:
            sys.exit("Aucun modèle 3D dans ce dossier.")
    fiches = [fiche(c) for c in chemins]
    if len(fiches) == 1:
        dire_fiche(fiches[0])
    else:
        lourds = [f for f in fiches if not f["passe"]]
        print("%d modèles : %d passent dans Roblox, %d trop lourds (un objet au-dessus de 20 000 triangles)." % (len(fiches), len(fiches) - len(lourds), len(lourds)))
        for f in sorted(fiches, key=lambda f: -f["plus_gros"]):
            dire_fiche(f, court=True)
    if a.json:
        json.dump(fiches, open(a.json, "w"), indent=1, ensure_ascii=False)


def cmd_alleger(a):
    f = fiche(a.chemin)
    obs = objets()
    cible = a.triangles or 18000
    mini, maxi = boite()
    diag = (maxi - mini).length
    avant = nuage(obs)
    n_avant = f["triangles"]
    sortie = a.sortie or sortie_par_defaut(a.chemin, "_leger")
    base = os.path.splitext(sortie)[0]
    if not a.sans_photo:
        photo(base + "_avant.png")
    niveaux = [(sortie, cible)] + [(base + "_loin%d%s" % (i + 1, os.path.splitext(sortie)[1]), max(200, cible // (2 ** (i + 1)))) for i in range(a.niveaux)]
    for k, (fichier, c) in enumerate(niveaux):
        for o in obs:
            reduire(o, c)
        n_apres = sum(triangles(o) for o in obs)
        gros = max(triangles(o) for o in obs)
        moyen, pire = ecart(avant, nuage(obs), diag)
        enregistrer(fichier)
        vue = None
        if not a.sans_photo:
            apres_png = os.path.splitext(fichier)[0] + "_apres.png"
            photo(apres_png)
            vue = ecart_image(base + "_avant.png", apres_png)
        # verdict : la forme (mesurée en 3D) et l'aspect (mesuré sur le rendu) doivent tenir tous les deux
        if moyen < 0.15 and pire < 1.0 and (vue is None or vue < 2.0):
            avis = "bon : de près, la différence ne se voit pas"
        elif moyen < 0.5 and pire < 2.5 and (vue is None or vue < 4.5):
            avis = "correct : petits détails adoucis, bien à distance moyenne"
        else:
            avis = "simplifié de façon visible : à garder pour les vues de loin"
        print("%s : %d -> %d triangles (%d %% en moins), plus gros objet %d. Écart de forme moyen %s %% de la taille, pire zone %s %%%s : %s."
              % (os.path.basename(fichier), n_avant, n_apres, round((1 - n_apres / max(n_avant, 1)) * 100), gros,
                 ("%.2f" % moyen).replace(".", ","), ("%.2f" % pire).replace(".", ","),
                 "" if vue is None else ", écart d'image %s %%" % ("%.1f" % vue).replace(".", ","), avis))
        if vue is not None:
            if k == 0:
                import shutil
                shutil.copy(base + "_avant.png", base + "_avant_tmp.png")
                cote_a_cote(base + "_avant_tmp.png", apres_png, "Avant : %d triangles" % n_avant, "Après : %d triangles" % n_apres, base + "_avant_apres.png")
                print("  image avant/après : " + base + "_avant_apres.png")
            else:
                os.remove(apres_png)
    if not a.sans_photo and os.path.exists(base + "_avant.png"):
        os.remove(base + "_avant.png")


def remplissage(o):
    """Part du carré de texture réellement couverte par le dépliage (0 à 1)."""
    uv = np.array([l.uv[:] for l in o.data.uv_layers.active.data])
    o.data.calc_loop_triangles()
    aire = 0.0
    for t in o.data.loop_triangles:
        p, q, r = (uv[i] for i in t.loops)
        aire += abs((q[0] - p[0]) * (r[1] - p[1]) - (r[0] - p[0]) * (q[1] - p[1])) / 2
    return aire


def deplier_blender(o):
    bpy.context.view_layer.objects.active = o
    for autre in bpy.context.scene.objects:
        autre.select_set(autre is o)
    with silence():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, margin=0.005)
        bpy.ops.object.mode_set(mode="OBJECT")


def deplier_xatlas(o):
    """Dépliage par xatlas (MIT) : découpe en morceaux peu déformés et les range serré."""
    import xatlas
    me = o.data
    me.calc_loop_triangles()
    v = np.array([p.co[:] for p in me.vertices], dtype=np.float32)
    f = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.uint32)
    mat = [me.polygons[t.polygon_index].material_index for t in me.loop_triangles]
    vmap, ind, uv = xatlas.parametrize(v, f)
    neuf = bpy.data.meshes.new(me.name + "_deplie")
    neuf.from_pydata(v[vmap].tolist(), [], ind.tolist())
    for m in me.materials:
        neuf.materials.append(m)
    couche = neuf.uv_layers.new(name="UVMap")
    for poly in neuf.polygons:
        poly.material_index = mat[poly.index] if poly.index < len(mat) else 0
        for li in poly.loop_indices:
            couche.data[li].uv = uv[neuf.loops[li].vertex_index]
    neuf.shade_smooth()
    neuf.update()
    o.data = neuf


def cmd_deplier(a):
    fiche(a.chemin)
    faits, notes = 0, []
    for o in objets():
        if o.data.uv_layers and not a.forcer:
            continue
        deplier_blender(o)
        r1, garde = remplissage(o), o.data
        try:
            deplier_xatlas(o)
            r2 = remplissage(o)
        except Exception:
            r2 = -1
        if r2 < r1:
            o.data = garde
        notes.append(max(r1, r2))
        faits += 1
    sortie = a.sortie or sortie_par_defaut(a.chemin, "_deplie")
    if not faits:
        print("Tous les objets ont déjà un dépliage UV : rien à faire (ajouter --forcer pour le refaire, les textures actuelles ne colleront plus).")
        return
    enregistrer(sortie)
    part = round(float(np.mean(notes)) * 100)
    avis = "bien rempli" if part >= 55 else "correct" if part >= 40 else "peu rempli : la texture devra être plus grande pour rester nette"
    print("%s : dépliage posé sur %d objet(s) ; %d %% du carré de texture est utilisé (%s)." % (os.path.basename(sortie), faits, part, avis))


def image_vers_tableau(im):
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    return np.flipud((px.reshape(h, w, 4) * 255 + 0.5).clip(0, 255).astype(np.uint8))


def source(entree):
    """Remonte depuis une entrée de la matière jusqu'à l'image branchée dessus. Renvoie (image, canal ou None)."""
    vus, lien = 0, entree.links[0] if entree.links else None
    canal = None
    while lien and vus < 6:
        n = lien.from_node
        if n.type == "TEX_IMAGE":
            return n.image, canal
        if n.type in ("SEPARATE_COLOR", "SEPRGB", "SEPARATE_RGB"):
            canal = {"Red": 0, "Green": 1, "Blue": 2, "R": 0, "G": 1, "B": 2}.get(lien.from_socket.name, canal)
            suivant = n.inputs[0]
        elif n.type == "NORMAL_MAP":
            suivant = n.inputs["Color"]
        else:
            suivant = next((i for i in n.inputs if i.links), None)
        lien = suivant.links[0] if suivant and suivant.links else None
        vus += 1
    return None, None


def sortir_textures(dossier):
    """Écrit les textures du modèle comme Roblox les attend (SurfaceAppearance) : une image par réglage."""
    from PIL import Image
    os.makedirs(dossier, exist_ok=True)
    ecrits = []
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        nom = "".join(c if c.isalnum() else "_" for c in m.name)
        for entree, carte in (("Base Color", "ColorMap"), ("Normal", "NormalMap"), ("Roughness", "RoughnessMap"), ("Metallic", "MetalnessMap")):
            im, canal = source(bsdf.inputs[entree])
            if im is None or im.size[0] == 0:
                continue
            t = image_vers_tableau(im)
            if carte == "ColorMap":
                img = Image.fromarray(t if t[..., 3].min() < 250 else t[..., :3])
            elif carte == "NormalMap":
                img = Image.fromarray(t[..., :3])
            else:
                img = Image.fromarray(t[..., canal if canal is not None else 0])
            f = os.path.join(dossier, "%s_%s.png" % (nom, carte))
            img.save(f)
            ecrits.append((carte, img.size, f))
    return ecrits


def cmd_textures(a):
    fiche(a.chemin)
    dossier = a.dossier or os.path.splitext(a.chemin)[0] + "_textures"
    e = sortir_textures(dossier)
    if not e:
        print("Ce modèle n'a pas de texture.")
        return
    print("%d image(s) écrites dans %s :" % (len(e), dossier))
    for carte, (w, h), f in e:
        print("  %-13s %dx%d  %s" % (carte, w, h, os.path.basename(f)))
    print("Dans Studio : glisser un SurfaceAppearance sous le MeshPart, puis mettre chaque image dans le réglage du même nom.")


def cmd_convertir(a):
    f = fiche(a.chemin)
    enregistrer(a.sortie)
    e = []
    if os.path.splitext(a.sortie)[1].lower() in (".fbx", ".obj") and f["textures"]:
        # ces formats ne portent que la couleur : les autres réglages (relief, brillance, métal) partent en images à part
        e = sortir_textures(os.path.splitext(a.sortie)[0] + "_textures")
    g = fiche(a.sortie)
    print("%s -> %s : %d triangles avant, %d après." % (os.path.basename(a.chemin), os.path.basename(a.sortie), f["triangles"], g["triangles"]))
    if e:
        print("  textures rangées à côté, prêtes pour un SurfaceAppearance : " + ", ".join(c for c, _, _ in e))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="commande", required=True)
    q = s.add_parser("info", help="fiche d'un modèle ou de tous ceux d'un dossier")
    q.add_argument("chemin")
    q.add_argument("--json", default="", help="écrire aussi la fiche dans ce fichier")
    q.set_defaults(f=cmd_info)
    q = s.add_parser("alleger", help="réduire le nombre de triangles")
    q.add_argument("chemin")
    q.add_argument("--triangles", type=int, default=0, help="maximum par objet (par défaut 18 000, sous la limite Roblox de 20 000)")
    q.add_argument("--niveaux", type=int, default=0, help="versions de loin en plus : chacune moitié moins lourde que la précédente")
    q.add_argument("--sortie", default="", help="fichier à écrire (par défaut : <nom>_leger, même format)")
    q.add_argument("--sans-photo", action="store_true", help="ne pas fabriquer l'image avant/après")
    q.set_defaults(f=cmd_alleger)
    q = s.add_parser("deplier", help="poser un dépliage UV")
    q.add_argument("chemin")
    q.add_argument("--forcer", action="store_true", help="refaire le dépliage même s'il existe")
    q.add_argument("--sortie", default="")
    q.set_defaults(f=cmd_deplier)
    q = s.add_parser("textures", help="sortir les textures d'un modèle au format Roblox (SurfaceAppearance)")
    q.add_argument("chemin")
    q.add_argument("dossier", nargs="?", default="")
    q.set_defaults(f=cmd_textures)
    q = s.add_parser("convertir", help="changer de format")
    q.add_argument("chemin")
    q.add_argument("sortie")
    q.set_defaults(f=cmd_convertir)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
