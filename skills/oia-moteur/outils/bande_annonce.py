#!/usr/bin/env python3
"""Bande-annonce : captures (images ou vidéos) + textes + musique -> une vidéo verticale 1080 x 1920 de 15 à 30 s (Shorts, TikTok).

  bande_annonce.py capture1.png clip2.mp4 capture3.png --textes "Une mer en ruines|38 fruits|Des boss géants" \
      --musique theme.mp3 --fin "RUIN SEAS" --sous-titre "Joue sur Roblox" --duree 20 --sortie bande.mp4
  bande_annonce.py dossier_de_captures/ --musique theme.mp3 --duree 15       # toutes les images et vidéos du dossier
  bande_annonce.py ... --voix narration.mp3                                  # voix off posée sur la musique (baissée dessous)

Ce qu'il fait :
  - chaque plan remplit l'écran vertical : la capture (souvent horizontale) au centre, nette, et la même image floutée
    et assombrie derrière, en plein écran ; les images fixes avancent doucement (zoom lent, sens alterné) ;
  - les coupes tombent sur les temps de la musique (détection du tempo), le premier plan dure moins (accroche) ;
  - un texte court par plan, gros et lisible sur téléphone (contour, dans la zone sûre, loin des boutons de l'appli) ;
  - un écran de fin avec le nom du jeu et une phrase d'appel ;
  - musique coupée à la bonne longueur, entrée et sortie en fondu, volume réglé pour les Shorts (-14 LUFS) ;
    voix off posée par-dessus avec la musique baissée dessous quand elle parle.
Ensuite : « oia regarder bande.mp4 » pour vérifier les images, et « oia ecouter » pour le son.
"""
import argparse, glob, os, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, IPS = 1080, 1920, 30
POLICE = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
if not os.path.exists(POLICE):
    POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
IMAGES = (".png", ".jpg", ".jpeg", ".webp")
VIDEOS = (".mp4", ".mov", ".webm", ".mkv")


def ff(*args):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, args)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg : " + r.stderr[-600:])


def taille_video(chemin):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", chemin], capture_output=True, text=True)
    try:
        w, h = (int(x) for x in r.stdout.strip().split(",")[:2])
        return w, h
    except ValueError:
        return W, H


def hauteur_avant(w, h):
    """Hauteur du plan net : une capture horizontale prend au moins 70 % de la hauteur (côtés rognés)."""
    return int(min(H, max(W * h / w, 0.7 * H))) // 2 * 2


def duree_media(chemin):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", chemin],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def temps_musique(chemin):
    """Instants des temps (beats) de la musique, en secondes."""
    try:
        import librosa
        y, sr = librosa.load(chemin, sr=22050, mono=True, duration=90)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        return librosa.frames_to_time(beats, sr=sr), float(np.atleast_1d(tempo)[0])
    except Exception:
        return np.array([]), 0.0


def decoupe(n, duree, beats, fin):
    """Durées des n plans : accroche plus courte, puis parts égales, coupes posées sur le temps le plus proche."""
    utile = duree - fin
    poids = np.array([0.75] + [1.0] * (n - 1))
    bornes = np.concatenate([[0], np.cumsum(poids / poids.sum() * utile)])
    if len(beats) > 4:
        for i in range(1, n):
            j = np.argmin(np.abs(beats - bornes[i]))
            if abs(beats[j] - bornes[i]) < 0.6 and beats[j] > bornes[i - 1] + 1.0:
                bornes[i] = beats[j]
    return np.diff(bornes)


