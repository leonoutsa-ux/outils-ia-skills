#!/usr/bin/env python3
"""Le jury de l'oreille : plusieurs juges indépendants qui votent, au lieu d'un seul modèle.

  - quatre juges « son <-> texte » entraînés séparément : deux CLAP de LAION (général, musique et parole),
    le CLAP d'origine de LAION (clap-htsat-unfused) — tous Apache 2.0 — et le CLAP 2023 de Microsoft
    (code MIT, poids MS-PL). Chacun dit à quel point le son ressemble à une description ; on met leurs avis
    à la même échelle et on fait la moyenne. Un juge seul se trompe ; quatre se trompent rarement ensemble.
  - un juge qui DÉCRIT le son avec ses propres mots (clapcap de Microsoft) ;
  - des questions de goût posées au jury par paires de phrases opposées (« mélodie agréable » contre
    « notes au hasard »), façon PAM (Microsoft, MIT) ;
  - une banque de vrais sons de référence : le son est comparé à de vrais enregistrements, pas seulement à du texte.

Utilisé par ecouter.py. Rien ici ne sort de la machine.
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np

OIA = os.environ.get("OIA", os.path.expanduser("~/oia"))
MODELES = os.environ.get("OIA_MODELES", OIA + "/modeles")
OREILLE = MODELES + "/oreille"
ICI = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

JUGES = ["general", "musique", "origine", "microsoft"]
DOSSIER = {"general": "clap-general", "musique": "clap-musique", "origine": "clap-unfused"}
_c = {}


def reech(m, sr, cible):
    import librosa
    return m if sr == cible else librosa.resample(m, orig_sr=sr, target_sr=cible)


def disponibles():
    """Les juges réellement installés (l'oreille marche avec ceux qui sont là)."""
    ok = [j for j in ("general", "musique", "origine") if os.path.exists(f"{OREILLE}/{DOSSIER[j]}/pytorch_model.bin")]
    if os.path.exists(OREILLE + "/msclap/CLAP_weights_2023.pth") and os.path.isdir(OIA + "/src/msclap_pkg/msclap"):
        ok.append("microsoft")
    return ok


def _laion(j):
    import torch
    from transformers import ClapModel, ClapProcessor
    if j not in _c:
        d = f"{OREILLE}/{DOSSIER[j]}"
        _c[j] = (ClapModel.from_pretrained(d).eval(), ClapProcessor.from_pretrained(d))
    return _c[j]


def _ms(version="2023"):
    cle = "ms" + version
    if cle not in _c:
        if OIA + "/src/msclap_pkg" not in sys.path:
            sys.path.insert(0, OIA + "/src/msclap_pkg")
        from msclap import CLAP
        fichier = "CLAP_weights_2023.pth" if version == "2023" else "clapcap_weights_2023.pth"
        _c[cle] = CLAP(model_fp=f"{OREILLE}/msclap/{fichier}", version=version, use_cuda=False)
    return _c[cle]


def _vec(sortie):
    return sortie if hasattr(sortie, "shape") else (sortie.pooler_output if getattr(sortie, "pooler_output", None) is not None else sortie[0])


def _bouts(x, L, maxi=6):
    """Découpe en morceaux de L échantillons ; un son plus court est répété jusqu'à remplir un morceau."""
    if len(x) < L:
        x = np.tile(x, int(np.ceil(L / max(len(x), 1))))[:L]
    return [x[i:i + L] for i in range(0, max(len(x) - L // 2, 1), L)][:maxi]


def son_vers_vecteur(m, sr, juge):
    """Le son vu par un juge : un vecteur de longueur 1."""
    import torch
    with torch.inference_mode():
        if juge == "microsoft":
            w = _ms()
            x = reech(m, sr, 44100).astype(np.float32)
            B = []
            for b in _bouts(x, 44100 * 7):
                if len(b) < 44100 * 7:
                    b = np.tile(b, int(np.ceil(44100 * 7 / len(b))))[:44100 * 7]
                B.append(torch.from_numpy(np.ascontiguousarray(b)))
            e = w.clap.audio_encoder(torch.stack(B))[0]
        else:
            mod, proc = _laion(juge)
            x = reech(m, sr, 48000).astype(np.float32)
            E = []
            for b in _bouts(x, 48000 * 10):
                try:
                    f = proc(audio=b, sampling_rate=48000, return_tensors="pt")
                except TypeError:
                    f = proc(audios=b, sampling_rate=48000, return_tensors="pt")
                E.append(_vec(mod.get_audio_features(**f))[0])
            e = torch.stack(E)
        e = torch.nn.functional.normalize(e, dim=-1).mean(0)
        return torch.nn.functional.normalize(e, dim=-1).numpy()


def textes_vers_vecteurs(textes, juge):
    """Des phrases vues par un juge : une ligne par phrase, de longueur 1 (gardées en mémoire)."""
    import torch
    textes = list(textes)
    cle = (juge, tuple(textes))
    if cle in _c:
        return _c[cle]
    with torch.inference_mode():
        if juge == "microsoft":
            w = _ms()  # (sans passer par encode_plus, absent des versions récentes de transformers)
            T = [t + " <|endoftext|>" if "gpt" in w.args.text_model else t for t in textes]
            tok = w.tokenizer(T, add_special_tokens=True, max_length=w.args.text_len, padding="max_length",
                              truncation=True, return_tensors="pt")
            with torch.no_grad():
                e = w.clap.caption_encoder({k: tok[k] for k in w.token_keys})
        else:
            mod, proc = _laion(juge)
            e = _vec(mod.get_text_features(**proc(text=list(textes), return_tensors="pt", padding=True)))
        _c[cle] = torch.nn.functional.normalize(e, dim=-1).numpy()
    return _c[cle]


def decrire(m, sr):
    """Le son raconté en une phrase d'anglais par le juge descripteur (clapcap, Microsoft)."""
    import torch
    if not os.path.exists(OREILLE + "/msclap/clapcap_weights_2023.pth"):
        return None
    w = _ms("clapcap")
    x = reech(m, sr, 44100).astype(np.float32)
    b = _bouts(x, 44100 * 7, 1)[0]
    with torch.inference_mode():
        prefixe = w.clapcap.clap(torch.from_numpy(np.ascontiguousarray(b))[None])[0]
        if w.args.normalize_prefix:
            prefixe = prefixe / prefixe.norm(2, -1).reshape(-1, 1)
        emb = w.clapcap.clap_project(prefixe).view(-1, w.args.prefix_length, w.clapcap.gpt.transformer.wte.weight.shape[1])
        return w._generate_beam(embed=emb[0].unsqueeze(0), beam_size=5, entry_length=40, temperature=1.0)[0].strip().capitalize()


# ------------------------------------------------------------------ le vote du jury sur une description
def phrases(textes, juge):
    """Chaque description est présentée au juge sous deux formes (« X » et « This is a sound of X ») et on garde
    la moyenne : sur 400 vrais bruits, c'est la présentation qui donne le plus de bonnes réponses."""
    a = textes_vers_vecteurs(tuple(textes), juge)
    b = textes_vers_vecteurs(tuple("This is a sound of " + t for t in textes), juge)
    e = a + b
    return e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9)


def vecteurs_du_son(m, sr, juges=None):
    """Le son vu par chaque juge installé (à calculer une fois, puis à passer à vote et à question)."""
    return {j: son_vers_vecteur(m, sr, j) for j in (juges or disponibles())}


def vote(m, sr, description, temoins, juges=None, vecteurs=None):
    """Chaque juge compare le son à la description et à toutes les descriptions témoins. Son avis est mis à
    l'échelle des témoins (0 = comme un témoin moyen, 3 = très au-dessus), puis on fait la moyenne des juges.
    Rend aussi le rang de la description parmi les témoins, pour le jury entier et pour chaque juge.
    Mesuré sur 400 vrais bruits de 50 sortes : le jury de 4 trouve la bonne sorte 95,5 fois sur 100
    (93 pour le meilleur juge seul) et la met dans ses 3 premiers choix 99,8 fois sur 100."""
    juges = juges or (list(vecteurs) if vecteurs else disponibles())
    Z, zd, r = [], [], {"juges": {}}
    for j in juges:
        a = vecteurs[j] if vecteurs else son_vers_vecteur(m, sr, j)
        T = phrases(temoins, j)
        st = T @ a
        mu, sd = st.mean(), st.std() + 1e-6
        Z.append((st - mu) / sd)
        if description:
            d = phrases([description], j)[0]
            s = float(d @ a)
            proches = (T @ d) > _seuil_proche(j)
            zj = float((s - mu) / sd)
            if proches.any():                 # un témoin qui dit la même chose compte comme la description
                zj = max(zj, float(Z[-1][proches].max()))
                s = max(s, float(st[proches].max()))
            # Demande en plusieurs morceaux (« pirate, orchestra, drums ») : un témoin qui redit un seul morceau
            # (« orchestral music ») n'est pas un rival, on le sort du classement ; il ne remonte pas la note.
            morceaux = [x.strip() for x in description.split(",") if len(x.strip()) > 2]
            if len(morceaux) > 1:
                proches = proches | ((T @ phrases(morceaux, j).T) > _seuil_proche(j)).any(axis=1)
            zd.append((zj, proches))
            r["juges"][j] = {"ressemblance": s, "z": zj,
                             "rang": 1 + int((st[~proches] > s).sum()), "sur": 1 + int((~proches).sum())}
    z = np.mean(Z, 0)
    ordre = np.argsort(-z)
    r["temoins"] = [(temoins[i], float(z[i])) for i in ordre[:5]]
    r["n"] = len(juges)
    if description:
        zz = float(np.mean([a for a, _ in zd]))
        proches = np.mean([p for _, p in zd], 0) >= 0.5          # témoins qui disent la même chose
        autres = np.where(proches, -9, z)
        r.update(z=zz, rang=1 + int((z[~proches] > zz).sum()), sur=1 + int((~proches).sum()),
                 meilleur_autre=(temoins[int(np.argmax(autres))], float(autres.max())),
                 accord=int(sum(1 for j in r["juges"].values() if j["rang"] <= 3)))
    return r


def _seuil_proche(j):
    return 0.8 if j == "microsoft" else 0.7


# ------------------------------------------------------------------ questions de goût posées au jury
QUESTIONS = {
    # nom : (phrases « c'est bien »), (phrases « c'est raté »)
    "musique_agreable": (["pleasant music with a beautiful melody", "a well composed, catchy tune", "professional music, well mixed and mastered"],
                         ["random notes played without any melody", "out of tune, dissonant, unpleasant music", "amateur noisy music, badly recorded"]),
    "son_propre": (["a clean, high quality sound effect", "a clear professional studio recording"],
                   ["a noisy, distorted, low quality recording", "a muffled sound with background hiss and artifacts"]),
    "voix_naturelle": (["a real person speaking naturally with a clear voice", "a professional narrator, warm and expressive"],
                       ["a robotic, monotone synthetic voice", "a glitchy, distorted computer voice"]),
}


def question(m, sr, nom, juges=None, vecteurs=None):
    """Réponse du jury à une question de goût : 0 = raté, 1 = bien (moyenne des juges)."""
    bien, rate = QUESTIONS[nom]
    P = []
    for j in (juges or disponibles()):
        a = vecteurs[j] if vecteurs else son_vers_vecteur(m, sr, j)
        T = textes_vers_vecteurs(bien + rate, j)
        s = T @ a
        ech = 100.0 if j != "microsoft" else 33.0                 # température apprise de chaque modèle
        d = ech * (s[:len(bien)].mean() - s[len(bien):].mean())
        P.append(1 / (1 + np.exp(-d)))
    return float(np.mean(P))


# ------------------------------------------------------------------ jugement musical (mesures sur le signal)
MAJEUR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINEUR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NOTES = ["do", "do♯", "ré", "mi♭", "mi", "fa", "fa♯", "sol", "la♭", "la", "si♭", "si"]


def musicalite(m, sr):
    """Ce qu'un musicien écouterait : justesse, tonalité, pulsation, mélodie, répétition des motifs.
    Chaque mesure est rendue brute ; les seuils sont posés dans ecouter.py d'après de vraies musiques."""
    import librosa
    x = reech(m, sr, 22050).astype(np.float32)
    x = x[: 22050 * 90]
    r = {}
    H, P = librosa.effects.hpss(x)
    eh, ep = float((H ** 2).sum()), float((P ** 2).sum())
    r["part_harmonique"] = eh / (eh + ep + 1e-12)
    # --- justesse : l'énergie tombe-t-elle sur les notes, ou entre les notes ?
    C = np.abs(librosa.cqt(H, sr=22050, hop_length=512, fmin=librosa.note_to_hz("C2"), n_bins=6 * 36, bins_per_octave=36)) ** 2
    prof = C.reshape(6, 12, 3, -1).sum((0, 1, 3)) if False else None
    tiers = np.array([C[k::3].sum() for k in range(3)])           # 3 cases par demi-ton
    r["justesse"] = float(tiers.max() / (tiers.sum() + 1e-12))    # 1/3 = au hasard, vers 0,7 et plus = juste
    # la même mesure, instant par instant : une musique fausse ou des accords qui se battent la font chuter
    loc = np.stack([C[k::3].sum(0) for k in range(3)])
    fort = loc.sum(0) > np.percentile(loc.sum(0), 40)
    r["justesse_stable"] = float((loc.argmax(0)[fort] == tiers.argmax()).mean()) if fort.any() else 0.0
    # --- tonalité : le morceau tient-il dans une gamme ?
    ch = librosa.feature.chroma_cqt(y=H, sr=22050, hop_length=512, tuning=None)
    cm = ch.mean(1)
    cors = [(np.corrcoef(np.roll(prof_, k), cm)[0, 1], k, nom) for prof_, nom in ((MAJEUR, "majeur"), (MINEUR, "mineur")) for k in range(12)]
    best = max(cors)
    r["tonalite"] = float(best[0]); r["gamme"] = f"{NOTES[best[1]]} {best[2]}"
    tri = np.sort(cm / (cm.sum() + 1e-12))[::-1]
    r["notes_dans_gamme"] = float(tri[:7].sum())                 # 7 notes d'une gamme : > 0,8 pour une musique tonale
    # --- pulsation : y a-t-il un battement net et régulier ?
    env = librosa.onset.onset_strength(y=x, sr=22050, hop_length=512)
    ac = librosa.autocorrelate(env - env.mean(), max_size=int(4 * 22050 / 512))
    ac = ac / (ac[0] + 1e-9)
    lo, hi = int(60 / 200 * 22050 / 512), int(60 / 50 * 22050 / 512)
    r["pulsation"] = float(ac[lo:hi].max()) if len(ac) > hi else 0.0
    tempo, beats = librosa.beat.beat_track(onset_envelope=env, sr=22050, hop_length=512)
    r["tempo"] = float(np.atleast_1d(tempo)[0])
    if len(beats) > 4:
        ibi = np.diff(beats)
        r["regularite"] = float(1 - min(np.std(ibi) / (np.mean(ibi) + 1e-9), 1))
    else:
        r["regularite"] = 0.0
    # --- mélodie : la ligne la plus saillante bouge-t-elle par petits pas (une mélodie) ou par sauts (du hasard) ?
    S = np.abs(librosa.cqt(H, sr=22050, hop_length=512, fmin=librosa.note_to_hz("C3"), n_bins=48, bins_per_octave=12))
    fortS = S.max(0) > np.percentile(S.max(0), 35)
    ligne = S.argmax(0)[fortS]
    if len(ligne) > 20:
        notes = ligne[np.r_[True, np.diff(ligne) != 0]]           # suite des notes distinctes
        duree_note = len(ligne) / max(len(notes), 1) * 512 / 22050
        pas = np.abs(np.diff(notes))
        r["petits_pas"] = float((pas <= 5).mean()) if len(pas) else 0.0
        r["duree_note"] = float(duree_note)
        r["saillance"] = float((S.max(0)[fortS] / (S.sum(0)[fortS] + 1e-9)).mean())
    else:
        r["petits_pas"], r["duree_note"], r["saillance"] = 0.0, 0.0, 0.0
    # --- motifs : ce qu'on entend revient-il plus tard (refrain, phrase reprise) ?
    if len(beats) > 16:
        cb = librosa.util.sync(ch, beats, aggregate=np.median)
        cb = cb / (np.linalg.norm(cb, axis=0, keepdims=True) + 1e-9)
        R = cb.T @ cb
        n = R.shape[0]
        diag = [np.mean(np.diag(R, k)) for k in range(4, min(n - 4, 64))]
        base = float(np.median(R[np.triu_indices(n, 1)]))
        r["motifs"] = float(max(diag) - base) if diag else 0.0
    else:
        r["motifs"] = 0.0
    # --- variété : un morceau qui ne change jamais lasse ; un morceau qui change tout le temps n'a pas de forme
    mf = librosa.feature.mfcc(y=x, sr=22050, n_mfcc=13, hop_length=2048)
    r["variete"] = float(np.mean(np.std(mf[1:], axis=1)))
    return r


# ------------------------------------------------------------------ jugement d'une voix
def prosodie(m, sr, mots=None, langue="fr", texte=None):
    """La « musique » de la voix : hauteur qui bouge ou voix plate, débit, pauses, accrocs.
    mots = [(mot, début, fin, sûreté)] venant de la retranscription."""
    import librosa
    x = reech(m, sr, 16000).astype(np.float32)
    x = x / (np.abs(x).max() + 1e-9)
    f0, voise, _ = librosa.pyin(x, fmin=60, fmax=420, sr=16000, frame_length=1024, hop_length=256)
    r = {}
    ok = voise & np.isfinite(f0)
    if ok.sum() < 20:
        return {"voisee": float(ok.mean())}
    st = 12 * np.log2(f0[ok] / np.median(f0[ok]))
    r["voisee"] = float(ok.mean())
    r["hauteur_hz"] = float(np.median(f0[ok]))
    r["variation_st"] = float(np.std(st))                         # voix plate < 1,5 demi-ton ; voix vivante 2 à 5
    r["etendue_st"] = float(np.percentile(st, 95) - np.percentile(st, 5))
    # accrocs : sauts de hauteur brutaux d'une image à la suivante à l'intérieur d'un même son voisé
    suite = ok[1:] & ok[:-1]
    d = np.abs(12 * np.log2(f0[1:][suite] / f0[:-1][suite]))
    r["accrocs_pct"] = 100 * float((d > 4).mean()) if len(d) else 0.0
    # mouvement : une vraie voix glisse sans arrêt ; une voix de machine tient des paliers
    r["glisse_st_s"] = float(np.median(d) * 16000 / 256) if len(d) else 0.0
    # --- débit et pauses, mesurés sur le signal lui-même (les horodatages mot à mot deviennent flous sur un son abîmé)
    t = 400                                                       # tranches de 25 ms
    env = np.array([np.sqrt((x[i:i + t] ** 2).mean()) for i in range(0, len(x) - t + 1, t)]) + 1e-9
    e = 20 * np.log10(env)
    seuil = max(np.percentile(e, 95) - 30, np.percentile(e, 10) + 6)
    actif = e > seuil
    idx = np.where(actif)[0]
    if len(idx) > 4:
        dedans = actif[idx[0]:idx[-1] + 1]
        trous, k = [], 0
        for v in list(dedans) + [True]:
            if not v: k += 1
            else:
                if k: trous.append(k * 0.025)
                k = 0
        pauses = [p for p in trous if p >= 0.25]
        total = len(dedans) * 0.025
        parle = max(total - sum(pauses), 0.2)
        syl = sum(syllabes(w, langue) for w in texte.split()) if texte else (sum(syllabes(w[0], langue) for w in mots) if mots else 0)
        if syl:
            r["debit_syl_s"] = float(syl / parle)
        r["pauses"] = len(pauses)
        r["pause_max_s"] = float(max(pauses)) if pauses else 0.0
        r["pause_part"] = float(sum(pauses) / max(total, 0.2))
    return r


def syllabes(mot, langue="fr"):
    import re
    w = re.sub(r"[^a-zàâäéèêëîïôöùûüÿçœæ]", "", mot.lower())
    if not w:
        return 1 if any(c.isdigit() for c in mot) else 0
    if langue == "fr":
        w2 = re.sub(r"(?<=[^aeiouyàâäéèêëîïôöùûüÿœæ])e(s|nt)?$", "", w) or w      # « e » muet final
        return max(len(re.findall(r"[aeiouyàâäéèêëîïôöùûüÿœæ]+", w2)), 1)
    w2 = re.sub(r"(?<=[^aeiouy])e$", "", w) or w
    return max(len(re.findall(r"[aeiouy]+", w2)), 1)


def prononciation(m, sr, texte):
    """Un second auditeur qui ne connaît QUE le français (wav2vec2 XLSR français, Apache 2.0).
    On lui donne le texte voulu ; il dit, son par son, à quel point ce qu'il entend est bien ce texte prononcé
    à la française. Une voix à l'accent étranger ou qui avale des syllabes fait chuter la note.
    Rend : sûreté moyenne par lettre (0 à 1), part des mots mal prononcés, et ce qu'il comprend seul."""
    import torch, re, torchaudio
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
    d = OREILLE + "/fr-phon"
    if not os.path.exists(d + "/pytorch_model.bin"):
        return None
    if "frphon" not in _c:
        _c["frphon"] = (Wav2Vec2Processor.from_pretrained(d), Wav2Vec2ForCTC.from_pretrained(d).eval())
    proc, mod = _c["frphon"]
    voc = proc.tokenizer.get_vocab()
    x = reech(m, sr, 16000).astype(np.float32)
    x = (x - x.mean()) / (x.std() + 1e-9)
    with torch.inference_mode():
        lp = torch.log_softmax(mod(torch.from_numpy(x)[None]).logits, -1)[0]
    blanc = proc.tokenizer.pad_token_id
    libre = proc.tokenizer.decode(lp.argmax(-1))
    maj = any(c.isupper() for c in voc if len(c) == 1)           # ce modèle écrit en majuscules
    t = texte.replace("’", "'").replace("-", " ")
    t = t.upper() if maj else t.lower()
    t = re.sub(r"\d+", " ", t)
    mots = [w.strip("'") for w in re.sub(r"\s+", " ", "".join(c if (c in voc or c == " ") else " " for c in t)).strip().split(" ")]
    mots = [w for w in mots if w]
    # ce qu'il comprend tout seul, comparé lettre à lettre au texte voulu (0 = tout pareil, 1 = rien à voir)
    import difflib
    net = lambda z: re.sub(r"[^a-zàâäéèêëîïôöùûüÿçœæ]+", " ", z.lower().replace("-", " ")).strip()
    a_, b_ = net(texte), net(libre)
    lettres_fausses = 1 - difflib.SequenceMatcher(None, a_, b_, autojunk=False).ratio() if a_ else 0.0
    if not mots:
        return {"libre": libre, "lettres_fausses": float(lettres_fausses)}
    cibles, bornes = [], []
    for w in mots:
        debut = len(cibles)
        cibles += [voc[c] for c in w]
        bornes.append((debut, len(cibles)))
        cibles.append(voc["|"])
    cibles = cibles[:-1]
    if len(cibles) >= lp.shape[0]:
        return {"libre": libre, "lettres_fausses": float(lettres_fausses)}
    al, sc = torchaudio.functional.forced_align(lp[None], torch.tensor([cibles]), blank=blanc)
    al, sc = al[0].numpy(), sc[0].exp().numpy()
    # sûreté de chaque lettre = meilleure image de cette lettre
    pos, k, par_lettre = -1, -1, []
    prec = blanc
    for a, s in zip(al, sc):
        if a != blanc and a != prec:
            par_lettre.append(s)
        elif a != blanc and a == prec and par_lettre:
            par_lettre[-1] = max(par_lettre[-1], s)
        prec = a
    par_lettre = np.array(par_lettre[:len(cibles)])
    if len(par_lettre) < len(cibles):
        par_lettre = np.r_[par_lettre, np.zeros(len(cibles) - len(par_lettre))]
    par_mot = [(w, float(par_lettre[a:b].mean())) for w, (a, b) in zip(mots, bornes)]
    return {"surete": float(np.mean([s for _, s in par_mot])), "mots_faibles": [w.lower() for w, s in par_mot if s < 0.45][:8],
            "part_faibles": float(np.mean([s < 0.45 for _, s in par_mot])), "libre": libre, "par_mot": par_mot,
            "lettres_fausses": float(lettres_fausses)}


# ------------------------------------------------------------------ bruitage prêt pour un jeu ?
def pret_pour_jeu(y, sr):
    """Ce qu'un monteur son vérifie avant de mettre un bruitage dans un jeu."""
    m = y.mean(1)
    n = len(m)
    t = max(sr // 200, 1)                                         # tranches de 5 ms
    env = np.array([np.abs(m[i:i + t]).max() for i in range(0, n - t + 1, t)]) + 1e-9
    e = 20 * np.log10(env / env.max())
    r = {}
    premier = int(np.argmax(e > -30))
    r["depart_ms"] = 1000 * premier * t / sr                      # délai avant que le son démarre vraiment
    pic = int(np.argmax(env))
    r["attaque_ms"] = 1000 * max(pic - premier, 0) * t / sr       # du départ au maximum
    r["fin_db"] = float(e[-max(len(e) // 100, 2):].max())         # niveau de la toute fin : > -30 dB = coupe nette, clic
    calme = np.percentile(e, 10)
    r["fond_db"] = float(calme)                                   # niveau des passages les plus calmes
    apres = e[pic:]
    sous = np.where(apres < -40)[0]
    r["queue_s"] = float((sous[0] if len(sous) else len(apres)) * t / sr)   # temps pour retomber de 40 dB
    r["debut_clic"] = float(abs(m[0])) > 0.05
    r["fin_clic"] = float(abs(m[-1])) > 0.05
    return r
