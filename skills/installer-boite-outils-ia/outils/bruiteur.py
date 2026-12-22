#!/usr/bin/env python3
"""bruiteur : fabrique par calcul les bruitages de jeu les plus courants (aucune IA, aucun téléchargement).

Pourquoi : les IA de bruitage ratent souvent les sons courts et secs (chocs d'épées, coups, pièces). Ici
chaque son est construit comme le fait un bruiteur : des résonances de métal, des souffles filtrés, des
coups sourds. Le résultat est net, sans souffle, démarre tout de suite et finit dans le silence.
L'outil fabrique beaucoup de variantes, l'oreille (ecouter) les écoute toutes et garde la meilleure.

  oia bruiteur --liste
  oia bruiteur epee --sortie choc.ogg                # un choc d'épées
  oia bruiteur combat --essais 24 --sortie duel.ogg  # un échange de trois coups
  oia bruiteur vagues --duree 12 --sortie mer.ogg    # ambiance en boucle parfaite
  oia bruiteur piece --graine 7 --sans-oreille       # tirage précis, sans passer par l'oreille

Tout est libre de droits : le son sort d'un calcul, pas d'un enregistrement.
"""
import argparse, os, subprocess, sys, tempfile
import numpy as np

SR = 44100


# ------------------------------------------------------------------ briques
def _t(d):
    return np.arange(int(d * SR)) / SR


def _bruit(n, g, couleur=0.0):
    """Bruit blanc (0), rose (1) ou brun (2), par filtrage en fréquence."""
    x = g.standard_normal(n)
    if couleur:
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(n, 1 / SR); f[0] = f[1] if n > 1 else 1
        X /= f ** (couleur / 2)
        x = np.fft.irfft(X, n)
    return x / (np.abs(x).max() + 1e-9)


def _filtre(x, bas=None, haut=None, ordre=2):
    from scipy.signal import butter, sosfilt
    ny = SR / 2
    if bas and haut:
        sos = butter(ordre, [bas / ny, min(haut / ny, 0.99)], "band", output="sos")
    elif bas:
        sos = butter(ordre, bas / ny, "high", output="sos")
    elif haut:
        sos = butter(ordre, min(haut / ny, 0.99), "low", output="sos")
    else:
        return x
    return sosfilt(sos, x)


def _balayage(x, f_centre, largeur=0.6):
    """Passe-bande dont le centre suit la courbe f_centre (Hz, une valeur par échantillon) : filtre d'état."""
    y = np.zeros_like(x); lo = bp = 0.0
    q = float(np.clip(largeur, 0.05, 1.4))                      # amortissement : petit = bande étroite
    F = 2 * np.sin(np.pi * np.minimum(f_centre, SR / 6.5) / SR)
    for i in range(len(x)):
        lo += F[i] * bp
        hi = x[i] - lo - q * bp
        bp += F[i] * hi
        y[i] = bp
    return y


def _norm(y, crete_db=-1.0):
    return y / (np.abs(y).max() + 1e-9) * 10 ** (crete_db / 20)


def _fondu(y, debut_ms=1.0, fin_ms=30.0):
    a, b = int(debut_ms * SR / 1000), int(fin_ms * SR / 1000)
    y = y.copy()
    if a: y[:a] *= np.linspace(0, 1, a)
    if b: y[-b:] *= np.linspace(1, 0, b) ** 2
    return y


def _salle(y, g, taille=0.25, part=0.12):
    """Un peu d'air autour du son : réponse de petite salle faite de bruit qui s'éteint."""
    from scipy.signal import fftconvolve
    n = int(taille * SR)
    ir = g.standard_normal(n) * np.exp(-np.arange(n) / (taille * SR / 5))
    ir = _filtre(ir, 300, 7000); ir /= np.sqrt((ir ** 2).sum()) + 1e-9
    w = fftconvolve(y, ir)
    out = np.zeros(len(w)); out[:len(y)] = y
    return out + part * w


