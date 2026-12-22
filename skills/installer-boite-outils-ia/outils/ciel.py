#!/usr/bin/env python3
"""Fabrique un ciel à 360° pour Roblox Studio : les 6 images d'un objet Sky, sans raccord visible.

  bash oia ciel couchant --dossier mon-jeu/ciel
  bash oia ciel nuit --graine 4
  bash oia ciel depuis --panorama mon_panorama.jpg     (une image 2:1 déjà faite, par exemple par le générateur d'images)
  bash oia ciel reperes                                 (ciel de contrôle : N, E, S, O écrits sur les faces)

Genres : jour, couchant, aube, nuit, orage.
Dans Studio : Lighting > ajouter un objet Sky, puis mettre chaque image dans la case du même nom
(SkyboxBk, SkyboxDn, SkyboxFt, SkyboxLf, SkyboxRt, SkyboxUp). Le fichier ciel_import.txt le redit.
Les ciels sont calculés ici (aucun modèle d'IA) : les images sont à toi.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Les 6 faces : direction = n + x*a + y*b (x vers la droite, y vers le bas, de -1 à 1 ; z = le haut).
# Même convention que l'outil libre panorama-to-cubemap (jaxry) ; le guide « Custom Skyboxes 101 » du forum
# des créateurs Roblox donne la suite : px > Rt, nx > Lf, py > Up, ny > Dn, pz > Bk, nz > Ft,
# puis tourner Up d'un quart de tour vers la droite et Dn d'un quart de tour vers la gauche.
FACES = {
    "pz": ((-1, 0, 0), (0, -1, 0), (0, 0, -1)), "nz": ((1, 0, 0), (0, 1, 0), (0, 0, -1)),
    "px": ((0, -1, 0), (1, 0, 0), (0, 0, -1)), "nx": ((0, 1, 0), (-1, 0, 0), (0, 0, -1)),
    "py": ((0, 0, 1), (0, -1, 0), (-1, 0, 0)), "ny": ((0, 0, -1), (0, -1, 0), (1, 0, 0)),
}
ROBLOX = {"px": "SkyboxRt", "nx": "SkyboxLf", "py": "SkyboxUp", "ny": "SkyboxDn", "pz": "SkyboxBk", "nz": "SkyboxFt"}

GENRES = {
    "jour": dict(zenith=(38, 96, 190), horizon=(168, 208, 240), sol=(96, 132, 160), soleil=(42, 30), teinte=(255, 246, 225),
                 halo=0.35, nuages=0.46, clair=(255, 255, 255), ombre=(150, 166, 190), etoiles=0),
    "couchant": dict(zenith=(44, 52, 112), horizon=(255, 150, 70), sol=(70, 50, 70), soleil=(4, 20), teinte=(255, 190, 110),
                     halo=1.0, nuages=0.50, clair=(255, 170, 120), ombre=(88, 60, 96), etoiles=0),
    "aube": dict(zenith=(70, 104, 170), horizon=(255, 196, 170), sol=(110, 110, 135), soleil=(5, 200), teinte=(255, 214, 170),
                 halo=0.42, nuages=0.42, clair=(255, 214, 200), ombre=(128, 120, 160), etoiles=0),
    "nuit": dict(zenith=(4, 7, 22), horizon=(22, 34, 66), sol=(6, 10, 20), soleil=(38, 140), teinte=(210, 224, 255),
                 halo=0.22, nuages=0.30, clair=(64, 78, 112), ombre=(10, 14, 30), etoiles=3200),
    "orage": dict(zenith=(40, 46, 56), horizon=(108, 114, 118), sol=(36, 42, 48), soleil=(30, 60), teinte=(210, 214, 220),
                  halo=0.10, nuages=0.86, clair=(150, 156, 162), ombre=(34, 38, 46), etoiles=0),
}


# ---------- bruit ----------
def _table(graine):
    r = np.random.default_rng(graine)
    perm = r.permutation(256)
    g = r.normal(size=(256, 3))
    return np.concatenate([perm, perm]), g / np.linalg.norm(g, axis=1, keepdims=True)


def perlin3(x, y, z, graine):
    perm, g = _table(graine)
    xi, yi, zi = np.floor(x).astype(int), np.floor(y).astype(int), np.floor(z).astype(int)
    xf, yf, zf = x - xi, y - yi, z - zi
    f = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    u, v, w = f(xf), f(yf), f(zf)

    def coin(dx, dy, dz):
        h = perm[(perm[(perm[(xi + dx) & 255] + yi + dy) & 255] + zi + dz) & 255]
        return g[h, 0] * (xf - dx) + g[h, 1] * (yf - dy) + g[h, 2] * (zf - dz)

    def mix(a, b, t):
        return a + t * (b - a)

    return mix(mix(mix(coin(0, 0, 0), coin(1, 0, 0), u), mix(coin(0, 1, 0), coin(1, 1, 0), u), v),
               mix(mix(coin(0, 0, 1), coin(1, 0, 1), u), mix(coin(0, 1, 1), coin(1, 1, 1), u), v), w) * 1.6


def fbm3(x, y, z, graine, octaves=5, freq=1.0):
    t, amp, norme = 0.0, 1.0, 0.0
    for o in range(octaves):
        t = t + amp * perlin3(x * freq, y * freq, z * freq, graine + 17 * o)
        norme += amp
        amp *= 0.5
        freq *= 2.03
    return t / norme


def lisse(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def vers(elev, azim):
    e, a = np.radians(elev), np.radians(azim)
    return np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])


# ---------- le ciel, comme fonction de la direction du regard ----------
def ciel(d, g, graine):
    """d : (..., 3) directions unitaires. Rend des couleurs 0..1."""
    col = lambda k: np.array(g[k], np.float32) / 255.0
    e = d[..., 2]
    haut = np.clip(e, 0, 1)
    t = (1 - haut) ** 3.0
    img = col("zenith") * (1 - t[..., None]) + col("horizon") * t[..., None]
    s = vers(*g["soleil"])
    cs = np.clip(d @ s, -1, 1)
    # halo autour de l'astre, plus large près de l'horizon
    halo = g["halo"] * (0.55 * np.clip(cs, 0, 1) ** 6 + 0.9 * np.clip(cs, 0, 1) ** 60)
    img = img + col("teinte") * halo[..., None] * (0.35 + 0.65 * t[..., None])
    # nuages : une nappe plate au-dessus de la tête + des bancs au loin
    den = e + 0.14
    px, py = d[..., 0] / np.maximum(den, 0.02), d[..., 1] / np.maximum(den, 0.02)
    wx = px + 0.6 * fbm3(px * 0.5, py * 0.5, 3.1, graine + 5, 3)
    wy = py + 0.6 * fbm3(px * 0.5, py * 0.5, 7.7, graine + 6, 3)
    n1 = (fbm3(wx * 0.9, wy * 0.9, 0.5, graine + 1, 6) + 1) / 2
    n2 = (fbm3(wx * 0.9 + s[0] * 0.25, wy * 0.9 + s[1] * 0.25, 0.5, graine + 1, 4) + 1) / 2  # la même nappe, vue un peu vers l'astre
    bancs = (fbm3(d[..., 0] * 3.0, d[..., 1] * 3.0, d[..., 2] * 11.0, graine + 9, 5) + 1) / 2
    seuil = 1.0 - g["nuages"]
    nappe = lisse(seuil, seuil + 0.22, n1) * lisse(0.0, 0.16, e)
    loin = lisse(seuil + 0.02, seuil + 0.25, bancs) * lisse(0.0, 0.04, e) * lisse(0.30, 0.06, e) * 0.9
    couv = np.clip(nappe + loin * (1 - nappe), 0, 1)
    eclaire = np.clip(0.5 + (n1 - n2) * 5.0, 0, 1) * (1 - 0.55 * lisse(seuil + 0.1, seuil + 0.45, n1))
    eclaire = np.clip(eclaire + 0.5 * np.clip(cs, 0, 1) ** 8, 0, 1)
    nuage = col("ombre") * (1 - eclaire[..., None]) + col("clair") * eclaire[..., None]
    nuage = nuage * (1 - 0.5 * t[..., None]) + col("horizon") * 0.5 * t[..., None]  # la brume mange les nuages lointains
    # l'astre lui-même (soleil, ou lune la nuit), caché par les nuages
    ang = np.degrees(np.arccos(cs))
    if g["etoiles"]:
        disque = lisse(3.2, 3.0, ang)
        taches = 0.80 + 0.20 * fbm3(d[..., 0] * 40, d[..., 1] * 40, d[..., 2] * 40, graine + 3, 4)
        astre = np.array([0.93, 0.95, 1.0]) * taches[..., None]
    else:
        disque = lisse(2.6, 2.2, ang)
        astre = (0.55 + 0.45 * col("teinte")) * np.ones_like(img)
        astre[..., :2] = np.maximum(astre[..., :2], 0.98)
    img = np.maximum(img * (1 - disque[..., None]) + astre * disque[..., None], img * (disque[..., None] > 0))
    img = img * (1 - couv[..., None]) + nuage * couv[..., None]
    # sous l'horizon : la brume puis une teinte de mer, pour ne jamais montrer un bord
    bas = lisse(0.0, -0.35, e)[..., None]
    img = img * (1 - bas) + col("sol") * bas
    return img


def etoiles(nb, graine):
    r = np.random.default_rng(graine + 100)
    v = r.normal(size=(nb, 3))
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    eclat = np.clip(r.pareto(2.4, nb) * 0.22 + 0.10, 0, 1.6)
    teinte = np.stack([1 - 0.25 * r.random(nb), 0.92 + 0.08 * r.random(nb) * 0 + 0.0 * eclat, 0.80 + 0.20 * r.random(nb)], 1)
    return v, eclat, teinte


def pose_etoiles(img, face, n, stars, voile):
    """Ajoute les étoiles sur une face (img 0..1). voile : ce qui les cache (nuages, brume), 0..1."""
    N, A, B = (np.array(k, np.float32) for k in FACES[face])
    v, eclat, teinte = stars
    c = v @ N
    for i in np.nonzero(c > 0.5)[0]:
        q = v[i] / c[i]
        x, y = q @ A, q @ B
        if abs(x) > 1.02 or abs(y) > 1.02:
            continue
        px, py = (x + 1) * n / 2 - 0.5, (y + 1) * n / 2 - 0.5
        rayon = 0.55 + 0.9 * min(eclat[i], 1.0)
        k = int(np.ceil(rayon * 2.5))
        x0, x1, y0, y1 = int(px) - k, int(px) + k + 1, int(py) - k, int(py) + k + 1
        xs, ys = np.arange(max(x0, 0), min(x1, n)), np.arange(max(y0, 0), min(y1, n))
        if not len(xs) or not len(ys):
            continue
        gx, gy = np.meshgrid(xs, ys)
        tache = eclat[i] * np.exp(-((gx - px) ** 2 + (gy - py) ** 2) / (2 * (rayon * 0.6) ** 2))
        img[gy, gx] += (tache * (1 - voile[gy, gx]))[..., None] * teinte[i]


def directions(face, n):
    N, A, B = (np.array(k, np.float32) for k in FACES[face])
    lin = (np.arange(n, dtype=np.float32) + 0.5) * 2 / n - 1
    x, y = np.meshgrid(lin, lin)
    d = N + x[..., None] * A + y[..., None] * B
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def face_et_xy(d):
    """Pour chaque direction : indice de face, x, y (pour relire un cube)."""
    noms = list(FACES)
    Ns = np.array([FACES[k][0] for k in noms], np.float32)
    c = d @ Ns.T
    f = c.argmax(-1)
    cm = np.take_along_axis(c, f[..., None], -1)
    q = d / cm
    A = np.array([FACES[k][1] for k in noms], np.float32)[f]
    B = np.array([FACES[k][2] for k in noms], np.float32)[f]
    return f, (q * A).sum(-1), (q * B).sum(-1)


def relire(cube, d):
    noms = list(FACES)
    n = cube[noms[0]].shape[0]
    f, x, y = face_et_xy(d)
    px = np.clip(((x + 1) * n / 2).astype(int), 0, n - 1)
    py = np.clip(((y + 1) * n / 2).astype(int), 0, n - 1)
    pile = np.stack([cube[k] for k in noms])
    return pile[f, py, px]


def depuis_panorama(chemin, n):
    pano = np.asarray(Image.open(chemin).convert("RGB"), np.float32) / 255.0
    H, W = pano.shape[:2]
    cube = {}
    for face in FACES:
        d = directions(face, n)
        lon = np.arctan2(d[..., 1], d[..., 0]) % (2 * np.pi)
        lat = np.arccos(np.clip(d[..., 2], -1, 1))
        u, v = lon / (2 * np.pi) * W - 0.5, lat / np.pi * H - 0.5
        u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
        fu, fv = (u - u0)[..., None], (v - v0)[..., None]
        g = lambda uu, vv: pano[np.clip(vv, 0, H - 1), uu % W]
        cube[face] = (g(u0, v0) * (1 - fu) + g(u0 + 1, v0) * fu) * (1 - fv) + (g(u0, v0 + 1) * (1 - fu) + g(u0 + 1, v0 + 1) * fu) * fv
    return cube


def reperes(n):
    cube = {}
    try:
        police = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", n // 9)
    except OSError:
        police = ImageFont.load_default()
    for face in FACES:
        d = directions(face, n)
        lon = np.degrees(np.arctan2(d[..., 1], d[..., 0])) % 360
        lat = np.degrees(np.arcsin(d[..., 2]))
        img = np.stack([0.25 + 0.5 * (lat > 0), 0.35 + 0.3 * np.cos(np.radians(lon)), 0.35 + 0.3 * np.sin(np.radians(lon))], -1)
        trait = (np.abs((lon + 7.5) % 15 - 7.5) < 0.25 * np.maximum(1, 1 / np.maximum(np.cos(np.radians(lat)), 0.05))) | (np.abs((lat + 7.5) % 15 - 7.5) < 0.25)
        img[trait] = 1.0
        img[np.abs(lat) < 0.6] = (1, 0.1, 0.1)
        im = Image.fromarray((img * 255).astype(np.uint8))
        ImageDraw.Draw(im).text((n // 2, n // 2), ROBLOX[face].replace("Skybox", ""), fill=(255, 255, 0), font=police, anchor="mm")
        cube[face] = np.asarray(im, np.float32) / 255.0
    return cube


def apercus(cube, azim, dossier):
    """Deux preuves : le tour complet remis à plat (un raccord raté s'y verrait) et ce que voit un joueur."""
    lon, lat = np.meshgrid(np.linspace(0, 2 * np.pi, 1600, endpoint=False), np.linspace(np.pi / 2, -np.pi / 2, 800))
    d = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1).astype(np.float32)
    tour = relire(cube, d)
    a = np.radians(azim)
    avant, droite, hautv = np.array([np.cos(a), np.sin(a), 0]), np.array([np.sin(a), -np.cos(a), 0]), np.array([0, 0, 1.0])
    x, y = np.meshgrid(np.linspace(-1, 1, 1280), np.linspace(0.75, -0.375, 720))
    dj = avant + x[..., None] * droite + y[..., None] * hautv
    dj = (dj / np.linalg.norm(dj, axis=-1, keepdims=True)).astype(np.float32)
    joueur = relire(cube, dj)
    Image.fromarray((np.clip(tour, 0, 1) * 255).astype(np.uint8)).save(os.path.join(dossier, "apercu_tour_complet.jpg"), quality=92)
    Image.fromarray((np.clip(joueur, 0, 1) * 255).astype(np.uint8)).save(os.path.join(dossier, "apercu_vue_joueur.jpg"), quality=92)


