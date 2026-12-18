#!/usr/bin/env python3
"""Bruitages : une description (en anglais) -> un son (EzAudio XL, licence MIT, sur processeur).

  son.py "Metal clanging loudly several times" --duree 10
  son.py "ocean waves crashing against a wooden ship" --duree 8 --sortie vagues.ogg
  son.py "a heavy wooden door creaking open" --graine 7 --pas 50

  son.py "Metal clanging loudly several times" --duree 10 --essais 4 --coup --cible "sword fight, steel blades clashing"
      (4 variantes ; l'oreille « ecouter » les classe d'après --cible et la meilleure est gardée ;
       --coup fait partir le son sur son choc le plus fort)

Le générateur comprend des phrases simples du genre « Metal clanging loudly », « Waves crashing on a shore ».
Il ne comprend PAS « sword » : pour des épées, décrire du métal qui s'entrechoque et juger avec --cible.

Le son sort en mono 24 kHz, silence coupé au début et à la fin, volume remis à niveau.
Sortie .wav, .mp3 ou .ogg (Roblox accepte mp3 et ogg). Décrire en anglais, c'est mieux compris.
"""
import argparse, os, subprocess, sys, time, types, warnings
warnings.filterwarnings("ignore")
import numpy as np, torch

RACINE = os.environ.get("OIA", os.path.expanduser("~/oia"))
SRC, MOD = RACINE + "/src/EzAudio", os.environ.get("OIA_MODELES", RACINE + "/modeles")


def charger():
    if not hasattr(torch.jit, "script"):                     # retiré des PyTorch récents ; inutile ici
        torch.jit.script = lambda f=None, *a, **k: f
    for nom, attrs in (("audiotools", ("AudioSignal", "STFTParams")), ("src.modules.dac", ("DAC",))):
        m = types.ModuleType(nom)                             # modules d'entraînement, pas nécessaires
        for at in attrs:
            setattr(m, at, object)
        sys.modules[nom] = m
    sys.path.insert(0, SRC)
    ici = os.getcwd(); os.chdir(SRC)
    from transformers import T5Tokenizer, T5EncoderModel
    from diffusers import DDIMScheduler
    from src.models.conditioners import MaskDiT
    from src.modules.autoencoder_wrapper import Autoencoder
    from src.utils import load_yaml_with_includes
    p = load_yaml_with_includes("ckpts/ezaudio-xl.yml")
    enc = MOD + "/flan-t5-xl-encodeur"
    tok = T5Tokenizer.from_pretrained(enc)
    te = T5EncoderModel.from_pretrained(enc, torch_dtype=torch.float32).eval()
    ae = Autoencoder(ckpt_path=MOD + "/ezaudio/ckpts/vae/1m.pt", model_type=p["autoencoder"]["name"],
                     quantization_first=p["autoencoder"]["q_first"]).eval()
    unet = MaskDiT(**p["model"])
    unet.load_state_dict(torch.load(MOD + "/ezaudio/ckpts/s3/ezaudio_s3_xl.pt", map_location="cpu")["model"])
    unet.eval()
    os.chdir(ici)
    return p, tok, te, ae, unet, DDIMScheduler(**p["diff"])


def rogner(x, sr, seuil_db=-40, marge=0.03):
    """Coupe le silence au début et à la fin."""
    n = int(sr * 0.01)
    env = np.array([np.abs(x[i:i + n]).max() for i in range(0, len(x), n)])
    fort = np.where(env > env.max() * 10 ** (seuil_db / 20))[0]
    if len(fort) == 0:
        return x
    a, b = max(fort[0] * n - int(marge * sr), 0), min((fort[-1] + 1) * n + int(marge * sr), len(x))
    return x[a:b]


def ecrire(chemin, x, sr):
    import soundfile as sf
    ext = os.path.splitext(chemin)[1].lower()
    if ext == ".wav":
        sf.write(chemin, x, sr); return
    tmp = chemin + ".tmp.wav"; sf.write(tmp, x, sr)
    codec = ["-c:a", "libmp3lame", "-q:a", "2"] if ext == ".mp3" else ["-c:a", "libvorbis", "-q:a", "6"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp] + codec + [chemin], check=True)
    os.remove(tmp)


def au_coup(x, sr, avance=0.02):
    """Fait commencer le son juste avant son coup le plus fort (pour les chocs : épée, explosion, porte)."""
    n = int(sr * 0.005)
    env = np.array([np.abs(x[i:i + n]).max() for i in range(0, len(x), n)])
    fort = np.where(env > env.max() * 0.35)[0]
    return x[max(fort[0] * n - int(avance * sr), 0):] if len(fort) else x


