#!/usr/bin/env python3
"""Sépare une musique ou un extrait en pistes : voix, batterie, basse, reste.

  separer_pistes.py chanson.mp3                    -> 4 pistes dans pistes_chanson/
  separer_pistes.py clip.mp4 --garder musique      -> la vidéo sans la voix (musique seule)
  separer_pistes.py clip.mp4 --garder voix         -> la voix seule, sans musique
  separer_pistes.py son.wav --garder batterie,basse

Modèle : HTDemucs (Meta / Alexandre Défossez), licence MIT, tourne sur le processeur.
Chaque piste est jugée par l'oreille (oia ecouter) et la somme des pistes est
comparée au son d'origine (fidélité en dB).
"""
import argparse, json, os, subprocess, sys, tempfile, time

DOSSIER = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/demucs"
HF = "https://huggingface.co/adefossez/HTDemucs/resolve/main/"
FICHIERS = ["955717e8.safetensors", "955717e8.json", "htdemucs.yaml", "README.md"]
NOMS = {"drums": "batterie", "bass": "basse", "other": "instruments", "vocals": "voix"}
GROUPES = {"musique": ["batterie", "basse", "instruments"], "voix": ["voix"],
           "sans-batterie": ["basse", "instruments", "voix"], "rythme": ["batterie", "basse"]}


def poids():
    os.makedirs(DOSSIER, exist_ok=True)
    import urllib.request
    for f in FICHIERS:
        c = os.path.join(DOSSIER, f)
        if not os.path.exists(c):
            urllib.request.urlretrieve(HF + f, c + ".part")
            os.rename(c + ".part", c)
    return os.path.join(DOSSIER, FICHIERS[0])


def charger():
    import torch
    from fractions import Fraction
    from safetensors import safe_open
    from safetensors.torch import load_file
    from demucs.htdemucs import HTDemucs
    p = poids()
    with safe_open(p, "pt") as f:
        meta = f.metadata()
    kw = json.loads(meta["kwargs"])
    for k, v in list(kw.items()):
        if isinstance(v, dict) and v.get("_type") == "fraction":
            kw[k] = Fraction(v["numerator"], v["denominator"])
    m = HTDemucs(**kw)
    m.load_state_dict(load_file(p))
    torch.set_num_threads(os.cpu_count() or 4)
    return m.eval()


