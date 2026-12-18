"""Mon générateur de vidéo : LTX-Video 2B 0.9.8 distillée, réglé pour processeur (sans carte graphique).

Exemples :
  python generer.py --texte "Un navire pirate fend les vagues au coucher du soleil" --sortie navire.mp4
  python generer.py --image capture.png --texte "La caméra avance lentement, le drapeau flotte" --format horizontal
  python generer.py --file clips.txt --dossier clips/          (une ligne = un clip, voir LISEZMOI)
Options : --format shorts|horizontal|carre  --duree 5  --qualite express|rapide|normale  --graine 42
"""
import argparse, gc, hashlib, json, os, subprocess, sys, threading, time

ICI = os.path.dirname(os.path.abspath(__file__))
FORMATS = {"shorts": (480, 832), "horizontal": (832, 480), "carre": (576, 576)}
# Étapes de calcul (pas de temps). « normale » = recette officielle du modèle distillé (8 passages).
QUALITES = {
    "normale": dict(pas=[1000, 993, 987, 981, 975, 909, 725, 0.03], ips_calcul=24),
    "rapide": dict(pas=[1000, 981, 909, 725, 0.03], ips_calcul=24),
    "express": dict(pas=[1000, 981, 909, 725, 0.03], ips_calcul=12),
}

ap = argparse.ArgumentParser(description="Générateur de vidéo LTX sur processeur")
ap.add_argument("--texte", action="append", default=[], help="description du clip (répétable)")
ap.add_argument("--image", help="image de départ à animer (png/jpg)")
ap.add_argument("--file", help="file d'attente : une ligne par clip, « texte » ou « image.png | texte »")
ap.add_argument("--sortie", default="clip.mp4")
ap.add_argument("--dossier", default="clips")
ap.add_argument("--format", default="shorts", choices=list(FORMATS))
ap.add_argument("--duree", type=float, default=5.0, help="secondes")
ap.add_argument("--ips", type=int, default=24, help="images par seconde du fichier final")
ap.add_argument("--qualite", default="rapide", choices=list(QUALITES))
ap.add_argument("--pas", help="liste de pas personnalisée, ex. 1000,909,725,0.03")
ap.add_argument("--ips_calcul", type=int, help="images par seconde réellement calculées (le reste est interpolé)")
ap.add_argument("--graine", type=int, default=42)
ap.add_argument("--modeles", default=os.environ.get("GV_MODELES", os.path.expanduser("~/models")))
a = ap.parse_args()

travaux = []  # (image ou None, texte, sortie, format, durée)
if a.file:
    n = 0
    for ligne in open(a.file, encoding="utf-8"):
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        n += 1
        p = [x.strip() for x in ligne.split("|")]
        if not p[0].lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            p = [""] + p                      # pas d'image en tête : la ligne commence par le texte
        img, txt = p[0] or None, p[1]
        if img and not os.path.exists(img):
            ap.error(f"ligne {n} : image introuvable « {img} »")
        fmt = p[2] if len(p) > 2 and p[2] else a.format
        dur = float(p[3]) if len(p) > 3 and p[3] else a.duree
        if fmt not in FORMATS:
            ap.error(f"ligne {n} : format inconnu « {fmt} » (shorts, horizontal ou carre)")
        travaux.append((img, txt, os.path.join(a.dossier, f"clip_{n:02d}.mp4"), fmt, dur))
for i, t in enumerate(a.texte):
    out = a.sortie if len(a.texte) == 1 and not a.file else os.path.join(a.dossier, f"texte_{i + 1:02d}.mp4")
    travaux.append((a.image, t, out, a.format, a.duree))
if not travaux:
    ap.error("donne au moins un --texte ou un --file")