def _metal(g, f0, duree, brillance=1.0, tenue=1.0, n_hauts=28):
    """Une lame qui sonne : quelques résonances graves de barre + un nuage de résonances aiguës, chacune qui
    s'éteint à sa vitesse (les aiguës plus vite). C'est ce nuage inharmonique qui fait « métal »."""
    t = _t(duree)
    y = np.zeros_like(t)
    barre = np.array([1.0, 2.76, 5.40, 8.93, 13.34]) * (1 + g.uniform(-0.03, 0.03, 5))
    freqs = list(f0 * barre) + list(np.exp(g.uniform(np.log(2500), np.log(15000), n_hauts)))
    for k, f in enumerate(freqs):
        if f > SR * 0.45: continue
        amp = (1.0 / (1 + k * 0.35)) if k < 5 else g.uniform(0.15, 0.6) * brillance
        tau = tenue * (g.uniform(0.25, 0.9) if k < 5 else g.uniform(0.04, 0.35)) * (1200 / (f + 600)) ** 0.5
        det = 1 + g.uniform(-0.002, 0.002)          # deux résonances voisines = léger battement
        ph = g.uniform(0, 2 * np.pi, 2)
        y += amp * np.exp(-t / tau) * (np.sin(2 * np.pi * f * t + ph[0]) + 0.6 * np.sin(2 * np.pi * f * det * t + ph[1]))
    return y


# ------------------------------------------------------------------ recettes
def epee(g, duree=None):
    """Choc de deux lames : un claquement très bref, puis les deux lames qui résonnent."""
    d = duree or g.uniform(0.9, 1.6)
    y = _metal(g, g.uniform(700, 1500), d, g.uniform(0.7, 1.4), g.uniform(0.6, 1.3))
    y += 0.8 * _metal(g, g.uniform(900, 2100), d, g.uniform(0.7, 1.4), g.uniform(0.5, 1.1))
    n = int(g.uniform(0.003, 0.012) * SR)                       # le claquement du contact
    clac = _filtre(_bruit(n, g), 1800, None) * np.exp(-np.arange(n) / (n / 4))
    y[:n] += g.uniform(0.5, 1.3) * clac * np.abs(y).max()
    if g.random() < 0.6:                                        # la lame qui glisse après le choc
        m = int(g.uniform(0.08, 0.22) * SR); dep = int(g.uniform(0.01, 0.05) * SR)
        f = np.linspace(g.uniform(3500, 6000), g.uniform(6000, 11000), m)
        gl = _balayage(_bruit(m, g), f, 0.25) * np.hanning(m)
        y[dep:dep + m] += g.uniform(0.15, 0.5) * gl / (np.abs(gl).max() + 1e-9) * np.abs(y).max()
    y = _filtre(y, 250, None)
    return _fondu(_norm(_salle(_norm(y), g, g.uniform(0.15, 0.4), g.uniform(0.05, 0.15))), 0.3, 60)


def sifflement(g, duree=None):
    """Lame qui fend l'air (coup dans le vide) : un souffle qui monte puis redescend."""
    d = duree or g.uniform(0.22, 0.42)
    n = int(d * SR); x = np.linspace(0, 1, n)
    pic = g.uniform(0.35, 0.6)
    forme = np.exp(-((x - pic) / g.uniform(0.16, 0.26)) ** 2)
    f = g.uniform(350, 700) + g.uniform(1800, 4200) * forme
    y = _balayage(_bruit(n, g, 0.5), f, g.uniform(0.5, 0.9)) * forme ** 1.5
    y += 0.3 * _filtre(_bruit(n, g), 5000, None) * forme ** 3
    return _fondu(_norm(y, -3), 5, 40)


def coup(g, duree=None):
    """Coup sourd (poing, corps, bois) : une note grave qui tombe + un claquement étouffé."""
    d = duree or g.uniform(0.25, 0.45)
    t = _t(d)
    f = g.uniform(45, 70) + g.uniform(90, 160) * np.exp(-t / g.uniform(0.02, 0.05))
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / g.uniform(0.05, 0.11))
    n = int(0.05 * SR)
    y[:n] += g.uniform(0.5, 1.1) * _filtre(_bruit(n, g), 200, g.uniform(1500, 3500)) * np.exp(-np.arange(n) / (n / 5))
    return _fondu(_norm(np.tanh(1.6 * y), -1), 0.3, 30)


