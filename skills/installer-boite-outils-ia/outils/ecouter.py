#!/usr/bin/env python3
"""Écouter : l'« oreille » de la boîte à outils. Un fichier son (ou vidéo) -> un avis lisible.

  ecouter.py bruitage.mp3 --description "sharp metallic sword clash"
  ecouter.py voix.mp3 --texte "Bienvenue sur Ruin Seas" --langue fr
  ecouter.py musique.ogg --description "calm island village, marimba" --bpm 100 --boucle
  ecouter.py a.mp3 b.mp3 c.mp3 --description "ocean waves"        (compare plusieurs essais)

Ce qu'elle fait, dans l'ordre :
  1. mesures du signal : niveau, saturation, silences, graves/aigus, stéréo, raccord de boucle, tempo ;
  2. une image du son (forme d'onde + spectrogramme) à regarder ;
  3. « ce que j'entends » : étiquettes AudioSet (AST, BSD-3) et une phrase écrite par le juge descripteur
     (clapcap, Microsoft) ;
  4. « est-ce bien ce qui était demandé » : un JURY de quatre juges son <-> texte entraînés séparément
     (trois CLAP de LAION, Apache 2.0, et le CLAP 2023 de Microsoft) vote ; sur 400 vrais bruits de 50 sortes
     le jury trouve la bonne sorte 95,5 fois sur 100 (voir jury.py) ;
  5. qualité : Audiobox Aesthetics (Meta, CC-BY 4.0), notes sur 10 ;
  6. selon ce que c'est :
     - une MUSIQUE : joue-t-elle juste, tient-elle dans une gamme, a-t-elle un battement, une mélodie qui
       chante, des phrases qui reviennent, est-elle agréable ? -> note de musique sur 10 ;
     - une VOIX : mots compris (Whisper), propreté (DNSMOS), naturel (UTMOS + jury), prononciation française
       son par son (un second auditeur qui ne connaît que le français), débit, pauses, voix plate ou vivante ;
     - un BRUITAGE : est-il prêt pour un jeu (part tout de suite, finit proprement, pas de clic, pas de
       souffle) et à quel vrai son professionnel ressemble-t-il ? -> note de bruitage sur 10.

Tous les seuils ont été réglés sur de vrais enregistrements et sur des copies abîmées exprès (LISEZMOI.md).
Décrire en anglais (--description) : les juges ont appris sur des légendes en anglais.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time, warnings
warnings.filterwarnings("ignore")
import numpy as np

OIA = os.environ.get("OIA", os.path.expanduser("~/oia"))
MODELES = os.environ.get("OIA_MODELES", OIA + "/modeles")
OREILLE = MODELES + "/oreille"
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

# Descriptions « témoins » : la description demandée doit ressembler au son plus que celles-ci.
TEMOINS = [
    "a man speaking", "a woman speaking", "a child talking", "people talking in a crowd", "people cheering and clapping",
    "a person singing", "a choir singing", "orchestral music", "epic cinematic music with drums", "electronic dance music",
    "rock music with electric guitar", "calm piano music", "acoustic guitar melody", "accordion and violin folk music",
    "marimba and flute music", "drums and percussion", "8-bit video game music", "rain falling", "wind blowing",
    "thunder", "ocean waves crashing on the shore", "water flowing in a river", "water splash", "fire crackling",
    "an explosion", "a gunshot", "a cannon firing", "footsteps on gravel", "footsteps on wood", "a door closing",
    "glass breaking", "wood breaking", "metal clanging", "sword fight, steel blades clashing", "a hammer hitting an anvil",
    "chains rattling", "birds singing", "seagulls calling", "a dog barking", "a monster growling", "a car engine",
    "a bell ringing", "a whoosh, something moving fast through the air", "a magic spell sound effect",
    "a coin pickup video game sound", "a button click", "static noise", "white noise hiss", "a low rumble",
    "a high pitched beep", "silence",
]

_cache = {}


# ------------------------------------------------------------------ lecture
def lire(chemin):
    """Décode n'importe quel fichier (mp3, ogg, wav, mp4...) -> (signal [n, canaux] float32, fréquence)."""
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                           "stream=sample_rate,channels", "-of", "json", chemin], capture_output=True, text=True)
    flux = json.loads(info.stdout or "{}").get("streams", [])
    if not flux:
        raise SystemExit(f"{chemin} : pas de piste son.")
    sr, ch = int(flux[0]["sample_rate"]), min(int(flux[0]["channels"]), 2)
    brut = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", chemin, "-vn", "-f", "f32le", "-ac", str(ch),
                           "-ar", str(sr), "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(brut, np.float32).reshape(-1, ch).copy()
    return y, sr


def reech(m, sr, cible):
    import librosa
    return m if sr == cible else librosa.resample(m, orig_sr=sr, target_sr=cible)


def db(v):
    return 20 * np.log10(max(float(v), 1e-9))


