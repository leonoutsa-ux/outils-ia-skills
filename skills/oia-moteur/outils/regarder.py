#!/usr/bin/env python3
"""Des yeux : regarder une vidéo (ou une image) et dire ce qu'on y voit de travers.

  regarder.py clip.mp4                         planche d'images horodatées + mesures + avis
  regarder.py clip.mp4 --pas 0.25              une image toutes les 0,25 s sur la planche
  regarder.py clip.mp4 --images 24             24 images sur la planche
  regarder.py clip.mp4 --debut 2 --fin 3 --pas 0.1     regarder de près un passage
  regarder.py clip.mp4 --instant 2.5           sortir une image en pleine taille à 2,5 s
  regarder.py a.mp4 b.mp4 --comparer           deux clips côte à côte, aux mêmes instants
  regarder.py image.png                        mesures + les 4 coins en gros (faux logo, signature)
  regarder.py avant.png apres.png --comparer   avant / après / carte des différences

Ce que ça donne :
  1. une planche-contact (PNG) que Claude ouvre et regarde lui-même : chaque image porte son heure,
     les images floues et les changements de plan sont marqués ;
  2. des mesures : netteté, luminosité, contraste, images figées ou en double, changements de plan,
     scintillement (la lumière qui bat), tremblement (les détails qui bouillonnent), bandes noires, rayures ;
  3. pour une vidéo avec du son, la piste est passée à « ecouter » ;
  4. un avis en français. Les seuils viennent d'essais sur des clips abîmés exprès (voir LISEZMOI).

Aucune IA ici : seulement ffmpeg, OpenCV et Pillow. C'est Claude qui regarde la planche et juge le contenu.
"""
import argparse, json, os, subprocess, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tga", ".gif")
POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
COTE = 960                                                    # grand côté des images analysées (au-delà, on réduit)


# ------------------------------------------------------------------ lecture
def sonde(chemin):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,nb_frames,duration"
                        ":stream_side_data=rotation:format=duration,bit_rate,size", "-of", "json", chemin],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"{chemin} : fichier illisible ({r.stderr.strip()[:200]})")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s.get("codec_type") == "video"), None)
    if v is None:
        sys.exit(f"{chemin} : pas d'image dans ce fichier (pour un son, utiliser « ecouter »).")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []):
        rot = int(abs(float(sd.get("rotation", 0)))) % 180 or rot
    if rot == 90:
        w, h = h, w

    def frac(t):
        try:
            a, b = t.split("/"); return float(a) / float(b) if float(b) else 0.0
        except Exception:
            return 0.0
    ips = frac(v.get("avg_frame_rate", "0/1")) or frac(v.get("r_frame_rate", "0/1")) or 25.0
    duree = float(v.get("duration") or d["format"].get("duration") or 0)
    return {"largeur": w, "hauteur": h, "ips": ips, "duree": duree, "codec": v.get("codec_name"),
            "debit_kbps": int(d["format"].get("bit_rate") or 0) // 1000,
            "son": any(s.get("codec_type") == "audio" for s in d["streams"])}


def taille_analyse(w, h, cote=COTE):
    k = min(1.0, cote / max(w, h))
    return max(2, int(round(w * k / 2)) * 2), max(2, int(round(h * k / 2)) * 2)


def cadre_utile(chemin, S, debut=None, fin=None):
    """Repère les bandes noires sur 3 images et rend (bandes en %, cadre utile en fractions)."""
    d0 = debut or 0.0
    d1 = fin if fin is not None else S["duree"]
    b = None
    for k in (0.15, 0.5, 0.85):
        im = image_a(chemin, d0 + k * max(d1 - d0, 0.01), 320)
        if im is None:
            continue
        bb = bandes_noires(gris(np.array(im)))
        b = bb if b is None else [min(x, y) for x, y in zip(b, bb)]
    b = b or [0, 0, 0, 0]
    b = [v if v > 2 else 0.0 for v in b]
    if b[0] + b[1] > 80 or b[2] + b[3] > 80:                    # image presque toute noire : on garde tout
        return b, (0, 1, 0, 1)
    m = [v / 100 + 0.012 if v else 0.0 for v in b]            # petite marge : le bord d'une bande n'est jamais net
    return b, (m[0], 1 - m[1], m[2], 1 - m[3])