def explosion(g, duree=None):
    """Explosion ou coup de canon : détonation, grondement grave qui roule, débris qui crépitent."""
    d = duree or g.uniform(1.6, 2.6)
    n = int(d * SR); t = _t(d)[:n]
    corps = np.zeros(n)
    for fc, tau, a in [(120, d / 3.2, 1.0), (500, d / 6, 0.7), (2500, d / 14, 0.45), (7000, d / 30, 0.25)]:
        corps += a * _filtre(_bruit(n, g, 1.0), None, fc * g.uniform(0.8, 1.25)) * np.exp(-t / tau)
    f = g.uniform(32, 48) + 80 * np.exp(-t / 0.05)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (d / 5))
    crep = _filtre(g.standard_normal(n) * (g.random(n) < 0.004), 1500, 9000) * np.exp(-t / (d / 3)) * (t > 0.08)
    y = _norm(corps) + 0.9 * sub + 0.5 * _norm(crep)
    y = np.tanh(2.2 * _norm(y))
    return _fondu(_norm(_salle(y, g, 0.5, 0.2)), 0.2, 150)


def piece(g, duree=None):
    """Pièce ramassée, récompense : deux notes de clochette qui montent."""
    d = duree or g.uniform(0.45, 0.8)
    t = _t(d); y = np.zeros_like(t)
    f1 = g.choice([988, 1047, 1175, 1319]) * g.uniform(0.98, 1.02)
    inter = g.choice([1.335, 1.498, 2.0])                     # quarte, quinte ou octave
    dec = int(g.uniform(0.06, 0.1) * SR)
    for f, d0 in ((f1, 0), (f1 * inter, dec)):
        tt = t[:len(t) - d0]
        note = sum(a * np.sin(2 * np.pi * f * r * tt) * np.exp(-tt / (tau * d))
                   for r, a, tau in [(1, 1, 0.28), (2.0, 0.45, 0.16), (3.01, 0.25, 0.1), (4.2, 0.12, 0.06), (5.4, 0.08, 0.04)])
        y[d0:] += note
    return _fondu(_norm(y, -2), 0.5, 40)


def vagues(g, duree=None):
    """Mer qui roule sur le rivage, en boucle parfaite : houle grave + écume qui monte et se retire."""
    d = duree or 12.0
    n = int(d * SR); x = np.arange(n) / n
    nb = max(1, int(round(d / g.uniform(5.0, 8.0))))            # nombre de vagues, entier pour boucler
    def tourne(n, couleur):                                     # bruit qui boucle : sa transformée est périodique
        return _bruit(n, g, couleur)
    env = np.zeros(n)
    for k in range(nb):
        c = (k + g.uniform(0.2, 0.8)) / nb
        dx = ((x - c + 0.5) % 1.0) - 0.5
        montee, retrait = g.uniform(0.05, 0.09) / nb * 4, g.uniform(0.16, 0.28) / nb * 4
        env += g.uniform(0.7, 1.0) * np.where(dx < 0, np.exp(-(dx / montee) ** 2), np.exp(-(dx / retrait) ** 2))
    env = 0.12 + env / env.max()
    fond = _filtre(tourne(n, 2.0), 40, 500) * (0.5 + 0.5 * env)
    corps = _filtre(tourne(n, 1.0), 150, 2500) * env
    ecume = _filtre(tourne(n, 0.0), 2500, 9000) * env ** 2.2
    y = 0.9 * _norm(fond) + 1.0 * _norm(corps) + g.uniform(0.25, 0.5) * _norm(ecume)
    k = int(0.5 * SR)                                           # raccord : la fin se fond dans le début
    y2 = y[:n - k].copy(); f = np.linspace(0, 1, k)
    y2[:k] = y[:k] * f + y[n - k:] * (1 - f)
    return _norm(y2, -3)


