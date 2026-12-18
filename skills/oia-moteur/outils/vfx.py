"""Œil VFX : juge un effet visuel de jeu (clip vidéo ou image) et donne une note sur 100, un avis en français
et une planche annotée.

  oia vfx clip.mp4                     clip filmé caméra fixe (le mieux : 1 s de calme avant l'effet)
  oia vfx clip.mp4 --fond calme.png    image de la même vue sans l'effet (plus précis)
  oia vfx capture.png                  une image seule (instantané de l'effet)
  oia vfx dossier_rafale/ --ips 10     une rafale de captures prises 10 fois par seconde (ordre alphabétique)
  options : --ultime (attaque ultime : jusqu'à 2 s permis)  --couleur "#4D8FB2" (couleur attendue du pouvoir)
            --debut 1.2 --fin 3.5  --ia (deuxième avis de l'IA d'image, ~1 min)  --json  --dossier /tmp/oia_yeux

Mesures (règles RELL Seas + charte Ruin Seas) : durée, montée, retombée, flash d'impact, clignotement,
part d'écran couverte, centre (joueur) masqué, nombre de couleurs, blanc brûlé, contraste avec le décor,
teinte plein écran trop longue.
"""
import argparse, json, os, sys, time
import numpy as np
import cv2
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oeil_commun import (lab, teinte_groupes, nom_couleur, hex_rgb, ecrire_planche, demander_ia, verdict, police,
                         charger_bareme)

LARG = 480          # largeur de travail
SEUIL = 22.0        # écart de couleur (ΔE) au-delà duquel un pixel « fait partie de l'effet »


