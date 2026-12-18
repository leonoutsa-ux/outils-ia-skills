#!/usr/bin/env python3
"""Musique en couches : une même musique en trois états (calme, exploration, combat), mêmes tempo, tonalité et
longueur, qui se fondent l'une dans l'autre sans coupure dans Roblox.

  musique_couches.py "pirate sea adventure, accordion, fiddle, cello" --bpm 110 --tonalite "D minor"
  musique_couches.py "dark cursed island, low strings, choir" --bpm 96 --mesures 16 --dossier ile_maudite
  musique_couches.py --depuis morceau.wav --bpm 120       # découpe une musique déjà faite en couches

Comment : la musique de combat (tout l'orchestre) est fabriquée en boucle par « musique » (ACE-Step, MIT), puis
séparée en trois pistes calées à l'échantillon près :
  - harmonie : mélodie et accords (sans les basses),
  - basse    : les basses et le bas des instruments,
  - rythme   : percussions et attaques.
Les trois pistes additionnées redonnent exactement la musique de combat. Dans le jeu, on fait jouer les trois en même
temps, en boucle, et on monte ou baisse le volume de chaque piste selon l'état :
  calme       = harmonie adoucie (rythme coupé, basse très basse)
  exploration = harmonie + basse + un peu de rythme
  combat      = tout à fond
Sortie : les trois pistes .ogg (à importer dans Roblox), un aperçu .mp3 de chaque état, un aperçu des transitions,
le module Luau MusiqueCouches.lua (fondu entre états) et NOTICE.txt. L'oreille « ecouter » note chaque état.
"""
import argparse, json, os, subprocess, sys, tempfile, warnings
warnings.filterwarnings("ignore")
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
SR = 48000
# volumes de chaque piste par état (harmonie, basse, rythme)
ETATS = {"calme": (0.85, 0.25, 0.0), "exploration": (1.0, 0.8, 0.45), "combat": (1.0, 1.0, 1.0)}


def lire(chemin):
    import soundfile as sf
    x, sr = sf.read(chemin, always_2d=True)
    if sr != SR:
        import librosa
        x = np.stack([librosa.resample(x[:, c], orig_sr=sr, target_sr=SR) for c in range(x.shape[1])], 1)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    return x[:, :2].astype(np.float32)


def ecrire(chemin, x):
    sys.path.insert(0, ICI)
    import musique
    musique.ecrire(chemin, x)


def separer_ia(x, bord=4.0):
    """Séparation par HTDemucs (batterie -> rythme, basse -> basse, le reste -> harmonie).
    La boucle est prolongée de chaque côté par elle-même avant séparation, pour que la piste raccorde sans coupure ;
    ce que la séparation a perdu revient à l'harmonie : la somme reste exacte."""
    import librosa
    sys.path.insert(0, ICI)
    import separer_pistes as sp
    n = len(x); b = int(bord * SR)
    tour = np.concatenate([x[-b:], x, x[:b]])
    a44 = librosa.resample(tour.T, orig_sr=SR, target_sr=44100, res_type="soxr_hq").astype("float32")
    st = sp.separer(np.ascontiguousarray(a44))
    def retour(v):
        y = librosa.resample(v, orig_sr=44100, target_sr=SR, res_type="soxr_hq").T
        y = y[:len(tour)] if len(y) >= len(tour) else np.pad(y, ((0, len(tour) - len(y)), (0, 0)))
        return y[b:b + n].astype(np.float64)
    pistes = {"rythme": retour(st["batterie"]), "basse": retour(st["basse"])}
    pistes["harmonie"] = x - pistes["rythme"] - pistes["basse"]
    return pistes


