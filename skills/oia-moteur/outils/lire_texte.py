#!/usr/bin/env python3
"""Lit tout le texte d'une capture d'écran ou d'une vidéo (jeu, Short, fenêtre d'erreurs).

  lire_texte.py capture.png                      -> chaque texte avec sa place et sa taille
  lire_texte.py capture.png --ia                 -> accents et lettres corrigés par l'IA d'image (plus lent)
  lire_texte.py partie.mp4 --pas 2               -> une image toutes les 2 s, textes horodatés sans doublons
  lire_texte.py captures/ --table LocalizationTable.csv
                                                 -> signale les textes du jeu absents de la table de traduction

Lecture : RapidOCR (modèles PP-OCR, licence Apache 2.0). Correction : Qwen3-VL 2B (Apache 2.0).
Tout tourne sur le processeur. Sorties : textes.txt et textes.json dans le dossier choisi.
"""
import argparse, csv, difflib, glob, json, os, re, subprocess, sys, unicodedata

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
_OCR = {}
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def ocr(rgb):
    import cv2
    from rapidocr_onnxruntime import RapidOCR
    if "o" not in _OCR:
        _OCR["o"] = RapidOCR()
    h, w = rgb.shape[:2]
    f = 2.0 if h < 1100 else 1.0
    big = cv2.resize(rgb, (int(w * f), int(h * f)), interpolation=cv2.INTER_CUBIC) if f != 1 else rgb
    res, _ = _OCR["o"](cv2.cvtColor(big, cv2.COLOR_RGB2BGR))
    out = []
    for boite, txt, conf in (res or []):
        b = np.array(boite, float) / f
        x0, y0, x1, y1 = b[:, 0].min(), b[:, 1].min(), b[:, 0].max(), b[:, 1].max()
        if conf < 0.5 or not txt.strip() or (y1 - y0) < 4:
            continue
        out.append({"texte": txt.strip(), "conf": round(float(conf), 2), "x": int(x0), "y": int(y0),
                    "l": int(x1 - x0), "h": int(y1 - y0)})
    out.sort(key=lambda t: (round(t["y"] / max(8, t["h"])), t["x"]))
    return out


def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def corriger_par_ia(rgb, textes):
    """L'IA d'image recopie le texte ; on remplace chaque lecture par la ligne la plus proche (accents compris)."""
    from oeil_commun import demander_ia
    rep = demander_ia(rgb, "Recopie exactement tout le texte visible dans cette image, une ligne par texte, "
                           "avec les accents, sans rien ajouter ni traduire.", max_mots=300)
    lignes = [l.strip(" -•*\t") for l in rep.splitlines() if l.strip(" -•*\t")]
    morceaux = []
    for l in lignes:
        morceaux.append(l)
        mots = l.split()
        for n in range(1, len(mots)):
            morceaux += [" ".join(mots[:n]), " ".join(mots[n:])]
    for t in textes:
        cle = sans_accents(t["texte"])
        meilleur, score = None, 0.0
        for m in morceaux:
            s = difflib.SequenceMatcher(None, cle, sans_accents(m)).ratio()
            if s > score:
                meilleur, score = m, s
        if meilleur and score >= 0.82 and meilleur != t["texte"]:
            t["lu"] = t["texte"]
            t["texte"] = meilleur
    return textes


def images_de(chemin, pas):
    """(horodatage, image RGB) pour une image, un dossier ou une vidéo."""
    from PIL import Image
    if os.path.isdir(chemin):
        for f in sorted(glob.glob(os.path.join(chemin, "*"))):
            if f.lower().endswith(IMAGES):
                yield os.path.basename(f), np.array(Image.open(f).convert("RGB"))
        return
    if chemin.lower().endswith(IMAGES):
        yield os.path.basename(chemin), np.array(Image.open(chemin).convert("RGB"))
        return
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                                    "stream=width,height:format=duration", "-of", "json", chemin],
                                   capture_output=True, text=True, check=True).stdout)
    w, h = pr["streams"][0]["width"], pr["streams"][0]["height"]
    duree = float(pr["format"]["duration"])
    t = 0.0
    while t < duree:
        b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", chemin, "-frames:v", "1", "-f",
                            "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(b) == w * h * 3:
            yield f"{int(t // 60)}:{t % 60:05.2f}", np.frombuffer(b, np.uint8).reshape(h, w, 3)
        t += pas


def table_sources(chemin):
    with open(chemin, encoding="utf-8-sig") as f:
        lignes = list(csv.DictReader(f))
    src = {}
    for l in lignes:
        s = (l.get("Source") or "").strip()
        if s:
            src[sans_accents(s)] = l
    return src


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entree", help="image, dossier d'images ou vidéo")
    p.add_argument("--ia", action="store_true", help="corrige accents et lettres avec l'IA d'image (~1 min/image)")
    p.add_argument("--pas", type=float, default=2.0, help="vidéo : secondes entre deux images lues")
    p.add_argument("--table", help="LocalizationTable.csv : signale les textes qui n'y sont pas")
    p.add_argument("--ecran", type=float, default=390.0,
                   help="largeur d'un téléphone en points, pour la taille des textes une fois sur téléphone")
    p.add_argument("--dossier", default="textes_lus")
    a = p.parse_args()
    os.makedirs(a.dossier, exist_ok=True)
    vus, resultats = {}, []
    for quand, rgb in images_de(a.entree, a.pas):
        textes = ocr(rgb)
        if a.ia and textes:
            textes = corriger_par_ia(rgb, textes)
        echelle = a.ecran / rgb.shape[1]
        for t in textes:
            t["taille_telephone_pt"] = round(t["h"] * echelle, 1)
            cle = sans_accents(t["texte"])
            if cle in vus:
                continue
            vus[cle] = quand
            t["ou"] = quand
            resultats.append(t)
        print(f"  {quand} : {len(textes)} textes", flush=True)
    manquants = []
    if a.table:
        src = table_sources(a.table)
        for t in resultats:
            k = sans_accents(t["texte"])
            if len(k) < 3 or re.fullmatch(r"[\d\W_]+", k):
                continue
            if k in src or any(difflib.SequenceMatcher(None, k, s).ratio() > 0.9 for s in src):
                t["traduit"] = True
            else:
                t["traduit"] = False
                manquants.append(t)
    with open(os.path.join(a.dossier, "textes.json"), "w") as f:
        json.dump({"entree": a.entree, "textes": resultats, "absents_de_la_table": len(manquants)}, f,
                  ensure_ascii=False, indent=2)
    with open(os.path.join(a.dossier, "textes.txt"), "w") as f:
        for t in resultats:
            petit = "  (petit sur téléphone)" if t["taille_telephone_pt"] < 9 else ""
            f.write(f"[{t['ou']}] {t['texte']}{petit}\n")
    print(f"{len(resultats)} textes différents lus. Liste : {os.path.join(a.dossier, 'textes.txt')}")
    if a.table:
        print(f"{len(manquants)} absents de la table de traduction :")
        for t in manquants[:30]:
            print(f"  [{t['ou']}] {t['texte']}")


if __name__ == "__main__":
    main()
