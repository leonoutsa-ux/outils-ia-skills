#!/usr/bin/env python3
"""Voix off : texte -> fichier audio (wav ou mp3), en français ou en anglais.

  voix.py "Bienvenue sur mon jeu !"                       -> voix.wav (français, voix F1)
  voix.py --fichier script.txt --langue en --sortie v.mp3
  voix.py "..." --voix M2 --vitesse 1.1
  voix.py --liste                                        -> les voix disponibles

Moteurs : supertonic (défaut en français, 31 langues, 10 voix F1-F5 / M1-M5)
          kokoro     (défaut en anglais, voix af_heart, am_michael, bf_emma... ; ff_siwis en français)
Astuce : un nom anglais dans une phrase française s'écrit comme il se prononce ("Rouine Siz").
"""
import argparse, os, subprocess, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np, soundfile as sf

KOKORO_VOIX = {"en": ["af_heart", "af_bella", "af_nicole", "am_michael", "am_fenrir", "am_puck", "bf_emma", "bm_george"],
               "fr": ["ff_siwis"]}
SUPER_VOIX = ["F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5"]

MODELES = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles")


def lire_supertonic(texte, langue, voix, vitesse):
    from supertonic import TTS
    local = MODELES + "/supertonic3"
    if os.path.isdir(local + "/onnx"):
        tts = TTS(model_dir=local, auto_download=False, intra_op_num_threads=os.cpu_count())
    else:
        tts = TTS(auto_download=True, intra_op_num_threads=os.cpu_count())
    style = tts.get_voice_style(voice_name=voix or "F1")
    wav, _ = tts.synthesize(texte, voice_style=style, lang=langue, speed=vitesse * 1.05)
    return np.asarray(wav).reshape(-1), tts.sample_rate


def lire_kokoro(texte, langue, voix, vitesse):
    import torch
    torch.set_num_threads(os.cpu_count())
    from kokoro import KPipeline
    voix = voix or KOKORO_VOIX[langue][0]
    code = "f" if langue == "fr" else ("b" if voix[0] == "b" else "a")
    local = MODELES + "/kokoro"
    if os.path.isfile(local + "/kokoro-v1_0.pth"):
        from kokoro import KModel
        modele = KModel(repo_id="hexgrad/Kokoro-82M", config=local + "/config.json", model=local + "/kokoro-v1_0.pth").eval()
        pipe = KPipeline(lang_code=code, repo_id="hexgrad/Kokoro-82M", model=modele)
        if os.path.isfile(f"{local}/voices/{voix}.pt"):
            voix = f"{local}/voices/{voix}.pt"
    else:
        pipe = KPipeline(lang_code=code, repo_id="hexgrad/Kokoro-82M")
    morceaux = [r.audio.numpy() for r in pipe(texte, voice=voix, speed=vitesse)]
    return np.concatenate(morceaux), 24000


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("texte", nargs="?")
    p.add_argument("--fichier", help="fichier texte à lire")
    p.add_argument("--langue", default="fr", choices=["fr", "en"])
    p.add_argument("--moteur", choices=["supertonic", "kokoro"])
    p.add_argument("--voix")
    p.add_argument("--vitesse", type=float, default=1.0)
    p.add_argument("--sortie", default="voix.wav", help=".wav ou .mp3")
    p.add_argument("--liste", action="store_true")
    a = p.parse_args()
    if a.liste:
        print("supertonic (fr, en + 29 langues) :", ", ".join(SUPER_VOIX))
        print("kokoro en :", ", ".join(KOKORO_VOIX["en"]), "| kokoro fr :", ", ".join(KOKORO_VOIX["fr"]))
        return
    texte = open(a.fichier, encoding="utf-8").read() if a.fichier else a.texte
    if not texte or not texte.strip():
        sys.exit("Donne un texte ou --fichier.")
    moteur = a.moteur or ("supertonic" if a.langue == "fr" else "kokoro")
    if a.voix and not a.moteur:
        moteur = "supertonic" if a.voix in SUPER_VOIX else "kokoro"
    t = time.time()
    audio, sr = (lire_supertonic if moteur == "supertonic" else lire_kokoro)(texte.strip(), a.langue, a.voix, a.vitesse)
    crete = float(np.max(np.abs(audio))) or 1.0
    audio = (audio / crete * 0.95).astype(np.float32)
    if a.sortie.lower().endswith(".mp3"):
        tmp = a.sortie[:-4] + ".tmp.wav"
        sf.write(tmp, audio, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-codec:a", "libmp3lame", "-q:a", "2", a.sortie], check=True)
        os.remove(tmp)
    else:
        sf.write(a.sortie, audio, sr)
    print(f"{a.sortie} : {len(audio)/sr:.1f} s de voix ({moteur}) en {time.time()-t:.1f} s")


if __name__ == "__main__":
    main()
