#!/usr/bin/env python3
"""Voix de PNJ : les répliques des personnages d'un jeu, chacun avec SA voix, toujours la même, dans chaque langue.

  voix_pnj.py repliques.txt                         # -> voix_pnj/<Personnage>/<langue>_<n>.ogg + registre_voix.json
  voix_pnj.py repliques.txt --langues fr,en,es,pt   # les traductions manquantes sont faites par « traducteur »
  voix_pnj.py --registre                            # montre qui a quelle voix
  voix_pnj.py --essai "Capitaine Rouille" boss       # une phrase d'essai pour entendre un personnage

Format de repliques.txt, une réplique par ligne :
  Bao (marchand, homme) : Bienvenue à bord, matelot ! Mes fruits sont les meilleurs des Mers en Ruine.
  Bao : Reviens quand tu auras des Berry.          <- le rôle est retenu après la première fois
  Capitaine Rouille (boss) : Tu n'aurais jamais dû poser le pied sur mon navire.
  Capitaine Rouille [en] : You should never have set foot on my ship.   <- version anglaise écrite à la main
Rôles : marchand, pirate, boss, capitaine, marin, vieux, mousse (jeune), garde, sirène, fantôme, narrateur, villageois.
Genre (facultatif) : homme ou femme.

La voix de chaque personnage (voix de base + débit + traitement du rôle) est tirée de son nom et rangée dans
registre_voix.json : elle ne change plus, même en ajoutant des personnages, et c'est la même voix dans toutes les
langues (Supertonic-3, OpenRAIL, usage commercial permis ; 31 langues). Deux personnages ne reçoivent jamais le même
réglage. L'oreille « ecouter » note chaque réplique (voix naturelle, mots bien dits) ; une réplique ratée est refaite.
"""
import argparse, csv, hashlib, json, os, re, subprocess, sys, tempfile, warnings
warnings.filterwarnings("ignore")
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
MODELES = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles")
SR = 44100
HOMMES, FEMMES = ["M1", "M2", "M3", "M4", "M5"], ["F1", "F2", "F3", "F4", "F5"]
# rôle : (genre par défaut, plage de hauteur en demi-tons, vitesse, effet)
ROLES = {
    "marchand":   ("homme", (-1.0, 1.5), 1.05, "chaleureux"),
    "pirate":     ("homme", (-3.0, -1.0), 1.0, "rauque"),
    "boss":       ("homme", (-5.5, -3.5), 0.88, "boss"),
    "capitaine":  ("homme", (-2.5, -0.5), 0.95, "autorite"),
    "marin":      ("homme", (-1.5, 1.0), 1.05, "net"),
    "vieux":      ("homme", (-2.0, 0.0), 0.86, "vieux"),
    "mousse":     ("homme", (2.0, 3.5), 1.1, "net"),
    "garde":      ("homme", (-2.0, 0.0), 1.0, "autorite"),
    "sirene":     ("femme", (0.5, 2.0), 0.95, "sirene"),
    "fantome":    ("homme", (-3.0, -1.0), 0.85, "fantome"),
    "narrateur":  ("homme", (-1.0, 0.5), 0.95, "chaleureux"),
    "villageois": ("homme", (-1.0, 1.5), 1.0, "net"),
}
EFFETS = {   # filtres ffmpeg appliqués après la voix
    "net":        "highpass=f=70,acompressor=threshold=-18dB:ratio=2.5:attack=8:release=120",
    "chaleureux": "highpass=f=60,equalizer=f=220:t=q:w=1:g=2,acompressor=threshold=-18dB:ratio=2.5",
    "rauque":     "highpass=f=70,equalizer=f=180:t=q:w=1:g=3,equalizer=f=3000:t=q:w=1.5:g=2,acompressor=threshold=-16dB:ratio=3,asoftclip=type=atan:param=1.4",
    "autorite":   "highpass=f=60,equalizer=f=150:t=q:w=1:g=3,acompressor=threshold=-20dB:ratio=3.5,aecho=0.8:0.6:40:0.12",
    "boss":       "highpass=f=45,equalizer=f=110:t=q:w=1:g=5,equalizer=f=2500:t=q:w=1:g=-1.5,acompressor=threshold=-20dB:ratio=3.5,aecho=0.8:0.5:45:0.1",
    "vieux":      "highpass=f=90,lowpass=f=7000,vibrato=f=5.5:d=0.08,acompressor=threshold=-18dB:ratio=2",
    "sirene":     "highpass=f=120,chorus=0.6:0.8:40:0.25:0.3:2,aecho=0.8:0.6:180:0.25",
    "fantome":    "highpass=f=100,lowpass=f=5000,chorus=0.5:0.8:55:0.4:0.25:1.5,aecho=0.8:0.8:250|500:0.35|0.2",
}
ALIAS = {"sirène": "sirene", "fantôme": "fantome", "méchant": "boss", "chef": "capitaine", "jeune": "mousse",
         "enfant": "mousse", "vendeur": "marchand", "marchande": "marchand", "vieille": "vieux", "vieil": "vieux"}


