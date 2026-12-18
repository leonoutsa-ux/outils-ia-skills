#!/usr/bin/env python3
"""Des yeux pour les interfaces de jeu : une capture d'écran → mesures, image annotée, avis en français, note sur 100.

  interface.py capture.png                      avis + planche annotée (/tmp/oia_yeux)
  interface.py capture.png --ia                 + deuxième avis d'une IA d'image (Qwen3-VL 2B, ~1 min)
  interface.py a.png b.png c.png                plusieurs captures d'un coup
  interface.py capture.png --json               chiffres seulement
  interface.py capture.png --ecran 390          hauteur de l'écran cible en points (390 = téléphone tenu en largeur)

Ce qu'il mesure :
  - chaque texte (lu par RapidOCR) : sa taille une fois sur téléphone, son contraste (règle WCAG), le fond derrière
    (uni ou chargé), s'il est coupé par « ... », les mots anglais dans une interface française ;
  - les boutons ronds : taille du doigt (44 points minimum), alignement, écarts réguliers, rayons égaux ;
  - les colonnes de texte presque alignées (2 à 10 pixels d'écart : l'œil le voit, ça fait amateur) ;
  - les éléments collés au bord (encoche, coins arrondis des téléphones) ;
  - la zone du joueur au centre : combien l'interface la cache ;
  - la quantité de texte, le nombre de tailles de texte, le nombre de couleurs vives ;
  - la ressemblance avec la palette de la charte Ruin Seas, et l'écart avec le barème tiré des jeux de référence.
Les seuils viennent des règles publiques (WCAG 2.2, Apple HIG, Material) et d'essais sur des captures abîmées exprès.
"""
import argparse, json, os, re, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import cv2
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oeil_commun import (luminance, ratio_contraste, teinte_groupes, police, ecrire_planche, demander_ia, verdict,
                         CHARTE_RUIN_SEAS, hex_rgb, lab, charger_bareme)

MOTS_ANGLAIS = {"back", "level", "shop", "inventory", "settings", "play", "quest", "quests", "health", "energy", "close",
                "buy", "sell", "equip", "unequip", "upgrade", "claim", "reward", "rewards", "daily", "store", "menu", "map",
                "crew", "stats", "skills", "skill", "ship", "boat", "fruit", "fruits", "loading", "cooldown", "ready",
                "the", "and", "your", "you", "of", "to", "with", "free", "new", "lvl", "xp", "hp", "misc", "craft"}
_OCR = {}


def lire_textes(rgb):
    from rapidocr_onnxruntime import RapidOCR
    if "o" not in _OCR:
        _OCR["o"] = RapidOCR()
    h, w = rgb.shape[:2]
    f = 2.0 if h < 1100 else 1.0                                 # agrandir aide à lire les petits textes
    big = cv2.resize(rgb, (int(w * f), int(h * f)), interpolation=cv2.INTER_CUBIC) if f != 1 else rgb
    res, _ = _OCR["o"](cv2.cvtColor(big, cv2.COLOR_RGB2BGR))
    out = []
    for boite, txt, conf in (res or []):
        b = np.array(boite, float) / f
        x0, y0 = b[:, 0].min(), b[:, 1].min(); x1, y1 = b[:, 0].max(), b[:, 1].max()
        if conf < 0.5 or len(txt.strip()) == 0 or (y1 - y0) < 4:
            continue
        out.append({"texte": txt.strip(), "conf": float(conf), "x0": int(x0), "y0": int(y0), "x1": int(np.ceil(x1)), "y1": int(np.ceil(y1))})
    return out