def lire_clip(chemin, debut=None, fin=None, ips=10.0):
    if os.path.isdir(chemin):                                   # rafale de captures (une image tous les 1/ips s)
        fs = sorted(f for f in os.listdir(chemin) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))
        imgs = []
        for f in fs:
            im = cv2.imread(os.path.join(chemin, f))
            if im is None: continue
            h, w = im.shape[:2]
            imgs.append(cv2.cvtColor(cv2.resize(im, (LARG, int(round(h * LARG / w))), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
        return np.array(imgs), float(ips)
    cap = cv2.VideoCapture(chemin)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if fps > 120 or fps < 5: fps = 30.0
    imgs, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok: break
        t = i / fps; i += 1
        if debut is not None and t < debut: continue
        if fin is not None and t > fin: break
        h, w = f.shape[:2]
        f = cv2.resize(f, (LARG, int(round(h * LARG / w))), interpolation=cv2.INTER_AREA)
        imgs.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    cap.release()
    return np.array(imgs), fps


def masque_effet(lab_img, lab_fond):
    d = np.linalg.norm(lab_img - lab_fond, axis=2)
    m = (d > SEUIL).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return m.astype(bool), d


def zone_centre(h, w):
    z = np.zeros((h, w), bool); z[int(h * .30):int(h * .75), int(w * .35):int(w * .65)] = True
    return z


def couleurs_effet(pix):
    """Groupes de teintes vives de l'effet + part de blanc et de noir."""
    if len(pix) < 50: return [], 0.0, 0.0
    L = lab(pix.reshape(-1, 1, 3)).reshape(-1, 3)
    chroma = np.hypot(L[:, 1], L[:, 2])
    blanc = float(np.mean((L[:, 0] > 84) & (chroma < 20)))
    noir = float(np.mean(L[:, 0] < 12))
    groupes, _ = teinte_groupes(pix, seuil_part=0.12)
    return groupes, blanc, noir


def analyser_clip(imgs, fps, fond=None, ultime=False, couleur=None):
    n, h, w = imgs.shape[:3]
    labs = np.array([lab(f) for f in imgs])
    if fond is not None:
        f = cv2.resize(fond, (w, h), interpolation=cv2.INTER_AREA); lab_fond = lab(f)
    else:
        # décor = images calmes du début et de la fin du clip (filmer 0,5 s avant et après l'effet)
        k = max(3, min(8, n // 8))
        lab_fond = np.median(np.concatenate([labs[:k], labs[-k:]]), axis=0)
    centre = zone_centre(h, w)
    cov, cov_c, lum, d_moy, masques = [], [], [], [], []
    teinte = []
    for k in range(n):
        m, d = masque_effet(labs[k], lab_fond)
        masques.append(m)
        cov.append(m.mean()); cov_c.append(m[centre].mean()); lum.append(labs[k][..., 0].mean())
        d_moy.append(float(np.median(d[m])) if m.sum() > 30 else 0.0)
        # teinte plein écran : presque tout l'écran décalé faiblement dans la même direction
        dl = (labs[k] - lab_fond).reshape(-1, 3)
        teinte.append(float(np.mean(np.linalg.norm(dl, axis=1) > 6)) > 0.70 and np.linalg.norm(np.median(dl, axis=0)) > 5)
    cov, cov_c, lum = np.array(cov), np.array(cov_c), np.array(lum)
    pic = int(np.argmax(cov)); cmax = float(cov[pic])
    actif = cov > max(0.008, 0.10 * cmax)
    if not actif.any() or cmax < 0.004:
        return {"vide": True, "n": n, "fps": fps}
    a0, a1 = int(np.argmax(actif)), int(n - 1 - np.argmax(actif[::-1]))
    duree = (a1 - a0 + 1) / fps
    montee = (pic - a0) / fps; retombee = (a1 - pic + 1) / fps
    # flash d'impact : pic de luminosité bref (1-2 images) près du pic de l'effet
    dl = np.diff(lum)
    flash = False
    for k in range(max(1, pic - 4), min(n - 2, pic + 4)):
        if lum[k] - lum[k - 1] > 4 and lum[k] - lum[min(n - 1, k + 2)] > 3: flash = True
    # clignotement : allers-retours de la couverture pendant l'effet
    seg = cov[a0:a1 + 1]
    dd = np.diff(seg); amp = 0.15 * cmax
    signes = np.sign(dd[np.abs(dd) > amp])
    inversions = int(np.sum(signes[1:] != signes[:-1])) if len(signes) > 1 else 0
    clign_par_s = inversions / max(duree, 0.2)
    # couleurs autour du pic
    pix = np.concatenate([imgs[k][masques[k]] for k in range(max(0, pic - 2), min(n, pic + 3))])
    if len(pix) > 60000: pix = pix[np.random.default_rng(0).choice(len(pix), 60000, replace=False)]
    groupes, blanc, noir = couleurs_effet(pix)
    temps_centre = float(np.sum(cov_c > 0.45)) / fps
    temps_teinte = float(np.sum(teinte)) / fps
    # lisibilité : couleur de l'effet au pic contre le décor juste autour (anneau de 12 px)
    mp = masques[pic].astype(np.uint8)
    anneau = cv2.dilate(mp, np.ones((25, 25), np.uint8)).astype(bool) & ~mp.astype(bool)
    contraste = float(np.linalg.norm(np.median(labs[pic][mp.astype(bool)], axis=0) - np.median(lab_fond[anneau], axis=0))) if mp.sum() > 30 and anneau.sum() > 30 else 0.0
    r = dict(vide=False, n=n, fps=fps, duree=duree, montee=montee, retombee=retombee, pic_s=pic / fps,
             debut_s=a0 / fps, couverture_max=cmax, flash=flash, clignotements_s=clign_par_s,
             couleurs=[(g[0], round(g[1], 2)) for g in groupes], couleurs_rgb=[g[2] for g in groupes],
             blanc=blanc, noir=noir, centre_cache_s=temps_centre, teinte_s=temps_teinte, contraste=contraste,
             courbe=cov.tolist(), images_cles=[a0, (a0 + pic) // 2, pic, (pic + a1) // 2, a1], ultime=ultime)
    r["problemes"] = juger(r, couleur)
    r["note"] = noter(r["problemes"])
    return r, masques


def juger(r, couleur=None, image_seule=False):
    P = []   # (gravité 1-3, catégorie, message)
    lim = 2.2 if r.get("ultime") else 1.05
    if not image_seule:
        d = r["duree"]
        if d > lim * 1.6: P.append((3, "duree", f"l'effet dure {d:.2f} s : beaucoup trop long (viser {'2 s max pour un ultime' if r['ultime'] else 'moins de 1 s'})"))
        elif d > lim: P.append((2, "duree", f"l'effet dure {d:.2f} s : un peu long (viser {'2 s max' if r['ultime'] else 'moins de 1 s'})"))
        if d < 0.15: P.append((2, "duree", f"l'effet ne dure que {d:.2f} s : trop court pour être vu"))
        if r["montee"] > 0.35 and not r.get("ultime"): P.append((2, "rythme", f"montée lente ({r['montee']:.2f} s avant le pic ; viser 0,1 à 0,2 s d'anticipation)"))
        if d >= 0.3 and r["retombee"] < 0.12: P.append((1, "rythme", f"coupure sèche après le pic ({r['retombee']:.2f} s ; viser 0,3 à 0,6 s de retombée)"))
        if r["retombee"] > (1.6 if r.get("ultime") else 0.9): P.append((1, "rythme", f"retombée qui traîne ({r['retombee']:.2f} s ; viser 0,3 à 0,6 s)"))
        if not r["flash"] and d >= 0.25: P.append((1, "impact", "pas de flash d'impact (une image plus claire au moment du coup donne du poids)"))
        if r["clignotements_s"] > 6: P.append((3, "clignote", f"l'effet clignote ({r['clignotements_s']:.0f} allers-retours par seconde) : fatigant à regarder"))
        elif r["clignotements_s"] > 3.5: P.append((2, "clignote", f"l'effet scintille ({r['clignotements_s']:.0f} allers-retours par seconde)"))
        if r["teinte_s"] > 2.0: P.append((2, "teinte", f"teinte de tout l'écran pendant {r['teinte_s']:.1f} s (2 s maximum)"))
        if r["centre_cache_s"] > 0.35: P.append((2 if r["centre_cache_s"] < 0.8 else 3, "centre", f"le centre (le joueur) est caché pendant {r['centre_cache_s']:.2f} s"))
    c = r["couverture_max"]
    if c > 0.55: P.append((3, "ecran", f"au plus fort, l'effet couvre {c:.0%} de l'écran : on ne voit plus le jeu"))
    elif c > 0.35: P.append((2, "ecran", f"au plus fort, l'effet couvre {c:.0%} de l'écran (viser 35 % au plus, hors ultime)"))
    elif c < 0.012 and not image_seule: P.append((1, "ecran", f"l'effet est minuscule ({c:.1%} de l'écran) : on risque de ne pas le voir"))
    vives = [g for g in r["couleurs"] if g[0] not in ("blanc", "noir", "gris", "gris clair")]
    if len(vives) >= 3: P.append((3 if len(vives) >= 4 else 2, "couleurs", f"{len(vives)} couleurs vives mélangées ({', '.join(g[0] for g in vives)}) : un pouvoir = 1 couleur dominante + du blanc"))
    if r["blanc"] > 0.45: P.append((2, "blanc", f"{r['blanc']:.0%} de l'effet est du blanc pur : la couleur du pouvoir disparaît (blanc brûlé)"))
    if r["contraste"] and r["contraste"] < 35: P.append((2, "fond", f"l'effet se distingue mal du décor autour (écart de couleur {r['contraste']:.0f} ; viser 35 et plus)"))
    if couleur and r.get("couleurs_rgb"):
        cible = lab(np.uint8([[hex_rgb(couleur)]]))[0, 0]
        dist = min(float(np.linalg.norm(lab(np.uint8([[g]]))[0, 0][1:] - cible[1:])) for g in r["couleurs_rgb"])
        if dist > 30: P.append((2, "couleurs", f"la couleur attendue {couleur} n'est pas la couleur dominante de l'effet"))
    return P


POIDS = {"duree": 22, "rythme": 10, "impact": 6, "clignote": 18, "teinte": 10, "centre": 16, "ecran": 20,
         "couleurs": 16, "blanc": 12, "fond": 14}


def noter(P):
    tot = {}
    for g, cat, _ in P:
        tot[cat] = tot.get(cat, 0) + POIDS[cat] * {3: 1.0, 2: 0.6, 1: 0.3}[g]
    note = int(max(0, round(100 - sum(min(v, POIDS[k]) for k, v in tot.items()))))
    if any(g == 3 for g, _, _ in P): note = min(note, 59)          # un défaut grave = à revoir, quoi qu'il arrive
    elif any(g == 2 for g, _, _ in P): note = min(note, 79)
    return note


def analyser_image(img, fond=None, couleur=None, hud=None):
    """Image seule : l'effet = ce qui tranche nettement avec son entourage (très vif, très clair ou très sombre)."""
    h0, w0 = img.shape[:2]
    img = cv2.resize(img, (LARG, int(round(h0 * LARG / w0))), interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    L = lab(img)
    if fond is not None:
        m, d = masque_effet(L, lab(cv2.resize(fond, (w, h))))
    else:
        # décor estimé à grande échelle (un effet de 30 % de l'écran ne doit pas devenir « le décor »)
        petit = cv2.resize(img, (w // 6, h // 6), interpolation=cv2.INTER_AREA)
        bg = cv2.resize(cv2.medianBlur(petit, 15), (w, h), interpolation=cv2.INTER_LINEAR)
        d = np.linalg.norm(L - lab(bg), axis=2)
        chroma = np.hypot(L[..., 1], L[..., 2])
        m = (d > 30) & ((chroma > 58) | ((L[..., 0] > 88) & (chroma < 25)))
        if hud is not None: m &= ~hud
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        nb, lbl, st, _ = cv2.connectedComponentsWithStats(m)
        garde = np.zeros(nb, bool); garde[1:] = st[1:, cv2.CC_STAT_AREA] > 0.004 * h * w
        # un effet a une couleur rare dans la scène ; une couleur qu'on retrouve ailleurs (herbe, arbres) est du décor
        Lp = L[::2, ::2].reshape(-1, 3); lp = lbl[::2, ::2].reshape(-1)
        for k in np.nonzero(garde)[0]:
            moy = np.median(L[lbl == k], axis=0)
            proche = np.linalg.norm(Lp - moy, axis=1) < 16
            ailleurs = np.sum(proche & (lp != k)); dedans = max(np.sum(lp == k), 1)
            if ailleurs > 0.8 * dedans: garde[k] = False
        m = garde[lbl]
    pix = img[m]
    groupes, blanc, noir = couleurs_effet(pix)
    r = dict(vide=bool(m.mean() < 0.004), couverture_max=float(m.mean()), centre=float(m[zone_centre(h, w)].mean()),
             couleurs=[(g[0], round(g[1], 2)) for g in groupes], couleurs_rgb=[g[2] for g in groupes],
             blanc=blanc, noir=noir, contraste=float(np.median(d[m])) if m.sum() > 30 else 0.0)
    P = juger(r, couleur, image_seule=True)
    if r["centre"] > 0.5: P.append((2, "centre", f"l'effet couvre {r['centre']:.0%} du centre de l'écran (là où est le joueur)"))
    r["problemes"], r["note"] = P, noter(P)
    return r, m, img


def masques_hud(chemins):
    """Avec plusieurs captures de même taille : ce qui ne bouge pas d'une capture à l'autre est l'interface, pas l'effet."""
    par_taille, out = {}, {}
    for c in chemins:
        im = cv2.imread(c)
        if im is None: continue
        par_taille.setdefault(im.shape[:2], []).append((c, im))
    for (h0, w0), lst in par_taille.items():
        if len(lst) < 3: continue
        h = int(round(h0 * LARG / w0))
        pile = np.array([cv2.resize(im, (LARG, h), interpolation=cv2.INTER_AREA) for _, im in lst]).astype(np.int16)
        med = np.median(pile, axis=0)
        for i, (c, _) in enumerate(lst):
            autres = np.delete(pile, i, axis=0)
            pareil = np.mean(np.abs(autres - pile[i]).max(axis=3) < 14, axis=0) >= 0.5   # identique dans la moitié des autres
            out[c] = cv2.dilate(pareil.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    return out


def contour(img, m, coul=(255, 60, 200)):
    out = img.copy()
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, cs, -1, coul, 1)
    return out


def courbe_png(r, w=900, h=170):
    c = np.array(r["courbe"]); n = len(c); fps = r["fps"]
    im = Image.new("RGB", (w, h), (24, 26, 30)); dr = ImageDraw.Draw(im)
    mx = max(c.max(), 0.05)
    pts = [(int(20 + (w - 40) * k / max(n - 1, 1)), int(h - 25 - (h - 45) * v / mx)) for k, v in enumerate(c)]
    dr.line(pts, fill=(90, 200, 255), width=2)
    for x in (r["debut_s"], r["pic_s"], r["debut_s"] + r["duree"]):
        X = int(20 + (w - 40) * x * fps / max(n - 1, 1)); dr.line([(X, 15), (X, h - 25)], fill=(255, 190, 60))
    f = police(14, False)
    dr.text((20, h - 20), f"0 s", fill=(200, 200, 200), font=f)
    dr.text((w - 70, h - 20), f"{(n - 1) / fps:.1f} s", fill=(200, 200, 200), font=f)
    dr.text((24, 2), f"part d'écran couverte (max {mx:.0%}) — traits : début, pic, fin", fill=(220, 220, 220), font=f)
    return np.array(im)


def texte_resume(r, image_seule):
    if image_seule:
        return (f"Effet sur {r['couverture_max']:.0%} de l'écran, centre couvert {r['centre']:.0%}, couleurs : "
                + (", ".join(f"{n} {p:.0%}" for n, p in r["couleurs"]) or "—") + f", blanc {r['blanc']:.0%}")
    return (f"Durée {r['duree']:.2f} s (montée {r['montee']:.2f} s, retombée {r['retombee']:.2f} s), "
            f"jusqu'à {r['couverture_max']:.0%} de l'écran, flash d'impact : {'oui' if r['flash'] else 'non'}, couleurs : "
            + (", ".join(f"{n} {p:.0%}" for n, p in r["couleurs"]) or "—") + f", blanc {r['blanc']:.0%}")


def principal():
    ap = argparse.ArgumentParser(description="Œil VFX : juge un effet visuel (clip ou image).")
    ap.add_argument("fichiers", nargs="+"); ap.add_argument("--fond"); ap.add_argument("--ultime", action="store_true")
    ap.add_argument("--couleur"); ap.add_argument("--debut", type=float); ap.add_argument("--fin", type=float)
    ap.add_argument("--ips", type=float, default=10.0, help="images par seconde d'une rafale de captures")
    ap.add_argument("--ia", action="store_true"); ap.add_argument("--json", action="store_true")
    ap.add_argument("--dossier", default="/tmp/oia_yeux")
    a = ap.parse_args()
    os.makedirs(a.dossier, exist_ok=True)
    fond = cv2.cvtColor(cv2.imread(a.fond), cv2.COLOR_BGR2RGB) if a.fond else None
    sorties = []
    huds = masques_hud([f for f in a.fichiers if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))])
    for chemin in a.fichiers:
        t0 = time.time(); base = os.path.splitext(os.path.basename(chemin))[0]
        image_seule = chemin.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))
        if image_seule:
            img = cv2.imread(chemin)
            if img is None: print(f"{chemin} : image illisible"); continue
            r, m, petite = analyser_image(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), fond, a.couleur, huds.get(chemin))
            planche = np.hstack([petite, contour(petite, m)])
        else:
            imgs, fps = lire_clip(chemin, a.debut, a.fin, a.ips)
            if len(imgs) < 3: print(f"{chemin} : clip illisible ou trop court"); continue
            res = analyser_clip(imgs, fps, fond, a.ultime, a.couleur)
            if isinstance(res, dict): print(f"{chemin} : NOTE 0/100 : aucun effet visible. Soit l'effet se fond dans le décor (à rendre plus vif ou plus clair), soit la caméra bougeait (filmer caméra fixe, ou donner --fond)."); continue
            r, masques = res
            cles = [contour(imgs[k], masques[k]) for k in r["images_cles"]]
            for k, im in zip(r["images_cles"], cles):
                cv2.putText(im, f"{k / fps:.2f} s", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            haut = np.hstack(cles[:3]); bas = np.hstack(cles[3:] + [np.zeros_like(cles[0])])
            cv = courbe_png(r, w=haut.shape[1])
            planche = np.vstack([haut, bas, cv])
        lignes = [("" if g == 1 else "✗ " if g == 3 else "! ") + msg for g, _, msg in sorted(r["problemes"], key=lambda p: -p[0])]
        out = os.path.join(a.dossier, f"{base}_vfx.png")
        ecrire_planche(planche, out, titre=(f"VFX {base} : image seule (pas de note)" if image_seule else f"VFX {base} : {r['note']}/100 — {verdict(r['note'])}"), lignes=[texte_resume(r, image_seule)] + lignes)
        avis_ia = None
        if a.ia:
            avis_ia = demander_ia(Image.fromarray(planche[:, :planche.shape[1] // (2 if image_seule else 1)]),
                                  "Tu es directeur artistique VFX de jeux vidéo. Juge cet effet visuel en 4 phrases en français : lisibilité, couleur, forme, ce qu'il faut corriger.")
        r.pop("courbe", None); r["planche"] = out; r["secondes"] = round(time.time() - t0, 1); r["avis_ia"] = avis_ia
        sorties.append((chemin, r))
        if not a.json:
            if image_seule:
                print(f"\n=== {chemin}\nIMAGE SEULE, PAS DE NOTE : forme, taille et couleurs seulement (le rythme, le flash et la durée se jugent sur une rafale ou un clip).\n{texte_resume(r, image_seule)}")
            else:
                print(f"\n=== {chemin}\nNOTE {r['note']}/100 : {verdict(r['note'])}\n{texte_resume(r, image_seule)}")
            if lignes: print("À corriger :"); [print("  " + ("· " + l if not l[:1] in "✗!" else l)) for l in lignes]
            else: print("Rien à corriger dans ce que cette image montre." if image_seule else "Rien à corriger selon les mesures.")
            if avis_ia: print("Avis de l'IA d'image (deuxième avis) : " + avis_ia)
            print(f"Planche annotée : {out}   ({r['secondes']} s)")
    if a.json:
        print(json.dumps([{"fichier": c, **{k: v for k, v in r.items() if k not in ("couleurs_rgb", "images_cles")}} for c, r in sorties],
                         ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    principal()
