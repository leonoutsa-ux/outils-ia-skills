"""Mesure la fiabilité des yeux « interface » et « vfx » sur des exemples fabriqués : un bon exemple et des copies
abîmées exprès (un défaut à la fois), posés sur des décors de vrais jeux.

  oia calibrer_yeux [--n 8] [--decors dossier_images] [--sortie /tmp/oia_calib]

Pour chaque défaut : taux de détection ; pour les bons exemples : fausses alertes et note moyenne.
"""
import argparse, glob, json, os, random, sys, time
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oeil_commun import police, hex_rgb
import interface as I
import vfx as V

PARCH, ENCRE, LAITON, BOIS = hex_rgb("#E6D9B8"), hex_rgb("#3B2A1A"), hex_rgb("#B58A4B"), hex_rgb("#76543B")

DEFAUTS_UI = {"contraste_faible": "contraste", "texte_minuscule": "taille", "desaligne": "alignement",
              "bouton_petit": "doigt", "bord_ecran": "bord", "trop_de_texte": "volume", "centre_encombre": "centre",
              "trop_de_tailles": "tailles", "texte_coupe": "coupe"}
DEFAUTS_VFX = {"trop_long": "duree", "ecran_couvert": "ecran", "arc_en_ciel": "couleurs", "blanc_brule": "blanc",
               "clignote": "clignote", "se_perd": "fond", "cache_joueur": "centre", "trop_court": "duree",
               "teinte_longue": "teinte", "montee_lente": "rythme"}


def decors(dossier):
    fs = sorted(glob.glob(os.path.join(dossier, "*.png")) + glob.glob(os.path.join(dossier, "*.jpg")))
    if not fs: sys.exit(f"aucune image de décor dans {dossier}")
    return fs


# ---------------------------------------------------------------- interface
def panneau(d, box, rayon=14):
    d.rounded_rectangle(box, rayon, fill=PARCH, outline=LAITON, width=4)