def contraste_boite(rgb, t):
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = max(0, t["x0"] - 2), max(0, t["y0"] - 2), min(w, t["x1"] + 2), min(h, t["y1"] + 2)
    crop = rgb[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
    if len(crop) < 20: return None
    L = luminance(crop)
    l8 = np.clip(L ** (1 / 2.2) * 255, 0, 255).astype(np.uint8)
    thr, _ = cv2.threshold(l8.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    a = l8 > thr
    if a.sum() == 0 or (~a).sum() == 0: return {"ratio": 1.0, "fond_charge": 0.0}
    texte_clair = a.mean() < 0.5                             # le texte est la classe minoritaire
    tx, fd = (L[a], L[~a]) if texte_clair else (L[~a], L[a])
    # cœur des lettres (pas leurs bords adoucis par le lissage ou la compression vidéo) contre le fond
    coeur = float(np.percentile(tx, 80 if texte_clair else 20))
    r = ratio_contraste(coeur, float(np.median(fd)))
    fond_std = float(np.std(np.clip(fd, 0, 1) ** (1 / 2.2)))
    return {"ratio": round(r, 2), "fond_charge": round(fond_std, 3), "texte_clair": bool(texte_clair),
            "couleur_texte": [int(v) for v in np.median(crop[(a if texte_clair else ~a)], axis=0)],
            "couleur_fond": [int(v) for v in np.median(crop[(~a if texte_clair else a)], axis=0)]}


def cercles(rgb):
    h, w = rgb.shape[:2]
    g = cv2.medianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), 5)
    c = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, dp=1.2, minDist=h * 0.04, param1=120, param2=42,
                         minRadius=int(h * 0.018), maxRadius=int(h * 0.075))
    out = []
    if c is None: return out
    for x, y, r in c[0]:
        x, y, r = int(x), int(y), int(r)
        # un vrai bouton : un anneau net tout autour (bord présent sur la plupart des angles)
        ang = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        ed = cv2.Canny(g, 60, 160)
        hits = 0
        for a in ang:
            ok = False
            for dr in (-2, -1, 0, 1, 2):
                xx, yy = int(x + (r + dr) * np.cos(a)), int(y + (r + dr) * np.sin(a))
                if 0 <= xx < w and 0 <= yy < h and ed[yy, xx]: ok = True; break
            hits += ok
        if hits / len(ang) < 0.70:
            continue
        # contraste de l'anneau : un bouton se détache de ce qui l'entoure (un pavé du sol, non)
        m_in = np.zeros((h, w), np.uint8); cv2.circle(m_in, (x, y), max(1, int(r * 0.85)), 1, -1)
        m_out = np.zeros((h, w), np.uint8); cv2.circle(m_out, (x, y), int(r * 1.35), 1, -1); m_out[m_in > 0] = 0
        gi, go = g[m_in > 0].astype(float), g[m_out > 0].astype(float)
        if len(gi) == 0 or len(go) == 0: continue
        sep = abs(gi.mean() - go.mean()) / (gi.std() + go.std() + 1)
        if sep < 0.35 and hits / len(ang) < 0.85:
            continue
        out.append({"x": x, "y": y, "r": r, "anneau": round(hits / len(ang), 2), "sep": round(float(sep), 2)})
    # doublons (deux cercles pour le même bouton)
    gard = []
    for c in sorted(out, key=lambda c: -c["anneau"]):
        if all(np.hypot(c["x"] - o["x"], c["y"] - o["y"]) > 0.6 * max(c["r"], o["r"]) for o in gard):
            gard.append(c)
    return gard


