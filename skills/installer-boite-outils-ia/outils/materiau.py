#!/usr/bin/env python3
"""Matière PBR pour Roblox : une description (en anglais) ou une image -> les 4 textures qui se répètent
sans raccord visible (StableMaterials, licence OpenRAIL).

  materiau.py "weathered wooden ship deck planks" --sortie pont_bois
  materiau.py "mossy ancient stone bricks" --graine 2 --taille 512
  materiau.py --image photo_de_mur.jpg --sortie mur

Le dossier de sortie contient, prêts pour un SurfaceAppearance ou un MaterialVariant :
  ColorMap.png, NormalMap.png, RoughnessMap.png, MetalnessMap.png  (+ HeightMap.png et apercu.jpg)
Taille 1024 par défaut (le maximum utile dans Roblox) : calcul en 512 puis agrandissement net.
"""
import argparse, os, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np, torch
from PIL import Image

MODELE = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/stablematerials"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def agrandir_raccord(img, reseau, marge=16):
    """Agrandit x2 une texture qui se répète, en gardant les bords raccordables."""
    import agrandir
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    a = np.pad(a, ((marge, marge), (marge, marge), (0, 0)), mode="wrap")
    g = agrandir.agrandir_rgb(reseau, a)[marge * 4:-marge * 4, marge * 4:-marge * 4]
    g = Image.fromarray((g * 255).round().astype(np.uint8))
    return g.resize((img.width * 2, img.height * 2), Image.LANCZOS)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("description", nargs="?")
    p.add_argument("--image", help="partir d'une photo ou d'un dessin de la matière")
    p.add_argument("--taille", type=int, default=1024, choices=[512, 1024])
    p.add_argument("--graine", type=int, default=0, help="changer pour une autre variante")
    p.add_argument("--pas", type=int, default=4, help="étapes de calcul (4 à 8)")
    p.add_argument("--inverser-normale", action="store_true", help="inverse le canal vert si le relief paraît en creux")
    p.add_argument("--sortie", default="materiau")
    a = p.parse_args()
    if not a.description and not a.image:
        p.error("donner une description ou --image")
    torch.set_num_threads(os.cpu_count())
    from diffusers import DiffusionPipeline, LCMScheduler, UNet2DConditionModel
    from diffusers.utils import logging
    logging.set_verbosity_error()
    t = time.time()
    unet = UNet2DConditionModel.from_pretrained(MODELE, subfolder="unet_lcm", torch_dtype=torch.float32)
    pipe = DiffusionPipeline.from_pretrained(MODELE, trust_remote_code=True, unet=unet, torch_dtype=torch.float32)
    pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
    pipe.set_progress_bar_config(disable=True)
    entree = Image.open(a.image).convert("RGB") if a.image else a.description
    m = pipe(prompt=entree, guidance_scale=10.0, tileable=True, num_images_per_prompt=1,
             num_inference_steps=a.pas, generator=torch.Generator().manual_seed(a.graine)).images[0]
    cartes = {"ColorMap": m.basecolor.convert("RGB"), "NormalMap": m.normal.convert("RGB"),
              "RoughnessMap": m.roughness.convert("L"), "MetalnessMap": m.metallic.convert("L"),
              "HeightMap": m.height.convert("L")}
    if a.inverser_normale:
        r, g, b = cartes["NormalMap"].split()
        cartes["NormalMap"] = Image.merge("RGB", (r, g.point(lambda v: 255 - v), b))
    if a.taille == 1024:
        import agrandir
        reseau = agrandir.charger("photo")
        for nom, im in cartes.items():
            cartes[nom] = agrandir_raccord(im, reseau) if nom == "ColorMap" else im.resize((1024, 1024), Image.LANCZOS)
    os.makedirs(a.sortie, exist_ok=True)
    for nom, im in cartes.items():
        im.save(os.path.join(a.sortie, nom + ".png"))
    # aperçu : la couleur répétée 2x2 (pour voir les raccords) puis les autres cartes
    c = cartes["ColorMap"].resize((256, 256)); ap = Image.new("RGB", (512 + 4 * 256, 512))
    for x in (0, 256):
        for y in (0, 256):
            ap.paste(c, (x, y))
    for i, nom in enumerate(["ColorMap", "NormalMap", "RoughnessMap", "MetalnessMap"]):
        ap.paste(cartes[nom].convert("RGB").resize((256, 256)), (512 + i * 256, 0))
    ap.paste(cartes["HeightMap"].convert("RGB").resize((256, 256)), (512, 256))
    ap.save(os.path.join(a.sortie, "apercu.jpg"), quality=88)
    print(f"{a.sortie}/ : 5 cartes en {a.taille}x{a.taille} en {time.time()-t:.0f} s")


if __name__ == "__main__":
    main()