import numpy as np, psutil, torch
from PIL import Image
torch.set_num_threads(os.cpu_count())
DT = torch.bfloat16
M = a.modeles
Q = QUALITES[a.qualite]
PAS = [float(x) for x in a.pas.split(",")] if a.pas else Q["pas"]
IPS_CALC = a.ips_calcul or Q["ips_calcul"]
import math
def nb_images(duree):
    nf = math.ceil(duree * IPS_CALC); return max(9, ((nf + 6) // 8) * 8 + 1)  # LTX veut 8k+1 images (arrondi au-dessus)

pic = [0]; fini = [False]
def surveille():
    pr = psutil.Process()
    while not fini[0]:
        pic[0] = max(pic[0], pr.memory_info().rss); time.sleep(0.25)
threading.Thread(target=surveille, daemon=True).start()
t0 = time.time(); chrono = {}

# 1) Textes -> T5 (bf16), mis en cache sur disque, puis T5 libéré
os.makedirs(f"{M}/emb_cache", exist_ok=True)
t = time.time(); embs = {}; t5 = tok = None
for _, txt, *_ in travaux:
    cf = f"{M}/emb_cache/{hashlib.sha1(txt.encode()).hexdigest()[:16]}.pt"
    if os.path.exists(cf):
        embs[txt] = torch.load(cf); continue
    if t5 is None:
        from transformers import T5EncoderModel, T5TokenizerFast
        tok = T5TokenizerFast.from_pretrained(f"{M}/ltx097/tokenizer")
        t5 = T5EncoderModel.from_pretrained(f"{M}/t5_bf16", torch_dtype=DT).eval()
    ids = tok([txt], padding="max_length", max_length=256, truncation=True, return_tensors="pt")
    with torch.inference_mode():
        e = t5(ids.input_ids, attention_mask=ids.attention_mask)[0].to(DT)
    embs[txt] = {"e": e, "m": ids.attention_mask}; torch.save(embs[txt], cf)
del t5; gc.collect()
chrono["texte"] = time.time() - t

# 2) Moteur : torch bf16 (calcul AMX du processeur), 1 bloc du transformer compilé et réutilisé 28 fois,
#    décodeur compilé avec rangement mémoire adapté aux convolutions 3D. (OpenVINO mesuré : pas plus rapide ici.)
t = time.time()
import torch._inductor.config as icfg
icfg.fx_graph_cache = True                      # garde les compilations d'une fois sur l'autre
from diffusers import LTXConditionPipeline, LTXVideoTransformer3DModel, AutoencoderKLLTXVideo, FlowMatchEulerDiscreteScheduler
from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
from diffusers.utils import export_to_video
ck = f"{M}/ltx2b/ltxv-2b-0.9.8-distilled.safetensors"
tr = LTXVideoTransformer3DModel.from_single_file(ck, torch_dtype=DT).eval()
vae = AutoencoderKLLTXVideo.from_single_file(ck, torch_dtype=DT).eval()
vae = vae.to(memory_format=torch.channels_last_3d)
tr.compile_repeated_blocks()
vae.decoder = torch.compile(vae.decoder, options={"freezing": True})
stats = {"pas": 0, "t_pas": 0.0, "t_dec": 0.0}
_fwd = tr.forward
def tr_mesure(*args, **kw):
    s = time.time(); r = _fwd(*args, **kw); stats["pas"] += 1; stats["t_pas"] += time.time() - s; return r
tr.forward = tr_mesure
_dec = vae.decode
def dec_mesure(*args, **kw):
    s = time.time(); r = _dec(*args, **kw); stats["t_dec"] += time.time() - s; return r
vae.decode = dec_mesure
sch = FlowMatchEulerDiscreteScheduler.from_pretrained(f"{M}/ltx097/scheduler")
pipe = LTXConditionPipeline(scheduler=sch, vae=vae, text_encoder=None, tokenizer=None, transformer=tr)
chrono["chargement"] = time.time() - t

def image_cadree(chemin, LARG, HAUT):
    im = Image.open(chemin).convert("RGB")
    r = max(LARG / im.width, HAUT / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x0, y0 = (im.width - LARG) // 2, (im.height - HAUT) // 2
    return im.crop((x0, y0, x0 + LARG, y0 + HAUT))

def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

resultats = []
for img, txt, out, fmt, duree in travaux:
    LARG, HAUT = FORMATS[fmt]; NF = nb_images(duree)
    t = time.time(); stats.update(pas=0, t_pas=0.0, t_dec=0.0)
    d = embs[txt]
    kw = dict(prompt_embeds=d["e"], prompt_attention_mask=d["m"], generator=torch.Generator().manual_seed(a.graine),
              guidance_scale=1.0, decode_timestep=0.05, decode_noise_scale=0.025, image_cond_noise_scale=0.0,
              num_frames=NF, frame_rate=IPS_CALC, width=LARG, height=HAUT, timesteps=PAS, output_type="pil")
    if img:
        kw["conditions"] = [LTXVideoCondition(image=image_cadree(img, LARG, HAUT), frame_index=0)]
    with torch.inference_mode():
        vid = pipe(**kw).frames[0]
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    if IPS_CALC < a.ips:
        brut = out + ".brut.mp4"
        export_to_video(vid, brut, fps=IPS_CALC)
        # images intermédiaires inventées par compensation de mouvement (ffmpeg)
        subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", brut, "-vf",
                        f"minterpolate=fps={a.ips}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
                        "-t", str(duree), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", out], check=True)
        os.remove(brut)
    else:
        export_to_video(vid, out, fps=a.ips)
    dt = time.time() - t
    resultats.append({"sortie": out, "format": fmt, "duree": duree, "image": bool(img), "secondes": round(dt), "calcul_images": round(stats["t_pas"]),
                      "passages": stats["pas"], "assemblage": round(stats["t_dec"])})
    print(f"✔ {out} : {dt:.0f} s (calcul {stats['t_pas']:.0f} s en {stats['pas']} passages, "
          f"assemblage {stats['t_dec']:.0f} s)", flush=True)
fini[0] = True
total = time.time() - t0
print(f"Texte {chrono['texte']:.0f} s | chargement {chrono['chargement']:.0f} s | TOTAL {total:.0f} s | "
      f"mémoire max {pic[0] / 1e9:.1f} Go | calcul à {IPS_CALC} i/s, {len(PAS)} passages")
with open(os.path.join(ICI, "journal.jsonl"), "a") as j:
    j.write(json.dumps({"quand": time.strftime("%Y-%m-%d %H:%M"), "qualite": a.qualite, "pas": PAS,
                        "ips_calcul": IPS_CALC, "total": round(total),
                        "texte": round(chrono["texte"]), "chargement": round(chrono["chargement"]),
                        "memoire_Go": round(pic[0] / 1e9, 1), "clips": resultats}) + "\n")
