#!/usr/bin/env python3
"""Animation R15 pour Roblox à partir d'une vidéo (ou d'une photo) d'une personne.

  bash oia animation video danse.mp4                    -> danse.rbxmx (à glisser dans Studio) + danse_apercu.mp4
  bash oia animation video coup.mp4 --debut 1 --fin 3 --nom CoupDeSabre
  bash oia animation video marche.mp4 --boucle          animation qui tourne en boucle sans à-coup
  bash oia animation photo pose.jpg                     une pose fixe (salut, garde, victoire)
  bash oia animation apercu fichier.rbxmx               rejoue n'importe quelle animation R15 en vidéo pour la juger

Le fichier produit est un KeyframeSequence : les 15 parties d'un avatar R15, image par image.
Suivi du corps : MediaPipe Pose (Google, Apache 2.0), calculé ici sans carte graphique.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

MODELE = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles/pose/pose_landmarker_heavy.task"
POSE_PY = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/venv-pose/bin/python"   # le suivi du corps a son propre environnement (il veut un numpy plus ancien)
LUNE = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/outils-roblox/bin/lune"

# Avatar R15 : partie -> parent. Au repos, toutes les parties sont droites, bras le long du corps.
PARENT = {
    "LowerTorso": "HumanoidRootPart", "UpperTorso": "LowerTorso", "Head": "UpperTorso",
    "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm", "LeftHand": "LeftLowerArm",
    "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm", "RightHand": "RightLowerArm",
    "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg",
    "RightUpperLeg": "LowerTorso", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg",
}
ORDRE = list(PARENT)
# Points d'articulation au repos (studs, X = droite de l'avatar, Y = haut, l'avatar regarde vers -Z), pour l'aperçu.
PIVOT = {
    "HumanoidRootPart": (0, 0, 0), "LowerTorso": (0, -1.0, 0), "UpperTorso": (0, -0.8, 0), "Head": (0, 0.8, 0),
    "LeftUpperArm": (-1.5, 0.5, 0), "LeftLowerArm": (-1.5, -0.4, 0), "LeftHand": (-1.5, -1.3, 0),
    "RightUpperArm": (1.5, 0.5, 0), "RightLowerArm": (1.5, -0.4, 0), "RightHand": (1.5, -1.3, 0),
    "LeftUpperLeg": (-0.5, -1.0, 0), "LeftLowerLeg": (-0.5, -2.0, 0), "LeftFoot": (-0.5, -2.8, 0),
    "RightUpperLeg": (0.5, -1.0, 0), "RightLowerLeg": (0.5, -2.0, 0), "RightFoot": (0.5, -2.8, 0),
}
BOUT = {  # extrémité de chaque partie au repos, pour le dessin
    "LowerTorso": (0, -0.8, 0), "UpperTorso": (0, 0.8, 0), "Head": (0, 2.0, 0),
    "LeftUpperArm": (-1.5, -0.4, 0), "LeftLowerArm": (-1.5, -1.3, 0), "LeftHand": (-1.5, -1.65, 0),
    "RightUpperArm": (1.5, -0.4, 0), "RightLowerArm": (1.5, -1.3, 0), "RightHand": (1.5, -1.65, 0),
    "LeftUpperLeg": (-0.5, -2.0, 0), "LeftLowerLeg": (-0.5, -2.8, 0), "LeftFoot": (-0.5, -3.0, -0.7),
    "RightUpperLeg": (0.5, -2.0, 0), "RightLowerLeg": (0.5, -2.8, 0), "RightFoot": (0.5, -3.0, -0.7),
}
HAUTEUR_HANCHES = 2.0  # studs entre les hanches et le sol sur un R15

# Repères MediaPipe
NEZ, OG, OD = 0, 7, 8
EG, ED, CG, CD, PG, PD = 11, 12, 13, 14, 15, 16
IG, ID = 19, 20
HG, HD, GG, GD, AG, AD = 23, 24, 25, 26, 27, 28
TG, TD, OTG, OTD = 29, 30, 31, 32


# ---------------------------------------------------------------- petites maths
def n(v):
    v = np.asarray(v, dtype=float)
    l = np.linalg.norm(v)
    return v / l if l > 1e-9 else v


def rot_axe(axe, angle):
    axe = n(axe)
    K = np.array([[0, -axe[2], axe[1]], [axe[2], 0, -axe[0]], [-axe[1], axe[0], 0]])
    return np.eye(3) + math.sin(angle) * K + (1 - math.cos(angle)) * K @ K


def arc(a, b, secours):
    """Plus petite rotation qui amène la direction a sur b. Quand elles sont opposées, on tourne autour de « secours »."""
    a, b = n(a), n(b)
    c = float(np.clip(a @ b, -1, 1))
    axe = np.cross(a, b)
    s = np.linalg.norm(axe)
    if s < 0.12:  # presque alignées ou presque opposées : l'axe du produit vectoriel ne veut plus rien dire
        if c > 0:
            return np.eye(3) if s < 1e-9 else rot_axe(axe, math.asin(min(s, 1)))
        p = n(secours - (secours @ a) * a)
        base = rot_axe(p, math.pi)          # demi-tour autour de l'axe de secours
        reste = np.cross(base @ a, b)
        sr = np.linalg.norm(reste)
        return (rot_axe(reste, math.asin(min(sr, 1))) if sr > 1e-9 else np.eye(3)) @ base
    return rot_axe(axe, math.atan2(s, c))


def vers_quat(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, 0.25 * s]
    else:
        i = int(np.argmax(np.diag(R)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1e-12, 1 + R[i, i] - R[j, j] - R[k, k])) * 2
        q = [0, 0, 0, (R[k, j] - R[j, k]) / s]
        q[i] = 0.25 * s
        q[j] = (R[j, i] + R[i, j]) / s
        q[k] = (R[k, i] + R[i, k]) / s
    return np.array(q)


def de_quat(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def melange(A, B, t):
    """Passe de la rotation A à la rotation B (t de 0 à 1) par le plus court chemin."""
    if t <= 0:
        return A
    if t >= 1:
        return B
    qa, qb = vers_quat(A), vers_quat(B)
    d = float(qa @ qb)
    if d < 0:
        qb, d = -qb, -d
    if d > 0.9995:
        return de_quat(qa + t * (qb - qa))
    th = math.acos(d)
    return de_quat((math.sin((1 - t) * th) * qa + math.sin(t * th) * qb) / math.sin(th))


def repere(x=None, y=None, z=None, d_abord="x"):
    """Rotation à partir de deux directions approximatives ; celle nommée en premier est respectée exactement."""
    if d_abord == "x" and y is not None:
        x = n(x); y = n(y - (y @ x) * x); z = np.cross(x, y)
    elif d_abord == "y" and x is not None:
        y = n(y); x = n(x - (x @ y) * y); z = np.cross(x, y)
    elif d_abord == "x" and z is not None:
        x = n(x); z = n(z - (z @ x) * x); y = np.cross(z, x)
    else:
        y = n(y); z = n(z - (z @ y) * y); x = np.cross(y, z)
    return np.column_stack([x, y, z])


# ---------------------------------------------------------------- du corps suivi à l'avatar
BAS, AVANT = np.array([0.0, -1.0, 0.0]), np.array([0.0, 0.0, -1.0])


def membre(R_ref, haut, milieu, bas, sens, secours):
    """Deux segments d'un bras ou d'une jambe. sens = +1 : le coude plie vers l'avant ; -1 : le genou plie vers l'arrière."""
    d1, d2 = n(milieu - haut), n(bas - milieu)
    R1 = arc(R_ref @ BAS, d1, secours) @ R_ref
    pli = np.cross(d1, d2)
    s = np.linalg.norm(pli)
    if s > 0.15:  # membre plié : la charnière donne aussi la torsion du premier segment
        x = sens * pli / s
        R1p = repere(x=x, y=-d1, d_abord="y")
        R1 = melange(R1, R1p, min(1.0, (s - 0.15) / 0.25))
    R2 = arc(R1 @ BAS, d2, R1[:, 0]) @ R1
    return R1, R2


def poses_monde(P):
    """P : 33 points du corps dans le repère Roblox (mètres). Renvoie la rotation de chaque partie R15 dans le monde."""
    R = {"HumanoidRootPart": np.eye(3)}
    hm, em = (P[HG] + P[HD]) / 2, (P[EG] + P[ED]) / 2
    R["LowerTorso"] = repere(x=P[HD] - P[HG], y=em - hm, d_abord="x")
    R["UpperTorso"] = repere(x=P[ED] - P[EG], y=em - hm, d_abord="y")
    om = (P[OG] + P[OD]) / 2
    tete = repere(x=P[OD] - P[OG], z=-(P[NEZ] - om), d_abord="x")
    R["Head"] = melange(R["UpperTorso"], tete, 0.85)
    for cote, e, c, p, i, h, g, a, t, o in (("Left", EG, CG, PG, IG, HG, GG, AG, TG, OTG), ("Right", ED, CD, PD, ID, HD, GD, AD, TD, OTD)):
        ut, lt = R["UpperTorso"], R["LowerTorso"]
        R[cote + "UpperArm"], R[cote + "LowerArm"] = membre(ut, P[e], P[c], P[p], +1, ut[:, 2])
        la = R[cote + "LowerArm"]
        main = arc(la @ BAS, n(P[i] - P[p]), la[:, 0]) @ la
        R[cote + "Hand"] = melange(la, main, 0.5)
        R[cote + "UpperLeg"], R[cote + "LowerLeg"] = membre(lt, P[h], P[g], P[a], -1, lt[:, 0])
        ll = R[cote + "LowerLeg"]
        R[cote + "Foot"] = arc(ll @ AVANT, n(P[o] - P[t]), ll[:, 0]) @ ll
    return R


def transformations(Rm):
    """Rotation de chaque articulation (ce que Roblox appelle Transform) à partir des rotations dans le monde."""
    return {p: Rm[PARENT[p]].T @ Rm[p] for p in ORDRE}


def squelette(T, dy=0.0):
    """Positions des articulations (studs) à partir des Transform : sert à l'aperçu et aux contrôles."""
    Rm, pos = {"HumanoidRootPart": np.eye(3)}, {"HumanoidRootPart": np.zeros(3)}
    bouts = {}
    for p in ORDRE:
        par = PARENT[p]
        Rm[p] = Rm[par] @ T[p]
        pos[p] = pos[par] + Rm[par] @ (np.array(PIVOT[p], float) - np.array(PIVOT[par], float))
        if p == "LowerTorso":
            pos[p] = pos[p] + np.array([0, dy, 0])
        bouts[p] = pos[p] + Rm[p] @ (np.array(BOUT[p], float) - np.array(PIVOT[p], float))
    return pos, bouts, Rm


