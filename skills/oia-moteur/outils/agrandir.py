#!/usr/bin/env python3
"""Agrandir une image sans flou (Real-ESRGAN, sur processeur). Garde la transparence.

  agrandir.py image.png                       -> image_x4.png
  agrandir.py icone.png --facteur 2           -> image_x2.png
  agrandir.py dessin.png --modele dessin      -> pour dessins, icônes, style cartoon
  agrandir.py photo.jpg --modele rapide       -> 10 fois plus rapide, un peu moins fin

Modèles : photo (RealESRGAN_x4plus, défaut), dessin (x4plus_anime_6B), rapide (realesr-general-x4v3).
"""
import argparse, os, sys, time, urllib.request, warnings
warnings.filterwarnings("ignore")
import numpy as np, torch
from PIL import Image

DOSSIER = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/realesrgan"
BASE = "https://github.com/xinntao/Real-ESRGAN/releases/download/"
MODELES = {"photo": "v0.1.0/RealESRGAN_x4plus.pth", "dessin": "v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
           "rapide": "v0.2.5.0/realesr-general-x4v3.pth"}


def poids(nom):
    chemin = os.path.join(DOSSIER, os.path.basename(MODELES[nom]))
    if not os.path.exists(chemin):
        os.makedirs(DOSSIER, exist_ok=True)
        urllib.request.urlretrieve(BASE + MODELES[nom], chemin + ".part")
        os.rename(chemin + ".part", chemin)
    return chemin


def charger(nom):
    from spandrel import ModelLoader
    return ModelLoader().load_from_file(poids(nom)).model.eval()


@torch.inference_mode()
def agrandir_rgb(modele, img, tuile=192, marge=16):
    """img : tableau HxWx3 entre 0 et 1. Traite par tuiles pour tenir en mémoire."""
    h, w, _ = img.shape
    x = torch.from_numpy(img).permute(2, 0, 1).unsqueeze(0).float()
    sortie = torch.zeros(1, 3, h * 4, w * 4)
    for y0 in range(0, h, tuile):
        for x0 in range(0, w, tuile):
            ya, yb, xa, xb = max(y0 - marge, 0), min(y0 + tuile + marge, h), max(x0 - marge, 0), min(x0 + tuile + marge, w)
            r = modele(x[:, :, ya:yb, xa:xb]).clamp(0, 1)
            y1, x1 = min(y0 + tuile, h), min(x0 + tuile, w)
            sortie[:, :, y0 * 4:y1 * 4, x0 * 4:x1 * 4] = r[:, :, (y0 - ya) * 4:(y1 - ya) * 4, (x0 - xa) * 4:(x1 - xa) * 4]
    return sortie[0].permute(1, 2, 0).numpy()


def agrandir(image, facteur=4, modele="photo", reseau=None):
    """image PIL -> image PIL agrandie (réutilisable depuis les autres scripts)."""
    reseau = reseau or charger(modele)
    rgba = image.convert("RGBA")
    a = np.asarray(rgba).astype(np.float32) / 255
    rgb = agrandir_rgb(reseau, a[:, :, :3])
    res = Image.fromarray((rgb * 255).round().astype(np.uint8))
    if image.mode in ("RGBA", "LA", "P") and a[:, :, 3].min() < 1:
        alpha = rgba.getchannel("A").resize(res.size, Image.LANCZOS)
        res.putalpha(alpha)
    if facteur != 4:
        res = res.resize((round(image.width * facteur), round(image.height * facteur)), Image.LANCZOS)
    return res


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("--facteur", type=float, default=4, help="2, 3 ou 4")
    p.add_argument("--modele", default="photo", choices=list(MODELES))
    p.add_argument("--sortie")
    a = p.parse_args()
    torch.set_num_threads(os.cpu_count())
    t = time.time()
    img = Image.open(a.image)
    res = agrandir(img, a.facteur, a.modele)
    sortie = a.sortie or f"{os.path.splitext(a.image)[0]}_x{a.facteur:g}.png"
    res.save(sortie)
    print(f"{sortie} : {img.width}x{img.height} -> {res.width}x{res.height} ({a.modele}) en {time.time()-t:.1f} s")


if __name__ == "__main__":
    main()
