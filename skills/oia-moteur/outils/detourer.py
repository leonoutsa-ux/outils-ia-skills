#!/usr/bin/env python3
"""Détourer : enlève le fond d'une image -> PNG transparent (BiRefNet, sur processeur).

  detourer.py image.png                     -> image_detoure.png
  detourer.py perso.jpg --fond "#00ff00"    -> fond uni à la place de la transparence
  detourer.py objet.png --modele leger      -> plus rapide, bords un peu moins fins
  detourer.py objet.png --rogner            -> coupe le vide autour du sujet

Modèles : precis (birefnet-general, défaut), leger (birefnet-general-lite), simple (isnet-general-use).
"""
import argparse, os, time, warnings
warnings.filterwarnings("ignore")
os.environ.setdefault("U2NET_HOME", os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/rembg")
os.environ.setdefault("OMP_NUM_THREADS", str(os.cpu_count()))
from PIL import Image

NOMS = {"precis": "birefnet-general", "leger": "birefnet-general-lite", "simple": "isnet-general-use"}
_sessions = {}


def detourer(image, modele="precis"):
    """image PIL -> image PIL RGBA sans fond (réutilisable depuis les autres scripts)."""
    from rembg import new_session, remove
    if modele not in _sessions:
        _sessions[modele] = new_session(NOMS[modele])
    return remove(image.convert("RGB") if image.mode not in ("RGB", "RGBA") else image, session=_sessions[modele])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("--modele", default="precis", choices=list(NOMS))
    p.add_argument("--fond", help="couleur de fond, par exemple #ffffff (sinon transparent)")
    p.add_argument("--rogner", action="store_true")
    p.add_argument("--sortie")
    a = p.parse_args()
    t = time.time()
    img = Image.open(a.image)
    res = detourer(img, a.modele)
    if a.rogner and res.getbbox():
        res = res.crop(res.getchannel("A").getbbox())
    if a.fond:
        fond = Image.new("RGBA", res.size, a.fond)
        res = Image.alpha_composite(fond, res).convert("RGB")
    sortie = a.sortie or os.path.splitext(a.image)[0] + "_detoure.png"
    res.save(sortie)
    print(f"{sortie} : {res.width}x{res.height} ({a.modele}) en {time.time()-t:.1f} s")


if __name__ == "__main__":
    main()
