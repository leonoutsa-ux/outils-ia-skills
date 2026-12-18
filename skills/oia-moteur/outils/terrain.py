#!/usr/bin/env python3
"""Fabrique un terrain pour Roblox Studio : une carte de hauteur, une carte de matières et un aperçu.

  bash oia terrain ile --dossier mon-jeu/terrain
  bash oia terrain volcan --taille 768 --hauteur 400 --graine 7

Genres : ile, archipel, volcan, montagne, canyon.
Dans Studio : Éditeur de terrain > Créer > Importer. Les tailles à saisir sont écrites
dans le fichier <nom>_import.txt fabriqué avec les images.
Tout est calculé ici (aucun modèle d'IA, aucune licence à respecter) : les images sont à toi.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

# Couleurs exactes lues par l'importeur de Roblox (documentation officielle « Terrain Editor > Import »)
MATIERES = {
    "Sand": (143, 126, 95), "Grass": (106, 127, 63), "LeafyGrass": (115, 132, 74), "Rock": (102, 108, 111),
    "Snow": (195, 199, 218), "Basalt": (30, 30, 37), "CrackedLava": (232, 156, 74), "Sandstone": (137, 90, 71),
    "Ground": (102, 92, 59), "Mud": (58, 46, 36), "Glacier": (101, 176, 234), "Slate": (63, 127, 107),
    "Limestone": (206, 173, 148), "Salt": (198, 189, 181),
}
NOMS = list(MATIERES)
STUDS_PAR_PIXEL = 4  # un pixel = un voxel de terrain = 4 studs (réglage conseillé par Roblox)


# ---------- bruit ----------
def _perlin(x, y, graine):
    r = np.random.default_rng(graine)
    perm = r.permutation(256)
    perm = np.concatenate([perm, perm])
    ang = r.uniform(0, 2 * np.pi, 256)
    gx, gy = np.cos(ang), np.sin(ang)
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * xf * (xf * (xf * 6 - 15) + 10), yf * yf * yf * (yf * (yf * 6 - 15) + 10)

    def coin(dx, dy):
        h = perm[(perm[(xi + dx) & 255] + yi + dy) & 255]
        return gx[h] * (xf - dx) + gy[h] * (yf - dy)

    a = coin(0, 0) + u * (coin(1, 0) - coin(0, 0))
    b = coin(0, 1) + u * (coin(1, 1) - coin(0, 1))
    return (a + v * (b - a)) * 1.41


def fbm(x, y, graine, octaves=6, freq=1.0, gain=0.5, cretes=False, erosion=0.0):
    """Bruit en couches. cretes=True : arêtes de montagne. erosion>0 : les pentes fortes reçoivent moins de détail (aspect raviné)."""
    total = np.zeros_like(x)
    amp, norme = 1.0, 0.0
    for o in range(octaves):
        n = _perlin(x * freq, y * freq, graine + 31 * o)
        if cretes:
            n = 1.0 - np.abs(n)
            n = n * n * 2 - 1
        frein = 1.0
        if erosion > 0 and o > 0:
            gy_, gx_ = np.gradient(total)
            pente = np.hypot(gx_, gy_) * x.shape[0] / 8.0
            frein = 1.0 / (1.0 + erosion * pente * pente)
        total += amp * n * frein
        norme += amp
        amp *= gain
        freq *= 2.0
    return total / norme


def lisse(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------- les genres ----------
def relief(genre, n, graine):
    """Rend (hauteur 0..1, niveau de la mer 0..1 ou None, données en plus)."""
    lin = np.linspace(-1, 1, n)
    u, v = np.meshgrid(lin, lin)
    wu = u + 0.18 * fbm(u, v, graine + 1, 4, 1.3)
    wv = v + 0.18 * fbm(u, v, graine + 2, 4, 1.3)
    r = np.hypot(wu, wv)
    plus = {}
    if genre == "ile":
        ang = np.arctan2(wv, wu)
        cote = 0.90 + 0.20 * fbm(u, v, graine + 3, 4, 1.4) + 0.10 * np.sin(ang * 3 + graine)
        rr = np.random.default_rng(graine + 77)
        a0 = rr.uniform(0, 2 * np.pi)  # une crique : un mouillage abrité pour les bateaux
        crique = np.exp(-((u - 0.62 * np.cos(a0)) ** 2 + (v - 0.62 * np.sin(a0)) ** 2) / 0.035)
        dome = lisse(1.0, 0.0, r / cote) * (1 - 0.85 * crique)
        monts = (fbm(wu, wv, graine + 4, 7, 2.2, cretes=True, erosion=1.2) + 1) / 2
        collines = (fbm(wu, wv, graine + 5, 5, 3.0) + 1) / 2
        # un massif décentré, pas un cône au milieu : plus naturel et plus lisible depuis la mer
        rr = np.random.default_rng(graine)
        cx, cy = rr.uniform(-0.25, 0.25, 2)
        massif = np.exp(-((wu - cx) ** 2 + (wv - cy) ** 2) / 0.10)
        massif = massif + 0.55 * np.exp(-((wu + cx * 1.8 + 0.2) ** 2 + (wv + cy * 1.8 - 0.25) ** 2) / 0.05)
        h = dome ** 0.75 * (0.30 + 0.16 * collines) + dome * massif * (0.16 + 0.40 * monts)
        mer = 0.20
    elif genre == "archipel":
        taches = (fbm(u, v, graine + 3, 4, 1.7) + 1) / 2
        bord = lisse(1.05, 0.55, np.hypot(u, v))
        iles = lisse(0.52, 0.80, taches * (0.55 + 0.45 * bord) + 0.12 * bord)
        monts = (fbm(wu, wv, graine + 4, 7, 3.5, cretes=True, erosion=1.0) + 1) / 2
        fond = 0.10 + 0.08 * (fbm(u, v, graine + 6, 4, 2.0) + 1) / 2
        h = fond + iles ** 0.8 * (0.20 + 0.10 * taches) + iles ** 2.5 * 0.30 * monts
        mer = 0.24
    elif genre == "volcan":
        cote = 0.80 + 0.14 * fbm(u, v, graine + 3, 3, 1.2)
        dome = lisse(1.0, 0.0, r / cote)
        cone = np.clip(1 - r / 0.62, 0, 1) ** 1.35
        ravines = (fbm(np.arctan2(wv, wu) * 3.0, r * 2.0, graine + 4, 5, 1.6, cretes=True) + 1) / 2
        detail = (fbm(wu, wv, graine + 5, 6, 4.0, erosion=0.8) + 1) / 2
        h = dome ** 0.8 * (0.24 + 0.06 * detail) + cone * (0.62 + 0.10 * ravines) + 0.03 * detail * dome
        cratere = lisse(0.115, 0.03, r)  # le sommet s'effondre en cuvette
        sommet = float(h[r < 0.13].max())
        h = h - cratere * (h - (sommet - 0.16)) * 0.95
        plus["cratere"] = r < 0.085
        coulee = (fbm(np.arctan2(wv, wu) * 2.0, r * 0.5, graine + 9, 3, 1.5) > 0.42) & (r > 0.085) & (r < 0.40)
        plus["coulee"] = ndimage.binary_opening(coulee, iterations=max(1, n // 256))
        mer = 0.17
    elif genre == "montagne":
        monts = (fbm(wu, wv, graine + 4, 8, 1.6, cretes=True, erosion=1.5) + 1) / 2
        large = (fbm(u, v, graine + 5, 3, 0.9) + 1) / 2
        vallee = np.abs(fbm(u, v, graine + 6, 3, 0.8))
        h = 0.10 + 0.80 * monts ** 1.6 * (0.35 + 0.65 * large) * lisse(0.02, 0.30, vallee) + 0.06 * large
        mer = 0.115  # un lac ou une rivière au fond de la vallée
    elif genre == "canyon":
        plateau = 0.72 + 0.10 * fbm(u, v, graine + 3, 5, 2.0)
        lit = v + 0.42 * np.sin(u * 2.6 + graine) + 0.22 * fbm(u, v, graine + 4, 3, 1.4)
        d = np.abs(lit)
        largeur = 0.34 + 0.08 * fbm(u, v, graine + 5, 2, 1.0)
        gorge = lisse(largeur, 0.03, d)
        # des marches de roche dans la paroi, comme de vraies strates
        strates = np.round(gorge * 5) / 5
        gorge = 0.55 * gorge + 0.45 * strates
        affluent = lisse(0.07, 0.01, np.abs(fbm(u, v, graine + 7, 3, 1.3))) * (1 - lisse(largeur, 0.0, d)) * 0.35
        plus["gorge"] = gorge
        h = plateau - gorge * 0.60 - affluent * 0.25 + 0.015 * fbm(u, v, graine + 8, 4, 9.0)
        mer = 0.20
    else:
        sys.exit("Genre inconnu : " + genre + ". Genres : ile, archipel, volcan, montagne, canyon.")
    h = np.clip(h, 0, None)
    h = h / max(float(h.max()), 1e-6)
    if genre == "montagne":
        h = 0.03 + 0.97 * h
    if mer is not None:
        # plage : la pente se couche près de l'eau, des deux côtés
        dz = h - mer
        h = mer + dz * (0.35 + 0.65 * lisse(0.0, 0.07, np.abs(dz)))
    return np.clip(h, 0, 1).astype(np.float32), mer, plus


def matieres(genre, h, mer, plus, hauteur_studs, graine):
    n = h.shape[0]
    gy, gx = np.gradient(h * hauteur_studs, STUDS_PAR_PIXEL)
    pente = np.degrees(np.arctan(np.hypot(gx, gy)))
    lin = np.linspace(-1, 1, n)
    u, v = np.meshgrid(lin, lin)
    foret = fbm(u, v, graine + 40, 4, 3.0)
    c = np.full(h.shape, NOMS.index("Grass"), np.uint8)

    def pose(nom, masque):
        c[masque] = NOMS.index(nom)

    m = mer if mer is not None else -1
    if genre in ("ile", "archipel"):
        pose("LeafyGrass", foret > 0.10)
        pose("Rock", (pente > 42) | ((h > m + 0.62) & (pente > 25)))
        pose("Sand", h < m + 0.035)
        pose("Rock", (h < m + 0.035) & (pente > 30))
    elif genre == "volcan":
        pose("LeafyGrass", foret > 0.05)
        pose("Ground", h > m + 0.22)
        pose("Basalt", (h > m + 0.33) | (pente > 40))
        pose("CrackedLava", plus["coulee"] & (h > m + 0.25))
        pose("CrackedLava", plus["cratere"])
        pose("Sand", h < m + 0.03)
        pose("Basalt", (h < m + 0.03) & (foret < -0.05))  # plages de sable noir par endroits
    elif genre == "montagne":
        pose("LeafyGrass", (foret > 0.0) & (h < 0.50))
        pose("Rock", (pente > 42) | ((h > 0.55) & (pente > 28)))
        pose("Snow", (h > 0.70 + 0.05 * foret) & (pente < 50))
        pose("Glacier", (h > 0.86) & (pente < 22))
        pose("Ground", (h < m + 0.02))
        pose("Sand", h < m)
    elif genre == "canyon":
        pose("Sandstone", np.ones_like(h, bool))
        pose("Ground", (h > 0.60) & (foret > 0.12) & (pente < 15))
        pose("Rock", (pente > 55) & (foret < 0))
        pose("Limestone", (pente > 30) & (np.round(h * 14) % 3 == 0) & (plus["gorge"] > 0.04))
        pose("Sand", h < m + 0.03)
    # règle de Roblox : couleurs exactes, bords nets. On retire aussi les confettis (taches de 1 ou 2 pixels).
    k = max(3, (n // 256) * 2 + 1)
    votes = np.stack([ndimage.uniform_filter((c == i).astype(np.float32), k) for i in range(len(NOMS))])
    c = votes.argmax(0).astype(np.uint8)
    return c, pente


def apercu(h, c, mer, hauteur_studs, chemin):
    """Deux vues pour juger sans Studio : de dessus avec les ombres, et de biais."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LightSource

    couleurs = np.array([MATIERES[k] for k in NOMS], np.float32)[c] / 255.0
    z = h * hauteur_studs
    eau = np.array([0.05, 0.33, 0.42])
    if mer is not None:
        sous = h < mer
        prof = np.clip((mer - h) / max(mer, 1e-6), 0, 1)[..., None]
        couleurs = np.where(sous[..., None], couleurs * (0.35 * (1 - prof)) + eau * (0.65 + 0.35 * prof), couleurs)
        z_vu = np.maximum(z, mer * hauteur_studs)
    else:
        z_vu = z
    ls = LightSource(azdeg=315, altdeg=40)
    ombre = ls.shade_rgb(couleurs, z_vu, vert_exag=1.5 / STUDS_PAR_PIXEL, blend_mode="soft")
    fig = plt.figure(figsize=(16, 8), dpi=100)
    a1 = fig.add_subplot(1, 2, 1)
    a1.imshow(ombre)
    a1.set_title("Vu de dessus (%d x %d studs)" % (h.shape[1] * STUDS_PAR_PIXEL, h.shape[0] * STUDS_PAR_PIXEL))
    a1.axis("off")
    a2 = fig.add_subplot(1, 2, 2, projection="3d")
    pas = max(1, h.shape[0] // 220)
    X, Y = np.meshgrid(np.arange(0, h.shape[1], pas), np.arange(0, h.shape[0], pas))
    a2.plot_surface(X * STUDS_PAR_PIXEL, Y * STUDS_PAR_PIXEL, z_vu[::pas, ::pas], facecolors=ombre[::pas, ::pas],
                    rstride=1, cstride=1, linewidth=0, antialiased=False, shade=False)
    a2.set_box_aspect((1, 1, hauteur_studs / (h.shape[0] * STUDS_PAR_PIXEL) * 1.0))
    a2.view_init(elev=24, azim=-58)
    a2.set_axis_off()
    a2.set_title("Vu de biais, aux vraies proportions")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(chemin)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("genre", choices=["ile", "archipel", "volcan", "montagne", "canyon"])
    p.add_argument("--taille", type=int, default=512, help="côté de l'image en pixels (512 = terrain de 2048 studs ; maximum 4096)")
    p.add_argument("--hauteur", type=int, default=0, help="hauteur du terrain en studs, du point le plus bas au plus haut (0 = choisie selon le genre)")
    p.add_argument("--graine", type=int, default=1, help="change le tirage : autre nombre, autre terrain")
    p.add_argument("--dossier", default=".", help="où ranger les fichiers")
    p.add_argument("--nom", default="", help="début du nom des fichiers (par défaut : le genre et la graine)")
    a = p.parse_args()
    if not 64 <= a.taille <= 4096:
        sys.exit("La taille doit être entre 64 et 4096 pixels (limite de Roblox).")
    hauteur = a.hauteur or {"ile": 320, "archipel": 280, "volcan": 520, "montagne": 480, "canyon": 360}[a.genre]
    hauteur = int(round(hauteur / 4) * 4)
    nom = a.nom or "%s_%d" % (a.genre, a.graine)
    os.makedirs(a.dossier, exist_ok=True)
    base = os.path.join(a.dossier, nom)

    h, mer, plus = relief(a.genre, a.taille, a.graine)
    c, pente = matieres(a.genre, h, mer, plus, hauteur, a.graine)
    Image.fromarray(np.round(h * 255).astype(np.uint8), "L").save(base + "_hauteur.png")
    Image.fromarray(np.array([MATIERES[k] for k in NOMS], np.uint8)[c], "RGB").save(base + "_matieres.png")
    apercu(h, c, mer, hauteur, base + "_apercu.png")

    cote = a.taille * STUDS_PAR_PIXEL
    terre = float((h >= mer).mean()) if mer is not None else 1.0
    parts = {NOMS[i]: round(float((c == i).mean()) * 100, 1) for i in range(len(NOMS)) if (c == i).any()}
    marchable = float(((pente < 45) & ((h >= mer) if mer is not None else True)).sum() / max(1, ((h >= mer) if mer is not None else np.ones_like(h, bool)).sum()))
    eau_y = None if mer is None else round(-hauteur / 2 + mer * hauteur, 1)
    lignes = [
        "TERRAIN « %s » pour Roblox Studio" % nom, "",
        "Dans Studio : Éditeur de terrain > Créer > Importer.",
        "  Carte de hauteur (Heightmap) : %s_hauteur.png" % nom,
        "  Carte de couleurs (Colormap) : %s_matieres.png" % nom,
        "  Position : 0, 0, 0",
        "  Taille : X = %d, Y = %d, Z = %d   (un pixel = un voxel de 4 studs)" % (cote, hauteur, cote),
    ]
    if mer is not None:
        lignes += ["", "Eau : onglet Modifier > Niveau de la mer (Sea Level).",
                   "  Même position et même taille X et Z, puis monter l'eau jusqu'à Y = %s." % str(eau_y).replace(".", ","),
                   "  (le fond de l'eau est déjà en sable)"]
    lignes += ["", "Ce que contient ce terrain :",
               "  terre hors de l'eau : %d %% de la carte" % round(terre * 100),
               "  sol où un personnage peut marcher (pente sous 45°) : %d %% de la terre" % round(marchable * 100),
               "  matières : " + ", ".join("%s %s %%" % (k, str(v).replace(".", ",")) for k, v in sorted(parts.items(), key=lambda kv: -kv[1])),
               "", "Autre terrain du même genre : même commande avec une autre --graine."]
    open(base + "_import.txt", "w", encoding="utf-8").write("\n".join(lignes) + "\n")
    json.dump(dict(genre=a.genre, graine=a.graine, pixels=a.taille, studs=[cote, hauteur, cote], niveau_eau_y=eau_y,
                   terre=round(terre, 3), marchable=round(marchable, 3), matieres=parts), open(base + "_fiche.json", "w"), indent=1)
    print("\n".join(lignes))
    print("\nFichiers : %s_hauteur.png, _matieres.png, _apercu.png, _import.txt" % base)


if __name__ == "__main__":
    main()