def separer(x, coupure_basse=160):
    """Trois pistes qui s'additionnent exactement en x : harmonie, basse, rythme.
    Séparation harmonique / percussive (médianes sur le spectrogramme, masques doux), puis la partie harmonique est
    coupée en deux par la fréquence. Le reste (ce qui n'est ni l'un ni l'autre) va à l'harmonie."""
    import librosa
    n_fft, hop = 4096, 1024
    pistes = {"harmonie": np.zeros_like(x), "basse": np.zeros_like(x), "rythme": np.zeros_like(x)}
    freqs = librosa.fft_frequencies(sr=SR, n_fft=n_fft)
    bas = (freqs < coupure_basse).astype(np.float32)[:, None]
    transition = np.clip((freqs - coupure_basse) / 60.0, 0, 1)[:, None]      # passage doux sur 60 Hz
    bas = 1 - transition
    for c in range(2):
        S = librosa.stft(x[:, c], n_fft=n_fft, hop_length=hop)
        H, P = librosa.decompose.hpss(np.abs(S), kernel_size=(17, 31), margin=1.0, power=2.0, mask=True)
        Sh, Sp = S * H, S * P
        Sr = S - Sh - Sp                                                     # résidu
        # les basses fréquences percussives (grosse caisse) restent au rythme ; les tenues graves vont à la basse
        harm = Sh + Sr
        basse = harm * bas
        haut = harm * (1 - bas)
        for nom, spec in (("harmonie", haut), ("basse", basse), ("rythme", Sp)):
            y = librosa.istft(spec, hop_length=hop, length=len(x))
            pistes[nom][:, c] = y
    # tout ce que l'arrondi a perdu revient à l'harmonie : la somme est exacte
    pistes["harmonie"] += x - (pistes["harmonie"] + pistes["basse"] + pistes["rythme"])
    return pistes


def boucle_propre(y, f):
    """Fondu enchaîné de f échantillons fin -> début, pour que chaque piste boucle sans clic (déjà fait sur le mix,
    on vérifie seulement le saut à la jointure)."""
    saut = float(np.abs(y[0] - y[-1]).max())
    return saut


def meilleur_depart(pistes, bpm, w_s=0.75):
    """La boucle peut commencer sur n'importe quelle mesure sans rien casser. On choisit la mesure où chaque piste
    et chaque état ont le même niveau juste avant et juste après la jointure (pas de saut de volume en boucle)."""
    n = len(pistes["harmonie"]); mesure = int(round(240 / bpm * SR)); w = int(w_s * SR)
    def db(a):
        return 10 * np.log10((a ** 2).mean() + 1e-12)
    vues = [pistes["harmonie"], pistes["basse"], mix(pistes, ETATS["calme"]), mix(pistes, ETATS["exploration"])]
    meilleur, ecart = 0, 1e9
    for p in range(0, n - w, mesure):
        e = max(abs(db(np.roll(v, -p, 0)[-w:]) - db(np.roll(v, -p, 0)[:w])) for v in vues)
        if e < ecart:
            meilleur, ecart = p, e
    return meilleur, ecart


def mix(pistes, vol):
    h, b, r = vol
    return pistes["harmonie"] * h + pistes["basse"] * b + pistes["rythme"] * r