def sans_accent_role(r):
    r = (r or "").strip().lower()
    return ALIAS.get(r, r)


def graine(nom):
    return int(hashlib.sha1(nom.strip().lower().encode()).hexdigest(), 16)


def attribuer(registre, nom, role, genre):
    """Réglage fixe pour un personnage : tiré de son nom, jamais le même qu'un autre personnage."""
    if nom in registre:
        r = registre[nom]
        if role and r.get("role") != role:            # un rôle donné plus tard ne change pas la voix déjà choisie
            pass
        return r
    role = role if role in ROLES else "villageois"
    g0, (h0, h1), vit, effet = ROLES[role]
    genre = genre or g0
    banque = FEMMES if genre == "femme" else HOMMES
    s = graine(nom)
    # La hauteur n'est plus déplacée : l'oreille a montré que même 1 demi-ton abîme le naturel de la voix.
    # Chaque personnage se distingue par sa voix de base, son débit et le traitement de son rôle.
    pris = {(v["voix"], round(v["vitesse"], 2), v["effet"]) for v in registre.values()}
    usage = {v: sum(1 for r in registre.values() if r["voix"] == v) for v in banque}
    ordre = sorted(banque, key=lambda v: (usage[v], (s >> (banque.index(v) * 4)) % 16))   # la voix la moins prise d'abord
    pas = [0, 3, -3, 6, -6, 9, -9, 12, -12]
    for essai in range(len(ordre) * len(pas)):
        voix = ordre[essai % len(ordre)]
        d = pas[(essai // len(ordre) + (s >> 40) % 3) % len(pas)]
        vitesse = round(vit * (1 + d / 100), 2)
        if (voix, vitesse, effet) not in pris:
            break
    hauteur = 0.0
    r = {"role": role, "genre": genre, "voix": voix, "hauteur": hauteur, "vitesse": vitesse, "effet": effet}
    registre[nom] = r
    return r


def lire_repliques(chemin):
    lignes, roles = [], {}
    for n, l in enumerate(open(chemin, encoding="utf-8").read().splitlines(), 1):
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        m = re.match(r"^(.+?)\s*(?:\(([^)]*)\))?\s*(?:\[(\w{2})\])?\s*:\s*(.+)$", l)
        if not m:
            continue
        nom, info, langue, texte = m.group(1).strip(), m.group(2), (m.group(3) or "fr").lower(), m.group(4).strip()
        role = genre = None
        if info:
            for mot in [x.strip().lower() for x in info.split(",")]:
                if mot in ("homme", "femme"):
                    genre = mot
                elif mot:
                    role = sans_accent_role(mot)
            roles[nom] = (role or roles.get(nom, (None, None))[0], genre or roles.get(nom, (None, None))[1])
        lignes.append({"nom": nom, "langue": langue, "texte": texte, "ligne": n})
    return lignes, roles


def traduire(textes_fr, langues):
    """Utilise « traducteur » pour les langues manquantes. Rend {texte_fr: {langue: texte}}."""
    if not textes_fr or not langues:
        return {}
    t = tempfile.mkdtemp(prefix="oia_pnj_")
    src = os.path.join(t, "repliques.txt")
    open(src, "w", encoding="utf-8").write("\n".join(textes_fr) + "\n")
    subprocess.run([sys.executable, os.path.join(ICI, "traducteur.py"), src, "--langues", ",".join(langues),
                    "--dossier", t, "--ton", "réplique parlée d'un personnage de jeu de pirates, naturelle à dire à voix haute"],
                   check=True, stdout=subprocess.DEVNULL)
    sortie = {}
    for r in csv.DictReader(open(os.path.join(t, "LocalizationTable.csv"), encoding="utf-8")):
        sortie[r["Source"]] = {l: r.get(l, "") for l in langues}
    return sortie


def dire(tts, cache_styles, reglage, texte, langue):
    if reglage["voix"] not in cache_styles:
        cache_styles[reglage["voix"]] = tts.get_voice_style(voice_name=reglage["voix"])
    propre = (texte.replace("…", ", ").replace("...", ", ").replace("«", "").replace("»", "").replace("“", "").replace("”", "")
              .replace("—", ", ").replace("–", ", "))
    propre = re.sub(r"\s*,\s*([,.!?])", r"\1", re.sub(r"\s+", " ", propre)).strip(" ,")
    for essai in (propre, re.sub(r"[^\w\s'.,!?-]", " ", propre)):
        wav, _ = tts.synthesize(essai, voice_style=cache_styles[reglage["voix"]], lang=langue, speed=float(reglage["vitesse"]) * 1.05)
        x = np.nan_to_num(np.asarray(wav, dtype=np.float32).reshape(-1))
        if len(x) and np.abs(x).max() > 1e-3:
            break
    return x, tts.sample_rate


def transformer(x, sr, reglage, sortie):
    import soundfile as sf
    t = sortie + ".brut.wav"
    sf.write(t, x / (np.abs(x).max() + 1e-9) * 0.9, sr)
    h = reglage["hauteur"]
    filtres = []
    if abs(h) > 0.01:
        filtres.append(f"rubberband=pitch={2 ** (h / 12):.5f}:formant=shifted:pitchq=quality")
    filtres.append(EFFETS[reglage["effet"]])
    filtres.append("loudnorm=I=-16:TP=-1.5:LRA=7")
    filtres.append(f"aresample={SR}")
    ext = os.path.splitext(sortie)[1].lower()
    codec = ["-c:a", "libvorbis", "-q:a", "6"] if ext == ".ogg" else (["-c:a", "libmp3lame", "-b:a", "192k"] if ext == ".mp3" else [])
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", t, "-af", ",".join(filtres), "-ac", "1"] + codec + [sortie], check=True)
    os.remove(t)


def empreinte_voix(chemin):
    """Résumé du timbre (MFCC moyens + hauteur) pour vérifier que deux personnages ne se ressemblent pas trop."""
    import librosa
    y, sr = librosa.load(chemin, sr=16000)
    m = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
    f0 = librosa.yin(y, fmin=60, fmax=500, sr=sr)
    f0 = f0[(f0 > 60) & (f0 < 500)]
    return np.concatenate([m.mean(1)[1:], m.std(1)[1:] * 0.5, [12 * np.log2(np.median(f0) / 100) if len(f0) else 0]])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repliques", nargs="?")
    p.add_argument("--langues", default="fr,en")
    p.add_argument("--dossier", default="voix_pnj")
    p.add_argument("--registre-fichier", help="registre des voix (par défaut : <dossier>/registre_voix.json)")
    p.add_argument("--format", default="ogg", choices=["ogg", "mp3", "wav"])
    p.add_argument("--registre", action="store_true", help="montre le registre et s'arrête")
    p.add_argument("--essai", nargs=2, metavar=("NOM", "ROLE"), help="une phrase d'essai pour un personnage")
    p.add_argument("--sans-ecoute", action="store_true")
    a = p.parse_args()
    os.makedirs(a.dossier, exist_ok=True)
    reg_f = a.registre_fichier or os.path.join(a.dossier, "registre_voix.json")
    registre = json.load(open(reg_f, encoding="utf-8")) if os.path.exists(reg_f) else {}
    if a.registre:
        for n, r in registre.items():
            print(f"{n:<24} {r['role']:<11} voix {r['voix']}  hauteur {r['hauteur']:+.1f}  vitesse {r['vitesse']:.2f}  effet {r['effet']}")
        return
    langues = [l.strip() for l in a.langues.split(",") if l.strip()]
    if a.essai:
        lignes = [{"nom": a.essai[0], "langue": "fr", "texte": "Ohé, matelot ! Approche, j'ai quelque chose à te dire.", "ligne": 0}]
        roles = {a.essai[0]: (sans_accent_role(a.essai[1]), None)}
    else:
        if not a.repliques:
            sys.exit("Donne un fichier de répliques.")
        lignes, roles = lire_repliques(a.repliques)
    for nom in dict.fromkeys(l["nom"] for l in lignes):
        role, genre = roles.get(nom, (None, None))
        attribuer(registre, nom, role, genre)
    json.dump(registre, open(reg_f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # répliques par personnage et par langue ; traductions manquantes
    fr = [l for l in lignes if l["langue"] == "fr"]
    ecrites = {(l["nom"], l["langue"], i) for i, l in enumerate(lignes)}
    a_dire = []
    compte = {}
    for l in lignes:
        k = (l["nom"], l["langue"])
        compte[k] = compte.get(k, 0) + 1
        a_dire.append(dict(l, n=compte[k]))
    manquent = [x for x in langues if x != "fr"]
    if fr and manquent:
        deja = {(l["nom"], l["langue"]) for l in lignes if l["langue"] != "fr"}
        a_traduire = [l["texte"] for l in fr if any((l["nom"], x) not in deja for x in manquent)]
        if a_traduire:
            print(f"Traduction de {len(a_traduire)} réplique(s) vers {', '.join(manquent)}…", flush=True)
            tr = traduire(a_traduire, manquent)
            num = {}
            for l in fr:
                for x in manquent:
                    if (l["nom"], x) in deja or not tr.get(l["texte"], {}).get(x):
                        continue
                    num[(l["nom"], x)] = num.get((l["nom"], x), 0) + 1
                    a_dire.append({"nom": l["nom"], "langue": x, "texte": tr[l["texte"]][x], "n": num[(l["nom"], x)], "ligne": l["ligne"]})
    a_dire = [d for d in a_dire if d["langue"] in langues]

    from supertonic import TTS
    local = MODELES + "/supertonic3"
    tts = TTS(model_dir=local, auto_download=False, intra_op_num_threads=os.cpu_count()) if os.path.isdir(local + "/onnx") \
        else TTS(auto_download=True, intra_op_num_threads=os.cpu_count())
    styles = {}
    faits = []
    for d in a_dire:
        reg = registre[d["nom"]]
        dossier = os.path.join(a.dossier, re.sub(r"[^\w-]+", "_", d["nom"]).strip("_"))
        os.makedirs(dossier, exist_ok=True)
        f = os.path.join(dossier, f"{d['langue']}_{d['n']:02d}.{a.format}")
        x, sr = dire(tts, styles, reg, d["texte"], d["langue"])
        transformer(x, sr, reg, f)
        faits.append(dict(d, fichier=f))
        print(f"  {d['nom']} [{d['langue']}] {f}", flush=True)
    del tts

    # l'oreille : voix naturelle et mots bien dits ; une réplique ratée est refaite une fois, un peu plus lentement
    rapport = []
    if not a.sans_ecoute:
        sys.path.insert(0, ICI)
        import ecouter
        print("L'oreille écoute chaque réplique…", flush=True)
        tts = None
        for d in faits:
            R = ecouter.analyser(d["fichier"], texte=d["texte"], langue=d["langue"], type_="voix")
            note, verdict = R["avis"]["note"], R["avis"]["verdict"]
            if note < 80:
                if tts is None:
                    tts = TTS(model_dir=local, auto_download=False, intra_op_num_threads=os.cpu_count()) if os.path.isdir(local + "/onnx") \
                        else TTS(auto_download=True, intra_op_num_threads=os.cpu_count())
                reg = dict(registre[d["nom"]]); reg["vitesse"] = reg["vitesse"] * 0.92
                x, sr = dire(tts, styles, reg, d["texte"], d["langue"])
                racine, ext = os.path.splitext(d["fichier"])
                essai = racine + ".essai" + ext
                transformer(x, sr, reg, essai)
                R2 = ecouter.analyser(essai, texte=d["texte"], langue=d["langue"], type_="voix")
                if R2["avis"]["note"] > note:
                    os.replace(essai, d["fichier"])
                    note, verdict = R2["avis"]["note"], R2["avis"]["verdict"] + " (refaite)"
                else:
                    os.remove(essai)
            rapport.append({"personnage": d["nom"], "langue": d["langue"], "fichier": d["fichier"], "texte": d["texte"],
                            "note": round(note), "verdict": verdict})
            print(f"  {d['nom']} [{d['langue']}] {note:.0f}/100 {verdict}", flush=True)
    # les personnages se distinguent-ils ?
    noms = list(dict.fromkeys(d["nom"] for d in faits))
    if len(noms) > 1:
        emp = {}
        for n in noms:
            fs = [d["fichier"] for d in faits if d["nom"] == n]
            emp[n] = np.mean([empreinte_voix(f) for f in fs], 0)
        M = np.stack([emp[n] for n in noms]); M = (M - M.mean(0)) / (M.std(0) + 1e-6)
        dist = [(float(np.linalg.norm(M[i] - M[j])), noms[i], noms[j]) for i in range(len(noms)) for j in range(i + 1, len(noms))]
        dist.sort()
        print(f"Personnages les plus proches à l'oreille : {dist[0][1]} et {dist[0][2]} (écart {dist[0][0]:.1f} ; "
              f"moyenne {np.mean([d[0] for d in dist]):.1f})")
    json.dump(rapport, open(os.path.join(a.dossier, "rapport.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if rapport:
        print(f"Note moyenne de l'oreille : {np.mean([r['note'] for r in rapport]):.0f}/100 sur {len(rapport)} répliques.")
    print(f"Registre des voix : {reg_f}")


if __name__ == "__main__":
    main()
