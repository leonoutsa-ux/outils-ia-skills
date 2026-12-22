"""Outils partagés par les yeux spécialisés « interface » et « vfx » (mesures de couleur, planches, IA d'image)."""
import json, os, warnings
warnings.filterwarnings("ignore")
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

ICI = os.path.dirname(os.path.abspath(__file__))
POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
POLICE_N = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
MODELE_VLM = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/qwen3-vl-2b"
BAREME = os.path.join(ICI, "bareme_yeux.json")

# Palette de la charte Ruin Seas (ruin-seas-charte/charte.txt, section 02)
CHARTE_RUIN_SEAS = {
    "océan profond": "#24495A", "eau côtière": "#6F9EAA", "pierre saline": "#AFAFA3", "bois vieilli": "#76543B",
    "voile écrue": "#E6D9B8", "métal patiné": "#64747A", "laiton ancien": "#B58A4B", "accent magique": "#4D8FB2",
}


def police(taille, gras=True):
    return ImageFont.truetype(POLICE if gras else POLICE_N, int(taille))


def hex_rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lin(c):
    c = np.asarray(c, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def luminance(rgb):
    """Luminance relative WCAG d'un tableau (..., 3) en RVB 0-255."""
    l = lin(rgb)
    return 0.2126 * l[..., 0] + 0.7152 * l[..., 1] + 0.0722 * l[..., 2]


def ratio_contraste(l1, l2):
    a, b = max(l1, l2), min(l1, l2)
    return (a + 0.05) / (b + 0.05)


def lab(rgb_u8):
    return cv2.cvtColor(rgb_u8.astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32) * np.array([100 / 255, 1, 1], np.float32) - np.array([0, 128, 128], np.float32)


def delta_e(a, b):
    return float(np.linalg.norm(np.asarray(a, np.float32) - np.asarray(b, np.float32)))


def nom_couleur(rgb):
    """Nom français approximatif d'une couleur."""
    r, g, b = [int(x) for x in rgb]
    hsv = cv2.cvtColor(np.uint8([[[r, g, b]]]), cv2.COLOR_RGB2HSV)[0, 0]
    h, s, v = int(hsv[0]) * 2, hsv[1] / 255, hsv[2] / 255
    if v < 0.18: return "noir"
    if s < 0.15: return "blanc" if v > 0.85 else ("gris clair" if v > 0.6 else "gris")
    noms = [(15, "rouge"), (40, "orange"), (65, "jaune"), (160, "vert"), (195, "cyan"), (255, "bleu"), (290, "violet"), (335, "rose"), (361, "rouge")]
    for lim, n in noms:
        if h < lim:
            if n in ("orange", "jaune") and v < 0.55: return "brun"
            return n
    return "rouge"


def teinte_groupes(rgb_pixels, seuil_part=0.10, s_min=0.28, v_min=0.25):
    """Groupes de teintes vives (part de chacune parmi les pixels colorés). Retourne [(nom, part, rgb_moyen)], part de pixels neutres."""
    px = np.asarray(rgb_pixels, np.uint8).reshape(-1, 3)
    if len(px) == 0: return [], 1.0
    hsv = cv2.cvtColor(px.reshape(-1, 1, 3), cv2.COLOR_RGB2HSV).reshape(-1, 3)
    s, v = hsv[:, 1] / 255, hsv[:, 2] / 255
    vif = (s >= s_min) & (v >= v_min)
    neutres = 1 - vif.mean()
    if vif.sum() < 20: return [], float(neutres)
    h = hsv[vif, 0].astype(int) * 2
    hist = np.bincount(h // 20, minlength=18).astype(float)          # 18 secteurs de 20°
    hist = hist / hist.sum()
    # regrouper les secteurs voisins (circulaire)
    groupes, vus = [], set()
    ordre = np.argsort(-hist)
    for i in ordre:
        if hist[i] < 0.03 or i in vus: continue
        membres = [i]; vus.add(i)
        for d in (1, -1):
            j = (i + d) % 18
            while hist[j] >= 0.03 and j not in vus and hist[j] <= hist[(j - d) % 18] + 0.02:
                membres.append(j); vus.add(j); j = (j + d) % 18
        part = float(hist[membres].sum())
        if part >= seuil_part:
            sel = np.isin(h // 20, membres)
            moy = px[vif][sel].mean(axis=0)
            groupes.append((nom_couleur(moy), part, tuple(int(x) for x in moy)))
    return groupes, float(neutres)


def charger_bareme():
    if os.path.exists(BAREME):
        return json.load(open(BAREME))
    return {}


def ecrire_planche(img_rgb, chemin, titre=None, lignes=None, largeur=1600):
    """Image annotée + bandeau de texte sous l'image."""
    im = Image.fromarray(img_rgb) if isinstance(img_rgb, np.ndarray) else img_rgb
    if im.width != largeur:
        im = im.resize((largeur, int(im.height * largeur / im.width)), Image.LANCZOS)
    lignes = lignes or []
    f = police(20, False); ft = police(26)
    h_txt = 50 + 28 * len(lignes)
    out = Image.new("RGB", (im.width, im.height + h_txt), (18, 18, 22))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    y = im.height + 10
    if titre:
        d.text((14, y), titre, font=ft, fill=(255, 220, 120)); y += 36
    for l in lignes:
        coul = (255, 120, 110) if l.startswith("✗") else (255, 200, 90) if l.startswith("!") else (210, 210, 210)
        d.text((14, y), l, font=f, fill=coul); y += 28
    out.save(chemin)
    return chemin


_VLM = {}


def demander_ia(image, question, max_mots=220):
    """Deuxième avis par une IA d'image ouverte (Qwen3-VL 2B, Apache 2.0), sur le processeur. ~1 min par image."""
    import torch
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    if not os.path.exists(os.path.join(MODELE_VLM, "model.safetensors")):
        return "(IA d'image absente : lancer installer.sh)"
    torch.set_num_threads(os.cpu_count() or 4)
    if "m" not in _VLM:
        _VLM["m"] = Qwen3VLForConditionalGeneration.from_pretrained(MODELE_VLM, dtype=torch.bfloat16).eval()
        _VLM["p"] = AutoProcessor.from_pretrained(MODELE_VLM)
    im = Image.fromarray(image) if isinstance(image, np.ndarray) else image.copy()
    im = im.convert("RGB"); im.thumbnail((1024, 1024))
    msgs = [{"role": "user", "content": [{"type": "image", "image": im}, {"type": "text", "text": question}]}]
    p = _VLM["p"]
    inp = p.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt")
    with torch.no_grad():
        out = _VLM["m"].generate(**inp, max_new_tokens=int(max_mots * 1.6), do_sample=False)
    return p.batch_decode(out[:, inp["input_ids"].shape[1]:], skip_special_tokens=True)[0].strip()


def verdict(note):
    return "BON" if note >= 80 else "BON, AVEC RÉSERVES" if note >= 60 else "À REVOIR"
