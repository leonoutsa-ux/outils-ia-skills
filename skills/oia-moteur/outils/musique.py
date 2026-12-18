#!/usr/bin/env python3
"""Musique : une description (en anglais) -> un morceau stéréo 48 kHz (ACE-Step 1.5 XL turbo, licence MIT).

  musique.py "epic pirate adventure theme, accordion, violin, drums" --duree 30
  musique.py "calm island village, marimba, soft flute" --boucle --mesures 8 --bpm 100 --sortie village.ogg
  musique.py "dark boss battle, heavy drums, choir" --bpm 140 --tonalite "D minor" --graine 3
  musique.py "epic pirate adventure, orchestra, drums" --essais 4 --sortie theme.mp3
      (4 variantes ; l'oreille « ecouter » les note : est-ce la musique demandée, joue-t-elle juste,
       est-elle agréable, le tempo est-il le bon ; la meilleure est gardée. --cible change ce qu'elle doit reconnaître)

--boucle : découpe un nombre entier de mesures et raccorde la fin au début, pour une musique
de fond qui tourne sans coupure dans Roblox (Sound.Looped = true).
Sans paroles par défaut ; --paroles "[verse]\\n..." pour une chanson. Sortie .wav, .mp3 ou .ogg.
"""
import argparse, os, subprocess, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np, torch

MODELE = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/acestep-xl-turbo"
SR = 48000


def fin_utile(x, seuil_db=-45):
    """Indice où la musique s'arrête vraiment (le modèle finit parfois avant la durée demandée)."""
    n = SR // 10
    env = np.array([np.abs(x[i:i + n]).max() for i in range(0, len(x), n)])
    fort = np.where(env > env.max() * 10 ** (seuil_db / 20))[0]
    return min((fort[-1] + 1) * n, len(x)) if len(fort) else len(x)


def premier_temps(x, bpm):
    """Cherche le décalage du premier temps fort pour couper pile sur la mesure."""
    m = np.abs(x.mean(1)); n = 480
    env = np.array([m[i:i + n].mean() for i in range(0, len(m) - n, n)])
    d = np.maximum(np.diff(env), 0)
    pas = 60 / bpm * SR / n                                   # un temps, en cases
    scores = [d[np.round(np.arange(dec, len(d) - 1, pas)).astype(int)].sum() for dec in range(int(pas))]
    return int(np.argmax(scores)) * n


def bandes(x, n=480):
    """Énergie par bandes de fréquence toutes les 10 ms : sert à comparer deux moments du morceau."""
    m = x.mean(1); k = (len(m) - 2048) // n
    S = np.abs(np.fft.rfft(np.stack([m[i * n:i * n + 2048] for i in range(k)]) * np.hanning(2048), axis=1))
    bords = np.geomspace(2, 1024, 13).astype(int)
    B = np.log1p(np.stack([S[:, a:b].sum(1) for a, b in zip(bords[:-1], bords[1:])], 1))
    return B - B.mean(0)


def meilleure_longueur(x, d, L, n=480):
    """Ajuste la longueur de boucle (à ±12 %) pour que la suite de la fin ressemble au début."""
    B = bandes(x, n); d0, fen = d // n, 300                    # compare 3 secondes
    meilleur, score = L, -2
    for cand in range(int(L * 0.88) // n, int(L * 1.12) // n + 1):
        if d0 + cand + fen > len(B):
            break
        u, v = B[d0:d0 + fen].ravel(), B[d0 + cand:d0 + cand + fen].ravel()
        sc = float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))
        sc -= 0.15 * abs(cand * n - L) / L                     # léger avantage à la longueur demandée
        if sc > score:
            meilleur, score = cand * n, sc
    return meilleur, score


def ecrire(chemin, x):
    import soundfile as sf
    ext = os.path.splitext(chemin)[1].lower()
    if ext == ".wav":
        sf.write(chemin, x, SR); return
    tmp = chemin + ".tmp.wav"; sf.write(tmp, x, SR)
    # qualité haute : mesuré le 18 déc., un MP3 moyen fait perdre des points au jury (2,63 -> 2,38), pas le 320 k ni l'OGG 7
    codec = ["-c:a", "libmp3lame", "-b:a", "320k"] if ext == ".mp3" else ["-c:a", "libvorbis", "-q:a", "7"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp] + codec + [chemin], check=True)
    os.remove(tmp)