def images_video(chemin, w, h, debut=None, fin=None):
    """Toutes les images de la vidéo, une par une, en RVB réduit (w x h). Aucune image inventée ou sautée."""
    cmd = ["ffmpeg", "-loglevel", "error"]
    if debut:
        cmd += ["-ss", f"{debut}"]
    if fin is not None:
        cmd += ["-to", f"{fin}"]
    cmd += ["-i", chemin, "-an", "-vf", f"scale={w}:{h}:flags=area", "-fps_mode", "passthrough",
            "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.stdout.close(); p.wait()


def image_a(chemin, t, largeur=None):
    """Une image de la vidéo à l'instant t (secondes), en pleine taille ou réduite."""
    from PIL import Image
    import io
    vf = ["-vf", f"scale={largeur}:-2:flags=lanczos"] if largeur else []
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{max(t, 0):.3f}", "-i", chemin, "-frames:v", "1"] + vf +
                       ["-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    if not r.stdout:
        return None
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


# ------------------------------------------------------------------ mesures d'une image
def gris(rvb):
    return (0.299 * rvb[..., 0] + 0.587 * rvb[..., 1] + 0.114 * rvb[..., 2]).astype(np.float32)


def nettete(g):
    """Variance du laplacien : haute = détails fins, basse = flou. Mesurée sur l'image ramenée à 960 px au plus."""
    import cv2
    return float(cv2.Laplacian(g, cv2.CV_32F, ksize=3).var())


def rayures(g):
    """Rayures régulières horizontales ou verticales : part du détail fin qui est alignée en lignes ou colonnes."""
    import cv2
    r = g - cv2.GaussianBlur(g, (0, 0), 3)
    e = r.std() + 1e-6
    return float(r.mean(axis=1).std() / e), float(r.mean(axis=0).std() / e)


def bandes_noires(g, seuil=12):
    """Bandes unies sombres collées aux bords (haut, bas, gauche, droite), en % de la hauteur ou largeur."""
    h, w = g.shape
    lig, col = g.max(axis=1) < seuil, g.max(axis=0) < seuil

    def bord(v):
        n = 0
        while n < len(v) and v[n]:
            n += 1
        return n
    return [100 * bord(lig) / h, 100 * bord(lig[::-1]) / h, 100 * bord(col) / w, 100 * bord(col[::-1]) / w]


def coins_suspects(g, rvb=None):
    """Indice de logo, signature ou texte dans un coin : un coin bien plus chargé en traits nets que son voisinage.
    Ce n'est qu'un indice : la planche des coins est faite pour être regardée."""
    import cv2
    h, w = g.shape
    b = cv2.Canny(np.clip(g, 0, 255).astype(np.uint8), 80, 200) > 0
    ch, cw = max(8, int(h * 0.12)), max(8, int(w * 0.22))
    noms = {"haut-gauche": (0, 0), "haut-droit": (0, w - cw), "bas-gauche": (h - ch, 0), "bas-droit": (h - ch, w - cw)}
    out = {}
    for nom, (y, x) in noms.items():
        coin = b[y:y + ch, x:x + cw].mean()
        y2, x2 = (0 if y == 0 else h - 3 * ch), (0 if x == 0 else w - 2 * cw)
        zone = b[max(y2, 0):max(y2, 0) + 3 * ch, max(x2, 0):max(x2, 0) + 2 * cw].copy().astype(float)
        zy, zx = y - max(y2, 0), x - max(x2, 0)
        zone[zy:zy + ch, zx:zx + cw] = np.nan
        autour = np.nanmean(zone)
        out[nom] = {"traits": float(coin), "autour": float(autour)}
    return out


def mesures_image(rvb, alpha=None):
    import cv2
    g = gris(rvb)
    hsv = cv2.cvtColor(rvb, cv2.COLOR_RGB2HSV)
    rl, rc = rayures(g)
    M = {"nettete": nettete(g), "lumiere": float(g.mean()), "contraste": float(g.std()),
         "noir_pct": float(100 * (g < 16).mean()), "blanc_pct": float(100 * (g > 240).mean()),
         "couleur": float(hsv[..., 1].mean() / 2.55), "rayures_h": rl, "rayures_v": rc,
         "bandes": bandes_noires(g), "coins": coins_suspects(g)}
    if alpha is not None:
        M["transparent_pct"] = float(100 * (alpha < 8).mean())
        M["demi_transparent_pct"] = float(100 * ((alpha >= 8) & (alpha < 247)).mean())
    return M


# ------------------------------------------------------------------ analyse d'une vidéo
def analyser_video(chemin, debut=None, fin=None):
    import cv2
    S = sonde(chemin)
    w, h = taille_analyse(S["largeur"], S["hauteur"])
    bandes, (y0, y1, x0, x1) = cadre_utile(chemin, S, debut, fin)
    y0, y1, x0, x1 = int(y0 * h), int(round(y1 * h)), int(x0 * w), int(round(x1 * w))
    net, lum, ctr, dif, his, trem, noir, blanc, coul, dif2 = [], [], [], [], [], [], [], [], [], []
    prec = prec2 = None
    hprec = None
    somme = None
    ray = []
    for i, f in enumerate(images_video(chemin, w, h, debut, fin)):
        f = f[y0:y1, x0:x1]
        g = gris(f)
        net.append(nettete(g)); lum.append(float(g.mean())); ctr.append(float(g.std()))
        noir.append(float((g < 16).mean())); blanc.append(float((g > 240).mean()))
        hsv_s = cv2.cvtColor(f[::4, ::4], cv2.COLOR_RGB2HSV)[..., 1]
        coul.append(float(hsv_s.mean() / 2.55))
        hh = cv2.calcHist([f[::2, ::2]], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3).ravel()
        hh /= hh.sum() + 1e-9
        if prec is not None:
            dif.append(float(np.abs(g - prec).mean()))
            his.append(float(np.abs(hh - hprec).sum() / 2))
        if prec2 is not None:                                  # l'image du milieu contre la moyenne de ses voisines
            trem.append(float(np.abs(prec - (g + prec2) / 2).mean()))
            dif2.append(float(np.abs(g - prec2).mean()))         # écart avec l'image d'avant la précédente
        prec2, prec, hprec = prec, g, hh
        somme = g.copy() if somme is None else somme + g
        if i % 12 == 0:
            ray.append(rayures(g))
    n = len(net)
    if n == 0:
        sys.exit(f"{chemin} : aucune image lisible.")
    ips = S["ips"]
    dif, his, trem, lum_a = np.array(dif), np.array(his), np.array(trem), np.array(lum)
    # changements de plan : la répartition des couleurs change d'un coup ET l'image entière change
    plans, eclairs = [], []
    for k in range(len(dif)):
        voisin = np.median(dif[max(0, k - 6):k + 7])
        if (his[k] > 0.35 and dif[k] > 12) or (dif[k] > 35 and dif[k] > 4 * voisin + 5):
            apres = dif2[k] if k < len(dif2) else dif[k]        # l'image suivante est-elle encore différente d'avant ?
            avant = dif2[k - 1] if 1 <= k <= len(dif2) else dif[k]
            if min(apres, avant) < 0.5 * dif[k]:                # non : un éclair d'une image, pas un nouveau plan
                if not eclairs or (k + 1) / ips - eclairs[-1] > 0.15:
                    eclairs.append((k + 1) / ips)
                continue
            if not plans or (k + 1 - plans[-1]) / ips > 0.25:
                plans.append(k + 1)
    coupe = np.zeros(len(dif), bool)
    for p in plans:
        coupe[max(0, p - 2):p + 1] = True
    calme = ~coupe
    # images en double / figées
    double = dif < 0.06
    figes = []
    # relevé des passages figés (au moins 0,4 s)
    k = 0
    while k < len(double):
        if double[k]:
            j = k
            while j < len(double) and double[j]:
                j += 1
            if (j - k) / ips >= 0.4:
                figes.append((k / ips, (j - k) / ips))
            k = j
        else:
            k += 1
    # scintillement : la luminosité d'ensemble qui monte et descend d'une image à l'autre
    dl = np.diff(lum_a)
    dlc = dl[calme[:len(dl)]] if len(dl) else dl
    scint = float(np.median(np.abs(dlc))) if len(dlc) else 0.0
    alterne = float(np.mean(np.sign(dlc[1:]) * np.sign(dlc[:-1]) < 0)) if len(dlc) > 2 else 0.0
    vif = calme & ~double
    mouv = float(np.median(dif[vif])) if vif.any() else 0.0
    trem_c = trem[calme[1:len(trem) + 1]] if len(trem) else trem
    tremb = float(np.median(trem_c)) if len(trem_c) else 0.0
    net_a = np.array(net)
    med_net = float(np.median(net_a))
    flous = [i for i in range(n) if net_a[i] < 0.45 * med_net] if med_net > 0 else []
    g_moy = somme / n
    ray = np.array(ray)
    M = {**S, "images": n, "nettete": med_net, "nettete_min": float(net_a.min()), "nettete_max": float(net_a.max()),
         "t_plus_flou": float(net_a.argmin() / ips), "images_floues_pct": 100 * len(flous) / n,
         "lumiere": float(np.mean(lum)), "lumiere_min": float(np.min(lum)), "lumiere_max": float(np.max(lum)),
         "contraste": float(np.mean(ctr)), "noir_pct": float(100 * np.mean(noir)), "blanc_pct": float(100 * np.mean(blanc)),
         "couleur": float(np.mean(coul)),
         "mouvement": mouv, "tremblement": tremb, "tremblement_relatif": float(tremb / (mouv + 1e-6)),
         "scintillement": scint, "scintillement_alterne": alterne,
         "plans": [p / ips for p in plans], "doubles_pct": float(100 * double.mean()) if len(double) else 0.0,
         "figes": figes, "boucle_ecart": None,
         "rayures_h": float(ray[:, 0].mean()), "rayures_v": float(ray[:, 1].mean()),
         "bandes": bandes, "debut": debut or 0.0, "eclairs": eclairs,
         "coins": coins_suspects(g_moy),
         "_nettete": net, "_ips": ips}
    return M


# ------------------------------------------------------------------ avis
def avis_video(M):
    graves, reserves, bons, infos = [], [], [], []
    w, h = M["largeur"], M["hauteur"]
    forme = "vertical (Shorts)" if h > w * 1.5 else "horizontal" if w > h * 1.5 else "presque carré"
    infos.append(f"{w} x {h}, {forme}, {M['ips']:.0f} images/s, {M['images']} images, {M['debit_kbps']} kb/s")
    if min(w, h) < 700:
        infos.append("petite définition : sur un téléphone ça passe, en plein écran sur PC ce sera mou (l'outil « agrandir » peut aider)")
    # netteté (repères : clips nets 2 100 à 4 400 ; même clip flouté ou en basse définition : 50 à 350)
    n = M["nettete"]
    if n < 150:
        graves.append(f"image floue dans l'ensemble (netteté {n:.0f} ; un clip net fait plus de 2 000)")
    elif n < 1000:
        reserves.append(f"image molle, floue ou agrandie depuis une petite taille (netteté {n:.0f} ; un clip net fait plus de 2 000)")
    else:
        bons.append(f"image nette (netteté {n:.0f})")
    if M["images_floues_pct"] > 8:
        reserves.append(f"{M['images_floues_pct']:.0f} % des images sont bien plus floues que les autres "
                        f"(la pire vers {M['t_plus_flou']:.1f} s)")
    # lumière
    L = M["lumiere"]
    if L < 30:
        graves.append(f"image très sombre (luminosité {L:.0f} sur 255)")
    elif L < 55:
        reserves.append(f"image sombre (luminosité {L:.0f} sur 255) : normal pour une scène de nuit, sinon peu lisible sur un téléphone")
    elif L > 215:
        reserves.append(f"image très claire, délavée (luminosité {L:.0f} sur 255)")
    else:
        bons.append(f"luminosité correcte ({L:.0f} sur 255)")
    if M["contraste"] < 22:
        reserves.append(f"image plate, peu de contraste ({M['contraste']:.0f})")
    if M["blanc_pct"] > 12:
        reserves.append(f"{M['blanc_pct']:.0f} % de l'image est blanc brûlé")
    if M["noir_pct"] > 45:
        reserves.append(f"{M['noir_pct']:.0f} % de l'image est noir bouché")
    # images figées
    if M["figes"]:
        tot = sum(d for _, d in M["figes"])
        txt = ", ".join(f"{d:.1f} s à partir de {t + M['debut']:.1f} s" for t, d in M["figes"][:4])
        (graves if tot > 0.25 * max(M["duree"], 0.1) else reserves).append(f"image figée : {txt}")
    elif M["doubles_pct"] > 15:
        vraie = M["ips"] * (1 - M["doubles_pct"] / 100)
        (graves if vraie < 12 else reserves).append(f"{M['doubles_pct']:.0f} % d'images en double : la vidéo saccade "
                                                    f"(vraie cadence proche de {vraie:.0f} images/s)")
    elif M["mouvement"] < 0.35:
        reserves.append("presque rien ne bouge : on dirait une image fixe")
    else:
        bons.append("pas d'image figée ni en double")
    # scintillement et tremblement
    if M["scintillement"] > 2.0 and M["scintillement_alterne"] > 0.6:
        graves.append(f"la lumière bat d'une image à l'autre (scintillement {M['scintillement']:.1f} ; un clip propre : moins de 0,4)")
    elif M["scintillement"] > 0.8 and M["scintillement_alterne"] > 0.6:
        reserves.append(f"léger battement de lumière (scintillement {M['scintillement']:.1f} ; un clip propre : moins de 0,4)")
    if M["tremblement"] > 5.0 and M["tremblement_relatif"] > 0.7:
        reserves.append(f"les détails bouillonnent d'une image à l'autre (tremblement {M['tremblement']:.1f}) : "
                        "défaut courant des vidéos faites par IA, à vérifier sur la planche serrée (--pas 0.05)")
    # plans
    if M["plans"]:
        infos.append(f"{len(M['plans'])} changement(s) de plan : " +
                     ", ".join(f"{t + M['debut']:.2f} s" for t in M["plans"][:12]) + (" …" if len(M["plans"]) > 12 else ""))
    else:
        infos.append("un seul plan, sans coupure franche (un fondu enchaîné ne se voit que sur la planche)")
    if M["eclairs"]:
        infos.append("éclair d'une seule image vers " + ", ".join(f"{t + M['debut']:.2f} s" for t in M["eclairs"][:8]))
    susp = [k for k, c in M["coins"].items() if c["traits"] > 0.02 and c["traits"] > 4 * c["autour"] + 0.01]
    if susp and M["mouvement"] > 1.0:
        reserves.append("quelque chose de net reste immobile dans un coin (" + ", ".join(susp) +
                        ") pendant que le reste bouge : logo, texte ou signature possible, à regarder avec --coins")
    b = M["bandes"]
    if max(b) > 2:
        noms = ["en haut", "en bas", "à gauche", "à droite"]
        reserves.append("bandes noires : " + ", ".join(f"{v:.0f} % {noms[i]}" for i, v in enumerate(b) if v > 2))
    if max(M["rayures_h"], M["rayures_v"]) > 0.40:
        reserves.append("rayures régulières dans l'image (" +
                        ("horizontales" if M["rayures_h"] >= M["rayures_v"] else "verticales") + ")")
    if not M["son"]:
        infos.append("pas de piste son")
    verdict = "à refaire" if graves else "bon" if not reserves else "bon, avec réserves" if len(reserves) <= 2 else "moyen"
    return {"verdict": verdict, "graves": graves, "reserves": reserves, "bons": bons, "infos": infos}


def avis_image(M, w, h):
    graves, reserves, bons, infos = [], [], [], []
    infos.append(f"{w} x {h}")
    n = M["nettete"]
    if n < 150:
        graves.append(f"image floue (netteté {n:.0f} ; une image nette fait plus de 2 000)")
    elif n < 1000:
        reserves.append(f"image molle, floue ou agrandie depuis une petite taille (netteté {n:.0f} ; une image nette fait plus de 2 000)")
    else:
        bons.append(f"image nette (netteté {n:.0f})")
    L = M["lumiere"]
    if "transparent_pct" in M and M["transparent_pct"] > 1:
        infos.append(f"fond transparent sur {M['transparent_pct']:.0f} % de l'image, bord adouci sur {M['demi_transparent_pct']:.1f} %")
    else:
        if L < 30:
            graves.append(f"image très sombre (luminosité {L:.0f} sur 255)")
        elif L < 55:
            reserves.append(f"image sombre (luminosité {L:.0f} sur 255) : normal pour une scène de nuit")
        elif L > 215:
            reserves.append(f"image très claire, délavée (luminosité {L:.0f} sur 255)")
        else:
            bons.append(f"luminosité correcte ({L:.0f} sur 255)")
        if M["contraste"] < 22:
            reserves.append(f"image plate, peu de contraste ({M['contraste']:.0f})")
    b = M["bandes"]
    if max(b) > 2 and M.get("transparent_pct", 0) <= 1:
        noms = ["en haut", "en bas", "à gauche", "à droite"]
        reserves.append("bandes noires : " + ", ".join(f"{v:.0f} % {noms[i]}" for i, v in enumerate(b) if v > 2))
    if max(M["rayures_h"], M["rayures_v"]) > 0.40:
        reserves.append("rayures régulières dans l'image (" +
                        ("horizontales" if M["rayures_h"] >= M["rayures_v"] else "verticales") + ")")
    infos.append("logo, signature ou texte parasite : pas de détection automatique sur une image fixe, regarder la planche des coins")
    verdict = "à refaire" if graves else "bon" if not reserves else "bon, avec réserves" if len(reserves) <= 2 else "moyen"
    return {"verdict": verdict, "graves": graves, "reserves": reserves, "bons": bons, "infos": infos}


# ------------------------------------------------------------------ planches
def _police(t):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(POLICE, t)
    except Exception:
        return ImageFont.load_default()


def _etiquette(d, x, y, texte, taille, fond=(0, 0, 0), encre=(255, 255, 255)):
    f = _police(taille)
    b = d.textbbox((x, y), texte, font=f)
    d.rectangle((b[0] - 4, b[1] - 3, b[2] + 4, b[3] + 3), fill=fond)
    d.text((x, y), texte, font=f, fill=encre)


def planche_video(chemin, M, sortie, pas=None, nb=None, debut=None, fin=None, largeur=1600):
    from PIL import Image, ImageDraw
    d0 = debut or 0.0
    d1 = fin if fin is not None else d0 + M["images"] / M["ips"]
    duree = max(d1 - d0, 1.0 / M["ips"])
    if pas:
        temps = list(np.arange(d0, d1 - 1e-6, pas))
    else:
        nb = nb or (12 if duree <= 8 else 16 if duree <= 30 else 24)
        temps = list(d0 + (np.arange(nb) + 0.5) * duree / nb)
    temps = temps[:120]
    w, h = M["largeur"], M["hauteur"]
    cols = int(np.clip(round(np.sqrt(len(temps) * (h / w) * 1.9)), 2, 10))   # planche plus large que haute
    cols = min(cols, len(temps))
    tw = min(int(largeur / cols), w)
    th = int(round(tw * h / w))
    lignes = int(np.ceil(len(temps) / cols))
    P = Image.new("RGB", (cols * tw, lignes * th), (18, 18, 18))
    D = ImageDraw.Draw(P)
    net, ips, med = M["_nettete"], M["_ips"], M["nettete"]
    plans = [t + d0 for t in M["plans"]]
    for i, t in enumerate(temps):
        im = image_a(chemin, t, tw)
        if im is None:
            continue
        x, y = (i % cols) * tw, (i // cols) * th
        P.paste(im.resize((tw, th)), (x, y))
        ts = max(13, tw // 14)
        _etiquette(D, x + 6, y + 5, f"{t:.2f} s", ts)
        k = int(round((t - d0) * ips))
        if 0 <= k < len(net) and med > 0 and net[k] < 0.45 * med:
            _etiquette(D, x + 6, y + th - ts - 12, "flou", ts, fond=(190, 30, 30))
        if i + 1 < len(temps) and any(t < p <= temps[i + 1] for p in plans):
            _etiquette(D, x + tw - ts * 5, y + 5, "coupe >", ts, fond=(200, 120, 0))
        D.rectangle((x, y, x + tw - 1, y + th - 1), outline=(18, 18, 18))
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    P.save(sortie)
    return sortie, len(temps)


def planche_comparer_videos(chemins, Ms, sortie, nb=6, largeur=1600):
    from PIL import Image, ImageDraw
    commun = min(M["images"] / M["ips"] for M in Ms)
    temps = list((np.arange(nb) + 0.5) * commun / nb)
    hmax = 0
    tuiles = []
    for c, M in zip(chemins, Ms):
        tw = min(int(largeur / nb), M["largeur"])
        ligne = [image_a(c, t, tw) for t in temps]
        ligne = [im for im in ligne if im is not None]
        tuiles.append(ligne)
    tw = min(im.size[0] for l in tuiles for im in l)
    bandeau = max(26, tw // 9)
    hs = [int(round(tw * M["hauteur"] / M["largeur"])) for M in Ms]
    P = Image.new("RGB", (tw * nb, sum(hs) + bandeau * len(Ms)), (18, 18, 18))
    D = ImageDraw.Draw(P)
    y = 0
    for c, ligne, hh in zip(chemins, tuiles, hs):
        D.text((8, y + 4), os.path.basename(c), font=_police(bandeau - 10), fill=(255, 220, 120))
        y += bandeau
        for i, im in enumerate(ligne):
            P.paste(im.resize((tw, hh)), (i * tw, y))
            _etiquette(D, i * tw + 6, y + 5, f"{temps[i]:.2f} s", max(13, tw // 14))
        y += hh
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    P.save(sortie)
    return sortie


def planche_coins(im, sortie, part=0.28, cote=640):
    """Les 4 coins en gros, côte à côte : c'est là que se cachent faux logos, signatures et textes parasites."""
    from PIL import Image, ImageDraw
    w, h = im.size
    cw, ch = int(w * part), int(h * part)
    k = cote / max(cw, ch)
    tw, th = int(cw * k), int(ch * k)
    P = Image.new("RGB", (tw * 2 + 6, th * 2 + 6), (255, 0, 255))
    D = ImageDraw.Draw(P)
    for nom, (x, y), (px, py) in (("haut-gauche", (0, 0), (0, 0)), ("haut-droit", (w - cw, 0), (tw + 6, 0)),
                                  ("bas-gauche", (0, h - ch), (0, th + 6)), ("bas-droit", (w - cw, h - ch), (tw + 6, th + 6))):
        P.paste(im.crop((x, y, x + cw, y + ch)).resize((tw, th), Image.LANCZOS), (px, py))
        _etiquette(D, px + 6, py + 5, nom, 16)
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    P.save(sortie)
    return sortie


def ouvrir_image(chemin):
    from PIL import Image
    im = Image.open(chemin)
    alpha = np.array(im.convert("RGBA"))[..., 3] if im.mode in ("RGBA", "LA", "P") and "A" in im.convert("RGBA").getbands() else None
    if alpha is not None and alpha.min() == 255:
        alpha = None
    return im.convert("RGB"), alpha


def comparer_images(a, b, sortie, largeur=1600):
    """Avant / après / carte des différences, plus un gros plan de l'endroit qui a le plus changé."""
    from PIL import Image, ImageDraw
    import cv2
    from skimage.metrics import structural_similarity
    A, _ = ouvrir_image(a); B, _ = ouvrir_image(b)
    note = None
    if A.size != B.size:
        note = f"tailles différentes ({A.size[0]} x {A.size[1]} contre {B.size[0]} x {B.size[1]}) : la première est agrandie à la taille de la seconde pour comparer"
        A = A.resize(B.size, Image.LANCZOS)
    x, y = np.array(A).astype(np.float32), np.array(B).astype(np.float32)
    d = np.abs(x - y).mean(axis=2)
    ga, gb = gris(x), gris(y)
    ssim = float(structural_similarity(ga, gb, data_range=255))
    eqm = float(((x - y) ** 2).mean())
    psnr = float(99.0 if eqm < 1e-9 else 10 * np.log10(255 ** 2 / eqm))
    change = d > 12
    R = {"identiques": bool(d.max() == 0), "ressemblance": ssim, "psnr_db": psnr, "change_pct": float(100 * change.mean()),
         "ecart_moyen": float(d.mean()), "nettete_avant": nettete(cv2.resize(ga, taille_analyse(*A.size))),
         "nettete_apres": nettete(cv2.resize(gb, taille_analyse(*B.size))),
         "lumiere_avant": float(ga.mean()), "lumiere_apres": float(gb.mean()), "note": note}
    w, h = B.size
    zoom = None
    if change.any():
        flou = cv2.blur(change.astype(np.float32), (max(3, w // 8) | 1, max(3, h // 8) | 1))
        cy, cx = np.unravel_index(flou.argmax(), flou.shape)
        zw, zh = max(64, w // 4), max(64, h // 4)
        x0, y0 = int(np.clip(cx - zw // 2, 0, w - zw)), int(np.clip(cy - zh // 2, 0, h - zh))
        zoom = (x0, y0, x0 + zw, y0 + zh)
        R["zone"] = {"x_pct": 100 * (x0 + zw / 2) / w, "y_pct": 100 * (y0 + zh / 2) / h}
    carte = np.clip(d * 4, 0, 255).astype(np.uint8)
    carte = Image.fromarray(cv2.cvtColor(cv2.applyColorMap(carte, cv2.COLORMAP_INFERNO), cv2.COLOR_BGR2RGB))
    tw = min(largeur // 3, w); th = int(round(tw * h / w))
    bas = th if zoom else 0
    P = Image.new("RGB", (tw * 3, th + bas), (18, 18, 18))
    D = ImageDraw.Draw(P)
    for i, (im, nom) in enumerate(((A, "avant"), (B, "après"), (carte, "différences (x4)"))):
        t = im.resize((tw, th), Image.LANCZOS)
        P.paste(t, (i * tw, 0))
        if zoom:
            k = tw / w
            D.rectangle((i * tw + zoom[0] * k, zoom[1] * k, i * tw + zoom[2] * k, zoom[3] * k), outline=(0, 255, 120), width=2)
            z = im.crop(zoom)
            kz = min(tw / z.size[0], th / z.size[1])
            z = z.resize((int(z.size[0] * kz), int(z.size[1] * kz)), Image.LANCZOS if kz < 1 else Image.NEAREST if kz > 3 else Image.BICUBIC)
            P.paste(z, (i * tw, th))
            _etiquette(D, i * tw + 6, th + 5, f"gros plan · {nom}", 16)
        _etiquette(D, i * tw + 6, 5, nom, 18)
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    P.save(sortie)
    R["image"] = sortie
    return R


# ------------------------------------------------------------------ affichage
def afficher_avis(A):
    print(f"  AVIS : {A['verdict'].upper()}")
    for k, s in (("graves", "✘"), ("reserves", "~"), ("bons", "✔"), ("infos", "·")):
        for l in A[k]:
            print(f"    {s} {l}")


def regarder_video(chemin, a, dossier):
    nom = os.path.splitext(os.path.basename(chemin))[0]
    M = analyser_video(chemin, a.debut, a.fin)
    A = avis_video(M)
    print(f"=== {os.path.basename(chemin)} ===")
    print(f"  {M['duree']:.1f} s" + (f" (regardé de {a.debut or 0:.1f} à {a.fin if a.fin is not None else M['duree']:.1f} s)"
                                     if a.debut or a.fin is not None else ""))
    print(f"  Netteté {M['nettete']:.0f} (de {M['nettete_min']:.0f} à {M['nettete_max']:.0f}) ; luminosité {M['lumiere']:.0f}/255 "
          f"(de {M['lumiere_min']:.0f} à {M['lumiere_max']:.0f}) ; contraste {M['contraste']:.0f} ; couleur {M['couleur']:.0f} %")
    print(f"  Mouvement {M['mouvement']:.1f} ; tremblement {M['tremblement']:.1f} ; scintillement {M['scintillement']:.2f} ; "
          f"images en double {M['doubles_pct']:.0f} %")
    afficher_avis(A)
    sortie = a.sortie or f"{dossier}/{nom}_planche.png"
    p, nb = planche_video(chemin, M, sortie, a.pas, a.images, a.debut, a.fin)
    print(f"  Planche de {nb} images : {p}")
    R = {"fichier": chemin, "mesures": {k: v for k, v in M.items() if not k.startswith("_")}, "avis": A, "planche": p}
    if a.coins:
        im = image_a(chemin, (a.debut or 0) + M["images"] / M["ips"] / 2)
        if im is not None:
            R["coins"] = planche_coins(im, f"{dossier}/{nom}_coins.png")
            print(f"  Les 4 coins en gros (image du milieu) : {R['coins']}")
    if a.instant is not None:
        im = image_a(chemin, a.instant)
        if im is not None:
            R["instant"] = f"{dossier}/{nom}_{a.instant:.2f}s.png"
            im.save(R["instant"])
            print(f"  Image entière à {a.instant:.2f} s : {R['instant']}")
    if M["son"] and not a.sans_son:
        print("  --- la piste son, passée à l'oreille ---")
        sys.path.insert(0, ICI)
        import ecouter
        Rs = ecouter.analyser(chemin, img=f"{dossier}/{nom}_son.png", rapide=False)
        ecouter.afficher(Rs)
        R["son"] = Rs.get("avis")
    return R, M


def regarder_image(chemin, a, dossier):
    import cv2
    nom = os.path.splitext(os.path.basename(chemin))[0]
    im, alpha = ouvrir_image(chemin)
    w, h = im.size
    tw, th = taille_analyse(w, h)
    petit = np.array(im.resize((tw, th)))
    pa = cv2.resize(alpha, (tw, th)) if alpha is not None else None
    M = mesures_image(petit, pa)
    A = avis_image(M, w, h)
    print(f"=== {os.path.basename(chemin)} ===")
    print(f"  Netteté {M['nettete']:.0f} ; luminosité {M['lumiere']:.0f}/255 ; contraste {M['contraste']:.0f} ; couleur {M['couleur']:.0f} %")
    afficher_avis(A)
    R = {"fichier": chemin, "mesures": M, "avis": A}
    if True:
        R["coins"] = planche_coins(im, a.sortie or f"{dossier}/{nom}_coins.png")
        print(f"  Les 4 coins en gros : {R['coins']}")
    return R


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fichiers", nargs="+")
    p.add_argument("--pas", type=float, help="secondes entre deux images de la planche (ex. 0.25)")
    p.add_argument("--images", type=int, help="nombre d'images sur la planche (défaut 12 à 24 selon la durée)")
    p.add_argument("--debut", type=float, help="ne regarder qu'à partir de cet instant (s)")
    p.add_argument("--fin", type=float, help="ne regarder que jusqu'à cet instant (s)")
    p.add_argument("--instant", type=float, help="sortir aussi l'image entière à cet instant (s)")
    p.add_argument("--comparer", action="store_true", help="deux fichiers côte à côte (2 vidéos ou 2 images)")
    p.add_argument("--coins", action="store_true", help="vidéo : sortir aussi les 4 coins en gros (faux logo, signature) ; toujours fait pour une image")
    p.add_argument("--sans-son", action="store_true", help="ne pas passer la piste son à « ecouter »")
    p.add_argument("--sortie", help="nom de la planche (défaut : /tmp/oia_regard/<nom>_planche.png)")
    p.add_argument("--dossier", default="/tmp/oia_regard", help="où ranger les images produites")
    p.add_argument("--json", action="store_true", help="tout sortir en JSON")
    a = p.parse_args()
    os.makedirs(a.dossier, exist_ok=True)
    est_image = [f.lower().endswith(IMAGES) for f in a.fichiers]
    tout = []
    if a.comparer:
        if len(a.fichiers) != 2 or est_image[0] != est_image[1]:
            sys.exit("--comparer attend deux vidéos, ou deux images.")
        n0, n1 = (os.path.splitext(os.path.basename(f))[0] for f in a.fichiers)
        sortie = a.sortie or f"{a.dossier}/{n0}_contre_{n1}.png"
        if est_image[0]:
            R = comparer_images(a.fichiers[0], a.fichiers[1], sortie)
            print(f"=== {os.path.basename(a.fichiers[0])}  →  {os.path.basename(a.fichiers[1])} ===")
            if R["note"]:
                print(f"  · {R['note']}")
            if R["identiques"]:
                print("  Les deux images sont identiques, au pixel près.")
            else:
                print(f"  Ressemblance {100 * R['ressemblance']:.0f} % ; {R['change_pct']:.1f} % de l'image a nettement changé ; "
                      f"écart moyen {R['ecart_moyen']:.1f}/255")
                dn = R["nettete_apres"] / (R["nettete_avant"] + 1e-6)
                print(f"  Netteté {R['nettete_avant']:.0f} → {R['nettete_apres']:.0f} "
                      f"({'plus net' if dn > 1.15 else 'plus flou' if dn < 0.87 else 'pareil'}) ; "
                      f"luminosité {R['lumiere_avant']:.0f} → {R['lumiere_apres']:.0f}")
                if "zone" in R:
                    print(f"  Le plus gros changement est vers {R['zone']['x_pct']:.0f} % de la largeur, {R['zone']['y_pct']:.0f} % de la hauteur (cadre vert)")
            print(f"  Avant / après / différences : {R['image']}")
            tout.append(R)
        else:
            a.sortie = None
            Ms = []
            for f in a.fichiers:
                R, M = regarder_video(f, a, a.dossier)
                tout.append(R); Ms.append(M)
                print()
            s = planche_comparer_videos(a.fichiers, Ms, sortie, a.images or 6)
            print(f"Côte à côte, aux mêmes instants : {s}")
            cles = (("netteté", "nettete", "{:.0f}"), ("luminosité", "lumiere", "{:.0f}"), ("mouvement", "mouvement", "{:.1f}"),
                    ("tremblement", "tremblement", "{:.1f}"), ("scintillement", "scintillement", "{:.2f}"))
            for nom, k, f in cles:
                print(f"  {nom:<14} " + "   contre   ".join(f.format(M[k]) for M in Ms))
            tout.append({"cote_a_cote": s})
    else:
        for f, img in zip(a.fichiers, est_image):
            if img:
                tout.append(regarder_image(f, a, a.dossier))
            else:
                tout.append(regarder_video(f, a, a.dossier)[0])
            print()
    if a.json:
        print(json.dumps(tout, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