def raccords(cube):
    """Mesure : écart moyen entre deux faces le long de leur arête commune, comparé à l'écart entre deux lignes voisines d'une même face."""
    noms = list(FACES)
    n = cube[noms[0]].shape[0]
    lin = (np.arange(n, dtype=np.float32) + 0.5) * 2 / n - 1
    bord, dedans = [], []
    for f in noms:
        N, A, B = (np.array(k, np.float32) for k in FACES[f])
        for axe, signe in ((A, 1), (A, -1), (B, 1), (B, -1)):
            autre = B if axe is A else A
            d_in = N + signe * (1 - 1.0 / n) * axe + lin[:, None] * autre   # dernière ligne de la face
            d_out = N * (1 - 1.0 / n) + signe * axe + lin[:, None] * autre  # première ligne de la face voisine
            d_in2 = N + signe * (1 - 3.0 / n) * axe + lin[:, None] * autre
            nz = lambda v: (v / np.linalg.norm(v, axis=-1, keepdims=True)).astype(np.float32)
            a, b, c = relire(cube, nz(d_in)), relire(cube, nz(d_out)), relire(cube, nz(d_in2))
            bord.append(np.abs(a - b).mean())
            dedans.append(np.abs(a - c).mean())
    return float(np.mean(bord)) * 255, float(np.mean(dedans)) * 255


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("genre", choices=list(GENRES) + ["depuis", "reperes"])
    p.add_argument("--taille", type=int, default=1024, help="côté de chaque face en pixels (1024 = le maximum utile dans Roblox)")
    p.add_argument("--graine", type=int, default=1, help="change le tirage des nuages et des étoiles")
    p.add_argument("--nuages", type=float, default=-1, help="quantité de nuages de 0 à 1 (par défaut : selon le genre)")
    p.add_argument("--panorama", default="", help="avec « depuis » : une image panoramique 2:1 à découper en 6 faces")
    p.add_argument("--dossier", default="", help="où ranger les fichiers (par défaut : ciel_<genre>)")
    a = p.parse_args()
    n = a.taille
    dossier = a.dossier or "ciel_" + a.genre
    os.makedirs(dossier, exist_ok=True)
    azim = 0
    if a.genre == "depuis":
        if not a.panorama or not os.path.exists(a.panorama):
            sys.exit("Avec « depuis », donner l'image : --panorama fichier.jpg (largeur = 2 fois la hauteur)")
        cube = depuis_panorama(a.panorama, n)
    elif a.genre == "reperes":
        cube = reperes(n)
    else:
        g = dict(GENRES[a.genre])
        if a.nuages >= 0:
            g["nuages"] = a.nuages
        azim = g["soleil"][1]
        stars = etoiles(g["etoiles"], a.graine) if g["etoiles"] else None
        cube = {}
        for face in FACES:
            d = directions(face, n)
            img = ciel(d, g, a.graine)
            if stars:
                # voie lactée : une bande plus claire et plus dense, puis les étoiles, cachées par nuages et brume
                pole = vers(35, 250)
                bande = np.exp(-((d @ pole) ** 2) / 0.02) * (0.5 + 0.5 * fbm3(d[..., 0] * 6, d[..., 1] * 6, d[..., 2] * 6, a.graine + 50, 5))
                clair = 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]
                voile = np.clip(lisse(0.05, 0.22, clair) + lisse(0.02, -0.02, d[..., 2]), 0, 1)
                img += (np.clip(bande, 0, 1) * 0.10 * (1 - voile))[..., None] * np.array([0.8, 0.85, 1.0])
                pose_etoiles(img, face, n, stars, voile)
            cube[face] = np.clip(img, 0, 1).astype(np.float32)
            print("  face", ROBLOX[face], "faite", flush=True)
    for face, nom in ROBLOX.items():
        im = Image.fromarray((np.clip(cube[face], 0, 1) * 255 + 0.5).astype(np.uint8))
        if face == "py":
            im = im.transpose(Image.ROTATE_270)  # un quart de tour vers la droite
        if face == "ny":
            im = im.transpose(Image.ROTATE_90)   # un quart de tour vers la gauche
        im.save(os.path.join(dossier, nom + ".png"))
    apercus(cube, azim, dossier)
    b, i = raccords(cube)
    lignes = [
        "CIEL « %s » pour Roblox Studio" % a.genre, "",
        "Dans Studio : Explorateur > Lighting > + > Sky.",
        "Importer les 6 images (Gestionnaire d'assets > Importer), puis dans les propriétés du Sky :",
    ] + ["  %s  <-  %s.png" % (nom, nom) for nom in sorted(ROBLOX.values())]
    if a.genre in GENRES:
        lignes += ["", "L'astre est peint dans l'image : décocher CelestialBodiesShown pour ne pas en avoir deux.",
                   "Pour que la lumière du jeu vienne du même côté : tourner le ciel avec SkyboxOrientation (axe Y)",
                   "jusqu'à ce que l'astre peint soit du côté d'où vient la lumière (Lighting > ClockTime)."]
    lignes += ["", "Raccords : écart moyen de %s niveau(x) sur 255 entre deux faces voisines (deux lignes d'une même face : %s)."
               % (("%.1f" % b).replace(".", ","), ("%.1f" % i).replace(".", ","))]
    open(os.path.join(dossier, "ciel_import.txt"), "w", encoding="utf-8").write("\n".join(lignes) + "\n")
    print("\n".join(lignes))
    print("\nFichiers dans", dossier, ": 6 faces Skybox*.png, apercu_tour_complet.jpg, apercu_vue_joueur.jpg, ciel_import.txt")


if __name__ == "__main__":
    main()
