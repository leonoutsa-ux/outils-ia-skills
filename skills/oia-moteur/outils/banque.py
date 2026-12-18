#!/usr/bin/env python3
"""banque : trouve, dans une banque de 320 bruitages professionnels libres, celui qui correspond à une description.

  bash oia banque "coin pickup"                      -> les 5 meilleurs, le premier copié dans banque_coin_pickup.wav
  bash oia banque "soft button click" --sortie clic.ogg
  bash oia banque "big impact" --combien 8 --tous dossier/     (copie les 8 meilleurs dans le dossier)
  bash oia banque --categories                        (les 28 familles de sons)
  bash oia banque --categorie money                   (tous les sons d'une famille)

La description se donne en anglais. La recherche se fait à l'oreille : les 4 juges de « ecouter » ont déjà écouté
les 320 sons, et ils comparent la description à ce qu'ils ont entendu (pas seulement au nom du fichier).
Les sons viennent du kit « sfx-kit » de Wyzowl, publié sous licence CC0 1.0 (domaine public : utilisable dans un
jeu Roblox, modifiable, sans rien devoir citer). Ce sont surtout des sons d'interface, d'impact, de pièces,
de passages d'air et de fête ; pour une épée, une explosion ou des vagues, voir « bruiteur » et « son ».
"""
import argparse, json, os, re, shutil, subprocess, sys
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
KIT = os.environ.get("OIA_KIT", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/src/sfx-kit")


def charger():
    f, v = ICI + "/banque/fiches.json", ICI + "/banque/vecteurs.npz"
    if not (os.path.exists(f) and os.path.exists(v)):
        sys.exit("Banque pas préparée : lancer  bash " + ICI + "/installer.sh")
    return json.load(open(f)), np.load(v)


def _radical(m):
    return m[:-1] if len(m) > 3 and m.endswith("s") else m


def vecteurs_des_fiches(fiches, juge):
    """Ce que chaque juge comprend du TEXTE de chaque fiche (nom, description, usages). Calculé une fois, gardé à côté de la banque."""
    sys.path.insert(0, ICI)
    import jury
    f = os.path.join(ICI, "banque", "vecteurs_texte.npz")
    T = dict(np.load(f)) if os.path.exists(f) else {}
    if juge not in T or len(T[juge]) != len(fiches):
        textes = [f"{fi['nom']}. {fi['description']}" for fi in fiches]
        T[juge] = np.vstack([jury.textes_vers_vecteurs(tuple(textes[k:k + 32]), juge) for k in range(0, len(textes), 32)]).astype(np.float16)
        try:
            np.savez(f, **T)
        except OSError:
            pass
    return T[juge].astype(np.float32)


def chercher(description, fiches, B, k=5):
    """Trois indices réunis : le son ressemble à la demande (4 juges), la fiche écrite ressemble à la demande (les mêmes 4 juges, côté texte),
    et les mots de la demande sont dans le nom ou les mots-clés."""
    sys.path.insert(0, ICI)
    import jury
    zs, zt = [], []
    norme = lambda s: (s - s.mean()) / (s.std() + 1e-6)
    for j in jury.disponibles():
        if j not in B.files:
            continue
        zs.append(norme(B[j].astype(np.float32) @ jury.phrases([description], j)[0]))
        q = jury.textes_vers_vecteurs((description,), j)[0]
        zt.append(norme(vecteurs_des_fiches(fiches, j) @ q))
    z = 0.5 * np.mean(zs, 0) + 0.5 * np.mean(zt, 0)
    mots = {_radical(m) for m in re.findall(r"[a-z]+", description.lower())} - {"a", "the", "of", "on", "in", "and", "with", "sound"}
    for i, fi in enumerate(fiches):
        dans = {_radical(m) for m in re.findall(r"[a-z]+", (fi["nom"] + " " + fi["categorie"] + " " + " ".join(fi.get("mots", []))).lower())}
        z[i] += 1.5 * len(mots & dans) / max(len(mots), 1)
    o = np.argsort(-z)[:k]
    return [(fiches[i], float(z[i])) for i in o]


def copier(fi, sortie):
    src = f"{KIT}/{fi['fichier']}"
    if not os.path.exists(src):
        sys.exit(f"Son introuvable ({src}) : relancer  bash {ICI}/installer.sh  pour retélécharger la banque.")
    if sortie.lower().endswith(".wav"):
        shutil.copy(src, sortie)
    else:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src] +
                       (["-c:a", "libvorbis", "-q:a", "6"] if sortie.lower().endswith(".ogg") else ["-b:a", "192k"]) + [sortie], check=True)
    return sortie


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("description", nargs="?", help="le son cherché, en anglais")
    p.add_argument("--combien", type=int, default=5)
    p.add_argument("--sortie", help="où copier le meilleur (.wav, .ogg ou .mp3)")
    p.add_argument("--tous", help="dossier où copier tous les sons trouvés")
    p.add_argument("--categories", action="store_true")
    p.add_argument("--categorie")
    a = p.parse_args()
    fiches, B = charger()
    if a.categories:
        from collections import Counter
        for c, n in Counter(f["categorie"] for f in fiches).most_common():
            print(f"  {n:3d}  {c}")
        return
    if a.categorie:
        for f in fiches:
            if f["categorie"] == a.categorie:
                print(f"  {f['id']:<34s} {f['duree']:.2f} s  {f['description']}")
        return
    if not a.description:
        p.error("donner une description, ou --categories")
    res = chercher(a.description, fiches, B, a.combien)
    print(f"Les {len(res)} sons les plus proches de « {a.description} » :")
    for n, (f, z) in enumerate(res, 1):
        print(f"  {n}. {f['nom']}  ({f['categorie']}, {f['duree']:.2f} s, accord {z:+.1f})\n       {f['description']}")
    if a.tous:
        os.makedirs(a.tous, exist_ok=True)
        for f, _ in res:
            copier(f, os.path.join(a.tous, f["id"] + ".wav"))
        print(f"Copiés dans {a.tous}")
    sortie = a.sortie or ("banque_" + re.sub(r"[^a-z0-9]+", "_", a.description.lower()).strip("_") + ".wav")
    copier(res[0][0], sortie)
    print(f"{sortie} : « {res[0][0]['nom']} » (licence CC0, libre pour un jeu)")


if __name__ == "__main__":
    main()