def panneaux(rgb):
    """Panneaux d'interface : rectangles nets, unis à l'intérieur (parchemin, cadres, fenêtres)."""
    H, W = rgb.shape[:2]
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    e = cv2.dilate(cv2.Canny(g, 60, 160), np.ones((3, 3), np.uint8))
    cs, _ = cv2.findContours(e, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in cs:
        x, y, w, h = cv2.boundingRect(c)
        if not (0.006 * W * H < w * h < 0.35 * W * H) or min(w, h) < 0.04 * H: continue
        if cv2.contourArea(c) < 0.80 * w * h: continue
        inter = rgb[y + h // 6:y + h - h // 6, x + w // 6:x + w - w // 6]
        if inter.size == 0 or inter.reshape(-1, 3).std(axis=0).mean() > 30: continue
        if any(abs(x - a) < 8 and abs(y - b) < 8 and abs(w - c2) < 16 for a, b, c2, _ in out): continue
        out.append((x, y, w, h))
    return out


def rangees(cs):
    """Regroupe les boutons ronds en rangées (même rayon, même hauteur)."""
    cs = sorted(cs, key=lambda c: c["x"]); rows = []
    for c in cs:
        for row in rows:
            m = row[0]
            if abs(c["r"] - m["r"]) <= 0.2 * m["r"] and abs(c["y"] - m["y"]) <= 0.6 * m["r"] and c["x"] - row[-1]["x"] <= 5.5 * m["r"]:
                row.append(c); break
        else:
            rows.append([c])
    return [r for r in rows if len(r) >= 2]


def analyser(chemin, ecran=390.0, ia=False, dossier="/tmp/oia_yeux"):
    t0 = time.time()
    rgb = np.array(Image.open(chemin).convert("RGB"))
    H, W = rgb.shape[:2]
    pt = ecran / H                                          # 1 pixel de la capture = pt points sur le téléphone
    textes = lire_textes(rgb)
    probs = []   # (gravité, catégorie, message, boite)

    tailles = []
    for t in textes:
        # boîte d'un texte en minuscules ≈ 1,2 fois la taille de police ; en MAJUSCULES/chiffres seulement ≈ 0,8 fois
        maj = not any(ch.islower() for ch in t["texte"])
        t["taille_pt"] = round((t["y1"] - t["y0"]) * (1.2 if maj else 0.82) * pt, 1)
        c = contraste_boite(rgb, t); t.update(c or {})
        tailles.append(t["taille_pt"])
        nom = f"« {t['texte'][:28]} »"
        if t["taille_pt"] < 8.5:
            probs.append((3, "taille", f"{nom} : {t['taille_pt']} pt sur téléphone, illisible (11 pt minimum)", t))
        elif t["taille_pt"] < 10.5:
            probs.append((2, "taille", f"{nom} : {t['taille_pt']} pt sur téléphone, trop petit (11 pt minimum)", t))
        r = t.get("ratio", 21)
        grand = t["taille_pt"] >= 14
        lim = 3.0 if grand else 4.5
        if r < lim * 0.67:
            probs.append((3, "contraste", f"{nom} : contraste {r}:1, se lit très mal (il faut {lim}:1)", t))
        elif r < lim:
            probs.append((2 if r < lim * 0.9 else 1, "contraste", f"{nom} : contraste {r}:1, un peu faible (il faut {lim}:1)", t))
        if t.get("fond_charge", 0) > 0.16 and r < 7:
            probs.append((1, "fond", f"{nom} : posé sur un fond chargé (décor qui bouge derrière) : ajouter un contour ou un panneau", t))
        if re.search(r"(\.\.\.?|…)\s*\)?$", t["texte"]):
            probs.append((2, "coupe", f"{nom} : texte coupé par « ... » : raccourcir ou élargir la case", t))
        mots = re.findall(r"[A-Za-zÀ-ÿ]+", t["texte"].lower())
        ang = [m for m in mots if m in MOTS_ANGLAIS]
        if ang:
            probs.append((1, "langue", f"{nom} : mot anglais dans une interface française ({', '.join(ang)})", t))

    # tailles de texte : combien de familles
    fam = []
    for s in sorted(tailles):
        if not fam or s > fam[-1][0] * 1.18: fam.append([s])
        else: fam[-1].append(s)
    nb_tailles = len([f for f in fam if len(f) >= 1])
    if nb_tailles > 4:
        probs.append((2, "tailles", f"{nb_tailles} tailles de texte différentes : en garder 3 ou 4 (titre, normal, petit)", None))

    # quantité de texte
    nb_car = sum(len(t["texte"]) for t in textes)
    mots_eq = round(nb_car / 6)
    if mots_eq > 45:
        probs.append((2, "volume", f"environ {mots_eq} mots à l'écran : trop pour un téléphone (viser moins de 25 en jeu)", None))

    # boutons ronds
    cs = cercles(rgb)
    for c in cs:
        c["diam_pt"] = round(2 * c["r"] * pt, 1)
    petits = [c for c in cs if c["diam_pt"] < 44]
    if petits:
        g = 3 if any(c["diam_pt"] < 32 for c in petits) else 2
        probs.append((g, "doigt", f"{len(petits)} bouton(s) rond(s) sous 44 points (le plus petit : {min(c['diam_pt'] for c in petits)} pt) : trop petits pour un doigt", None))
    rows = rangees(cs)
    for row in rows:
        ys = [c["y"] for c in row]; rs = [c["r"] for c in row]; xs = [c["x"] for c in row]
        if len(row) < 3: gaps = np.array([1.0, 1.0])
        else: gaps = np.diff(xs).astype(float)
        g0 = np.min(gaps)                                   # un bouton non vu fait un écart double : ce n'est pas une irrégularité
        gaps = np.array([g / round(g / g0) if round(g / g0) >= 2 and abs(g / g0 - round(g / g0)) < 0.15 else g for g in gaps])
        dy = max(ys) - min(ys); dr = (max(rs) - min(rs)) / np.mean(rs); cv = float(np.std(gaps) / max(1, np.mean(gaps)))
        if max(6, 0.12 * np.mean(rs)) < dy <= 0.6 * np.mean(rs):
            probs.append((2, "alignement", f"rangée de {len(row)} boutons pas à la même hauteur ({dy} px d'écart)", None))
        if cv > 0.09:
            probs.append((1, "alignement", f"rangée de {len(row)} boutons : écarts irréguliers ({int(cv * 100)} %)", None))
        if dr > 0.14 and len(row) >= 3:
            probs.append((1, "alignement", f"rangée de {len(row)} boutons : tailles inégales ({int(dr * 100)} %)", None))

    # colonnes de texte presque alignées
    vus = set()
    for i, a in enumerate(textes):
        for j, b in enumerate(textes):
            if j <= i: continue
            hl = max(a["y1"] - a["y0"], b["y1"] - b["y0"])
            if abs(a["y0"] - b["y0"]) < hl * 1.0 or abs(a["y0"] - b["y0"]) > hl * 3.5: continue   # empilés l'un sous l'autre
            if min(a["x1"], b["x1"]) < max(a["x0"], b["x0"]) - hl: continue                         # se chevauchent en largeur
            d = min(abs(a["x0"] - b["x0"]), abs(a["x1"] - b["x1"]), abs((a["x0"] + a["x1"]) / 2 - (b["x0"] + b["x1"]) / 2))
            k = H / 1080                                                        # 5 px à 1080p = moins de 2 pt : invisible
            if 6 * k <= d <= min(16 * k, hl * 0.6):
                cle = (min(a["x0"], b["x0"]) // 20, min(a["y0"], b["y0"]) // 40)
                if cle in vus: continue
                vus.add(cle)
                probs.append((1, "alignement", f"« {a['texte'][:16]} » et « {b['texte'][:16]} » presque alignés ({int(d)} px) : aligner pile", a))

    # bords d'écran
    marge_x, marge_y = W * 0.012, H * 0.012
    for t in textes:
        if t["x0"] < marge_x or t["x1"] > W - marge_x or t["y0"] < marge_y or t["y1"] > H - marge_y:
            probs.append((1, "bord", f"« {t['texte'][:20]} » collé au bord : caché par l'encoche ou les coins du téléphone", t))
    nb_bord = sum(1 for c in cs if c["x"] - c["r"] < marge_x or c["x"] + c["r"] > W - marge_x or c["y"] - c["r"] < marge_y or c["y"] + c["r"] > H - marge_y)
    if nb_bord:
        probs.append((1, "bord", f"{nb_bord} bouton(s) rond(s) touchent le bord de l'écran", None))

    # zone du joueur
    zx0, zx1, zy0, zy1 = int(W * 0.35), int(W * 0.65), int(H * 0.30), int(H * 0.75)
    masque = np.zeros((H, W), bool)
    for t in textes: masque[t["y0"]:t["y1"], t["x0"]:t["x1"]] = True
    for c in cs: cv2.circle(masque.view(np.uint8), (c["x"], c["y"]), c["r"], 1, -1)
    pans = panneaux(rgb)
    for (x, y, w, h) in pans: masque[y:y + h, x:x + w] = True
    centre = float(masque[zy0:zy1, zx0:zx1].mean())
    if centre > 0.06:
        probs.append((2 if centre > 0.12 else 1, "centre", f"l'interface couvre {int(centre * 100)} % de la zone du joueur au centre", None))

    # couleurs de l'interface (autour des textes et des boutons)
    zone = np.zeros((H, W), np.uint8)
    for t in textes: cv2.rectangle(zone, (t["x0"] - 4, t["y0"] - 4), (t["x1"] + 4, t["y1"] + 4), 1, -1)
    for c in cs: cv2.circle(zone, (c["x"], c["y"]), c["r"] + 3, 1, -1)
    px = rgb[zone.astype(bool)]
    groupes, neutres = teinte_groupes(px, seuil_part=0.08)
    if len(groupes) > 4:
        probs.append((2, "couleurs", f"{len(groupes)} couleurs vives dans l'interface ({', '.join(g[0] for g in groupes)}) : en garder 2 ou 3", None))
    charte = None
    if len(px) > 200:
        pal = lab(np.array([[hex_rgb(v) for v in CHARTE_RUIN_SEAS.values()] + [[40, 28, 18], [245, 240, 225]]], np.uint8))[0]
        L = lab(px.reshape(1, -1, 3))[0][::7]
        d = np.min(np.linalg.norm(L[:, None, :] - pal[None, :, :], axis=2), axis=1)
        charte = round(float((d < 18).mean()), 2)

    # note
    poids = {"taille": (5, 25), "contraste": (5, 25), "fond": (2, 8), "coupe": (4, 8), "langue": (2, 6), "tailles": (6, 6),
             "volume": (8, 8), "doigt": (8, 12), "alignement": (4, 14), "bord": (3, 9), "centre": (8, 12), "couleurs": (6, 6)}
    note = 100.0
    for cat, (p, mx) in poids.items():
        tot = sum(p * (1.6 if g == 3 else 1 if g == 2 else 0.6) for g, c, _, _ in probs if c == cat)
        note -= min(tot, mx)
    note = int(round(max(0, note)))
    if any(g == 3 for g, _, _, _ in probs): note = min(note, 59)
    elif any(g == 2 for g, _, _, _ in probs): note = min(note, 79)

    vide_ui = len(textes) == 0 and len(cs) == 0 and not probs
    res = {"fichier": chemin, "taille": [W, H], "points_par_pixel": round(pt, 3), "note": None if vide_ui else note,
           "avis": "AUCUNE INTERFACE VUE (rien à juger)" if vide_ui else verdict(note),
           "textes": len(textes), "mots_environ": mots_eq, "tailles_de_texte": nb_tailles, "boutons_ronds": len(cs),
           "centre_couvert": round(centre, 3), "couleurs_vives": [g[0] for g in groupes], "proche_charte": charte,
           "problemes": [{"gravite": g, "type": c, "message": m} for g, c, m, _ in sorted(probs, key=lambda p: -p[0])],
           "detail_textes": textes, "detail_boutons": cs, "secondes": None}

    # planche annotée
    os.makedirs(dossier, exist_ok=True)
    im = Image.fromarray(rgb).convert("RGB"); d = ImageDraw.Draw(im)
    f = police(max(11, H // 55))
    lw = max(2, H // 300)
    mauvais = {id(b): g for g, c, m, b in probs if b is not None}
    for t in textes:
        g = mauvais.get(id(t), 0)
        col = (255, 60, 60) if g == 3 else (255, 170, 0) if g == 2 else (120, 230, 120)
        d.rectangle([t["x0"], t["y0"], t["x1"], t["y1"]], outline=col, width=lw)
        d.text((t["x0"], max(0, t["y0"] - f.size - 2)), f"{t['taille_pt']}pt {t.get('ratio', '?')}:1", font=f, fill=col,
               stroke_width=2, stroke_fill=(0, 0, 0))
    for c in cs:
        col = (255, 60, 60) if c["diam_pt"] < 32 else (255, 170, 0) if c["diam_pt"] < 44 else (90, 200, 255)
        d.ellipse([c["x"] - c["r"], c["y"] - c["r"], c["x"] + c["r"], c["y"] + c["r"]], outline=col, width=lw)
        d.text((c["x"] - c["r"], c["y"] + c["r"] + 2), f"{c['diam_pt']}pt", font=f, fill=col, stroke_width=2, stroke_fill=(0, 0, 0))
    d.rectangle([zx0, zy0, zx1, zy1], outline=(255, 255, 255), width=max(1, lw // 2))
    lignes = [f"Note {note}/100 : {verdict(note)}   ·   {len(textes)} textes, ~{mots_eq} mots, {nb_tailles} tailles, "
              f"{len(cs)} boutons ronds, centre couvert {int(centre * 100)} %, couleurs vives : {', '.join(g[0] for g in groupes) or 'aucune'}"
              + (f", proche de la charte : {int(charte * 100)} %" if charte is not None else "")]
    for g, c, m, _ in sorted(probs, key=lambda p: -p[0])[:14]:
        lignes.append(("✗ " if g == 3 else "! " if g == 2 else "· ") + m)
    base = os.path.splitext(os.path.basename(chemin))[0]
    res["planche"] = ecrire_planche(im, os.path.join(dossier, f"{base}_interface.png"), f"Interface : {os.path.basename(chemin)}", lignes)

    if ia:
        res["ia"] = demander_ia(rgb, "Tu es directeur artistique d'interfaces de jeux mobiles. Regarde cette capture de jeu. "
                                     "Donne en français les 4 défauts les plus graves de l'interface (lisibilité sur téléphone, contraste, "
                                     "alignement, encombrement, cohérence du style), chacun avec l'endroit à l'écran et une correction concrète. "
                                     "Ne parle pas du décor 3D. Sois bref et précis.")
    res["secondes"] = round(time.time() - t0, 1)
    return res


def regrouper(problemes, seuil=3):
    """Quand un même défaut touche beaucoup de textes, une ligne qui les cite tous."""
    out, paquets = [], {}
    for p in problemes:
        m = re.match(r"« (.*?) » : (.*)", p["message"])
        if m:
            cle = (p["gravite"], p["type"], re.sub(r"[0-9.]+", "#", m.group(2).split(",")[0]))
            paquets.setdefault(cle, []).append((m.group(1), m.group(2)))
        else:
            out.append(p)
    titres = {("taille", 3): "illisibles sur téléphone (sous 8,5 pt ; viser 11 pt et plus)",
              ("taille", 2): "trop petits sur téléphone (sous 10,5 pt ; viser 11 pt et plus)",
              ("contraste", 3): "se lisent très mal (contraste sous 3:1 ; il faut 4,5:1)",
              ("contraste", 2): "un peu pâles (contraste sous 4,5:1)",
              ("fond", 1): "posés sur un décor chargé (ajouter un contour sombre ou un panneau)",
              ("bord", 1): "collés au bord de l'écran (encoche, coins arrondis)"}
    for (g, t, _), items in paquets.items():
        if len(items) >= seuil and (t, g) in titres:
            noms = ", ".join(f"« {n} »" for n, _ in items[:8]) + (" …" if len(items) > 8 else "")
            out.append({"gravite": g, "type": t, "message": f"{len(items)} textes {titres[(t, g)]} : {noms}"})
        else:
            out += [{"gravite": g, "type": t, "message": f"« {n} » : {m}"} for n, m in items]
    return sorted(out, key=lambda p: -p["gravite"])


def afficher(r):
    print(f"\n=== {r['fichier']}  ({r['taille'][0]}x{r['taille'][1]}, 1 px = {r['points_par_pixel']} pt sur téléphone)")
    if r['note'] is None:
        print(f"PAS DE NOTE : {r['avis']}")
        print(f"Planche annotée : {r['planche']}   ({r['secondes']} s)")
        return
    print(f"NOTE {r['note']}/100 : {r['avis']}")
    print(f"{r['textes']} textes (~{r['mots_environ']} mots), {r['tailles_de_texte']} tailles, {r['boutons_ronds']} boutons ronds, "
          f"centre couvert {int(r['centre_couvert'] * 100)} %, couleurs vives : {', '.join(r['couleurs_vives']) or 'aucune'}"
          + (f", proche de la charte Ruin Seas : {int(r['proche_charte'] * 100)} %" if r['proche_charte'] is not None else ""))
    b = charger_bareme().get("interface")
    if b:
        print(f"Barème des jeux de référence ({b['source']}) : {b['textes']} textes, ~{b['mots']} mots, {b['tailles']} tailles, "
              f"centre couvert {b['centre']} %, contraste médian {b['contraste']}:1, texte médian {b.get('taille_texte_pt', '?')} pt, note {b.get('note', '?')}/100")
        tps = [t["taille_pt"] for t in r["detail_textes"]]; cts = [t["ratio"] for t in r["detail_textes"] if t.get("ratio")]
        if tps and cts:
            print(f"Cette capture : texte médian {np.median(tps):.1f} pt, contraste médian {np.median(cts):.1f}:1"
                  + ("  → plus lisible que la référence" if np.median(cts) > b['contraste'] and np.median(tps) >= b.get('taille_texte_pt', 0) else ""))
    if r["problemes"]:
        print("À corriger :")
        for p in regrouper(r["problemes"]):
            print(("  ✗ " if p["gravite"] == 3 else "  ! " if p["gravite"] == 2 else "  · ") + p["message"])
    else:
        print("Rien à corriger dans ce que je sais mesurer.")
    if r.get("ia"):
        print("Deuxième avis (IA d'image Qwen3-VL 2B, à vérifier sur la planche) :\n" + r["ia"])
    print(f"Planche annotée : {r['planche']}   ({r['secondes']} s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captures", nargs="+")
    ap.add_argument("--ecran", type=float, default=390.0, help="hauteur de l'écran cible en points (390 : téléphone en largeur ; 820 : tablette ; 0 : pas de conversion)")
    ap.add_argument("--ia", action="store_true", help="ajouter l'avis de l'IA d'image (~1 min par capture)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--dossier", default="/tmp/oia_yeux")
    a = ap.parse_args()
    tous = []
    for c in a.captures:
        h = Image.open(c).height
        r = analyser(c, a.ecran if a.ecran > 0 else h, a.ia, a.dossier)
        tous.append(r)
        if not a.json: afficher(r)
    if a.json:
        for r in tous: r.pop("detail_textes", None); r.pop("detail_boutons", None)
        print(json.dumps(tous, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