def fabriquer(pipe, a, graine):
    """Un morceau (ou une boucle) pour une graine. Rend (son, ressemblance du raccord) ou (None, raison)."""
    mesure = 240 / a.bpm
    long_boucle = a.mesures * mesure
    duree = max(long_boucle * 2 + 12, 30) if a.boucle else a.duree      # marge : on coupe dans le début
    duree = 2 * int(-(-float(duree) // 2))                              # durée paire : évite un décalage d'une image dans le modèle
    desc = a.description + (", instrumental" if a.paroles == "[instrumental]" else "")
    audio = pipe(prompt=desc, lyrics=a.paroles, audio_duration=float(duree), num_inference_steps=8, bpm=a.bpm,
                 keyscale=a.tonalite, timesignature="4", generator=torch.Generator().manual_seed(graine)).audios
    x = audio[0].float().cpu().numpy().T                                  # (échantillons, 2)
    x = x[:fin_utile(x)]
    ressemblance = None
    if a.boucle:
        L, f = int(round(long_boucle * SR)), int(60 / a.bpm * SR)          # fondu enchaîné d'un temps
        d = premier_temps(x, a.bpm) + int(round(mesure * SR))              # on saute la première mesure (intro)
        L, ressemblance = meilleure_longueur(x, d, L)
        if d + L + f > len(x):
            return None, (f"le morceau s'est arrêté trop tôt ({len(x)/SR:.0f} s) pour une boucle de {long_boucle:.0f} s")
        seg = x[d:d + L + f].copy()
        r = np.linspace(0, np.pi / 2, f)[:, None]
        seg[:f] = seg[:f] * np.sin(r) + seg[L:L + f] * np.cos(r)          # la suite de la fin se fond dans le début
        x = seg[:L]
    else:
        f = int(0.5 * SR); x[-f:] *= np.linspace(1, 0, f)[:, None]
    return x / (np.abs(x).max() + 1e-9) * 0.95, ressemblance


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("description")
    p.add_argument("--duree", type=float, default=30, help="secondes (10 à 240)")
    p.add_argument("--bpm", type=int, default=120, help="tempo")
    p.add_argument("--tonalite", help='par exemple "C major" ou "A minor"')
    p.add_argument("--paroles", default="[instrumental]")
    p.add_argument("--boucle", action="store_true", help="boucle sans coupure")
    p.add_argument("--mesures", type=int, default=8, help="longueur de la boucle en mesures à 4 temps")
    p.add_argument("--graine", type=int, default=0, help="changer pour une autre variante")
    p.add_argument("--essais", type=int, default=1,
                   help="fabriquer plusieurs variantes, les faire écouter par « ecouter » et garder la meilleure")
    p.add_argument("--cible", help="ce que l'oreille doit reconnaître (par défaut : la description)")
    p.add_argument("--sortie", default="musique.wav")
    a = p.parse_args()
    torch.set_num_threads(os.cpu_count())
    from diffusers import AceStepPipeline
    t = time.time()
    pipe = AceStepPipeline.from_pretrained(MODELE, torch_dtype=torch.bfloat16)
    pipe.set_progress_bar_config(disable=True)
    t1 = time.time()
    if a.essais <= 1:
        x, r = fabriquer(pipe, a, a.graine)
        if x is None:
            sys.exit(f"Raté : {r} : essayer une autre --graine ou moins de --mesures.")
        ecrire(a.sortie, x)
        print(f"{a.sortie} : {len(x)/SR:.1f} s{' (boucle, raccord %.0f %%)' % (r * 100) if a.boucle else ''}"
              f" (chargement {t1-t:.0f} s, calcul {time.time()-t1:.0f} s)")
        return
    # ---- plusieurs variantes, triées par l'oreille
    import gc, tempfile, shutil
    dossier = tempfile.mkdtemp(prefix="oia_musiques_")
    ext = os.path.splitext(a.sortie)[1] or ".wav"
    essais = []
    for g in range(a.graine, a.graine + a.essais):
        x, r = fabriquer(pipe, a, g)
        if x is None:
            print(f"  variante {g} écartée : {r}", flush=True); continue
        f = os.path.join(dossier, f"variante_{g}{ext}"); ecrire(f, x); essais.append((g, f, len(x) / SR))
        print(f"  variante {g} faite ({len(x)/SR:.1f} s)", flush=True)
    if not essais:
        sys.exit("Aucune variante n'a tenu : essayer d'autres --graine ou moins de --mesures.")
    t2 = time.time()
    del pipe; gc.collect()                                    # libérer la mémoire avant de charger l'oreille
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ecouter
    notes = []
    for g, f, d in essais:
        R = ecouter.analyser(f, description=a.cible or a.description, type_="musique", boucle=a.boucle, bpm=a.bpm)
        A, J = R["avis"], R.get("jury") or {}
        notes.append((A["note"], g, f, d, A["verdict"], R.get("note_musique", 0), J.get("rang"), J.get("sur")))
    notes.sort(reverse=True)
    print("Classement par l'oreille (est-ce « %s » ? juste ? agréable ? bon tempo ?) :" % (a.cible or a.description))
    for n, g, f, d, v, nm, rg, sur in notes:
        print(f"  graine {g} : {n:.0f}/100, {v} (note de musique {nm:.1f}/10, description {rg}e sur {sur}, {d:.1f} s)")
    n, g, f = notes[0][:3]
    shutil.copyfile(f, a.sortie)
    print(f"{a.sortie} : variante gardée = graine {g} ({n:.0f}/100) ; les autres restent dans {dossier}"
          f" (chargement {t1-t:.0f} s, calcul {t2-t1:.0f} s, écoute {time.time()-t2:.0f} s)")


if __name__ == "__main__":
    main()
