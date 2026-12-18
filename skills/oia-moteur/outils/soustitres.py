#!/usr/bin/env python3
"""Sous-titres : audio ou vidéo -> fichier .srt (Whisper large-v3-turbo, sur processeur).

  soustitres.py video.mp4                      -> video.srt (une phrase par sous-titre)
  soustitres.py voix.wav --mots 3              -> sous-titres courts de 3 mots (style Shorts)
  soustitres.py video.mp4 --mots 3 --incruster -> video_soustitree.mp4 (texte gravé dans l'image)
  soustitres.py video.mp4 --langue en --texte  -> écrit aussi video.txt

Options : --langue fr|en|auto, --modele turbo|small (small = plus rapide, moins précis).
"""
import argparse, os, subprocess, sys, time, warnings
warnings.filterwarnings("ignore")


def hms(t):
    t = max(0.0, t)
    h, r = divmod(int(t * 1000), 3600000)
    m, r = divmod(r, 60000)
    s, ms = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def couper(texte, largeur=42):
    """Coupe une phrase en 2 lignes au plus, près du milieu."""
    if len(texte) <= largeur:
        return texte
    mots, milieu, ligne = texte.split(), len(texte) / 2, ""
    for i, m in enumerate(mots):
        if len(ligne) + len(m) > milieu and ligne:
            return ligne.strip() + "\n" + " ".join(mots[i:])
        ligne += m + " "
    return texte


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("media")
    p.add_argument("--langue", default="auto")
    p.add_argument("--modele", default="turbo", choices=["turbo", "small"])
    p.add_argument("--mots", type=int, default=0, help="nombre de mots par sous-titre (0 = par phrase)")
    p.add_argument("--texte", action="store_true", help="écrit aussi le texte brut (.txt)")
    p.add_argument("--incruster", action="store_true", help="grave les sous-titres dans la vidéo")
    p.add_argument("--taille", type=int, default=16, help="taille du texte gravé")
    p.add_argument("--sortie")
    a = p.parse_args()
    from faster_whisper import WhisperModel
    t = time.time()
    local = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/whisper-turbo"
    nom = "small" if a.modele != "turbo" else (local if os.path.isfile(local + "/model.bin") else "large-v3-turbo")
    modele = WhisperModel(nom, device="cpu",
                          compute_type="int8", cpu_threads=os.cpu_count())
    segments, info = modele.transcribe(a.media, language=None if a.langue == "auto" else a.langue,
                                       word_timestamps=True, vad_filter=True)
    blocs = []
    for s in segments:
        mots = [m for m in (s.words or []) if m.word.strip()]
        if a.mots and mots:
            g = []
            for m in mots:
                mot = m.word.strip()
                if g and all(not c.isalnum() for c in mot):      # ponctuation seule : collée au mot d'avant
                    g[-1] = (g[-1][0], m.end, g[-1][2] + " " + mot)
                else:
                    g.append((m.start, m.end, mot))
                if len(g) >= a.mots or mot[-1:] in ".!?…":
                    blocs.append((g[0][0], g[-1][1], " ".join(x[2] for x in g)))
                    g = []
            if g:
                blocs.append((g[0][0], g[-1][1], " ".join(x[2] for x in g)))
        else:
            blocs.append((s.start, s.end, couper(s.text.strip())))
    # un sous-titre ne déborde jamais sur le suivant
    blocs = [(d, min(f, blocs[i + 1][0]) if i + 1 < len(blocs) else f, x) for i, (d, f, x) in enumerate(blocs)]
    base = os.path.splitext(a.media)[0]
    srt = a.sortie if (a.sortie and a.sortie.endswith(".srt")) else base + ".srt"
    with open(srt, "w", encoding="utf-8") as f:
        for i, (d, fin, x) in enumerate(blocs, 1):
            f.write(f"{i}\n{hms(d)} --> {hms(fin)}\n{x}\n\n")
    if a.texte:
        with open(base + ".txt", "w", encoding="utf-8") as f:
            f.write(" ".join(x.replace("\n", " ") for _, _, x in blocs) + "\n")
    print(f"{srt} : {len(blocs)} sous-titres, langue {info.language}, {info.duration:.1f} s de son traitées en {time.time()-t:.1f} s")
    if a.incruster:
        sortie = a.sortie if (a.sortie and not a.sortie.endswith(".srt")) else base + "_soustitree.mp4"
        style = (f"FontName=DejaVu Sans,Bold=1,FontSize={a.taille},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                 "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=60")
        chemin = srt.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.media, "-vf",
                        f"subtitles='{chemin}':force_style='{style}'", "-c:v", "libx264", "-crf", "18",
                        "-preset", "medium", "-c:a", "copy", sortie], check=True)
        print(f"{sortie} : sous-titres gravés")


if __name__ == "__main__":
    main()