def finir(x, sr, a):
    if not a.brut:
        x = rogner(x, sr)
    if a.coup:
        x = au_coup(x, sr)
    x = x / (np.abs(x).max() + 1e-9) * 0.95
    f = min(int(0.01 * sr), len(x) // 2)                      # petits fondus pour éviter les clics
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    k = int(0.05 * sr)
    if not a.brut and len(x) > 4 * k and np.abs(x[-2 * k:-k]).max() > 0.03:
        # le générateur a coupé le son en plein élan (durée atteinte) : on le laisse s'éteindre au lieu de le couper net.
        # Mesuré sur une explosion : la note de l'oreille passe de 7,4 à 8,5 sur 10.
        q = min(int(1.5 * sr), int(0.4 * len(x)))
        x[-q:] *= np.linspace(1, 0, q) ** 2
    return x


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("description")
    p.add_argument("--duree", type=float, default=5, help="secondes générées, 2 à 10 (défaut 5)")
    p.add_argument("--pas", type=int, default=30, help="étapes de calcul : 30 rapide, 50 plus fin")
    p.add_argument("--graine", type=int, default=0, help="changer pour une autre variante")
    p.add_argument("--essais", type=int, default=1,
                   help="fabriquer plusieurs variantes, les faire écouter par « ecouter » et garder la meilleure")
    p.add_argument("--cible", default=None,
                   help="ce que le son doit évoquer, en anglais, si différent de la description donnée au générateur "
                        "(ex. générer « metal clanging » mais juger sur « sword fight, steel blades clashing »)")
    p.add_argument("--coup", action="store_true", help="faire commencer le son à son coup le plus fort (chocs, épées)")
    p.add_argument("--brut", action="store_true", help="ne pas couper le silence")
    p.add_argument("--sortie", default="son.wav")
    a = p.parse_args()
    torch.set_num_threads(os.cpu_count())
    t = time.time()
    params, tok, te, ae, unet, sch = charger()
    from src.inference import inference
    sr, lsr = params["autoencoder"]["sr"], params["autoencoder"]["latent_sr"]
    t1 = time.time()

    def generer(graine):
        pas = a.pas
        for essai in range(3):                                # certains nombres d'étapes donnent un calcul invalide
            with torch.inference_mode(), torch.autocast("cpu", dtype=torch.bfloat16):   # demi-précision : 2 fois plus rapide
                pred = inference(ae, unet, None, None, tok, te, params, sch, a.description, None,
                                 int(min(max(a.duree, 2), 10) * lsr), 5, 0.75, pas, 1, graine, "cpu")
            x = pred.float().cpu().numpy().squeeze()
            if np.isfinite(x).all():
                return finir(x, sr, a)
            pas += 5
        return None

    if a.essais <= 1:
        x = generer(a.graine)
        if x is None:
            sys.exit("Le calcul a échoué : essayer --pas 30 ou --pas 50.")
        ecrire(a.sortie, x, sr)
        print(f"{a.sortie} : {len(x)/sr:.1f} s de son (chargement {t1-t:.0f} s, calcul {time.time()-t1:.0f} s)")
        return

    import gc, tempfile
    ext = os.path.splitext(a.sortie)[1].lower() or ".wav"
    dossier = tempfile.mkdtemp(prefix="oia_essais_")
    essais = []
    for g in range(a.graine, a.graine + a.essais):
        x = generer(g)
        if x is None:
            continue
        f = f"{dossier}/graine{g}{ext}"
        ecrire(f, x, sr)                                      # jugé tel qu'il sera livré (mp3 ou ogg compris)
        essais.append((g, f, len(x) / sr))
        print(f"  variante graine {g} : {len(x)/sr:.1f} s", flush=True)
    if not essais:
        sys.exit("Le calcul a échoué : essayer --pas 30 ou --pas 50.")
    t2 = time.time()
    del tok, te, ae, unet, sch; gc.collect()                  # libérer la mémoire avant de charger l'oreille
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ecouter
    notes = []
    for g, f, d in essais:
        R = ecouter.analyser(f, description=a.cible or a.description, type_="son")
        A, c = R["avis"], R.get("jury") or {}
        notes.append((len(A["graves"]) == 0, A["tri"], g, f, A["verdict"], c.get("z", 0.0), c.get("rang", 0), R.get("note_bruitage") or 0.0))
    notes.sort(reverse=True)
    print("Classement par l'oreille (jury de 4 juges : est-ce « %s » ? net ? prêt pour un jeu ?) :" % (a.cible or a.description))
    for ok, note, g, f, v, r, rang, nb in notes:
        print(f"  {min(max(note, 0), 100):3.0f}/100  graine {g:<3d} {v:<20s} bruitage {nb:.1f}/10, jury : {rang}e choix, écart {r:+.1f}")
    import shutil
    shutil.copy(notes[0][3], a.sortie)
    print(f"{a.sortie} : variante graine {notes[0][2]} gardée, avis « {notes[0][4]} » "
          f"(calcul {t2-t1:.0f} s, écoute {time.time()-t2:.0f} s)")
    if not notes[0][0]:
        print("Attention : même la meilleure variante est jugée à refaire. Changer la description ou augmenter --essais.")


if __name__ == "__main__":
    main()