# ------------------------------------------------------------------ mesures du signal
def mesures(y, sr, boucle=False, bpm=None, ext=""):
    import librosa
    m = y.mean(1)
    n = len(m)
    r = {"duree": n / sr, "frequence": sr, "canaux": y.shape[1]}
    if n < sr // 250 or not np.isfinite(y).all() or np.abs(y).max() < 1e-5:      # moins de 4 ms : rien à juger
        r["vide"] = True
        return r
    r["crete_db"] = db(np.abs(y).max())
    r["rms_db"] = db(np.sqrt((m ** 2).mean()))
    try:
        import pyloudnorm
        r["lufs"] = float(pyloudnorm.Meter(sr).integrated_loudness(y)) if n > 0.45 * sr else None
        if r["lufs"] is not None and not np.isfinite(r["lufs"]):
            r["lufs"] = None
    except Exception:
        r["lufs"] = None
    # saturation : suites d'au moins 3 échantillons collés au maximum
    # saturation : part du son collée au plafond (un son sain y passe moins de 0,3 % du temps)
    a = np.abs(y).max(1)
    r["sature_pct"] = 100 * float((a > 0.95 * a.max()).mean())
    r["dc"] = float(abs(m.mean()))
    # enveloppe par tranches de 20 ms
    t = max(min(sr // 50, n // 8), 1)                    # un clic de 20 ms garde 8 tranches
    env = np.array([np.sqrt((m[i:i + t] ** 2).mean()) for i in range(0, n - t + 1, t)])
    envdb = 20 * np.log10(env + 1e-9)
    ref = np.percentile(envdb, 95)
    actif = envdb > max(ref - 45, -60)
    idx = np.where(actif)[0]
    r["silence_debut"] = float(idx[0] * t / sr) if len(idx) else r["duree"]
    r["silence_fin"] = float((len(env) - 1 - idx[-1]) * t / sr) if len(idx) else r["duree"]
    milieu = actif[idx[0]:idx[-1] + 1] if len(idx) else actif
    r["trous_pct"] = 100 * float(1 - milieu.mean()) if len(milieu) else 0.0
    r["dynamique_db"] = float(ref - np.percentile(envdb[idx[0]:idx[-1] + 1], 10)) if len(idx) else 0.0
    # temps de montée : du début utile au maximum de l'enveloppe
    r["pic_s"] = float(int(np.argmax(env)) * t / sr)
    r["pic_sur_mediane"] = float(env.max() / (np.median(env) + 1e-6))
    # spectre
    ms = m if n >= 2048 else np.pad(m, (0, 2048 - n))
    S = np.abs(librosa.stft(ms, n_fft=2048, hop_length=512)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    P = S.sum(1); tot = P.sum() + 1e-12
    part = lambda a, b: 100 * float(P[(f >= a) & (f < b)].sum() / tot)
    r["graves_pct"], r["bas_medium_pct"] = part(0, 150), part(150, 1000)
    r["medium_pct"], r["aigus_pct"], r["tres_aigus_pct"] = part(1000, 4000), part(4000, 10000), part(10000, 1e9)
    r["centre_hz"] = float((f * P).sum() / tot)
    r["haut_pct"] = part(4000, 1e9)
    lisse = np.convolve(10 * np.log10(P / P.max() + 1e-20), np.ones(9) / 9, mode="same")
    ok = np.where(lisse > -60)[0]
    r["bande_hz"] = float(f[ok[-1]]) if len(ok) else 0.0
    # bruit de fond (rapport entre passages forts et passages calmes) et platitude spectrale
    r["platitude"] = float(np.exp(np.log(P[1:] + 1e-12).mean()) / (P[1:].mean() + 1e-12))
    if y.shape[1] == 2:
        g, d = y[:, 0], y[:, 1]
        den = np.sqrt((g ** 2).sum() * (d ** 2).sum()) + 1e-12
        r["stereo_corr"] = float((g * d).sum() / den)
    # coups / attaques
    try:
        m22 = reech(m, sr, 22050)
        o = librosa.onset.onset_detect(y=m22, sr=22050, units="time")
        r["attaques"] = int(len(o))
        if r["duree"] >= 6:
            tempo, _ = librosa.beat.beat_track(y=m22, sr=22050)
            r["tempo"] = float(np.atleast_1d(tempo)[0])
    except Exception:
        pass
    if bpm and r.get("tempo"):
        cands = [r["tempo"] * k for k in (0.5, 1, 2, 2 / 3, 1.5)]
        r["tempo_ecart_pct"] = float(min(abs(c - bpm) / bpm * 100 for c in cands))
    if boucle:
        r["boucle"] = raccord(y, sr, ext)
    return r


def raccord(y, sr, ext=""):
    """Colle la fin au début et mesure ce qui s'entendrait à la reprise : clic, saut de niveau, saut de timbre."""
    import librosa
    m = y.mean(1)
    b = {}
    d = np.abs(np.diff(m))
    b["saut"] = float(abs(m[0] - m[-1]) / (np.percentile(d, 99.5) + 1e-9))        # > 1,5 : clic probable
    k = int(0.25 * sr)
    b["niveau_db"] = db(np.sqrt((m[:k] ** 2).mean())) - db(np.sqrt((m[-k:] ** 2).mean()))
    w = int(0.4 * sr)
    mel = lambda x: np.log1p(librosa.feature.melspectrogram(y=x, sr=sr, n_fft=2048, hop_length=1024, n_mels=48).mean(1))
    cos = lambda u, v: float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))
    b["timbre"] = cos(mel(m[-w:]), mel(m[:w]))
    # référence : ressemblance entre deux tranches voisines ailleurs dans le morceau
    pos = np.linspace(w, len(m) - 2 * w, 12).astype(int)
    b["timbre_ref"] = float(np.median([cos(mel(m[p - w:p]), mel(m[p:p + w])) for p in pos])) if len(m) > 4 * w else 1.0
    # un test plus direct : y a-t-il un pic d'« attaque » pile à la jonction, plus fort qu'ailleurs ?
    tour = np.concatenate([m[-2 * sr:], m[:2 * sr]]) if len(m) > 4 * sr else np.concatenate([m, m])
    env = librosa.onset.onset_strength(y=tour, sr=sr, hop_length=512)
    c = len(env) // 2
    b["attaque_jonction"] = float(env[c - 2:c + 3].max() / (np.percentile(env, 95) + 1e-9))
    b["mp3"] = ext.lower() == ".mp3"
    return b


# ------------------------------------------------------------------ image du son
def image(y, sr, chemin, titre="", r=None):
    import librosa, matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    m = y.mean(1)
    fig, ax = plt.subplots(2, 1, figsize=(11, 6.2), gridspec_kw={"height_ratios": [1, 2.3]}, constrained_layout=True)
    t = np.arange(len(m)) / sr
    pas = max(len(m) // 6000, 1)
    k = len(m) // pas
    haut, bas = m[:k * pas].reshape(k, pas).max(1), m[:k * pas].reshape(k, pas).min(1)
    ax[0].fill_between(t[:k * pas:pas], bas, haut, color="#2a6fb0", lw=0)
    ax[0].axhline(1, color="#c33", lw=.6, ls=":"); ax[0].axhline(-1, color="#c33", lw=.6, ls=":")
    ax[0].set_ylim(-1.05, 1.05); ax[0].set_xlim(0, len(m) / sr); ax[0].set_ylabel("forme d'onde")
    ax[0].set_title(titre, fontsize=10, loc="left")
    nfft = 2048
    S = librosa.feature.melspectrogram(y=m, sr=sr, n_fft=nfft, hop_length=max(len(m) // 1400, 64), n_mels=160, fmax=sr / 2)
    D = librosa.power_to_db(S, ref=np.max, top_db=80)
    fm = librosa.mel_frequencies(n_mels=160, fmax=sr / 2)
    ax[1].imshow(D, origin="lower", aspect="auto", cmap="magma", extent=[0, len(m) / sr, 0, 160], vmin=-80, vmax=0)
    rep = [100, 250, 500, 1000, 2000, 4000, 8000, 16000]
    rep = [h for h in rep if h < sr / 2]
    ax[1].set_yticks([int(np.argmin(np.abs(fm - h))) for h in rep]); ax[1].set_yticklabels([f"{h} Hz" for h in rep])
    ax[1].set_xlabel("secondes"); ax[1].set_ylabel("grave  →  aigu")
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    fig.savefig(chemin, dpi=100); plt.close(fig)


# ------------------------------------------------------------------ modèles
def etiquettes(m, sr, k=8):
    """AST (AudioSet, 527 étiquettes) : ce que le modèle reconnaît dans le son."""
    import torch
    from transformers import ASTFeatureExtractor, ASTForAudioClassification
    if "ast" not in _cache:
        d = OREILLE + "/ast"
        _cache["ast"] = (ASTFeatureExtractor.from_pretrained(d), ASTForAudioClassification.from_pretrained(d).eval())
    fe, mod = _cache["ast"]
    x = reech(m, sr, 16000)
    x = x / (np.abs(x).max() + 1e-9) * 0.5
    L = 16000 * 10
    bouts = [x[i:i + L] for i in range(0, max(len(x) - 8000, 1), L)][:6]
    with torch.inference_mode():
        P = torch.stack([torch.sigmoid(mod(**fe(b, sampling_rate=16000, return_tensors="pt")).logits[0]) for b in bouts])
    p = P.mean(0).numpy()
    noms = mod.config.id2label
    ordre = np.argsort(-p)[:k]
    tout = {noms[i]: float(p[i]) for i in range(len(p))}
    return [(noms[int(i)], float(p[i])) for i in ordre], tout


def clap(m, sr, description=None, modele="general"):
    """CLAP : ressemblance entre le son et des descriptions en texte (-1 à 1 ; au-dessus de ~0,3 ça colle)."""
    import torch
    from transformers import ClapModel, ClapProcessor
    cle = "clap-" + modele
    if cle not in _cache:
        d = OREILLE + ("/clap-musique" if modele == "musique" else "/clap-general")
        mod = ClapModel.from_pretrained(d).eval()
        proc = ClapProcessor.from_pretrained(d)
        with torch.inference_mode():
            tt = proc(text=TEMOINS, return_tensors="pt", padding=True)
            T = torch.nn.functional.normalize(_emb(mod.get_text_features(**tt)), dim=-1)
        _cache[cle] = (mod, proc, T)
    mod, proc, T = _cache[cle]
    x = reech(m, sr, 48000)
    L = 48000 * 10
    bouts = [x[i:i + L] for i in range(0, max(len(x) - 24000, 1), L)][:6]
    with torch.inference_mode():
        A = []
        for b in bouts:
            try:
                e = proc(audio=b, sampling_rate=48000, return_tensors="pt")
            except TypeError:
                e = proc(audios=b, sampling_rate=48000, return_tensors="pt")
            A.append(torch.nn.functional.normalize(_emb(mod.get_audio_features(**e)), dim=-1)[0])
        a = torch.nn.functional.normalize(torch.stack(A).mean(0), dim=-1)
        st = (T @ a).numpy()
        r = {"temoins": sorted(zip(TEMOINS, [float(v) for v in st]), key=lambda c: -c[1])[:5]}
        if description:
            td = proc(text=[description], return_tensors="pt", padding=True)
            d = torch.nn.functional.normalize(_emb(mod.get_text_features(**td)), dim=-1)[0]
            s = float(d @ a)
            r["ressemblance"] = s
            # les témoins qui disent la même chose que la description ne comptent pas contre elle
            proches = (T @ d).numpy() > 0.7
            r["rang"] = 1 + int((st[~proches] > s).sum())
            r["sur"] = 1 + int((~proches).sum())
            r["meilleur_autre"] = float(st[~proches].max()) if (~proches).any() else 0.0
    return r


def _emb(sortie):
    return sortie if hasattr(sortie, "shape") else (sortie.pooler_output if getattr(sortie, "pooler_output", None) is not None else sortie[0])


def qualite(m, sr):
    """Audiobox Aesthetics : 4 notes sur 10 (qualité de production, complexité, plaisir d'écoute, utilité)."""
    import torch, logging
    logging.disable(logging.INFO)
    from audiobox_aesthetics.infer import AesPredictor
    if "aes" not in _cache:
        _cache["aes"] = AesPredictor(checkpoint_pth=OREILLE + "/audiobox/checkpoint.pt", precision="bf16")
    w = torch.from_numpy(np.ascontiguousarray(m)).float()[None]
    out = _cache["aes"].forward([{"path": w, "sample_rate": sr}])[0]
    return {"production": out["PQ"], "complexite": out["PC"], "plaisir": out["CE"], "utilite": out["CU"]}


def notes_voix(m, sr):
    """DNSMOS (propreté : signal, bruit de fond, global) et UTMOS (naturel), sur 5."""
    import torch
    x = reech(m, sr, 16000).astype(np.float32)
    x = np.clip(x / (np.abs(x).max() + 1e-9) * 0.9, -1, 1)
    r = {}
    try:
        from speechmos import dnsmos
        d = dnsmos.run(x, 16000)
        r.update(dnsmos_global=float(d["ovrl_mos"]), dnsmos_signal=float(d["sig_mos"]), dnsmos_fond=float(d["bak_mos"]),
                 dnsmos_p808=float(d["p808_mos"]))
    except Exception as e:
        r["dnsmos_erreur"] = str(e)[:80]
    try:
        if "utmos" not in _cache:
            sys.path.insert(0, OIA + "/src/SpeechMOS/speechmos")
            from utmos22.strong.model import UTMOS22Strong
            mod = UTMOS22Strong()
            mod.load_state_dict(torch.load(OREILLE + "/utmos/utmos22_strong_step7459_v1.pt", map_location="cpu"))
            _cache["utmos"] = mod.eval()
        with torch.inference_mode():
            r["utmos"] = float(_cache["utmos"](torch.from_numpy(x)[None], 16000)[0])
    except Exception as e:
        r["utmos_erreur"] = str(e)[:80]
    return r


NOMBRES = set("""zéro un une deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize
vingt vingts trente quarante cinquante soixante cent cents mille et
zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen
eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand and""".split())


def mots(t):
    t = t.lower().replace("’", "'")
    t = re.sub(r"[^\w\s']", " ", t)
    w = [x for x in re.sub(r"\s+", " ", t).strip().split(" ") if x]
    # Whisper écrit « 25 » là où le texte dit « vingt-cinq » : un nombre, en chiffres ou en lettres, compte pareil.
    out, i = [], 0
    while i < len(w):
        if w[i].isdigit():
            out.append("#"); i += 1
        elif w[i] in NOMBRES and (w[i] not in ("et", "and", "un", "une", "one") or
                                  (w[i] == "one" and i + 1 < len(w) and w[i + 1] in ("hundred", "thousand"))):
            while i < len(w) and w[i] in NOMBRES:
                i += 1
            out.append("#")
        else:
            out.append(w[i]); i += 1
    return out


def ecart_mots(ref, hyp):
    """Part de mots à changer pour passer du texte voulu au texte entendu (0 = identique)."""
    a, b = mots(ref), mots(hyp)
    if not a:
        return 0.0, []
    D = np.zeros((len(a) + 1, len(b) + 1), int)
    D[:, 0] = np.arange(len(a) + 1); D[0, :] = np.arange(len(b) + 1)
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            D[i, j] = min(D[i - 1, j] + 1, D[i, j - 1] + 1, D[i - 1, j - 1] + (a[i - 1] != b[j - 1]))
    rates = [w for w in a if w not in b and w != "#"]
    return float(D[-1, -1] / len(a)), rates[:8]


def transcrire(chemin, langue=None):
    from faster_whisper import WhisperModel
    if "whisper" not in _cache:
        local = MODELES + "/whisper-turbo"
        _cache["whisper"] = WhisperModel(local if os.path.exists(local + "/model.bin") else "large-v3-turbo",
                                         device="cpu", compute_type="int8", cpu_threads=4)
    segs, info = _cache["whisper"].transcribe(chemin, language=langue, beam_size=5, word_timestamps=True)
    segs = list(segs)
    texte = " ".join(s.text.strip() for s in segs).strip()
    probs = [w.probability for s in segs for w in (s.words or [])]
    return {"texte": texte, "langue": info.language, "langue_proba": float(info.language_probability),
            "confiance": float(np.mean(probs)) if probs else 0.0,
            "mots_douteux": [w.word.strip() for s in segs for w in (s.words or []) if w.probability < 0.5][:8],
            "mots": [(w.word.strip(), float(w.start), float(w.end), float(w.probability))
                     for s in segs for w in (s.words or [])]}


# ------------------------------------------------------------------ analyse + avis
def c01(v, bas, haut):
    """Ramène v entre 0 (au niveau « bas » ou pire) et 1 (au niveau « haut » ou mieux)."""
    return float(np.clip((v - bas) / (haut - bas), 0, 1))


def analyser(chemin, description=None, texte=None, langue=None, type_="auto", boucle=False, bpm=None,
             img=None, rapide=False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import jury
    y, sr = lire(chemin)
    ext = os.path.splitext(chemin)[1]
    R = {"fichier": chemin, "mesures": mesures(y, sr, boucle, bpm, ext)}
    if R["mesures"].get("vide"):
        R["type"] = type_
        R["avis"] = avis(R, description, texte)
        return R
    m = y.mean(1).astype(np.float32)
    if img:
        image(y, sr, img, f"{os.path.basename(chemin)}  —  {len(m)/sr:.1f} s, {sr} Hz, {'stéréo' if y.shape[1] == 2 else 'mono'}")
        R["image"] = img
    R["etiquettes"], tout = etiquettes(m, sr)
    parole = max(tout.get("Speech", 0), tout.get("Narration, monologue", 0), tout.get("Conversation", 0))
    musique = max(tout.get("Music", 0), tout.get("Musical instrument", 0))
    R["parole"], R["musique"] = parole, musique
    if type_ == "auto":
        type_ = "voix" if (texte or (parole > 0.5 and parole > musique)) else ("musique" if musique > 0.35 else "son")
    R["type"] = type_
    V = jury.vecteurs_du_son(m, sr)                              # le son écouté une fois par chaque juge
    R["jury"] = jury.vote(m, sr, description, TEMOINS, vecteurs=V)
    if not rapide:
        R["qualite"] = qualite(m, sr)
        try:
            R["decrit"] = jury.decrire(m, sr) if type_ != "voix" else None      # pour une voix, la retranscription dit déjà tout
        except Exception as e:
            R["decrit"] = None
    if type_ == "musique":
        R["musicalite"] = jury.musicalite(m, sr)
        R["gout"] = jury.question(m, sr, "musique_agreable", vecteurs=V)
        R["note_musique"] = note_musique(R)
    elif type_ == "son":
        R["jeu"] = jury.pret_pour_jeu(y, sr)
        R["propre_brut"] = jury.question(m, sr, "son_propre", vecteurs=V)
        R["propre"] = propre_relatif(V, R["propre_brut"])
        R["proches"] = banque_proches(V)
        R["note_bruitage"] = _note_son(R, boucle)
    elif type_ == "voix":
        R["voix"] = notes_voix(m, sr)
        R["ecoute"] = transcrire(chemin, langue)
        lg = langue or R["ecoute"]["langue"]
        if texte:
            R["ecoute"]["ecart"], R["ecoute"]["mots_absents"] = ecart_mots(texte, R["ecoute"]["texte"])
        R["prosodie"] = jury.prosodie(m, sr, R["ecoute"].get("mots"), lg, texte=texte or R["ecoute"]["texte"])
        if lg == "fr":
            try:
                R["prononciation"] = jury.prononciation(m, sr, texte or R["ecoute"]["texte"])
            except Exception:
                R["prononciation"] = None
        R["note_voix"] = note_voix(R, lg, texte)
    R["avis"] = avis(R, description, texte)
    return R


# ------------------------------------------------------------------ notes sur 10 par sorte de son
def note_musique(R):
    """Note de musique sur 10. Réglée sur 18 vraies musiques et 69 copies abîmées exprès (fausses, mâchées,
    mélangées, ralenties n'importe comment, noyées de souffle) : elle met la vraie au-dessus de sa copie abîmée
    60 fois sur 60, et un vrai air au-dessus de notes tirées au hasard 36 fois sur 36.
    Vraies musiques : 8,3 à 9,4. Notes au hasard : 2,9 à 4,1. Bruit : moins de 1."""
    mu, q = R["musicalite"], R.get("qualite") or {}
    ce, pq = q.get("plaisir", 6.5), q.get("production", 7.0)
    if mu["part_harmonique"] < 0.2:                               # musique surtout de percussions : pas de justesse à juger
        return 10 * (0.35 * c01(mu["pulsation"], 0.1, 0.5) + 0.35 * c01(ce, 5.5, 7.8) + 0.30 * c01(pq, 6, 8))
    return 10 * (0.30 * c01(mu["justesse_stable"], .45, .9) + 0.15 * c01(mu["tonalite"], .45, .75)
                 + 0.25 * c01(ce, 5.5, 7.8) + 0.20 * c01(pq, 6, 8) + 0.10 * c01(mu["motifs"], 0, .3))


_banque = {}


def banque_proches(V, k=3):
    """Les vrais sons professionnels (banque libre de 320 sons) qui ressemblent le plus à celui-ci."""
    ici = os.path.dirname(os.path.abspath(__file__)) + "/banque"
    if not os.path.exists(ici + "/vecteurs.npz"):
        return None
    if not _banque:
        _banque["v"] = np.load(ici + "/vecteurs.npz")
        _banque["fiche"] = {f["id"]: f for f in json.load(open(ici + "/fiches.json"))}
    B = _banque["v"]
    sims = [B[j].astype(np.float32) @ V[j] for j in V if j in B.files]
    if not sims:
        return None
    Z = np.mean([(x - x.mean()) / (x.std() + 1e-6) for x in sims], 0)
    brut = np.mean(sims, 0)
    o = np.argsort(-Z)[:k]
    return [(_banque["fiche"][str(B["ids"][i])]["nom"], float(brut[i]), float(Z[i])) for i in o]


def propre_relatif(V, propre, sauf=None, k=5):
    """La question « son net ? » pénalise par nature les sons faits de bruit (explosion, applaudissements, tonnerre) :
    même les professionnels y tombent à 50 sur 100. On compare donc aux 5 sons professionnels les plus proches :
    1 = aussi net qu'eux."""
    if banque_proches(V, 1) is None:
        return propre
    B, F = _banque["v"], _banque["fiche"]
    sims = [B[j].astype(np.float32) @ V[j] for j in V if j in B.files]
    Z = np.mean([(x - x.mean()) / (x.std() + 1e-6) for x in sims], 0)
    ids = [str(i) for i in B["ids"]]
    o = [i for i in np.argsort(-Z) if ids[i] != sauf][:k]
    ref = float(np.median([F[ids[i]]["propre"] for i in o]))
    nat = nature_bruyante(V)
    if nat:
        ref = min(ref, nat[1])
    return float(min(1.0, propre / max(ref, 0.3)))


# Sons faits de bruit par nature. Valeur = réponse à « son net ? » pour de bons enregistrements réels de cette
# sorte (3e quartile de 8 enregistrements chacune ; explosion et canon : entre le tonnerre et le feu d'artifice).
NATURES = {"wind blowing": 0.33, "rain falling": 0.48, "fire crackling": 0.48, "thunder": 0.64,
           "an explosion": 0.72, "a cannon firing": 0.72}


def nature_bruyante(V, seuil=2.5):
    """Si le jury reconnaît nettement un son bruyant par nature, rend (sa description, la netteté normale pour lui)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import jury
    noms = [n for n in NATURES if n in TEMOINS]
    Z = []
    for j, a in V.items():
        st = jury.phrases(TEMOINS, j) @ a
        Z.append((st - st.mean()) / (st.std() + 1e-6))
    z = np.mean(Z, 0)
    i = max((TEMOINS.index(n) for n in noms), key=lambda k: z[k])
    return (TEMOINS[i], NATURES[TEMOINS[i]]) if z[i] >= seuil else None


# Seuils réglés sur de vrais sons (voir LISEZMOI, « Comment l'oreille a été réglée »).
SEUILS = {
    "jury_bon": 2.5, "jury_moyen": 1.8,          # écart du jury au-dessus des descriptions témoins
    "depart_ms": 30, "fin_db": -30,              # bruitage de jeu : délai avant le son, niveau de la toute fin
    "propre_bon": 0.6, "propre_mauvais": 0.35,   # question « son net ? » posée au jury
    # voix française, réglée sur 136 phrases (40 vraies personnes, 36 de synthèse, 60 abîmées exprès)
    "pron_bon": 0.80, "pron_mauvais": 0.66,      # sûreté moyenne par lettre : vraies voix 0,85 à 0,99 ; accent anglais 0,36 à 0,63
    "lettres_bon": 0.12, "lettres_mauvais": 0.20,  # part de lettres entendues autrement : bonnes voix sous 0,09 ; accent anglais 0,24 à 0,45
    "plat_st": 1.2, "etendue_st": 3.0,           # voix plate : la hauteur bouge de moins de 1,2 demi-ton ou tient dans 3 demi-tons
    "debit_max": 7.5, "debit_min": 4.2,          # syllabes par seconde : normal 4,7 à 6,9 ; accéléré 8,4 et plus ; ralenti 4,1 et moins
    "utmos_fr": (1.6, 3.2),                      # naturel en français : synthèses propres 3,2 à 4,0 ; vraies personnes au téléphone 2,0 à 2,9 ; robot 1,3
}


def _note_son(R, boucle=False):
    """Note de bruitage sur 10 : est-ce le bon son (jury), est-il net, bien produit, prêt à poser dans un jeu ?"""
    M, J, jeu, q = R["mesures"], R.get("jury", {}), R.get("jeu") or {}, R.get("qualite") or {}
    parts = []
    if "z" in J:
        contenu = c01(J["z"], 1.0, 3.5) * (1.0 if J["rang"] == 1 else 0.85 if J["rang"] <= 3 else 0.6)
        parts.append((4.0, contenu))
    parts.append((2.0, c01(R.get("propre", 0.5), SEUILS["propre_mauvais"] - 0.15, 0.98)))
    if "production" in q:
        parts.append((1.5, c01(q["production"], 4.5, 8.4)))
    pret = 1.0
    if M["sature_pct"] > 2: pret -= 0.5
    elif M["sature_pct"] > 0.3: pret -= 0.2
    if M["crete_db"] < -20: pret -= 0.15
    if not boucle and jeu:
        if jeu["depart_ms"] > SEUILS["depart_ms"]: pret -= min(0.4, jeu["depart_ms"] / 500)
        if jeu["fin_db"] > SEUILS["fin_db"]: pret -= 0.3
        if jeu["debut_clic"]: pret -= 0.1
    b = M.get("boucle")
    if boucle and b:
        if b["saut"] > 2.5: pret -= 0.3
        if abs(b["niveau_db"]) > 4: pret -= 0.2
        if b["timbre"] < b["timbre_ref"] - 0.08: pret -= 0.3
    parts.append((2.5, max(pret, 0.0)))
    return 10 * sum(p * v for p, v in parts) / sum(p for p, _ in parts)


def note_bruitage(y, sr, cible=None, boucle=False, complet=False):
    """Juge un bruitage qui n'est pas encore un fichier (tableau numpy). Sert à trier des variantes.
    Rend {"note": 0 à 10, "resume": phrase, ...}. complet=True ajoute la note de production (plus lent)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import jury
    y = np.asarray(y, np.float32)
    if y.ndim == 1:
        y = y[:, None]
    R = {"mesures": mesures(y, sr, boucle, None, ".wav"), "type": "son"}
    if R["mesures"].get("vide"):
        return {"note": 0.0, "resume": "vide"}
    m = y.mean(1).astype(np.float32)
    V = jury.vecteurs_du_son(m, sr)
    R["jury"] = jury.vote(m, sr, cible, TEMOINS, vecteurs=V)
    R["propre"] = propre_relatif(V, jury.question(m, sr, "son_propre", vecteurs=V))
    R["jeu"] = jury.pret_pour_jeu(y, sr)
    if complet:
        R["qualite"] = qualite(m, sr)
    n = _note_son(R, boucle)
    J = R["jury"]
    res = (f"jury {J['rang']}e/{J['sur']} (écart {J['z']:+.1f}, {J['accord']}/{J['n']} juges), " if "z" in J else "") + \
          f"net {R['propre']*100:.0f}/100, entend « {J['temoins'][0][0]} »"
    return {"note": float(n), "resume": res, "jury": J, "propre": R["propre"], "jeu": R["jeu"], "vecteurs": V}


def note_voix(R, langue="fr", texte=None):
    """Note de voix sur 10 : comprise, bien prononcée, propre, naturelle, vivante, débit normal.
    Réglée sur 136 phrases françaises : vraies personnes, 3 voix de synthèse, et les mêmes abîmées
    (accent anglais, voix de robot, téléphone, trop lente, trop rapide)."""
    v, e, pr, pn = R.get("voix") or {}, R.get("ecoute") or {}, R.get("prosodie") or {}, R.get("prononciation") or {}
    parts = []
    parts.append((2.5, 1 - min(e.get("ecart", 0.0) * 4, 1) if texte is not None else c01(e.get("confiance", 0.8), 0.6, 0.95)))
    if "surete" in pn:
        parts.append((2.5, c01(pn["surete"], SEUILS["pron_mauvais"] - 0.1, SEUILS["pron_bon"] + 0.1)
                      * (1 - c01(pn.get("lettres_fausses", 0.0), SEUILS["lettres_bon"], SEUILS["lettres_mauvais"]))))
    if "dnsmos_global" in v: parts.append((1.5, c01(v["dnsmos_global"], 2.5, 3.4)))
    if "utmos" in v: parts.append((1.5, c01(v["utmos"], *((2.5, 4.2) if langue == "en" else SEUILS["utmos_fr"]))))
    if "variation_st" in pr:
        parts.append((1.0, 0.0 if voix_plate(pr) else c01(pr["variation_st"], 1.0, 2.0)))
    if (R.get("mesures") or {}).get("bande_hz"):
        parts.append((1.0, c01(R["mesures"]["bande_hz"], 3500, 7000)))          # voix de téléphone : rien au-dessus de 4 kHz
    if pr.get("debit_syl_s"):
        d = pr["debit_syl_s"]
        parts.append((1.0, 1.0 if SEUILS["debit_min"] <= d <= SEUILS["debit_max"] else 0.4 if SEUILS["debit_min"] - 0.5 <= d <= SEUILS["debit_max"] + 0.8 else 0.0))
    return 10 * sum(p * x for p, x in parts) / sum(p for p, _ in parts)


def voix_plate(pr):
    """Voix de robot : la hauteur ne bouge presque pas (toutes les vraies voix et les bonnes synthèses bougent de plus de 4 demi-tons)."""
    return pr.get("etendue_st", 99) < SEUILS["etendue_st"] or pr.get("variation_st", 99) < SEUILS["plat_st"]


def avis(R, description=None, texte=None):
    """Transforme les chiffres en phrases. graves = à refaire ; reserves = à savoir ; bons = ce qui va.
    Les seuils viennent d'essais sur de vrais enregistrements et sur des copies abîmées exprès (voir LISEZMOI)."""
    M, graves, reserves, bons, infos = R["mesures"], [], [], [], []
    t = R.get("type", "son")
    if M.get("vide"):
        return {"verdict": "à refaire", "note": 0, "tri": -999.0, "graves": ["fichier vide ou silencieux"], "reserves": [], "bons": [], "infos": []}
    # --- signal
    if M["sature_pct"] > 2:
        graves.append(f"saturé : {M['sature_pct']:.0f} % du son est écrasé au plafond (grésillement)")
    elif M["sature_pct"] > 0.3:
        reserves.append(f"un peu de saturation ({M['sature_pct']:.1f} % du son au plafond)")
    if M["crete_db"] < (-20 if t == "son" else -12):
        reserves.append(f"niveau faible (crête à {M['crete_db']:.0f} dB) : à remonter")
    elif M["crete_db"] < -12:                                     # les bruitages professionnels gardent souvent cette marge
        infos.append(f"niveau prudent (crête à {M['crete_db']:.0f} dB, comme beaucoup de bruitages professionnels) : monter le volume dans le jeu si besoin")
    if M["silence_debut"] > (0.12 if t == "son" else 0.8):
        reserves.append(f"{M['silence_debut']:.2f} s de silence au début" + (" : le bruitage partira en retard dans le jeu" if t == "son" else ""))
    elif t == "son" and M["duree"] <= 6 and M["pic_s"] > 0.4 and M["pic_sur_mediane"] > 8:
        reserves.append(f"le coup principal n'arrive qu'à {M['pic_s']:.1f} s : à recouper pour qu'il parte tout de suite dans le jeu")
    if M["silence_fin"] > 1.5:
        reserves.append(f"{M['silence_fin']:.1f} s de silence à la fin")
    if t == "musique" and M["trous_pct"] > 12:
        reserves.append(f"des trous : {M['trous_pct']:.0f} % du morceau est presque silencieux")
    if M["dc"] > 0.02:
        reserves.append("décalage continu du signal (peut faire un « poc » au début et à la fin)")
    if M.get("stereo_corr", 1) < -0.2:
        reserves.append("les deux canaux s'annulent en mono (son creux sur téléphone)")
    if t in ("musique", "voix") and M["haut_pct"] < 0.03:
        reserves.append("son étouffé : rien au-dessus de 4 kHz (comme derrière une porte)")
    if "tempo_ecart_pct" in M:
        (bons if M["tempo_ecart_pct"] < 6 else reserves).append(
            f"tempo entendu ≈ {M['tempo']:.0f} bpm" + ("" if M["tempo_ecart_pct"] < 6 else f" (écart de {M['tempo_ecart_pct']:.0f} % avec la demande)"))
    b = M.get("boucle")
    if b:
        pb = []
        if b["saut"] > 2.5: pb.append("clic au raccord")
        if abs(b["niveau_db"]) > 4: pb.append(f"saut de volume de {abs(b['niveau_db']):.0f} dB")
        if b["timbre"] < b["timbre_ref"] - 0.08: pb.append("le son change d'un coup à la reprise")
        if M["silence_debut"] > 0.03 or M["silence_fin"] > 0.05: pb.append("blanc au raccord")
        if pb:
            reserves.append("boucle : " + ", ".join(pb))
        else:
            bons.append("boucle : raccord propre (pas de clic, pas de saut de volume ni de timbre)")
        if b["mp3"]:
            infos.append("boucle en MP3 : ce format peut ajouter un très court blanc au début ; en .ogg la boucle est exacte")
    # --- contenu : le jury reconnaît-il le son demandé ?
    J = R.get("jury", {})
    if description and "z" in J:
        z, rang, sur, acc, n = J["z"], J["rang"], J["sur"], J["accord"], J["n"]
        autre = J["meilleur_autre"][0]
        quoi = f"{acc} juge{'s' if acc > 1 else ''} sur {n} le classe{'nt' if acc > 1 else ''} dans les 3 premiers, {rang}{'er' if rang == 1 else 'e'} sur {sur} pour le jury"
        if (rang == 1 and z >= SEUILS["jury_bon"]) or (rang <= 3 and z >= SEUILS["jury_bon"] + 0.5):
            bons.append(f"c'est bien le son demandé ({quoi})")
        elif rang <= 5 and z >= SEUILS["jury_moyen"]:
            reserves.append(f"c'est à peu près le son demandé ({quoi}) ; il fait aussi penser à « {autre} »")
        else:
            graves.append(f"ce n'est pas le son demandé ({quoi}) ; le jury entend plutôt « {J['temoins'][0][0]} »")
    # --- qualité de production (vraie musique : 7,7 à 8,3 ; vrais bruits enregistrés : 4,3 à 7,9)
    q = R.get("qualite")
    if q:
        p = q["production"]
        if t == "son":
            if p >= 6: bons.append(f"qualité de production {p:.1f}/10")
            elif p >= 4.3: infos.append(f"qualité de production {p:.1f}/10, dans la moyenne des vrais bruits enregistrés (4,3 à 7,9)")
            else: reserves.append(f"qualité de production faible ({p:.1f}/10) : souffle ou son abîmé")
        else:
            if p >= 7: bons.append(f"qualité de production {p:.1f}/10" + (" (une vraie musique : 7,7 à 8,3)" if t == "musique" else ""))
            elif p >= 5.5: reserves.append(f"qualité de production moyenne ({p:.1f}/10)")
            else: graves.append(f"qualité de production faible ({p:.1f}/10) : bruit, saturation ou son abîmé")
    # --- musique : ce qu'un musicien écouterait
    mu = R.get("musicalite")
    if mu:
        if mu["part_harmonique"] >= 0.2:
            js = mu["justesse_stable"]
            if js >= 0.7: bons.append(f"joue juste (les notes tombent sur la gamme {js*100:.0f} % du temps ; vraie musique : 75 à 99 %)")
            elif js >= 0.55: reserves.append(f"justesse douteuse ({js*100:.0f} % du temps sur la gamme ; vraie musique : 75 à 99 %)")
            else: graves.append(f"sonne faux ({js*100:.0f} % du temps seulement sur la gamme ; une musique désaccordée exprès : 38 à 47 %)")
            if mu["tonalite"] >= 0.6: bons.append(f"tonalité claire : {mu['gamme']}")
            elif mu["tonalite"] < 0.45: reserves.append("pas de tonalité nette : les notes ne tiennent pas dans une gamme")
            if mu["saillance"] >= 0.25:
                if mu["petits_pas"] >= 0.8: bons.append("la mélodie chante (elle avance par petits pas, comme un air qu'on fredonne)")
                elif mu["petits_pas"] < 0.5: reserves.append("mélodie décousue (grands sauts d'une note à l'autre, comme des notes au hasard)")
        infos.append(f"battement net, autour de {mu['tempo']:.0f} bpm" if mu["pulsation"] >= 0.3 else "rythme libre, sans battement marqué")
        if mu["motifs"] >= 0.15: bons.append("des phrases reviennent : l'air se retient")
        g = R.get("gout")
        if q:
            ce = q["plaisir"]
            if ce >= 7: bons.append(f"agréable à écouter ({ce:.1f}/10 ; vraies musiques : 7,4 à 8,0)")
            elif ce >= 5.5: reserves.append(f"moyennement agréable ({ce:.1f}/10 ; vraies musiques : 7,4 à 8,0)")
            else: graves.append(f"désagréable à écouter ({ce:.1f}/10 ; des notes au hasard : 5,0 à 5,5)")
        nm = R.get("note_musique")
        if nm is not None:
            infos.append(f"note de musique {nm:.1f}/10 (vraies musiques : 8,3 à 9,4 ; notes au hasard : 2,9 à 4,1)")
    # --- bruitage : prêt pour un jeu ?
    jeu = R.get("jeu")
    if jeu and t == "son":
        if not b:                                                   # un son en boucle n'a ni début ni fin
            if jeu["depart_ms"] <= SEUILS["depart_ms"]: bons.append(f"part tout de suite ({jeu['depart_ms']:.0f} ms)")
            if jeu["fin_db"] > SEUILS["fin_db"]: reserves.append(f"fin coupée net (encore {jeu['fin_db']:.0f} dB à la dernière image) : ajouter un fondu, sinon clic")
            else: bons.append("finit proprement (le son s'éteint avant la fin)")
            if jeu["debut_clic"]: reserves.append("démarre au milieu d'une onde : petit clic au départ")
        pr = R.get("propre")
        if pr is not None:
            if pr >= SEUILS["propre_bon"]: bons.append(f"son net et propre pour le jury ({pr*100:.0f} sur 100)")
            elif pr < SEUILS["propre_mauvais"]: reserves.append(f"son sale ou étouffé pour le jury ({pr*100:.0f} sur 100)")
        pro = R.get("proches")
        if pro:
            infos.append("vrais sons professionnels les plus proches : " + " ; ".join(f"« {n} »" for n, _, _ in pro[:2]))
        nb = R.get("note_bruitage")
        if nb is not None:
            infos.append(f"note de bruitage {nb:.1f}/10")
    # --- voix
    v, e = R.get("voix"), R.get("ecoute")
    if e:
        if texte is not None:
            ec = e["ecart"]
            if ec <= 0.05:
                bons.append("tous les mots voulus sont compris à la réécoute")
            elif ec <= 0.2:
                reserves.append(f"{ec*100:.0f} % des mots mal compris à la réécoute" + (f" (ex. : {', '.join(e['mots_absents'][:4])})" if e["mots_absents"] else ""))
            else:
                graves.append(f"{ec*100:.0f} % des mots mal compris à la réécoute : diction ou texte à revoir")
        elif e["confiance"] < 0.7:
            reserves.append(f"parole peu nette (confiance de la retranscription {e['confiance']*100:.0f} %)")
        else:
            bons.append(f"parole nette (retranscription sûre à {e['confiance']*100:.0f} %)")
    if v:
        if "dnsmos_global" in v:
            g = v["dnsmos_global"]
            (bons if g >= 3.2 else reserves if g >= 2.8 else graves).append(f"propreté de la voix {g:.1f}/5 (une voix nette sans bruit : environ 3,5)")
        if "utmos" in v:
            u = v["utmos"]
            if (e or {}).get("langue", "en") == "en":
                (bons if u >= 4.0 else reserves if u >= 3.2 else graves).append(f"naturel de la voix {u:.1f}/5 (un vrai lecteur anglais : environ 4,3)")
            else:
                (bons if u >= 3.0 else reserves if u >= 1.6 else graves).append(
                    f"naturel de la voix {u:.1f}/5 (en français : bonne voix de synthèse 3,2 à 4,0 ; vraie personne au téléphone 2,0 à 2,9 ; voix de robot 1,3)")
    pn, pr = R.get("prononciation"), R.get("prosodie")
    if pn and "surete" in pn:
        su, lf = pn["surete"], pn.get("lettres_fausses", 0.0)
        faibles = f" ; mots peu nets : {', '.join(pn['mots_faibles'][:4])}" if pn.get("mots_faibles") else ""
        if su < SEUILS["pron_mauvais"] or lf > SEUILS["lettres_mauvais"]:
            graves.append(f"accent étranger ou prononciation abîmée (netteté {su*100:.0f} sur 100, {lf*100:.0f} % des lettres entendues autrement ; "
                          f"un Français : plus de 85 et moins de 9 %){faibles}")
        elif su < SEUILS["pron_bon"] or lf > SEUILS["lettres_bon"]:
            reserves.append(f"prononciation un peu floue (netteté {su*100:.0f} sur 100, {lf*100:.0f} % des lettres entendues autrement){faibles}")
        else:
            bons.append(f"prononciation française nette ({su*100:.0f} sur 100, comme une vraie voix française)")
    if pr and "variation_st" in pr:
        if voix_plate(pr):
            graves.append(f"voix plate, de robot (la hauteur ne bouge que de {pr['variation_st']:.1f} demi-ton ; une voix vivante : 2 à 6)")
        else:
            bons.append(f"voix vivante (la hauteur bouge de {pr['variation_st']:.1f} demi-tons)")
        if pr.get("debit_syl_s"):
            d = pr["debit_syl_s"]
            if d > SEUILS["debit_max"] + 0.8: graves.append(f"parle beaucoup trop vite ({d:.1f} syllabes par seconde ; débit normal : 4,5 à 7)")
            elif d > SEUILS["debit_max"]: reserves.append(f"parle trop vite ({d:.1f} syllabes par seconde ; débit normal : 4,5 à 7)")
            elif d < SEUILS["debit_min"]: reserves.append(f"parle lentement ({d:.1f} syllabes par seconde ; débit normal : 4,5 à 7)")
            else: bons.append(f"débit normal ({d:.1f} syllabes par seconde)")
        if pr.get("pause_max_s", 0) > 1.2:
            reserves.append(f"un blanc de {pr['pause_max_s']:.1f} s au milieu de la phrase")
    if R.get("note_voix") is not None:
        infos.append(f"note de voix {R['note_voix']:.1f}/10")
    # --- note de classement sur 100 : la note de la sorte de son, mêlée à « est-ce le bon son », moins les défauts
    qual = R.get("note_musique") if t == "musique" else R.get("note_bruitage") if t == "son" else R.get("note_voix")
    if qual is None:
        qual = 5.0 + (0.8 * (q["production"] - 6) if q else 0)
    note = 10 * qual
    if description and "z" in J and t != "son":                   # (la note de bruitage contient déjà le vote du jury)
        note = 0.6 * note + 40 * c01(J["z"], 1.0, 3.5)
    note -= 10 * len(graves) + 3 * len(reserves)
    brut = float(note)                                        # départage les essais tous notés 0
    note = float(np.clip(note, 0, 100))
    verdict = "à refaire" if graves else ("bon" if not reserves else "bon, avec réserves" if len(reserves) <= 2 else "moyen")
    return {"verdict": verdict, "note": note, "tri": brut, "graves": graves, "reserves": reserves, "bons": bons, "infos": infos}


def afficher(R):
    M, A = R["mesures"], R["avis"]
    print(f"\n=== {os.path.basename(R['fichier'])} ===")
    if M.get("vide"):
        print("  Fichier vide ou silencieux."); return
    print(f"  {M['duree']:.1f} s, {M['frequence']} Hz, {'stéréo' if M['canaux'] == 2 else 'mono'} — traité comme : {R['type']}")
    lufs = f", volume perçu {M['lufs']:.0f} LUFS" if M.get("lufs") is not None else ""
    print(f"  Niveau : crête {M['crete_db']:.1f} dB{lufs} ; saturation {M['sature_pct']:.2f} % ; "
          f"silence {M['silence_debut']:.2f} s au début, {M['silence_fin']:.2f} s à la fin")
    print(f"  Spectre : graves {M['graves_pct']:.0f} % | bas-médium {M['bas_medium_pct']:.0f} % | médium {M['medium_pct']:.0f} % | "
          f"aigus {M['aigus_pct']:.1f} % | très aigus {M['tres_aigus_pct']:.1f} % ; du son jusqu'à {M['bande_hz']/1000:.1f} kHz")
    if "etiquettes" in R:
        print("  J'entends (AST) : " + ", ".join(f"{n} {p*100:.0f} %" for n, p in R["etiquettes"][:6]))
    J = R.get("jury")
    if J and R["type"] != "voix":
        print(f"  Le jury ({J['n']} juges) entend : " + " ; ".join(f"{n} ({z:+.1f})" for n, z in J["temoins"][:3]))
        if "z" in J:
            print(f"  Description demandée : {J['rang']}e sur {J['sur']}, écart {J['z']:+.1f}, "
                  f"{J['accord']} juge(s) sur {J['n']} d'accord")
    if R.get("decrit"):
        print(f"  Décrit avec des mots par un juge : « {R['decrit']} »")
    q = R.get("qualite")
    if q:
        print(f"  Qualité (Audiobox, /10) : production {q['production']:.1f}, plaisir d'écoute {q['plaisir']:.1f}, "
              f"utilité {q['utilite']:.1f}, complexité {q['complexite']:.1f}")
    if R.get("ecoute"):
        e = R["ecoute"]
        print(f"  J'ai compris ({e['langue']}, sûr à {e['confiance']*100:.0f} %) : « {e['texte']} »")
        if e.get("mots_douteux"):
            print("  Mots peu nets : " + ", ".join(e["mots_douteux"]))
    v = R.get("voix")
    if v and "dnsmos_global" in v:
        print(f"  Voix (/5) : propreté {v['dnsmos_global']:.1f} (signal {v['dnsmos_signal']:.1f}, fond {v['dnsmos_fond']:.1f}), "
              f"naturel {v.get('utmos', float('nan')):.1f}")
    pn, pr = R.get("prononciation"), R.get("prosodie")
    if pr and "variation_st" in pr:
        print(f"  Façon de parler : {pr.get('debit_syl_s', float('nan')):.1f} syllabes/s, {pr.get('pauses', 0)} pause(s), "
              f"hauteur autour de {pr.get('hauteur_hz', 0):.0f} Hz qui bouge de {pr['variation_st']:.1f} demi-tons")
    if pn and "surete" in pn:
        print(f"  Prononciation française : {pn['surete']*100:.0f} sur 100"
              + (f" ; mots peu nets : {', '.join(pn['mots_faibles'][:5])}" if pn.get("mots_faibles") else ""))
    mu = R.get("musicalite")
    if mu:
        print(f"  Musique : justesse {mu['justesse_stable']*100:.0f} %, tonalité {mu.get('gamme', '?')} ({mu['tonalite']:.2f}), "
              f"battement {mu['pulsation']:.2f}, phrases qui reviennent {mu['motifs']:.2f}")
    jeu = R.get("jeu")
    if jeu and R["type"] == "son":
        print(f"  Pour un jeu : départ à {jeu['depart_ms']:.0f} ms, attaque {jeu['attaque_ms']:.0f} ms, "
              f"fin à {jeu['fin_db']:.0f} dB, queue de {jeu['queue_s']:.2f} s"
              + (f" ; net {R['propre']*100:.0f} sur 100" if R.get("propre") is not None else ""))
    b = M.get("boucle")
    if b:
        print(f"  Raccord de boucle : saut {b['saut']:.1f} (clic si > 2,5), volume {b['niveau_db']:+.1f} dB, "
              f"timbre {b['timbre']:.2f} (ailleurs {b['timbre_ref']:.2f})")
    if "tempo" in M and R["type"] == "musique":
        print(f"  Tempo entendu : {M['tempo']:.0f} bpm")
    print(f"  AVIS : {A['verdict'].upper()}  (note de classement {A['note']:.0f}/100)")
    for g in A["graves"]: print(f"    ✘ {g}")
    for g in A["reserves"]: print(f"    ~ {g}")
    for g in A["bons"]: print(f"    ✔ {g}")
    for g in A.get("infos", []): print(f"    · {g}")
    if R.get("image"):
        print(f"  Image du son : {R['image']}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fichiers", nargs="+", help="un ou plusieurs fichiers son ou vidéo")
    p.add_argument("--description", help="ce que le son devait être, en anglais (bruitage ou musique)")
    p.add_argument("--texte", help="le texte que la voix devait dire")
    p.add_argument("--langue", help="langue de la voix (fr, en...) ; devinée sinon")
    p.add_argument("--type", dest="type_", default="auto", choices=["auto", "son", "musique", "voix"])
    p.add_argument("--boucle", action="store_true", help="vérifie le raccord fin -> début")
    p.add_argument("--bpm", type=float, help="tempo demandé, pour comparer")
    p.add_argument("--image", help="où écrire l'image du son (défaut : /tmp/oia_ecoute/<nom>.png)")
    p.add_argument("--sans-image", action="store_true")
    p.add_argument("--rapide", action="store_true", help="saute la note de qualité")
    p.add_argument("--json", help="écrit aussi tous les chiffres dans ce fichier")
    a = p.parse_args()
    t0 = time.time()
    tous = []
    for f in a.fichiers:
        if not os.path.exists(f):
            print(f"{f} : introuvable"); continue
        img = None
        if not a.sans_image:
            img = a.image if (a.image and len(a.fichiers) == 1) else os.path.join(
                a.image if a.image and os.path.isdir(a.image) else "/tmp/oia_ecoute",
                os.path.splitext(os.path.basename(f))[0] + ".png")
        R = analyser(f, a.description, a.texte, a.langue, a.type_, a.boucle, a.bpm, img, a.rapide)
        afficher(R); tous.append(R)
    if len(tous) > 1:
        print("\nClassement (du meilleur au moins bon) :")
        for R in sorted(tous, key=lambda r: -r["avis"]["tri"]):
            print(f"  {R['avis']['note']:5.0f}  {R['avis']['verdict']:<20} {os.path.basename(R['fichier'])}")
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(tous, fh, ensure_ascii=False, indent=1, default=float)
    print(f"\n({time.time()-t0:.0f} s)")


if __name__ == "__main__":
    main()