def ui_exemple(fond_path, defaut=None, rng=None):
    W, H = 1920, 1080
    bg = Image.open(fond_path).convert("RGB").resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(7))
    im = bg.copy(); d = ImageDraw.Draw(im)
    encre = ENCRE
    t_norm, t_titre = 36, 44
    if defaut == "texte_minuscule": t_norm, t_titre = 17, 20
    if defaut == "contraste_faible": encre = (196, 182, 150)
    x0 = 6 if defaut == "bord_ecran" else 70
    # quête en haut à gauche
    panneau(d, (x0, 50, x0 + 620, 220))
    tailles = [t_titre, t_norm, t_norm]
    if defaut == "trop_de_tailles": tailles = [74, 50, 36]
    d.text((x0 + 24, 64), "Quête : la Cloche", font=police(tailles[0]), fill=encre)
    ligne = "Trouve la cloche du port" if defaut != "texte_coupe" else "Trouve la cloche du vieux p..."
    d.text((x0 + 24, 128), ligne, font=police(tailles[1], False), fill=encre)
    d.text((x0 + 24, 172 if defaut != "trop_de_tailles" else 176), "0 / 1", font=police(tailles[2] if defaut != "trop_de_tailles" else 30, False), fill=encre)
    # argent en haut à droite
    xr = W - (10 if defaut == "bord_ecran" else 70)
    panneau(d, (xr - 380, 50, xr, 130))
    d.text((xr - 356, 66), "1 410 pièces", font=police(40 if defaut != "trop_de_tailles" else 58), fill=encre)
    if defaut == "trop_de_tailles":
        d.text((x0 + 24, 250), "Niveau 12", font=police(110), fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
        d.text((x0 + 24, 360), "Vent du nord", font=police(24, False), fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
    # barre de coups en bas au centre
    r = 38 if defaut == "bouton_petit" else 76
    pas = 2 * r + 40
    xs = [W // 2 + (i - 1.5) * pas for i in range(4)]
    ys = [960 - (0 if defaut == "bouton_petit" else 0)] * 4
    if defaut == "desaligne": ys = [960, 932, 975, 948]; xs[2] += 34
    for i, (x, y) in enumerate(zip(xs, ys)):
        d.ellipse((x - r, y - r, x + r, y + r), fill=BOIS, outline=LAITON, width=7)
        f = police(int(r * 0.6))
        d.text((x, y), "ZXCV"[i], font=f, fill=(255, 245, 225), anchor="mm")
    # boutons ronds à droite
    xb = W - (r + (4 if defaut == "bord_ecran" else 60))
    for j, y in enumerate((330, 330 + 2 * r + 34, 330 + 2 * (2 * r + 34))):
        d.ellipse((xb - r, y - r, xb + r, y + r), fill=BOIS, outline=LAITON, width=7)
        d.text((xb, y), "♦", font=police(int(r * 0.7)), fill=(255, 245, 225), anchor="mm")
    if defaut == "trop_de_texte":
        panneau(d, (70, 260, 760, 760))
        txt = ("Bienvenue au Port d'Aurore, matelot. Ici tu peux acheter des voiles, réparer ta coque, recruter un "
               "équipage et vendre ton butin. Parle au capitaine pour une quête, au forgeron pour tes armes, au "
               "marchand pour les fruits et à la vigie pour la carte des îles voisines avant la nuit.")
        mots, lignes, cur = txt.split(), [], ""
        for m in mots:
            if len(cur) + len(m) > 34: lignes.append(cur); cur = m
            else: cur = (cur + " " + m).strip()
        lignes.append(cur)
        for k, l in enumerate(lignes[:11]):
            d.text((94, 280 + k * 42), l, font=police(32, False), fill=ENCRE)
    if defaut == "centre_encombre":
        panneau(d, (720, 330, 1200, 800))
        d.text((960, 560), "Coffre", font=police(48), fill=ENCRE, anchor="mm")
    return np.array(im)


# ---------------------------------------------------------------- vfx
def arc(masque, cx, cy, rx, ry, a0, a1, ep):
    cv2.ellipse(masque, (int(cx), int(cy)), (int(rx), int(ry)), 0, a0, a1, 1.0, int(ep), lineType=cv2.LINE_AA)


def vfx_exemple(fond_path, chemin, defaut=None, rng=None):
    rng = rng or random.Random(0)
    W, H, fps = 854, 480, 30
    bg = np.array(Image.open(fond_path).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)
    teinte_h = rng.choice([0, 210, 30, 280, 120])                    # une couleur de pouvoir
    coul = cv2.cvtColor(np.uint8([[[teinte_h // 2, 230, 255]]]), cv2.COLOR_HSV2RGB)[0, 0].astype(np.float32)
    if defaut == "se_perd":                                         # couleur du décor autour de l'effet
        coul = None
    calme, montee, pic_im, retombee, apres = 18, 4, 1, 13, 14
    if defaut == "trop_long": retombee = 70; pic_im = 6
    if defaut == "trop_court": montee, pic_im, retombee = 1, 1, 1
    if defaut == "montee_lente": montee = 22
    if defaut == "teinte_longue": apres = 80
    n = calme + montee + pic_im + retombee + apres
    t_pic = calme + montee
    forme = np.zeros((H, W), np.float32)
    cx, cy = W * 0.5 + rng.uniform(-40, 40), H * 0.55
    taille = 1.0 if defaut != "ecran_couvert" else 2.6
    arc(forme, cx, cy, 150 * taille, 70 * taille, 190, 350, 26 * taille)
    if defaut == "ecran_couvert":
        cv2.ellipse(forme, (int(cx), int(cy)), (330, 190), 0, 0, 360, 1.0, -1)
    forme = cv2.GaussianBlur(forme, (0, 0), 3)
    coeur = cv2.GaussianBlur((forme > 0.75).astype(np.float32), (0, 0), 1.5) * (0.55 if defaut != "blanc_brule" else 1.0)
    if defaut == "blanc_brule": coeur = np.clip(cv2.GaussianBlur(forme, (0, 0), 2) * 1.6, 0, 1)
    if defaut == "se_perd": coeur = coeur * 0.15
    if coul is None:                                                 # se_perd : la couleur du décor juste sous l'arc
        coul = np.median(bg[forme > 0.3], axis=0) * 1.08 + 5
    couleur_img = np.ones((H, W, 3), np.float32) * coul
    if defaut == "arc_en_ciel":
        for k, hh in enumerate((0, 60, 120, 240)):
            c = cv2.cvtColor(np.uint8([[[hh // 2, 230, 255]]]), cv2.COLOR_HSV2RGB)[0, 0]
            couleur_img[:, int(cx - 160 + k * 80):int(cx - 80 + k * 80)] = c
        couleur_img[:, :int(cx - 160)] = cv2.cvtColor(np.uint8([[[0, 230, 255]]]), cv2.COLOR_HSV2RGB)[0, 0]
        couleur_img[:, int(cx + 160):] = cv2.cvtColor(np.uint8([[[120, 230, 255]]]), cv2.COLOR_HSV2RGB)[0, 0]
    joueur = np.zeros((H, W), np.float32); cv2.ellipse(joueur, (int(W / 2), int(H * .6)), (18, 42), 0, 0, 360, 1, -1)
    out = cv2.VideoWriter(chemin, cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    for k in range(n):
        if k < calme: a = 0.0
        elif k < t_pic: a = (k - calme + 1) / (montee + 1)
        elif k < t_pic + pic_im: a = 1.0
        elif k < t_pic + pic_im + retombee: a = 1 - (k - t_pic - pic_im + 1) / (retombee + 1)
        else: a = 0.0
        if defaut == "clignote" and a > 0 and (k // 2) % 2: a *= 0.15
        f = bg.copy()
        f[joueur > 0] = (40, 50, 70)                                # le joueur (sombre, immobile)
        al = (forme * a)[..., None]
        f = f * (1 - al) + couleur_img * al
        wh = (coeur * a)[..., None]
        f = f * (1 - wh) + 255 * wh
        if defaut == "cache_joueur" and a > 0:
            boule = np.zeros((H, W), np.float32)
            cv2.circle(boule, (int(W / 2), int(H * .55)), 120, 1, -1)
            boule = cv2.GaussianBlur(boule, (0, 0), 8)[..., None] * min(1, a * 1.2)
            f = f * (1 - boule) + coul * boule
        if k == t_pic and defaut not in ("trop_court",):            # flash d'impact : une image plus claire
            f = f * 0.85 + 255 * 0.15
        if defaut == "teinte_longue" and calme - 4 <= k < calme - 4 + 84:
            f = f * 0.65 + np.array([40, 60, 140], np.float32) * 0.35
        f += np.random.default_rng(k).normal(0, 1.5, f.shape)       # grain de compression
        out.write(cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    out.release()


# ---------------------------------------------------------------- mesure
def mesurer(n, dec, sortie):
    os.makedirs(sortie, exist_ok=True)
    rng = random.Random(7)
    choix = rng.sample(dec, min(n, len(dec)))
    res = {"interface": {}, "vfx": {}}
    # interface
    for defaut in [None] + list(DEFAUTS_UI):
        notes, vus, alertes = [], 0, 0
        for i, fp in enumerate(choix):
            p = os.path.join(sortie, f"ui_{defaut or 'bon'}_{i}.png")
            Image.fromarray(ui_exemple(fp, defaut, rng)).save(p)
            r = I.analyser(p, 390.0, False, os.path.join(sortie, "planches"))
            types = [(q["gravite"], q["type"]) for q in r["problemes"]]
            notes.append(r["note"])
            if defaut: vus += any(t == DEFAUTS_UI[defaut] for _, t in types)
            else: alertes += any(g >= 2 for g, _ in types)
        res["interface"][defaut or "bon"] = {"note_moyenne": round(float(np.mean(notes)), 1),
                                             ("detecte" if defaut else "fausses_alertes"): f"{vus if defaut else alertes}/{len(choix)}"}
        print("interface", defaut or "bon", res["interface"][defaut or "bon"], flush=True)
    # vfx
    for defaut in [None] + list(DEFAUTS_VFX):
        notes, vus, alertes = [], 0, 0
        for i, fp in enumerate(choix):
            p = os.path.join(sortie, f"vfx_{defaut or 'bon'}_{i}.mp4")
            vfx_exemple(fp, p, defaut, random.Random(i))
            imgs, fps = V.lire_clip(p)
            r = V.analyser_clip(imgs, fps)
            if isinstance(r, dict):                                  # rien de visible : l'effet s'est fondu dans le décor
                notes.append(0); vus += defaut in ("se_perd", "trop_court"); alertes += defaut is None; continue
            r = r[0]; types = [(g, c) for g, c, _ in r["problemes"]]
            notes.append(r["note"])
            if defaut: vus += any(c == DEFAUTS_VFX[defaut] for _, c in types)
            else: alertes += any(g >= 2 for g, _ in types)
            if defaut is None and i == 0: print("   bon exemple :", [m for _, _, m in r["problemes"]])
        res["vfx"][defaut or "bon"] = {"note_moyenne": round(float(np.mean(notes)), 1),
                                       ("detecte" if defaut else "fausses_alertes"): f"{vus if defaut else alertes}/{len(choix)}"}
        print("vfx", defaut or "bon", res["vfx"][defaut or "bon"], flush=True)
    json.dump(res, open(os.path.join(sortie, "fiabilite.json"), "w"), ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--decors", default=os.environ.get("OIA_DECORS", os.path.expanduser("~/oia/references/roblox")))
    ap.add_argument("--sortie", default="/tmp/oia_calib")
    a = ap.parse_args()
    t0 = time.time(); mesurer(a.n, decors(a.decors), a.sortie); print(f"fini en {time.time() - t0:.0f} s")
