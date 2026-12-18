#!/usr/bin/env python3
"""Planche d'effet (flipbook) pour les particules Roblox.

Transforme une petite vidéo d'effet (feu, fumée, explosion, magie) en une seule
image carrée contenant 4, 16 ou 64 vignettes, prête pour un ParticleEmitter
(FlipbookLayout = Grid2x2, Grid4x4 ou Grid8x8).

  flipbook.py explosion.mp4                      -> explosion_flipbook_4x4.png (1024)
  flipbook.py feu.mp4 --grille 8 --boucle        -> 64 vignettes, fin fondue dans le début
  flipbook.py fumee.mp4 --fond garde             -> garde le fond tel quel
  flipbook.py effet.mp4 --debut 0.5 --fin 2.0    -> seulement ce passage

Le fond noir devient transparent (plus c'est sombre, plus c'est transparent),
donc l'effet doit être filmé ou généré sur fond noir.
Un aperçu animé (.gif) est écrit à côté pour vérifier le mouvement.
"""
import argparse, json, os, subprocess, sys, time

import numpy as np
from PIL import Image


def infos(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,duration:format=duration", "-of", "json", video],
                       capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    s = j["streams"][0]
    duree = float(s.get("duration") or j["format"]["duration"])
    return int(s["width"]), int(s["height"]), duree


def lire_images(video, debut, fin, n, cote):
    """n images carrées (recadrage au centre), réparties régulièrement sur le passage choisi."""
    l, h, duree = infos(video)
    fin = min(fin if fin else duree, duree)
    if fin - debut <= 0:
        sys.exit("Le passage choisi est vide.")
    c = min(l, h)
    cadence = min(60.0, 3 * n / (fin - debut))
    vf = f"fps={cadence:.3f},crop={c}:{c},scale={cote}:{cote}:flags=lanczos"
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{debut:.4f}", "-t", f"{fin - debut:.4f}", "-i", video,
                        "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    total = len(r.stdout) // (cote * cote * 3)
    if total == 0:
        sys.exit("Aucune image lisible dans cette vidéo.")
    tout = np.frombuffer(r.stdout[:total * cote * cote * 3], np.uint8).reshape(total, cote, cote, 3)
    choix = [min(total - 1, int((i + 0.5) * total / n)) for i in range(n)]
    return [tout[k].astype(np.float32) / 255 for k in choix]


def noir_vers_transparent(img, seuil=0.03):
    """Opacité = luminosité la plus forte du pixel ; la couleur est rehaussée pour compenser."""
    a = img.max(axis=2)
    a = np.clip((a - seuil) / (1 - seuil), 0, 1)
    rgb = np.where(a[..., None] > 1e-4, np.clip(img / np.maximum(a[..., None], 1e-4), 0, 1), 0)
    return np.dstack([rgb, a])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--grille", type=int, default=4, choices=[2, 4, 8], help="2 = 4 vignettes, 4 = 16, 8 = 64")
    p.add_argument("--taille", type=int, default=1024, choices=[256, 512, 1024], help="côté de la planche (1024 max dans Roblox)")
    p.add_argument("--fond", default="noir", choices=["noir", "garde"], help="noir = le noir devient transparent")
    p.add_argument("--debut", type=float, default=0.0)
    p.add_argument("--fin", type=float, default=0.0)
    p.add_argument("--boucle", action="store_true", help="fond la fin dans le début pour un effet qui tourne en boucle")
    p.add_argument("--sortie")
    a = p.parse_args()

    t0 = time.time()
    n = a.grille * a.grille
    cote = a.taille // a.grille
    extra = max(2, n // 4) if a.boucle else 0
    images = lire_images(a.video, a.debut, a.fin, n + extra, cote)
    if a.boucle:  # les dernières images sont fondues sur les premières
        for i in range(extra):
            k = (i + 1) / (extra + 1)
            images[i] = images[n + i] * (1 - k) + images[i] * k
        images = images[:n]
    if a.fond == "noir":
        images = [noir_vers_transparent(im) for im in images]
        mode = "RGBA"
    else:
        mode = "RGB"
    canaux = 4 if mode == "RGBA" else 3
    planche = np.zeros((a.taille, a.taille, canaux), np.float32)
    for i, im in enumerate(images):
        y, x = divmod(i, a.grille)
        planche[y * cote:(y + 1) * cote, x * cote:(x + 1) * cote] = im
    sortie = a.sortie or os.path.splitext(a.video)[0] + f"_flipbook_{a.grille}x{a.grille}.png"
    Image.fromarray((planche * 255 + 0.5).astype(np.uint8), mode).save(sortie)

    # aperçu animé sur fond gris foncé
    apercu = []
    for im in images:
        if canaux == 4:
            im = im[..., :3] * im[..., 3:] + 0.18 * (1 - im[..., 3:])
        apercu.append(Image.fromarray((im * 255 + 0.5).astype(np.uint8)).resize((256, 256), Image.LANCZOS))
    gif = os.path.splitext(sortie)[0] + "_apercu.gif"
    apercu[0].save(gif, save_all=True, append_images=apercu[1:], duration=max(40, 1500 // n), loop=0)
    print(f"{sortie}  ({n} vignettes de {cote} px, {time.time() - t0:.1f} s)")
    print(f"aperçu : {gif}")
    print(f"Dans Roblox : ParticleEmitter.FlipbookLayout = Grid{a.grille}x{a.grille}, FlipbookMode = "
          f"{'Loop' if a.boucle else 'OneShot'}, LightEmission = 1 pour un effet lumineux.")


if __name__ == "__main__":
    main()