def lire(chemin, sr=44100):
    """Lit n'importe quel son ou vidéo en stéréo 44,1 kHz via ffmpeg."""
    import numpy as np
    brut = subprocess.run(["ffmpeg", "-v", "error", "-i", chemin, "-vn", "-ac", "2", "-ar", str(sr),
                           "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(brut, dtype="float32").reshape(-1, 2).T.copy()


def separer(audio, modele=None):
    import torch
    from demucs.apply import apply_model
    modele = modele or charger()
    x = torch.from_numpy(audio)
    ref = x.mean(0)
    moy, ec = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        out = apply_model(modele, ((x - moy) / ec)[None], shifts=1, split=True, overlap=0.25,
                          progress=False, num_workers=0)[0]
    out = out * ec + moy
    return {NOMS[s]: out[i].numpy() for i, s in enumerate(modele.sources)}


def ecrire(sig, chemin, sr=44100):
    import numpy as np, soundfile as sf
    pic = float(np.abs(sig).max()) if sig.size else 0
    if pic > 0.99:
        sig = sig * (0.99 / pic)
    if chemin.endswith(".wav"):
        sf.write(chemin, sig.T, sr)
        return
    tmp = chemin + ".tmp.wav"
    sf.write(tmp, sig.T, sr)
    args = ["-c:a", "libmp3lame", "-b:a", "192k"] if chemin.endswith(".mp3") else ["-c:a", "libvorbis", "-q:a", "6"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp] + args + [chemin], check=True)
    os.remove(tmp)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fichier")
    p.add_argument("--garder", help="musique, voix, sans-batterie, rythme, ou une liste : batterie,basse,instruments,voix")
    p.add_argument("--dossier")
    p.add_argument("--format", default="mp3", choices=["mp3", "ogg", "wav"])
    p.add_argument("--sans-ecoute", action="store_true")
    a = p.parse_args()

    import numpy as np
    base = os.path.splitext(os.path.basename(a.fichier))[0]
    dossier = a.dossier or f"pistes_{base}"
    os.makedirs(dossier, exist_ok=True)
    t0 = time.time()
    audio = lire(a.fichier)
    pistes = separer(audio)
    duree = audio.shape[1] / 44100
    somme = sum(pistes.values())
    n = min(somme.shape[1], audio.shape[1])
    err = audio[:, :n] - somme[:, :n]
    fidelite = 10 * np.log10((audio[:, :n] ** 2).sum() / max((err ** 2).sum(), 1e-12))
    rapport = {"fichier": a.fichier, "duree_s": round(duree, 1), "fidelite_db": round(float(fidelite), 1),
               "temps_s": None, "pistes": {}}
    sorties = {}
    for nom, sig in pistes.items():
        c = os.path.join(dossier, f"{nom}.{a.format}")
        ecrire(sig, c)
        sorties[nom] = c
        part = float((sig ** 2).sum() / max((audio ** 2).sum(), 1e-12))
        rapport["pistes"][nom] = {"fichier": c, "part_energie_pct": round(100 * part, 1)}

    if a.garder:
        choix = GROUPES.get(a.garder, [g.strip() for g in a.garder.split(",")])
        inconnus = [c for c in choix if c not in pistes]
        if inconnus:
            sys.exit(f"Piste inconnue : {inconnus}. Choix : {list(pistes)}")
        mix = sum(pistes[c] for c in choix)
        video = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_type",
                                "-of", "csv=p=0", a.fichier], capture_output=True, text=True).stdout.strip()
        nom = f"{base}_{a.garder.replace(',', '+')}"
        if video:
            tmp = os.path.join(dossier, "_mix.wav")
            ecrire(mix, tmp)
            sortie = os.path.join(dossier, nom + ".mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.fichier, "-i", tmp, "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", sortie], check=True)
            os.remove(tmp)
        else:
            sortie = os.path.join(dossier, f"{nom}.{a.format}")
            ecrire(mix, sortie)
        rapport["resultat"] = sortie
        sorties["resultat"] = sortie

    rapport["temps_s"] = round(time.time() - t0, 1)
    if not a.sans_ecoute:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        try:
            from ecouter import analyser
            for nom in pistes:
                if rapport["pistes"][nom]["part_energie_pct"] < 1:
                    rapport["pistes"][nom]["oreille"] = "presque vide"
                    continue
                r = analyser(sorties[nom], type_="voix" if nom == "voix" else "musique")
                n = r.get("note_voix") if nom == "voix" else r.get("note_musique")
                rapport["pistes"][nom]["oreille"] = round(float(n), 1) if n is not None else None
                if nom == "voix" and r.get("ecoute"):
                    rapport["pistes"][nom]["paroles"] = r["ecoute"].get("texte", "")[:200]
            if "resultat" in sorties and a.garder in ("musique", "sans-batterie", "rythme"):
                r = analyser(sorties["resultat"], type_="musique")
                rapport["parole_restante"] = r.get("parole")
        except Exception as e:  # l'oreille est un bonus, la séparation reste valable
            rapport["oreille_erreur"] = str(e)[:200]
    json.dump(rapport, open(os.path.join(dossier, "rapport.json"), "w"), ensure_ascii=False, indent=2)
    print(f"{duree:.1f} s de son séparé en {rapport['temps_s']} s, fidélité {rapport['fidelite_db']} dB")
    for nom, r in rapport["pistes"].items():
        print(f"  {nom:12s} {r['part_energie_pct']:5.1f} % de l'énergie  oreille {r.get('oreille', '-')}/10  {r['fichier']}")
    if "resultat" in rapport:
        print("Résultat :", rapport["resultat"])


if __name__ == "__main__":
    main()
