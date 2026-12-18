#!/usr/bin/env python3
"""decouper : sort le meilleur coup isolé d'un bruitage qui en contient plusieurs (aucune IA de fabrication).

Pourquoi : une IA de bruitage réussit mieux un combat entier qu'un coup seul. Ici on prend le combat réussi,
on le découpe à chaque choc, l'oreille (ecouter) écoute chaque morceau et on garde le meilleur. On peut lui
ajouter la résonance d'une recette du bruiteur (--resonance epee) pour que le coup sonne plein jusqu'au bout.

  oia decouper combat.mp3 --cible "sword clash, two metal blades hitting each other" --sortie coup.ogg
  oia decouper combat.mp3 --cible "sword clash, two metal blades hitting each other" --resonance epee --sortie coup.ogg
  oia decouper porte.wav --cible "a door slamming" --duree 1.0

Mesuré sur l'exemple d'épées : coup seul fabriqué par recette 7,8 sur 10 ; meilleur coup découpé du combat 9,5 ;
avec la résonance de la recette 9,8.
"""
import argparse, os, subprocess, sys, tempfile, warnings
warnings.filterwarnings("ignore")
import numpy as np


def lire(f):
    import soundfile as sf
    if not f.lower().endswith((".wav", ".flac", ".ogg")):
        t = tempfile.mktemp(suffix=".wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f, t], check=True); f = t
    y, sr = sf.read(f, dtype="float32", always_2d=True)
    return y.mean(1), sr


def ecrire(chemin, x, sr):
    import soundfile as sf
    ext = os.path.splitext(chemin)[1].lower()
    if ext == ".wav":
        sf.write(chemin, x, sr); return
    tmp = chemin + ".tmp.wav"; sf.write(tmp, x, sr)
    codec = ["-c:a", "libmp3lame", "-q:a", "2"] if ext == ".mp3" else ["-c:a", "libvorbis", "-q:a", "6"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp] + codec + [chemin], check=True)
    os.remove(tmp)


def norm(x):
    return (x / (np.abs(x).max() + 1e-9) * 0.9).astype(np.float32)


def morceaux(y, sr, duree):
    """Un ou deux découpages par choc : jusqu'au choc suivant, et sur une durée fixe. La fin s'éteint en douceur."""
    import librosa
    on = [int(o) for o in librosa.onset.onset_detect(y=y, sr=sr, units="samples", backtrack=True, delta=0.12)]
    on = on + [len(y)]
    M = []
    for j in range(len(on) - 1):
        vus = set()
        for fin, nom in ((on[j + 1], "jusqu'au coup suivant"), (min(len(y), on[j] + int(duree * sr)), f"{duree:g} s")):
            z = y[max(0, on[j] - int(0.003 * sr)):fin].copy()
            if len(z) < 0.25 * sr or len(z) in vus:
                continue
            vus.add(len(z))
            q = int(0.45 * len(z)); z[-q:] *= np.linspace(1, 0, q) ** 2
            M.append((f"coup {j + 1} à {on[j] / sr:.2f} s, {nom}", norm(z)))
    return M


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fichier", help="bruitage qui contient plusieurs coups")
    p.add_argument("--cible", required=True, help="description en anglais du coup voulu")
    p.add_argument("--duree", type=float, default=1.4, help="durée maximale d'un coup, en secondes")
    p.add_argument("--resonance", help="recette du bruiteur à glisser dessous (epee, coup, explosion, piece)")
    p.add_argument("--sortie", default="coup.ogg", help=".ogg (conseillé pour Roblox), .mp3 ou .wav")
    a = p.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    y, sr = lire(a.fichier)
    M = morceaux(y, sr, a.duree)
    if not M:
        sys.exit("Aucun coup net trouvé dans ce son.")
    import ecouter

    def note(nom, z):
        n = ecouter.note_bruitage(z[:, None], sr, a.cible, complet=True)
        print(f"  {n['note']:.1f}/10  {nom} ({len(z) / sr:.2f} s) : {n['resume']}", flush=True)
        return n["note"]

    print(f"{len(M)} morceaux écoutés pour « {a.cible} » :")
    C = sorted(((note(n, z), n, z) for n, z in M), key=lambda c: -c[0])
    meilleur = C[0]
    if a.resonance:
        import bruiteur, librosa
        if a.resonance not in bruiteur.RECETTES:
            sys.exit("Recette inconnue : " + ", ".join(bruiteur.RECETTES))
        r = np.asarray(bruiteur.fabriquer(a.resonance, essais=6, cible=a.cible, bavard=False)[0], np.float32)
        if r.ndim > 1:
            r = r.mean(1)
        r = librosa.resample(r, orig_sr=bruiteur.SR, target_sr=sr) if sr != bruiteur.SR else r
        for v, n, z in C[:3]:
            for g in (0.25, 0.5):
                L = max(len(z), len(r)); m = np.zeros(L, np.float32); m[:len(z)] += z; m[:len(r)] += g * r
                m = norm(m); nom = f"{n} + résonance « {a.resonance} » ×{g}"
                w = note(nom, m)
                if w > meilleur[0]:
                    meilleur = (w, nom, m)
    ecrire(a.sortie, meilleur[2], sr)
    print(f"{a.sortie} : gardé = {meilleur[1]} ({meilleur[0]:.1f}/10)")


if __name__ == "__main__":
    main()
