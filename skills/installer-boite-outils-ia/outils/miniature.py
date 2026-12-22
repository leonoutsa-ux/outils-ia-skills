#!/usr/bin/env python3
"""Miniature : note une icône ou une miniature de jeu Roblox comme la voit un joueur sur son téléphone, et classe des variantes.

  miniature.py icone.png                       # icône de jeu (carrée, vue à ~150 px dans l'appli)
  miniature.py vignette.png --genre miniature  # miniature 16:9 (vue à ~320 px de large sur téléphone)
  miniature.py a.png b.png c.png               # compare des variantes, la meilleure en tête
  miniature.py a.png --dossier planches/       # où écrire la planche (défaut /tmp/oia_miniature)

Mesures, toutes faites à la taille où le joueur la voit vraiment :
  - sujet : le détourage (BiRefNet/ISNet) trouve le sujet ; part de l'image qu'il occupe, place, coupé par le bord ;
  - séparation : le sujet ressort-il de son fond (écart de couleur Lab et de lumière) ;
  - lisibilité en petit : fouillis (bords par surface), nombre de couleurs franches, netteté ;
  - texte : chaque texte lu par OCR, sa hauteur à l'écran (moins de 9 px : illisible), nombre de mots ;
  - couleur : saturation et lumière moyennes (une miniature terne ou trop sombre disparaît dans la liste) ;
  - fond de l'appli : la vignette se détache-t-elle du fond sombre et du fond clair de Roblox.
Note sur 100, avis, liste de choses à corriger, et une planche : la vignette à taille réelle de téléphone,
posée sur les fonds sombre et clair de l'appli, avec le masque du sujet.
"""
import argparse, os, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np
import cv2
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oeil_commun import luminance, ratio_contraste, lab, police, verdict

GENRES = {"icone": {"vue": (150, 150), "mots": 2}, "miniature": {"vue": (320, 180), "mots": 4}}
FOND_SOMBRE, FOND_CLAIR = (25, 27, 29), (242, 244, 245)        # fonds de l'appli Roblox
_OCR = {}