def adoucir(y, force=0.35):
    """Pour l'état calme : enlève un peu d'aigu et d'attaque (filtre passe-bas léger)."""
    from scipy.signal import butter, sosfiltfilt
    sos = butter(2, 5000, btype="low", fs=SR, output="sos")
    m = min(len(y) // 4, SR)                                         # filtrage « en rond » : la jointure reste propre
    z = sosfiltfilt(sos, np.concatenate([y[-m:], y, y[:m]]), axis=0)[m:m + len(y)]
    return (1 - force) * y + force * z.astype(np.float32)


LUAU = r'''--!strict
-- MusiqueCouches : une musique en trois pistes (harmonie, basse, rythme) qui jouent ensemble en boucle.
-- On change d'état ("calme", "exploration", "combat") et les volumes glissent en douceur, sans coupure.
-- Fabriqué par l'outil « musique en couches ». À placer dans ReplicatedStorage, à utiliser côté client :
--   local Musique = require(ReplicatedStorage.MusiqueCouches)
--   local m = Musique.new({ harmonie = "rbxassetid://…", basse = "rbxassetid://…", rythme = "rbxassetid://…" })
--   m:Jouer()                 -- démarre en "calme"
--   m:Etat("combat")          -- un combat commence : fondu en %FONDU_COMBAT% s
--   m:Etat("exploration")     -- fin du combat : retour en %FONDU_RETOUR% s
local TweenService = game:GetService("TweenService")
local SoundService = game:GetService("SoundService")

local VOLUMES = {
%VOLUMES%
}
local VOLUME_GENERAL = %VOLUME%

local Musique = {}
Musique.__index = Musique

export type Musique = typeof(setmetatable({} :: {
	sons: { [string]: Sound },
	etat: string,
	tweens: { Tween },
}, Musique))

function Musique.new(ids: { [string]: string }, parent: Instance?): Musique
	local self = setmetatable({ sons = {}, etat = "calme", tweens = {} }, Musique)
	local groupe = Instance.new("SoundGroup")
	groupe.Name = "MusiqueCouches"
	groupe.Volume = VOLUME_GENERAL
	groupe.Parent = SoundService
	for _, nom in { "harmonie", "basse", "rythme" } do
		local s = Instance.new("Sound")
		s.Name = nom
		s.SoundId = ids[nom]
		s.Looped = true
		s.Volume = VOLUMES.calme[nom]
		s.SoundGroup = groupe
		s.Parent = parent or SoundService
		self.sons[nom] = s
	end
	return self
end

function Musique.Jouer(self: Musique)
	-- les trois pistes doivent être chargées pour partir ensemble, au même instant
	for _, s in self.sons do
		if not s.IsLoaded then
			s.Loaded:Wait()
		end
	end
	for _, s in self.sons do
		s.TimePosition = 0
	end
	for _, s in self.sons do
		s:Play()
	end
	-- recale les pistes si l'une a dérivé (rare, après un gros ralentissement du téléphone)
	task.spawn(function()
		while self.sons.harmonie.Parent do
			task.wait(8)
			local ref = self.sons.harmonie.TimePosition
			for nom, s in self.sons do
				if nom ~= "harmonie" and math.abs(s.TimePosition - ref) > 0.05 then
					s.TimePosition = ref
				end
			end
		end
	end)
end

function Musique.Etat(self: Musique, etat: string, duree: number?)
	local cible = VOLUMES[etat]
	if not cible or etat == self.etat then
		return
	end
	local d = duree or (etat == "combat" and %FONDU_COMBAT% or %FONDU_RETOUR%)
	for _, t in self.tweens do
		t:Cancel()
	end
	table.clear(self.tweens)
	for nom, s in self.sons do
		local t = TweenService:Create(s, TweenInfo.new(d, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { Volume = cible[nom] })
		t:Play()
		table.insert(self.tweens, t)
	end
	self.etat = etat
end

function Musique.Arreter(self: Musique, duree: number?)
	for _, s in self.sons do
		local t = TweenService:Create(s, TweenInfo.new(duree or 1.5), { Volume = 0 })
		t:Play()
		t.Completed:Once(function()
			s:Stop()
		end)
	end
end

return Musique
'''


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("description", nargs="?", help="la musique de combat, en anglais (tout l'orchestre)")
    p.add_argument("--depuis", help="découper une musique déjà faite au lieu d'en fabriquer une")
    p.add_argument("--bpm", type=int, default=110)
    p.add_argument("--tonalite", help='par exemple "D minor"')
    p.add_argument("--mesures", type=int, default=16, help="longueur de la boucle, en mesures à 4 temps")
    p.add_argument("--essais", type=int, default=2, help="variantes fabriquées, la meilleure (selon l'oreille) est gardée")
    p.add_argument("--graine", type=int, default=0)
    p.add_argument("--fondu-combat", type=float, default=1.5, help="secondes pour passer en combat")
    p.add_argument("--fondu-retour", type=float, default=4.0, help="secondes pour revenir au calme ou à l'exploration")
    p.add_argument("--dossier", default="musique_couches")
    p.add_argument("--sans-ecoute", action="store_true")
    a = p.parse_args()
    os.makedirs(a.dossier, exist_ok=True)

    source = a.depuis
    if not source:
        if not a.description:
            sys.exit("Donne une description (en anglais) ou --depuis un fichier.")
        source = os.path.join(a.dossier, "source_combat.wav")
        desc = a.description + ", intense battle music, driving drum beat, taiko and snare percussion"
        if "bass" not in desc.lower():
            desc += ", deep bass"
        cmd = [sys.executable, os.path.join(ICI, "musique.py"), desc, "--boucle", "--mesures", str(a.mesures),
               "--bpm", str(a.bpm), "--graine", str(a.graine), "--essais", str(a.essais), "--sortie", source]
        if a.tonalite:
            cmd += ["--tonalite", a.tonalite]
        if a.essais > 1:
            cmd += ["--cible", a.description + ", intense battle music, loud drums"]
        print("Fabrication de la musique de combat (boucle de %d mesures à %d temps/min)…" % (a.mesures, a.bpm), flush=True)
        subprocess.run(cmd, check=True)

    x = lire(source)
    print(f"Séparation en trois pistes ({len(x)/SR:.1f} s)…", flush=True)
    try:
        pistes = separer_ia(x)
        part = float((pistes["rythme"] ** 2).sum() / ((x.astype(np.float64) ** 2).sum() + 1e-12))
        if part < 0.06:      # presque pas de batterie : les attaques des instruments font le rythme
            print(f"  peu de batterie ({100 * part:.0f} %) : rythme tiré des attaques des instruments", flush=True)
            spec = separer(pistes["harmonie"].astype(np.float32))
            pistes["harmonie"] = spec["harmonie"] + spec["basse"]
            pistes["rythme"] = pistes["rythme"] + spec["rythme"]
        else:
            print("  séparée par HTDemucs", flush=True)
    except Exception as ex:
        print(f"  HTDemucs indisponible ({ex}), séparation par le spectre", flush=True)
        pistes = separer(x)
    dep, ecart = meilleur_depart(pistes, a.bpm)
    if dep:
        x = np.roll(x, -dep, 0)
        for k in pistes:
            pistes[k] = np.roll(pistes[k], -dep, 0)
    print(f"  départ de la boucle : mesure {int(round(dep / (240 / a.bpm * SR))) + 1} (écart de niveau à la jointure {ecart:.1f} dB)", flush=True)
    somme = pistes["harmonie"] + pistes["basse"] + pistes["rythme"]
    erreur = float(np.abs(somme - x).max())
    # niveau commun : la musique de combat touche -1 dB au plus haut ; les pistes gardent ce même gain
    g = 0.89 / (np.abs(x).max() + 1e-9)
    for k in pistes:
        pistes[k] *= g
    energie = {k: float(np.sqrt((v ** 2).mean())) for k, v in pistes.items()}
    for nom, y in pistes.items():
        ecrire(os.path.join(a.dossier, f"piste_{nom}.ogg"), y)
    apercus = {}
    for etat, vol in ETATS.items():
        y = mix(pistes, vol)
        if etat == "calme":
            y = adoucir(y)
        y = y / max(1.0, np.abs(y).max() / 0.95)
        f = os.path.join(a.dossier, f"etat_{etat}.mp3")
        ecrire(f, y)
        apercus[etat] = f
    # aperçu des transitions : calme 8 s -> exploration 8 s -> combat 10 s -> retour exploration, avec les vrais fondus
    L = len(x)
    def vol_a(t):
        plan = [(0, "calme"), (8, "exploration"), (16, "combat"), (26, "exploration"), (34, None)]
        for (t0, e0), (t1, e1) in zip(plan, plan[1:]):
            if t0 <= t < t1:
                if e1 is None:
                    return np.array(ETATS[e0])
                d = a.fondu_combat if e1 == "combat" else a.fondu_retour
                k = np.clip((t - (t1 - d)) / d, 0, 1)
                k = 0.5 - 0.5 * np.cos(np.pi * k)
                return np.array(ETATS[e0]) * (1 - k) + np.array(ETATS[e1]) * k
        return np.array(ETATS["exploration"])
    n = int(34 * SR)
    idx = np.arange(n) % L
    t = np.arange(n) / SR
    pas = 480
    V = np.stack([vol_a(tt) for tt in t[::pas]])
    V = np.repeat(V, pas, 0)[:n]
    demo = sum(pistes[k][idx] * V[:, i:i + 1] for i, k in enumerate(["harmonie", "basse", "rythme"]))
    demo = demo / max(1.0, np.abs(demo).max() / 0.95)
    ecrire(os.path.join(a.dossier, "apercu_transitions.mp3"), demo.astype(np.float32))

    # module Luau + notice
    vols = "\n".join(f'\t{e} = {{ harmonie = {h}, basse = {b}, rythme = {r} }},' for e, (h, b, r) in ETATS.items())
    lua = (LUAU.replace("%VOLUMES%", vols).replace("%VOLUME%", "0.5")
           .replace("%FONDU_COMBAT%", f"{a.fondu_combat:g}").replace("%FONDU_RETOUR%", f"{a.fondu_retour:g}"))
    open(os.path.join(a.dossier, "MusiqueCouches.lua"), "w").write(lua)
    duree = L / SR
    notice = f"""Musique en couches : {duree:.2f} s par tour de boucle, {a.bpm} temps par minute.

Dans Roblox Studio :
1. Importer les trois fichiers piste_harmonie.ogg, piste_basse.ogg, piste_rythme.ogg (Gestionnaire de ressources >
   Importer). Noter les trois identifiants rbxassetid.
2. Mettre MusiqueCouches.lua dans ReplicatedStorage (ModuleScript nommé MusiqueCouches).
3. Dans un LocalScript :
     local Musique = require(game.ReplicatedStorage.MusiqueCouches)
     local m = Musique.new({{ harmonie = "rbxassetid://…", basse = "rbxassetid://…", rythme = "rbxassetid://…" }})
     m:Jouer()
     -- quand un ennemi attaque le joueur : m:Etat("combat")
     -- quand le combat est fini depuis quelques secondes : m:Etat("exploration")
     -- dans un port ou un menu : m:Etat("calme")
Les trois pistes ont exactement la même longueur et partent ensemble : elles restent calées.
Volumes par état (harmonie, basse, rythme) : calme {ETATS['calme']}, exploration {ETATS['exploration']}, combat {ETATS['combat']}.
Fondus : {a.fondu_combat:g} s vers le combat, {a.fondu_retour:g} s pour en revenir.
"""
    open(os.path.join(a.dossier, "NOTICE.txt"), "w").write(notice)

    rapport = {"duree_boucle_s": round(duree, 3), "erreur_somme": erreur,
               "part_energie": {k: round(v / sum(energie.values()), 3) for k, v in energie.items()},
               "saut_jointure": {k: round(boucle_propre(v, 0), 4) for k, v in pistes.items()}}
    print(f"Pistes calées : somme = musique d'origine à {erreur:.1e} près ; boucle de {duree:.2f} s.")
    print("Part de chaque piste : " + ", ".join(f"{k} {v*100:.0f} %" for k, v in rapport["part_energie"].items()))

    if not a.sans_ecoute:
        sys.path.insert(0, ICI)
        import ecouter
        print("L'oreille écoute chaque état…", flush=True)
        notes = {}
        cibles = {"calme": "calm", "exploration": "adventure", "combat": "epic battle music, drums"}
        intens = {}
        for etat, f in apercus.items():
            dsc = cibles[etat] if etat == "combat" else (a.description or "music") + ", " + cibles[etat]
            R = ecouter.analyser(f, description=dsc, type_="musique",
                                 boucle=True, bpm=a.bpm)
            notes[etat] = round(R["avis"]["note"])
            y = mix(pistes, ETATS[etat])
            import librosa
            on = librosa.onset.onset_strength(y=y.mean(1), sr=SR)
            intens[etat] = (float(np.sqrt((y ** 2).mean())), float(on.mean()))
            print(f"  {etat} : {notes[etat]}/100 ({R['avis']['verdict']})", flush=True)
        r = [intens[e] for e in ("calme", "exploration", "combat")]
        monte = r[0][0] < r[1][0] < r[2][0] and r[0][1] < r[1][1] < r[2][1]
        rapport["notes_oreille"] = notes
        rapport["intensite_monte"] = monte
        print("Intensité (volume, attaques) : " + " < ".join(f"{e} {v[0]:.3f}/{v[1]:.2f}" for e, v in zip(("calme", "exploration", "combat"), r))
              + ("  -> monte bien d'un état à l'autre" if monte else "  -> ATTENTION : les états ne montent pas assez"))
    json.dump(rapport, open(os.path.join(a.dossier, "rapport.json"), "w"), indent=1, ensure_ascii=False)
    print(f"Fichiers dans {a.dossier}/ : piste_*.ogg (pour Roblox), etat_*.mp3 et apercu_transitions.mp3 (à écouter), "
          "MusiqueCouches.lua, NOTICE.txt")


if __name__ == "__main__":
    main()
