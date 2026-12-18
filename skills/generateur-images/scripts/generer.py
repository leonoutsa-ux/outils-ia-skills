#!/usr/bin/env python3
"""Générateur d'images de Claude (ordi cloud, sans carte graphique).
Texte -> PNG. Deux moteurs :
  qualite : FLUX.2 [klein] 4B (Black Forest Labs, Apache 2.0), 4 étapes, ~1,5 min/image
  rapide  : SANA-Sprint 1.6B (NVIDIA, Apache 2.0), 2 étapes, ~15 s/image
Exemples :
  python generer.py "pirate ship near an island" --format carre
  python generer.py "..." --format vertical --nombre 3 --graine 7 --moteur rapide
  python generer.py --fichier prompts.txt --dossier sorties/
  python generer.py "same scene at night" --image depart.png     (modifier une image, moteur qualite)
"""
import argparse, gc, hashlib, os, sys, time, json
MODELES = os.environ.get("GEN_IMG_MODELES", os.path.expanduser("~/models"))
CACHE = os.path.join(MODELES, "cache_textes")
FORMATS = {"carre": (1024, 1024), "vertical": (768, 1344), "horizontal": (1344, 768),
           "short": (768, 1344), "miniature": (1280, 720), "icone": (512, 512)}

def multiple16(x): return max(256, int(round(x / 16)) * 16)

def main():
    a = argparse.ArgumentParser(description="Texte -> image PNG")
    a.add_argument("prompt", nargs="?", help="description (en anglais de préférence)")
    a.add_argument("--fichier", help="un prompt par ligne")
    a.add_argument("--format", default="carre", help="carre, vertical/short, horizontal, miniature, icone, ou LxH (ex. 896x1152)")
    a.add_argument("--nombre", type=int, default=1)
    a.add_argument("--graine", type=int, default=None, help="même graine + même texte = même image")
    a.add_argument("--moteur", choices=["qualite", "rapide"], default="qualite")
    a.add_argument("--etapes", type=int, default=None, help="défaut 4 (qualite) / 2 (rapide)")
    a.add_argument("--image", action="append", help="image de référence à modifier (moteur qualite)")
    a.add_argument("--dossier", default=".")
    a.add_argument("--nom", default=None, help="nom du fichier (sans .png)")
    a.add_argument("--sans_compiler", action="store_true", help="ne pas compiler (la compilation se fait seule dès 2 images)")
    o = a.parse_args()
    prompts = []
    if o.fichier:
        prompts = [l.strip() for l in open(o.fichier, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if o.prompt: prompts.insert(0, o.prompt)
    if not prompts: a.error("donne un texte ou --fichier")
    if o.format in FORMATS: W, H = FORMATS[o.format]
    else:
        W, H = (int(v) for v in o.format.lower().split("x"))
    W, H = multiple16(W), multiple16(H)
    os.makedirs(o.dossier, exist_ok=True)
    import torch
    torch.set_num_threads(os.cpu_count() or 4)
    graine = o.graine if o.graine is not None else int(time.time()) % 100000
    o.compiler = (not o.sans_compiler) and len(prompts) * o.nombre >= 2
    t0 = time.time(); sorties = []
    if o.moteur == "rapide":
        from diffusers import SanaSprintPipeline
        p = SanaSprintPipeline.from_pretrained(os.path.join(MODELES, "sana_sprint_1.6b"), torch_dtype=torch.bfloat16)
        if o.compiler: p.transformer.compile_repeated_blocks(fullgraph=False)
        etapes = o.etapes or 2
        appel = lambda i, pr, g: p(prompt=pr, num_inference_steps=etapes, width=W, height=H, generator=g).images[0]
        textes = prompts
    else:
        from diffusers import Flux2KleinPipeline, Flux2Transformer2DModel
        M = os.path.join(MODELES, "flux2_klein_4b")
        p = Flux2KleinPipeline.from_pretrained(M, transformer=None, torch_dtype=torch.bfloat16)
        os.makedirs(CACHE, exist_ok=True)
        emb = []
        for pr in prompts:  # lecture du texte une seule fois, gardée en cache sur disque
            f = os.path.join(CACHE, hashlib.sha1(pr.encode()).hexdigest() + ".pt")
            if os.path.exists(f): emb.append(torch.load(f))
            else:
                with torch.inference_mode(): e = p.encode_prompt(pr, device="cpu")[0]
                torch.save(e, f); emb.append(e)
        p.text_encoder = None; gc.collect()   # libère ~8 Go avant de charger le dessinateur
        p.transformer = Flux2Transformer2DModel.from_pretrained(M, subfolder="transformer", torch_dtype=torch.bfloat16)
        if o.compiler: p.transformer.compile_repeated_blocks(fullgraph=False)
        etapes = o.etapes or 4
        refs = None
        if o.image:
            from PIL import Image
            refs = [Image.open(x).convert("RGB") for x in o.image]
        appel = lambda i, pr, g: p(image=refs, prompt_embeds=emb[i], num_inference_steps=etapes, width=W, height=H,
                                   guidance_scale=1.0, generator=g).images[0]
        textes = prompts
    print(f"chargement : {time.time()-t0:.0f} s", flush=True)
    for i, pr in enumerate(textes):
        for n in range(o.nombre):
            g = graine + n
            t = time.time()
            img = appel(i, pr, torch.Generator().manual_seed(g))
            base = o.nom or "".join(c if c.isalnum() else "_" for c in pr[:40]).strip("_")
            if len(textes) > 1 and o.nom: base += f"_{i+1}"
            chemin = os.path.join(o.dossier, f"{base}_{o.moteur}_g{g}.png")
            img.save(chemin); sorties.append(chemin)
            print(f"{chemin}  ({W}x{H}, {time.time()-t:.0f} s)", flush=True)
    print(f"total : {time.time()-t0:.0f} s pour {len(sorties)} image(s)")

if __name__ == "__main__":
    main()