# ---------------------------------------------------------------- suivi du corps
def suivre(chemin, debut=0.0, fin=None, photo=False):
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    if not os.path.exists(MODELE):
        sys.exit("Le modèle de suivi du corps manque sur cette machine : lancer  bash installer.sh")
    mode = vision.RunningMode.IMAGE if photo else vision.RunningMode.VIDEO
    opt = vision.PoseLandmarkerOptions(base_options=mpt.BaseOptions(model_asset_path=MODELE), running_mode=mode, num_poses=1,
                                       min_pose_detection_confidence=0.4, min_pose_presence_confidence=0.4, min_tracking_confidence=0.4)
    monde, image, vis, temps, vues = [], [], [], [], []
    with vision.PoseLandmarker.create_from_options(opt) as suiveur:
        if photo:
            img = cv2.imread(chemin)
            if img is None:
                sys.exit("Image illisible : " + chemin)
            cadres, ips = [(0.0, img)], 1.0
        else:
            cap = cv2.VideoCapture(chemin)
            ips = cap.get(cv2.CAP_PROP_FPS) or 30.0
            if not cap.isOpened():
                sys.exit("Vidéo illisible : " + chemin)

            def lire():
                k = 0
                while True:
                    ok, img = cap.read()
                    if not ok:
                        break
                    t = k / ips
                    k += 1
                    if t < debut:
                        continue
                    if fin is not None and t > fin:
                        break
                    yield t, img
            cadres = lire()
        for t, img in cadres:
            rgb = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            r = suiveur.detect(rgb) if photo else suiveur.detect_for_video(rgb, int(round(t * 1000)))
            temps.append(t)
            vues.append(cv2.resize(img, (int(img.shape[1] * 360 / img.shape[0]) // 2 * 2, 360)))
            if r.pose_world_landmarks:
                w = r.pose_world_landmarks[0]
                monde.append([[-p.x, -p.y, p.z] for p in w])          # vers le repère Roblox : X droite de la personne, Y haut
                vis.append([p.visibility for p in w])
                image.append([[p.x, p.y] for p in r.pose_landmarks[0]])
            else:
                monde.append([[np.nan] * 3] * 33)
                vis.append([0.0] * 33)
                image.append([[np.nan] * 2] * 33)
    if not temps:
        sys.exit("Aucune image lue dans ce fichier.")
    return dict(t=np.array(temps) - temps[0], monde=np.array(monde, float), vis=np.array(vis, float), image=np.array(image, float), vues=vues, ips=ips)


def boucher(serie):
    """Remplit les images où le corps n'a pas été trouvé en glissant entre les voisines."""
    ok = ~np.isnan(serie[:, 0, 0])
    if ok.all() or not ok.any():
        return serie
    idx = np.arange(len(serie))
    plat = serie.reshape(len(serie), -1)
    for j in range(plat.shape[1]):
        plat[~ok, j] = np.interp(idx[~ok], idx[ok], plat[ok, j])
    return plat.reshape(serie.shape)


def lisser(serie, ips, force):
    """Retire le tremblement du suivi sans gommer les gestes rapides."""
    if force <= 0 or len(serie) < 7:
        return serie
    from scipy.signal import savgol_filter
    fen = int(round(ips * (0.12 + 0.38 * force))) | 1
    fen = max(5, min(fen, (len(serie) - 1) | 1))
    if fen > len(serie):
        return serie
    return savgol_filter(serie, fen, 2, axis=0, mode="nearest")


def _angle(a, b, c):
    u, v = a - b, c - b
    return np.degrees(np.arccos(np.clip((u * v).sum(-1) / (np.linalg.norm(u, axis=-1) * np.linalg.norm(v, axis=-1) + 1e-9), -1, 1)))


def corriger(P):
    """Deux défauts connus du suivi, corrigés avant le calcul des rotations (réglés sur un mannequin au mouvement connu).
    1. Un bras ou une jambe vu droit et à pleine longueur à l'image est droit et à plat : on efface la profondeur inventée
       (sinon les jambes d'une personne debout partent en arrière et les genoux plient).
    2. Le suivi tord les épaules dans un sens et le bassin dans l'autre : on ramène les deux vers leur moyenne."""
    P = P.copy()
    chaines = [(EG, CG, PG), (ED, CD, PD), (HG, GG, AG), (HD, GD, AD)]
    suite = {PG: (IG,), PD: (ID,), AG: (TG, OTG), AD: (TD, OTD)}
    if len(P) >= 5:
        for a, b, c in chaines:
            xy = P[:, :, :2]
            a2, a3 = _angle(xy[:, a], xy[:, b], xy[:, c]), _angle(P[:, a], P[:, b], P[:, c])
            l2 = np.linalg.norm(xy[:, c] - xy[:, a], axis=1)
            w = np.clip((a2 - 160) / 10, 0, 1) * np.clip((l2 / np.percentile(l2, 95) - 0.90) / 0.04, 0, 1) * (a3 > 125)
            w = np.convolve(w, np.ones(5) / 5, mode="same")
            for j in (b, c):
                delta = (P[:, a, 2] - P[:, j, 2]) * w
                for k in (j,) + suite.get(j, ()):
                    P[:, k, 2] += delta
    bas = [HG, HD, GG, GD, AG, AD, TG, TD, OTG, OTD]
    hauts = [i for i in range(33) if i not in bas]
    de, dh = P[:, ED] - P[:, EG], P[:, HD] - P[:, HG]
    tw = np.arctan2(-de[:, 2], de[:, 0]) - np.arctan2(-dh[:, 2], dh[:, 0])
    tw = (tw + np.pi) % (2 * np.pi) - np.pi
    if len(tw) >= 7:
        from scipy.signal import savgol_filter
        tw = savgol_filter(tw, 7, 2, mode="nearest")
    ce, ch = (P[:, EG] + P[:, ED]) / 2, (P[:, HG] + P[:, HD]) / 2
    for i in range(len(P)):
        Rh, Rb = rot_axe([0, 1, 0], -tw[i] / 2), rot_axe([0, 1, 0], tw[i] / 2)
        P[i, hauts] = (P[i, hauts] - ce[i]) @ Rh.T + ce[i]
        P[i, bas] = (P[i, bas] - ch[i]) @ Rb.T + ch[i]
    return P


def fabriquer(s, ips_sortie=24.0, lissage=0.5, boucle=False, garder_orientation=False):
    """Du suivi aux images clés : liste de (temps, Transform par partie, hauteur des hanches)."""
    ok = ~np.isnan(s["monde"][:, 0, 0])
    trouve = float(ok.mean())
    if trouve < 0.3:
        sys.exit("Je ne trouve une personne que sur %d %% des images : il faut une vidéo où elle est visible en entier." % round(trouve * 100))
    P = lisser(corriger(boucher(s["monde"].copy())), s["ips"], lissage)
    t = s["t"]
    if not garder_orientation:  # la personne regarde « devant » au début, quel que soit l'angle de la caméra
        k = max(1, min(len(P), int(s["ips"] * 0.3)))
        dr = n(np.nanmedian(P[:k, HD] - P[:k, HG], axis=0)) + n(np.nanmedian(P[:k, ED] - P[:k, EG], axis=0))
        lacet = math.atan2(-dr[2], dr[0])          # angle des lignes hanches + épaules autour de la verticale
        Ry = rot_axe([0, 1, 0], -lacet)
        P = P @ Ry.T
    # hauteur des hanches au-dessus du point le plus bas des pieds : donne les accroupis
    pieds = P[:, [AG, AD, TG, TD, OTG, OTD], 1].min(axis=1)
    hm = (P[:, HG, 1] + P[:, HD, 1]) / 2
    haut = hm - pieds
    ref = float(np.percentile(haut, 90))
    dy = (haut - ref) * (HAUTEUR_HANCHES / max(ref, 1e-6))
    dy = np.clip(dy, -1.6, 0.6)
    n_img = max(2, int(round(t[-1] * ips_sortie)) + 1) if len(t) > 1 else 2
    ts = np.linspace(0, t[-1] if len(t) > 1 else 1.0, n_img)
    cles = []
    for tk in ts:
        if len(t) > 1:
            Pk = np.stack([[np.interp(tk, t, P[:, i, j]) for j in range(3)] for i in range(33)])
            dk = float(np.interp(tk, t, dy))
        else:
            Pk, dk = P[0], 0.0
        cles.append((float(tk), transformations(poses_monde(Pk)), dk))
    if boucle and len(cles) > 8:  # la fin revient en douceur sur le début
        m = max(3, int(ips_sortie * 0.3))
        t0, T0, d0 = cles[0]
        for i in range(m):
            w = (i + 1) / m
            tk, Tk, dk = cles[-m + i]
            cles[-m + i] = (tk, {p: melange(Tk[p], T0[p], w) for p in ORDRE}, dk * (1 - w) + d0 * w)
    return cles, trouve


# ---------------------------------------------------------------- fichier Roblox
def _cf(R, pos=(0, 0, 0)):
    noms = ["R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"]
    return ("<CoordinateFrame name=\"CFrame\"><X>%.5f</X><Y>%.5f</Y><Z>%.5f</Z>" % tuple(pos)
            + "".join("<%s>%.6f</%s>" % (nm, v, nm) for nm, v in zip(noms, np.asarray(R).reshape(-1))) + "</CoordinateFrame>")


def ecrire(cles, chemin, nom="Animation", boucle=False, priorite=2):
    compteur = [0]

    def ref():
        compteur[0] += 1
        return "RBX%d" % compteur[0]
    enfants = {}
    for p in ORDRE:
        enfants.setdefault(PARENT[p], []).append(p)

    def pose(p, T, dy):
        R = T[p] if p in T else np.eye(3)
        pos = (0, dy, 0) if p == "LowerTorso" else (0, 0, 0)
        x = ("<Item class=\"Pose\" referent=\"%s\"><Properties><string name=\"Name\">%s</string>%s"
             "<token name=\"EasingDirection\">0</token><token name=\"EasingStyle\">0</token><float name=\"Weight\">1</float></Properties>" % (ref(), p, _cf(R, pos)))
        return x + "".join(pose(e, T, dy) for e in enfants.get(p, [])) + "</Item>"
    xml = ["<roblox xmlns:xmime=\"http://www.w3.org/2005/05/xmlmime\" xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" "
           "xsi:noNamespaceSchemaLocation=\"http://www.roblox.com/roblox.xsd\" version=\"4\">",
           "<Item class=\"KeyframeSequence\" referent=\"%s\"><Properties><string name=\"Name\">%s</string><bool name=\"Loop\">%s</bool>"
           "<token name=\"Priority\">%d</token><float name=\"AuthoredHipHeight\">%.2f</float></Properties>" % (ref(), nom, "true" if boucle else "false", priorite, HAUTEUR_HANCHES)]
    for tk, T, dy in cles:
        xml.append("<Item class=\"Keyframe\" referent=\"%s\"><Properties><string name=\"Name\">Keyframe</string><float name=\"Time\">%.4f</float></Properties>%s</Item>"
                   % (ref(), tk, pose("HumanoidRootPart", T, dy)))
    xml.append("</Item></roblox>")
    with open(chemin, "w") as f:
        f.write("\n".join(xml))


RELIRE = r'''
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local process = require("@lune/process")
local objets = roblox.deserializeModel(fs.readFile(process.args[1]))
local seq = objets[1]
assert(seq.ClassName == "KeyframeSequence", "ce fichier ne contient pas un KeyframeSequence")
local sortie = { nom = seq.Name, boucle = seq.Loop, cles = {} }
local function lire(pose, dans)
    local c = pose.CFrame
    dans[pose.Name] = { c:GetComponents() }
    for _, e in pose:GetChildren() do
        if e.ClassName == "Pose" then lire(e, dans) end
    end
end
for _, k in seq:GetChildren() do
    if k.ClassName == "Keyframe" then
        local poses = {}
        for _, p in k:GetChildren() do
            if p.ClassName == "Pose" then lire(p, poses) end
        end
        table.insert(sortie.cles, { t = k.Time, poses = poses })
    end
end
table.sort(sortie.cles, function(a, b) return a.t < b.t end)
fs.writeFile(process.args[2], serde.encode("json", sortie))
if process.args[3] then fs.writeFile(process.args[3], roblox.serializeModel(objets)) end
'''


def relire(chemin, binaire=None):
    """Relit le fichier avec Lune (le lecteur de fichiers Roblox) : preuve que Studio saura l'ouvrir."""
    with tempfile.TemporaryDirectory() as tmp:
        script, js = os.path.join(tmp, "relire.luau"), os.path.join(tmp, "anim.json")
        open(script, "w").write(RELIRE)
        r = subprocess.run([LUNE, "run", script, os.path.abspath(chemin), js] + ([os.path.abspath(binaire)] if binaire else []), capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("fichier Roblox refusé : " + (r.stderr or r.stdout).strip()[:300])
        d = json.load(open(js))
    cles = []
    for k in d["cles"]:
        T, dy = {}, 0.0
        for p, c in k["poses"].items():
            if p in PARENT:
                T[p] = np.array(c[3:12], float).reshape(3, 3)
                if p == "LowerTorso":
                    dy = c[1]
        for p in ORDRE:
            T.setdefault(p, np.eye(3))
        cles.append((k["t"], T, dy))
    return cles, d


# ---------------------------------------------------------------- aperçu
COULEUR = {"Head": (95, 200, 245), "UpperTorso": (200, 120, 40), "LowerTorso": (170, 100, 35), "Arm": (95, 200, 245), "Hand": (95, 200, 245),
           "Leg": (90, 160, 60), "Foot": (60, 110, 40)}


def dessiner(T, dy, taille=360, vue="face"):
    import cv2
    img = np.full((taille, taille, 3), (38, 34, 30), np.uint8)
    pos, bouts, Rm = squelette(T, dy)
    ech, cx, cy = taille / 7.4, taille / 2, taille * 0.44

    def ecran(p):
        x = -p[0] if vue == "face" else p[2]       # de face : comme dans la vidéo ; de profil : l'avatar regarde à gauche
        return int(cx + x * ech), int(cy - p[1] * ech)
    cv2.line(img, (0, ecran((0, -3.0, 0))[1] + 4), (taille, ecran((0, -3.0, 0))[1] + 4), (90, 84, 78), 1)
    prof = (lambda p: p[2]) if vue == "face" else (lambda p: -p[0])
    for p in sorted(ORDRE, key=lambda p: -prof((pos[p] + bouts[p]) / 2)):   # le plus loin d'abord
        cle = next(k for k in COULEUR if p.endswith(k))
        c = COULEUR[cle]
        if "Right" in p:
            c = tuple(int(v * 0.72) for v in c)
        a, b = ecran(pos[p]), ecran(bouts[p])
        ep = {"Head": 0.95, "UpperTorso": 1.7, "LowerTorso": 1.7, "Arm": 0.75, "Hand": 0.75, "Leg": 0.85, "Foot": 0.8}[cle]
        if p == "Head":
            centre = ecran((pos[p] + bouts[p]) / 2)
            cv2.circle(img, centre, int(0.62 * ech), c, -1, cv2.LINE_AA)
            nez = ecran((pos[p] + bouts[p]) / 2 + Rm[p] @ np.array([0, 0, -0.62]))
            cv2.circle(img, nez, max(2, int(0.13 * ech)), (30, 30, 200), -1, cv2.LINE_AA)
        else:
            cv2.line(img, a, b, c, max(2, int(ep * ech)), cv2.LINE_AA)
            cv2.line(img, a, b, tuple(int(v * 0.55) for v in c), 1, cv2.LINE_AA)
    cv2.putText(img, "face" if vue == "face" else "profil", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 230, 230), 1, cv2.LINE_AA)
    return img


LIENS = [(EG, ED), (EG, CG), (CG, PG), (ED, CD), (CD, PD), (EG, HG), (ED, HD), (HG, HD), (HG, GG), (GG, AG), (HD, GD), (GD, AD), (AG, OTG), (AD, OTD)]


def apercu(cles, chemin, s=None, ips=24.0):
    """Vidéo de contrôle : la vidéo d'origine avec le corps suivi, puis l'avatar R15 de face et de profil."""
    import cv2
    with tempfile.TemporaryDirectory() as tmp:
        brut = os.path.join(tmp, "a.mp4")
        ecr = None
        for tk, T, dy in cles:
            panneaux = []
            if s is not None:
                i = int(np.argmin(np.abs(s["t"] - tk)))
                v = s["vues"][i].copy()
                pts = s["image"][i]
                if not np.isnan(pts[0, 0]):
                    h, w = v.shape[:2]
                    for a, b in LIENS:
                        cv2.line(v, (int(pts[a, 0] * w), int(pts[a, 1] * h)), (int(pts[b, 0] * w), int(pts[b, 1] * h)), (60, 230, 60), 2, cv2.LINE_AA)
                panneaux.append(v)
            panneaux += [dessiner(T, dy, 360, "face"), dessiner(T, dy, 360, "profil")]
            img = np.hstack(panneaux)
            img = img[:, : img.shape[1] // 2 * 2]
            if ecr is None:
                ecr = cv2.VideoWriter(brut, cv2.VideoWriter_fourcc(*"mp4v"), ips, (img.shape[1], img.shape[0]))
            ecr.write(img)
        ecr.release()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", brut, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", chemin], check=True)


def controle(cles):
    """Mesures sur l'animation finie : tremblement (à-coups d'une image à l'autre) et pieds sous le sol."""
    P = []
    for _, T, dy in cles:
        pos, bouts, _ = squelette(T, dy)
        P.append([bouts[p] for p in ORDRE])
    P = np.array(P)
    if len(P) < 4:
        return dict(tremblement=0.0, bas=float(P[..., 1].min()))
    acc = P[2:] - 2 * P[1:-1] + P[:-2]
    vit = P[1:] - P[:-1]
    trembl = float(np.median(np.linalg.norm(acc, axis=2)) / (np.median(np.linalg.norm(vit, axis=2)) + 1e-3))
    return dict(tremblement=trembl, bas=float(P[..., 1].min()))


NOTICE = """Animation R15 « {nom} » : {duree} s, {n} images clés{boucle}.

Dans Roblox Studio :
1. Glisser le fichier {fichier} dans la fenêtre 3D : un objet « {nom} » (KeyframeSequence) apparaît dans l'Explorateur.
2. Pour la voir tout de suite sur un avatar R15, sans rien envoyer (barre de commandes de Studio) :
     local seq = workspace:FindFirstChild("{nom}", true)
     local id = game:GetService("AnimationClipProvider"):RegisterAnimationClip(seq)
     local anim = Instance.new("Animation"); anim.AnimationId = id
     workspace.Rig.Humanoid.Animator:LoadAnimation(anim):Play()   -- « Rig » = le nom de l'avatar d'essai
   Ce numéro ne marche que dans Studio.
3. Pour le jeu publié : l'ouvrir dans l'Éditeur d'animation sur un avatar R15, bouton « … » > Publish to Roblox.
   Roblox donne alors le vrai numéro de l'animation, à mettre dans un objet Animation du jeu.
   Cet envoi passe par la modération de ton compte : c'est toi qui le fais.
"""


def cmd_video(a, photo=False):
    s = suivre(a.chemin, 0.0 if photo else a.debut, None if photo else a.fin, photo=photo)
    cles, trouve = fabriquer(s, a.ips, 0.0 if photo else a.lissage, (not photo) and a.boucle, a.garder_orientation)
    if photo:
        cles = [(0.0, cles[0][1], cles[0][2]), (1.0, cles[0][1], cles[0][2])]
    base = os.path.splitext(a.sortie or a.chemin)[0]
    nom = a.nom or os.path.basename(base)
    ecrire(cles, base + ".rbxmx", nom, (not photo) and a.boucle, {"repos": 0, "deplacement": 1, "action": 2}[a.priorite])
    relues, _ = relire(base + ".rbxmx", base + ".rbxm")
    ecart_max = max(float(np.abs(T[p] - T2[p]).max()) for (_, T, _), (_, T2, _) in zip(cles, relues) for p in ORDRE)
    apercu(relues, base + "_apercu.mp4", s, a.ips if not photo else 2)
    c = controle(relues)
    open(base + "_notice.txt", "w").write(NOTICE.format(nom=nom, duree=("%.1f" % cles[-1][0]).replace(".", ","), n=len(cles),
                                                         boucle=", en boucle" if (not photo and a.boucle) else "", fichier=os.path.basename(base) + ".rbxm"))
    print("%s.rbxm : %s s, %d images clés, 15 parties R15. Personne trouvée sur %d %% des images." % (os.path.basename(base), ("%.1f" % cles[-1][0]).replace(".", ","), len(cles), round(trouve * 100)))
    print("  relu par le lecteur de fichiers Roblox : %d images clés, écart %.5f (fichier fidèle)." % (len(relues), ecart_max))
    if not photo:
        avis = "mouvement fluide" if c["tremblement"] < 0.9 else "un peu de tremblement : relancer avec --lissage 0.8" if c["tremblement"] < 1.4 else "tremblement net : vidéo trop floue ou personne trop petite"
        print("  fluidité : %s (indice %.2f)." % (avis, c["tremblement"]))
    print("  aperçu : %s_apercu.mp4   notice : %s_notice.txt" % (base, base))


def cmd_apercu(a):
    cles, d = relire(a.chemin)
    sortie = a.sortie or os.path.splitext(a.chemin)[0] + "_apercu.mp4"
    if len(cles) < 2:
        sys.exit("Cette animation n'a qu'une image clé.")
    pas = 1 / 24.0
    dense, ts = [], np.arange(0, cles[-1][0] + 1e-6, pas)
    tk = np.array([c[0] for c in cles])
    for t in ts:  # Roblox glisse entre les images clés : on fait pareil
        i = int(np.clip(np.searchsorted(tk, t) - 1, 0, len(cles) - 2))
        w = (t - tk[i]) / max(tk[i + 1] - tk[i], 1e-6)
        dense.append((float(t), {p: melange(cles[i][1][p], cles[i + 1][1][p], float(np.clip(w, 0, 1))) for p in ORDRE}, cles[i][2] * (1 - w) + cles[i + 1][2] * w))
    apercu(dense, sortie, None, 24.0)
    print("%s : « %s », %s s, %d images clés. Aperçu : %s" % (os.path.basename(a.chemin), d["nom"], ("%.1f" % cles[-1][0]).replace(".", ","), len(cles), sortie))


def main():
    if not os.environ.get("OIA_POSE"):
        if not os.path.exists(POSE_PY):
            sys.exit("Le suivi du corps n'est pas installé sur cette machine : lancer  bash installer.sh")
        os.environ["OIA_POSE"] = "1"
        os.execv(POSE_PY, [POSE_PY, os.path.abspath(__file__)] + sys.argv[1:])
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="commande", required=True)
    for nom in ("video", "photo"):
        q = sp.add_parser(nom)
        q.add_argument("chemin")
        q.add_argument("--sortie", default="", help="nom des fichiers produits, sans extension")
        q.add_argument("--nom", default="", help="nom de l'animation dans Studio")
        q.add_argument("--ips", type=float, default=24.0, help="images clés par seconde (24 par défaut)")
        q.add_argument("--priorite", default="action", choices=["repos", "deplacement", "action"])
        q.add_argument("--garder-orientation", action="store_true", help="ne pas tourner la personne face à l'avant au début")
        if nom == "video":
            q.add_argument("--debut", type=float, default=0.0, help="seconde où commencer")
            q.add_argument("--fin", type=float, default=None, help="seconde où finir")
            q.add_argument("--boucle", action="store_true", help="animation qui se répète sans à-coup (marche, repos)")
            q.add_argument("--lissage", type=float, default=0.5, help="0 = aucun, 1 = très lisse")
        q.set_defaults(f=(lambda a, ph=(nom == "photo"): cmd_video(a, ph)))
    q = sp.add_parser("apercu")
    q.add_argument("chemin")
    q.add_argument("--sortie", default="")
    q.set_defaults(f=cmd_apercu)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