def texte_png(texte, chemin, taille=92, y_rel=0.16, titre=False, sous=None):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(POLICE, taille)
    lignes, mots, cur = [], texte.split(), ""
    for m in mots:                                            # retour à la ligne dans 86 % de la largeur
        essai = (cur + " " + m).strip()
        if d.textlength(essai, font=f) > W * 0.86 and cur:
            lignes.append(cur); cur = m
        else:
            cur = essai
    lignes.append(cur)
    y = H * y_rel
    for l in lignes:
        w = d.textlength(l, font=f)
        d.text(((W - w) / 2, y), l, font=f, fill=(255, 255, 255), stroke_width=max(4, taille // 12), stroke_fill=(10, 14, 22))
        y += taille * 1.15
    if sous:
        f2 = ImageFont.truetype(POLICE, int(taille * 0.45))
        w = d.textlength(sous, font=f2)
        d.text(((W - w) / 2, y + taille * 0.3), sous, font=f2, fill=(255, 214, 120), stroke_width=4, stroke_fill=(10, 14, 22))
    im.save(chemin)


def fond_et_avant(src_png, dossier, i):
    """Image de fond floutée plein écran + image nette à la largeur de l'écran."""
    im = Image.open(src_png).convert("RGB")
    r = max(W / im.width, H / im.height)
    fond = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    fond = fond.crop(((fond.width - W) // 2, (fond.height - H) // 2, (fond.width - W) // 2 + W, (fond.height - H) // 2 + H))
    fond = fond.filter(ImageFilter.GaussianBlur(28)).point(lambda v: int(v * 0.75))
    if im.width / im.height > 0.75:                          # capture horizontale : posée au centre, nette
        hf = hauteur_avant(im.width, im.height)
        wf = int(im.width * hf / im.height)
        av = im.resize((wf, hf), Image.LANCZOS).crop(((wf - W) // 2, 0, (wf - W) // 2 + W, hf)) if wf > W else im.resize((wf, hf), Image.LANCZOS)
        fond.paste(av, ((W - av.width) // 2, (H - av.height) // 2))
    else:
        fond = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS).crop(
            ((int(im.width * r) + 1 - W) // 2, (int(im.height * r) + 1 - H) // 2, (int(im.width * r) + 1 - W) // 2 + W, (int(im.height * r) + 1 - H) // 2 + H))
    c = os.path.join(dossier, f"plan{i}_cadre.png"); fond.save(c)
    return c


def plan_image(src, duree, sortie, dossier, i, txt):
    cadre = fond_et_avant(src, dossier, i)
    n = int(round(duree * IPS))
    z0, z1 = (1.0, 1.10) if i % 2 == 0 else (1.10, 1.0)
    zoom = f"zoompan=z='{z0}+({z1}-{z0})*on/{max(n-1,1)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={IPS}"
    entrees = ["-loop", "1", "-i", cadre]
    filtre = f"[0:v]scale={W*2}:{H*2},{zoom},setsar=1[v]"
    if txt:
        entrees += ["-loop", "1", "-i", txt]
        filtre += f";[v][1:v]overlay=0:0:shortest=1,format=yuv420p[o]"
        sortie_v = "[o]"
    else:
        filtre += ";[v]format=yuv420p[o]"; sortie_v = "[o]"
    ff(*entrees, "-filter_complex", filtre, "-map", sortie_v, "-t", f"{duree:.3f}", "-r", IPS, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", sortie)


def plan_video(src, duree, sortie, dossier, i, txt, debut=0.0):
    d = duree_media(src)
    debut = min(debut, max(0, d - duree))
    vitesse = 1.0 if d - debut >= duree else max(0.5, (d - debut) / duree)   # trop court : ralenti léger
    entrees = ["-ss", f"{debut:.2f}", "-i", src]
    w0, h0 = taille_video(src)
    if w0 / h0 > 0.75:
        hf = hauteur_avant(w0, h0)
        avant = f"scale=-2:{hf},crop='min(iw,{W})':ih"
    else:
        avant = f"scale={W}:-2:force_original_aspect_ratio=decrease"
    filtre = (f"[0:v]setpts=PTS/{vitesse:.3f},split[a][b];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:2,eq=brightness=-0.08[f];"
              f"[b]{avant}[n];[f][n]overlay=(W-w)/2:(H-h)/2,fps={IPS},setsar=1[v]")
    if txt:
        entrees += ["-loop", "1", "-i", txt]
        filtre += ";[v][1:v]overlay=0:0:shortest=1,format=yuv420p[o]"
    else:
        filtre += ";[v]format=yuv420p[o]"
    ff(*entrees, "-filter_complex", filtre, "-map", "[o]", "-an", "-t", f"{duree:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", sortie)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("medias", nargs="+", help="images et vidéos, dans l'ordre (ou un dossier)")
    p.add_argument("--textes", default="", help='un texte par plan, séparés par « | » (vide = pas de texte sur ce plan)')
    p.add_argument("--musique", help="mp3/ogg/wav (par exemple sorti de « oia musique »)")
    p.add_argument("--voix", help="voix off posée sur la musique")
    p.add_argument("--duree", type=float, default=20, help="secondes, 15 à 30")
    p.add_argument("--fin", default="", help="nom du jeu sur l'écran de fin (vide = pas d'écran de fin)")
    p.add_argument("--sous-titre", default="Joue sur Roblox", help="phrase sous le nom, sur l'écran de fin")
    p.add_argument("--image-fin", help="image de fond de l'écran de fin (sinon le dernier plan, flouté)")
    p.add_argument("--fondu", type=float, default=0.25, help="fondu entre deux plans (s), 0 = coupe franche")
    p.add_argument("--sortie", default="bande_annonce.mp4")
    a = p.parse_args()
    a.duree = float(np.clip(a.duree, 6, 60))
    medias = []
    for m in a.medias:
        if os.path.isdir(m):
            medias += sorted(f for f in glob.glob(os.path.join(m, "*")) if f.lower().endswith(IMAGES + VIDEOS))
        else:
            medias.append(m)
    if not medias:
        sys.exit("Aucune image ni vidéo.")
    textes = a.textes.split("|") if a.textes else []
    beats, tempo = temps_musique(a.musique) if a.musique else (np.array([]), 0.0)
    fin = 2.5 if a.fin else 0.0
    durees = decoupe(len(medias), a.duree + a.fondu * len(medias), beats, fin)
    t = tempfile.mkdtemp(prefix="oia_bande_")
    plans = []
    for i, (m, d) in enumerate(zip(medias, durees)):
        txt = None
        if i < len(textes) and textes[i].strip():
            txt = os.path.join(t, f"t{i}.png"); texte_png(textes[i].strip(), txt)
        s = os.path.join(t, f"p{i}.mp4")
        if m.lower().endswith(IMAGES):
            plan_image(m, d, s, t, i, txt)
        else:
            plan_video(m, d, s, t, i, txt)
        plans.append((s, d))
    if a.fin:
        src = a.image_fin
        if not src:                                             # dernière capture, sans son texte
            if medias[-1].lower().endswith(IMAGES):
                src = medias[-1]
            else:
                src = os.path.join(t, "der.png"); ff("-sseof", "-0.2", "-i", medias[-1], "-frames:v", "1", src)
        fondp = os.path.join(t, "fin_fond.png")
        im = Image.open(src).convert("RGB").resize((W, H)).filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.45))
        im.save(fondp)
        txt = os.path.join(t, "tfin.png"); texte_png(a.fin, txt, taille=150, y_rel=0.40, titre=True, sous=a.sous_titre)
        s = os.path.join(t, "pfin.mp4")
        plan_image(fondp, fin + a.fondu, s, t, 1, txt)
        plans.append((s, fin + a.fondu))
    # assemblage avec fondus
    video = os.path.join(t, "video.mp4")
    if len(plans) == 1 or a.fondu <= 0:
        liste = os.path.join(t, "liste.txt")
        open(liste, "w").write("".join(f"file '{s}'\n" for s, _ in plans))
        ff("-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", video)
    else:
        entrees, filtre, cum, prec = [], "", 0.0, "[0:v]"
        for s, _ in plans:
            entrees += ["-i", s]
        for k in range(1, len(plans)):
            cum += plans[k - 1][1] - a.fondu
            sortie_k = f"[x{k}]"
            filtre += f"{prec}[{k}:v]xfade=transition=fade:duration={a.fondu}:offset={cum:.3f}{sortie_k};"
            prec = sortie_k
        ff(*entrees, "-filter_complex", filtre.rstrip(";"), "-map", prec, "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "18", "-pix_fmt", "yuv420p", "-r", IPS, video)
    total = duree_media(video)
    # son
    if a.musique or a.voix:
        entrees, filtre = ["-i", video], ""
        if a.musique:
            entrees += ["-i", a.musique]
            filtre += f"[1:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.3,afade=t=out:st={max(0,total-1.5):.3f}:d=1.5[m];"
        if a.voix:
            k = 2 if a.musique else 1
            entrees += ["-i", a.voix]
            filtre += f"[{k}:a]adelay=400|400,apad,atrim=0:{total:.3f}[vx];"
            if a.musique:
                filtre += "[vx]asplit[vx1][vx2];[m][vx1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[mb];[mb][vx2]amix=inputs=2:duration=first:normalize=0[mx];"
            else:
                filtre += "[vx]anull[mx];"
        else:
            filtre += "[m]anull[mx];"
        filtre += "[mx]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
        ff(*entrees, "-filter_complex", filtre, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", a.sortie)
    else:
        shutil.copy(video, a.sortie)
    shutil.rmtree(t, ignore_errors=True)
    print(f"{a.sortie} : {duree_media(a.sortie):.1f} s, {W}x{H}, {len(medias)} plans" +
          (f", coupes sur le tempo ({tempo:.0f} temps/min)" if len(beats) else "") + (", écran de fin" if a.fin else ""))
    print("Vérifier : oia regarder " + a.sortie)


if __name__ == "__main__":
    main()