def combat(g, duree=None):
    """Échange de trois coups d'épée : sifflements et chocs, espacés comme dans un vrai duel."""
    morceaux, pos = [], 0.0
    for i in range(3):
        if g.random() < 0.8:
            morceaux.append((pos, 0.55 * sifflement(g)))
            pos += g.uniform(0.12, 0.2)
        morceaux.append((pos, epee(g, g.uniform(0.7, 1.2)) * g.uniform(0.75, 1.0)))
        pos += g.uniform(0.32, 0.6)
    n = int(max(p + len(m) / SR for p, m in morceaux) * SR) + 1
    y = np.zeros(n)
    for p, m in morceaux:
        a = int(p * SR); y[a:a + len(m)] += m
    return _fondu(_norm(y), 0.3, 80)


RECETTES = {
    "epee": (epee, "sword clash, two metal blades hitting each other", "choc de deux lames"),
    "combat": (combat, "sword fight, metal blades clashing several times", "trois coups d'épée d'affilée"),
    "sifflement": (sifflement, "whoosh, a sword swinging through the air", "lame qui fend l'air"),
    "coup": (coup, "punch, a dull thud hitting a body", "coup sourd (poing, chute)"),
    "explosion": (explosion, "explosion, a loud cannon blast", "explosion, coup de canon"),
    "piece": (piece, "coin pickup video game sound", "pièce ramassée, récompense"),
    "vagues": (vagues, "ocean waves crashing on the shore", "mer en boucle"),
}


def ecrire(y, chemin):
    import soundfile as sf
    ext = os.path.splitext(chemin)[1].lower()
    if ext == ".wav":
        sf.write(chemin, y.astype(np.float32), SR); return
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        sf.write(f.name, y.astype(np.float32), SR)
    codec = ["-c:a", "libvorbis", "-q:a", "6"] if ext == ".ogg" else ["-c:a", "libmp3lame", "-q:a", "2"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name] + codec + [chemin], check=True)
    os.unlink(f.name)


def fabriquer(nom, essais=16, graine=0, duree=None, oreille=True, cible=None, bavard=True):
    """Fabrique `essais` variantes, les fait écouter au jury et rend (meilleur son, graine, tableau des notes)."""
    f, cible_def, _ = RECETTES[nom]
    sons = [(graine + i, f(np.random.default_rng(graine + i), duree)) for i in range(max(1, essais))]
    if not oreille or len(sons) == 1:
        return sons[0][1], sons[0][0], []
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ecouter
    notes = []
    for s, y in sons:
        n = ecouter.note_bruitage(y, SR, cible or cible_def, boucle=(nom == "vagues"))
        notes.append((n["note"], s, n))
        if bavard:
            print(f"  graine {s} : {n['note']:.1f}/10  ({n['resume']})", flush=True)
    notes.sort(key=lambda a: -a[0])
    meilleur = notes[0][1]
    return dict(sons)[meilleur], meilleur, notes


def main():
    p = argparse.ArgumentParser(description="Fabrique un bruitage de jeu par calcul, choisi par l'oreille.")
    p.add_argument("son", nargs="?", choices=list(RECETTES))
    p.add_argument("--liste", action="store_true")
    p.add_argument("--essais", type=int, default=16, help="variantes écoutées avant de garder la meilleure")
    p.add_argument("--graine", type=int, default=0)
    p.add_argument("--duree", type=float)
    p.add_argument("--cible", help="description en anglais à laquelle le son doit ressembler")
    p.add_argument("--sans-oreille", action="store_true", help="ne pas faire écouter : garde le tirage --graine")
    p.add_argument("--sortie", default=None, help=".ogg (conseillé pour Roblox), .mp3 ou .wav")
    a = p.parse_args()
    if a.liste or not a.son:
        for k, (_, _, fr) in RECETTES.items():
            print(f"  {k:<11} {fr}")
        return
    y, s, notes = fabriquer(a.son, 1 if a.sans_oreille else a.essais, a.graine, a.duree, not a.sans_oreille, a.cible)
    sortie = a.sortie or f"{a.son}.ogg"
    ecrire(y, sortie)
    print(f"{sortie} : {len(y) / SR:.2f} s, tirage n° {s}" + (f", note de l'oreille {notes[0][0]:.1f}/10" if notes else ""))


if __name__ == "__main__":
    main()