def ocr(rgb):
    from rapidocr_onnxruntime import RapidOCR
    if "o" not in _OCR:
        _OCR["o"] = RapidOCR()
    res, _ = _OCR["o"](cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    out = []
    for boite, txt, conf in (res or []):
        b = np.array(boite, float)
        if conf >= 0.6 and len(txt.strip()) >= 2:
            out.append({"texte": txt.strip(), "h": b[:, 1].max() - b[:, 1].min(), "conf": conf})
    return out


def masque_sujet(im, modele):
    try:
        from detourer import detourer
        a = np.asarray(detourer(im, modele).split()[-1], np.float32) / 255
        return a
    except Exception as e:                                    # sans modèle : la zone la plus saillante (résidu spectral)
        g = cv2.cvtColor(np.asarray(im.convert("RGB").resize((64, 64))), cv2.COLOR_RGB2GRAY).astype(np.float32)
        f = np.fft.fft2(g); la = np.log(np.abs(f) + 1e-6); ph = np.angle(f)
        sr = np.abs(np.fft.ifft2(np.exp(la - cv2.blur(la, (3, 3)) + 1j * ph))) ** 2
        sr = cv2.GaussianBlur(sr, (9, 9), 2.5); sr = (sr - sr.min()) / (sr.ptp() + 1e-9)
        return cv2.resize((sr > 0.35).astype(np.float32), im.size)


def borne(x, a, b):
    """0 en dessous de a, 1 au-dessus de b, linéaire entre."""
    return float(np.clip((x - a) / (b - a), 0, 1))


def analyser(chemin, genre, modele="simple"):
    im = Image.open(chemin).convert("RGB")
    W, H = im.size
    cfg = GENRES[genre]
    vw, vh = cfg["vue"]
    # la vignette telle qu'affichée (recadrage au format, comme l'appli)
    ratio = vw / vh
    if abs(W / H - ratio) > 0.02:
        if W / H > ratio:
            nw = int(H * ratio); im = im.crop(((W - nw) // 2, 0, (W - nw) // 2 + nw, H))
        else:
            nh = int(W / ratio); im = im.crop((0, (H - nh) // 2, W, (H - nh) // 2 + nh))
        W, H = im.size
    petit = np.asarray(im.resize((vw, vh), Image.LANCZOS))
    grand = np.asarray(im)
    notes, pb = {}, []

    # sujet
    m = masque_sujet(im, modele)
    m_p = cv2.resize(m, (vw, vh)) > 0.5
    part = float(m_p.mean())
    s_part = min(borne(part, 0.06, 0.22), 1 - borne(part, 0.75, 0.95))
    if part < 0.12:
        pb.append(f"sujet trop petit : {part*100:.0f} % de l'image (viser 25 à 60 %)")
    elif part > 0.8:
        pb.append(f"sujet qui remplit tout ({part*100:.0f} %) : rien ne le détache")
    if m_p.any():
        ys, xs = np.nonzero(m_p)
        cx, cy = xs.mean() / vw, ys.mean() / vh
        s_place = 1 - borne(np.hypot(cx - 0.5, cy - 0.5), 0.18, 0.4)
        if s_place < 0.5:
            pb.append("sujet loin du centre : il se perd dans le recadrage de l'appli")
    else:
        s_place = 0; pb.append("aucun sujet net trouvé : l'œil ne sait pas où se poser")
    notes["sujet"] = 100 * s_part * (0.75 + 0.25 * s_place)

    # séparation sujet / fond
    if 0.02 < part < 0.98:
        L = lab(petit)
        anneau = cv2.dilate(m_p.astype(np.uint8), np.ones((max(3, vw // 15),) * 2, np.uint8)).astype(bool) & ~m_p
        fond = anneau if anneau.sum() > 30 else ~m_p
        de = float(np.linalg.norm(L[m_p].mean(0) - L[fond].mean(0)))
        lum = luminance(petit.astype(np.float64))
        cr = ratio_contraste(float(np.median(lum[m_p])), float(np.median(lum[fond])))
        s_sep = 0.6 * borne(de, 8, 35) + 0.4 * borne(cr, 1.2, 3.0)
        if s_sep < 0.5:
            pb.append(f"sujet qui se fond dans son fond (écart de couleur {de:.0f}, contraste {cr:.1f}:1) : éclairer le sujet ou assombrir le fond")
    else:
        s_sep, de, cr = 0.3, 0, 1
    notes["séparation"] = 100 * s_sep * (0.3 + 0.7 * borne(part, 0.03, 0.15))   # sans vrai sujet, rien à détacher

    # lisibilité en petit : fouillis, couleurs franches, netteté
    g = cv2.cvtColor(petit, cv2.COLOR_RGB2GRAY)
    bords = cv2.Canny(g, 80, 160)
    densite = float((bords > 0).mean())
    hsv = cv2.cvtColor(petit, cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(np.float32)
    vives = hsv[(hsv[:, 1] > 90) & (hsv[:, 2] > 70)]
    if len(vives):
        hist = np.histogram(vives[:, 0], bins=12, range=(0, 180))[0] / len(hsv)
        franches = int((hist > 0.04).sum())
    else:
        franches = 0
    gg = cv2.cvtColor(grand, cv2.COLOR_RGB2GRAY)
    gg = cv2.resize(gg, (512, int(512 * gg.shape[0] / gg.shape[1])))
    nettete = float(cv2.Laplacian(gg, cv2.CV_64F).var())
    s_fouillis = 1 - borne(densite, 0.12, 0.30)
    s_couleurs = 1 - borne(franches, 4, 7)
    s_net = borne(nettete, 40, 250)
    ecart_lum = float(luminance(petit.astype(np.float64)).std())       # contraste d'ensemble
    s_contr = borne(ecart_lum, 0.07, 0.18)
    if s_contr < 0.5:
        pb.append(f"image plate, sans contraste (écart de lumière {ecart_lum:.2f}) : renforcer ombres et lumières")
    if s_fouillis < 0.5:
        pb.append(f"trop de détails à cette taille ({densite*100:.0f} % de bords) : simplifier le fond, flouter l'arrière-plan")
    if s_couleurs < 0.5:
        pb.append(f"{franches} couleurs vives différentes : garder 2 ou 3 couleurs fortes")
    if s_net < 0.4:
        pb.append("image floue : l'agrandir proprement (oia agrandir) ou repartir d'une image plus grande")
    notes["lisibilité"] = 100 * (0.40 * s_fouillis + 0.20 * s_couleurs + 0.20 * s_net + 0.20 * s_contr)

    # texte
    textes = ocr(grand)
    mots = sum(len(t["texte"].split()) for t in textes)
    s_txt = 1.0
    for t in textes:
        h_ecran = t["h"] * vh / H
        if h_ecran < 9:
            pb.append(f"texte « {t['texte'][:24]} » illisible sur téléphone ({h_ecran:.0f} px de haut à l'écran, 9 au moins)")
            s_txt -= 0.35
    if mots > cfg["mots"]:
        pb.append(f"{mots} mots : {cfg['mots']} au plus pour une {'icône' if genre == 'icone' else 'miniature'}")
        s_txt -= 0.15 * (mots - cfg["mots"])
    notes["texte"] = 100 * max(0.0, s_txt)

    # couleur et lumière
    sat = float(hsv[:, 1].mean() / 255); val = float(hsv[:, 2].mean() / 255)
    s_sat = min(borne(sat, 0.15, 0.40), 1 - borne(sat, 0.85, 1.0))
    s_val = min(borne(val, 0.18, 0.38), 1 - borne(val, 0.85, 0.97))
    if s_sat < 0.5:
        pb.append(f"couleurs ternes (saturation {sat*100:.0f} %) : la vignette disparaît parmi les autres")
    if s_val < 0.5:
        pb.append("image trop sombre" if val < 0.4 else "image trop claire, comme délavée")
    notes["couleur"] = 100 * (0.55 * s_sat + 0.45 * s_val)

    # se détache du fond de l'appli
    bord = np.concatenate([petit[:4].reshape(-1, 3), petit[-4:].reshape(-1, 3), petit[:, :4].reshape(-1, 3), petit[:, -4:].reshape(-1, 3)]).astype(np.float64)
    lb = float(np.median(luminance(bord)))
    c_s = ratio_contraste(lb, float(luminance(np.array(FOND_SOMBRE, float))))
    c_c = ratio_contraste(lb, float(luminance(np.array(FOND_CLAIR, float))))
    notes["fond de l'appli"] = 100 * (0.5 * borne(c_s, 1.1, 2.0) + 0.5 * borne(c_c, 1.1, 2.0))
    if min(c_s, c_c) < 1.15:
        pb.append("le bord de l'image se confond avec le fond " + ("sombre" if c_s < c_c else "clair") + " de l'appli")

    poids = {"sujet": 0.22, "séparation": 0.22, "lisibilité": 0.22, "texte": 0.14, "couleur": 0.14, "fond de l'appli": 0.06}
    note = sum(notes[k] * w for k, w in poids.items())
    note *= 0.75 + 0.25 * s_net                     # une vignette floue perd partout : elle paraît mal faite
    return {"chemin": chemin, "note": note, "notes": notes, "problemes": pb, "petit": petit, "masque": m_p,
            "mesures": {"part_sujet": part, "ecart_couleur": de, "contraste_sujet": cr, "bords": densite,
                        "couleurs_vives": franches, "nettete": nettete, "contraste_global": ecart_lum, "mots": mots, "saturation": sat, "lumiere": val}}


def planche(resultats, chemin, genre):
    vw, vh = GENRES[genre]["vue"]
    z = 2                                       # écran de téléphone ~ 2 pixels réels par point
    lw = vw * z + 40
    larg = max(lw * len(resultats) + 20, 700)
    haut = vh * z * 2 + 120 + 22 * 9
    out = Image.new("RGB", (larg, haut), (40, 40, 44))
    d = ImageDraw.Draw(out)
    for i, r in enumerate(resultats):
        x = 20 + i * lw
        tuile = Image.fromarray(r["petit"]).resize((vw * z, vh * z), Image.NEAREST)
        for j, fond in enumerate((FOND_SOMBRE, FOND_CLAIR)):
            y = 50 + j * (vh * z + 10)
            d.rectangle([x - 10, y - 10, x + vw * z + 10, y + vh * z], fill=fond)
            out.paste(tuile, (x, y))
        d.text((x, 10), f"{i+1}. {os.path.basename(r['chemin'])[:22]}  {r['note']:.0f}/100", font=police(18), fill=(255, 220, 120))
        y = 60 + 2 * (vh * z + 10)
        for k, v in r["notes"].items():
            d.text((x, y), f"{k} : {v:.0f}", font=police(15, False), fill=(220, 220, 220)); y += 20
    out.save(chemin)
    return chemin


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("images", nargs="+")
    p.add_argument("--genre", choices=list(GENRES), help="icone (carrée) ou miniature (16:9) ; deviné d'après le format")
    p.add_argument("--modele", default="simple", choices=["simple", "leger", "precis"], help="détourage du sujet")
    p.add_argument("--dossier", default="/tmp/oia_miniature")
    a = p.parse_args()
    os.makedirs(a.dossier, exist_ok=True)
    res = []
    for c in a.images:
        w, h = Image.open(c).size
        genre = a.genre or ("icone" if abs(w / h - 1) < 0.2 else "miniature")
        res.append(analyser(c, genre, a.modele))
    res.sort(key=lambda r: -r["note"])
    for i, r in enumerate(res):
        print(f"{i+1}. {r['chemin']} : {r['note']:.0f}/100, {verdict(r['note'])}")
        print("   " + "  ".join(f"{k} {v:.0f}" for k, v in r["notes"].items()))
        for x in r["problemes"]:
            print("   - " + x)
    out = planche(res, os.path.join(a.dossier, "planche_miniatures.png"), genre)
    print(f"\nPlanche (taille réelle sur téléphone, fonds sombre et clair de l'appli) : {out}")


if __name__ == "__main__":
    main()
