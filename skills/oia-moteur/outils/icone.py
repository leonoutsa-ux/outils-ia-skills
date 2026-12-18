#!/usr/bin/env python3
"""Icône de jeu prête pour Roblox à partir de n'importe quelle image.

Enlève le fond, recadre sur le sujet, le centre dans un carré transparent avec
une marge, et sort un PNG net à la bonne taille (512 par défaut).

  icone.py epee.png                              -> epee_icone.png (512 x 512)
  icone.py fruit.png --taille 256 --contour 6    -> avec un contour blanc de 6 px
  icone.py logo.png --contour 8 --couleur "#000000"
  icone.py deja_detoure.png --sans-detourage     -> garde la transparence existante

Si le sujet est trop petit pour la taille demandée, il est agrandi sans flou
(même moteur que agrandir.py).
"""
import argparse, os, sys, time

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("--taille", type=int, default=512, choices=[128, 256, 512, 1024])
    p.add_argument("--marge", type=float, default=6, help="marge autour du sujet, en %% du côté")
    p.add_argument("--contour", type=int, default=0, help="épaisseur du contour en pixels (0 = aucun)")
    p.add_argument("--couleur", default="#ffffff", help="couleur du contour")
    p.add_argument("--modele", default="precis", choices=["precis", "leger", "simple"])
    p.add_argument("--dessin", action="store_true", help="agrandissement réglé pour un dessin plutôt qu'une photo")
    p.add_argument("--sans-detourage", action="store_true")
    p.add_argument("--sortie")
    a = p.parse_args()

    t0 = time.time()
    img = Image.open(a.image)
    if a.sans_detourage:
        img = img.convert("RGBA")
    else:
        from detourer import detourer
        img = detourer(img.convert("RGB"), a.modele)
    alpha = np.asarray(img)[..., 3]
    ys, xs = np.where(alpha > 12)
    if len(xs) == 0:
        sys.exit("Aucun sujet trouvé dans l'image.")
    img = img.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))

    utile = int(a.taille * (1 - 2 * a.marge / 100)) - 2 * a.contour
    ratio = utile / max(img.size)
    if ratio > 1.25:  # sujet trop petit : agrandissement sans flou
        from agrandir import agrandir
        img = agrandir(img, 4 if ratio > 2 else 2, "dessin" if a.dessin else "photo")
        ratio = utile / max(img.size)
    l, h = max(1, round(img.width * ratio)), max(1, round(img.height * ratio))
    img = img.resize((l, h), Image.LANCZOS)

    carre = Image.new("RGBA", (a.taille, a.taille), (0, 0, 0, 0))
    pos = ((a.taille - l) // 2, (a.taille - h) // 2)
    if a.contour > 0:
        masque = Image.new("L", (a.taille, a.taille), 0)
        masque.paste(img.getchannel("A"), pos)
        gros = masque.filter(ImageFilter.MaxFilter(2 * a.contour + 1)).filter(ImageFilter.GaussianBlur(0.8))
        c = a.couleur.lstrip("#")
        rgb = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        carre = Image.merge("RGBA", [Image.new("L", carre.size, v) for v in rgb] + [gros])
    carre.alpha_composite(img, pos)
    sortie = a.sortie or os.path.splitext(a.image)[0] + "_icone.png"
    carre.save(sortie)
    print(f"{sortie}  ({a.taille} x {a.taille}, {time.time() - t0:.1f} s)")


if __name__ == "__main__":
    main()
