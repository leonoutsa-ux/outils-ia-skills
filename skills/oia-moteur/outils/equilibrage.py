#!/usr/bin/env python3
"""Équilibrage : simule les combats des fruits (ou armes) contre les boss et signale ce qui est trop fort ou trop faible.

  equilibrage.py fruits.csv --boss boss.csv
  equilibrage.py FruitsConfig.luau --boss boss.csv        # lit directement le code du jeu (fruit({...}) et ab("Z", ...))
  equilibrage.py fruits.json --duree 60 --energie 100 --regen 8
  equilibrage.py --modele modele_fruits.csv               # écrit un tableau vide à remplir

Tableau des techniques (une ligne par technique), colonnes (noms français ou ceux du jeu) :
  fruit, rarete, touche, nom, degats (BaseDamage/Damage), coups (Hits), intervalle (HitInterval/Interval),
  delai (Delay), recharge (Cooldown), energie (EnergyCost/Energy), statut (StatusEffect/Status), rayon, portee
Tableau des boss : nom, pv, [degats, recharge]  (degats/recharge = ce que le boss inflige au joueur)

Ce que l'outil calcule, pour chaque fruit :
  - un combat de --duree secondes : il lance à chaque instant la technique prête qui fait le plus de dégâts,
    en payant l'énergie (réserve --energie, regain --regen par seconde), sans lancer deux techniques en même temps ;
  - dégâts par seconde (DPS), dégâts des 5 premières secondes (rafale), temps pour tuer chaque boss ;
  - par technique : dégâts par coup lancé, par seconde de recharge, par point d'énergie.
Puis il compare chaque fruit à la courbe attendue pour sa rareté (Commun < Rare < Épique < Légendaire < Mythique)
et signale : trop fort / trop faible pour sa rareté, technique hors norme, contrôle enchaînable (étourdir plus souvent
que la recharge ne le permet), et l'ordre des raretés cassé. Rapport texte + image + tableau CSV des résultats.
"""
import argparse, csv, json, math, os, re, statistics, sys

RARETES = ["commun", "rare", "epique", "legendaire", "mythique"]
# écart de puissance attendu entre deux raretés voisines (DPS) : réglable avec --pas-rarete
ALIAS = {
    "fruit": ["fruit", "id", "arme", "fruitid"], "rarete": ["rarete", "rarity", "rareté"],
    "touche": ["touche", "key"], "nom": ["nom", "name", "technique"],
    "degats": ["degats", "dégâts", "basedamage", "damage", "dmg"], "coups": ["coups", "hits"],
    "intervalle": ["intervalle", "hitinterval", "interval"], "delai": ["delai", "délai", "delay"],
    "recharge": ["recharge", "cooldown", "cd"], "energie": ["energie", "énergie", "energycost", "energy"],
    "statut": ["statut", "statuseffect", "status"], "rayon": ["rayon", "radius"], "portee": ["portee", "portée", "range"],
    "pv": ["pv", "hp", "health", "vie"],
}
# bonus de dégâts approximatif des effets d'état (dégâts sur la durée ou coups gratuits pendant le contrôle)
BONUS_STATUT = {"burn": 0.15, "poison": 0.18, "stun": 0.10, "freeze": 0.12, "knockup": 0.08, "grab": 0.10,
                "pull": 0.05, "slow": 0.04}
CONTROLE = {"stun", "freeze", "grab", "knockup"}


def sans_accent(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn").lower().strip()


def champ(ligne, cle, defaut=None):
    for a in ALIAS[cle]:
        for k, v in ligne.items():
            if sans_accent(k) == sans_accent(a) and v not in (None, ""):
                return v
    return defaut


def nombre(v, d=0.0):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return d


def lire_luau(texte):
    """Lit fruit({ Id = ..., Rarity = ..., Abilities = { ab("Z", "Nom", "Desc", "Forme", { Damage = ... }) } })."""
    lignes = []
    blocs = re.split(r"\bfruit\s*\(\s*\{", texte)
    for bloc in blocs[1:]:
        fid = re.search(r'\bId\s*=\s*"([^"]+)"', bloc)
        rar = re.search(r'\bRarity\s*=\s*"([^"]+)"', bloc)
        for m in re.finditer(r'\bab\(\s*"([^"]+)"\s*,\s*"([^"]*)"\s*,\s*"(?:[^"\\]|\\.)*"\s*,\s*"([^"]*)"\s*,\s*\{([^}]*)\}', bloc):
            prm = dict(re.findall(r'(\w+)\s*=\s*("?[^,"]*"?)', m.group(4)))
            prm = {k: v.strip('"') for k, v in prm.items()}
            ligne = {"fruit": fid.group(1) if fid else "?", "rarete": rar.group(1) if rar else "", "touche": m.group(1),
                     "nom": m.group(2)}
            ligne.update(prm)
            lignes.append(ligne)
    return lignes


def lire_table(chemin):
    ext = os.path.splitext(chemin)[1].lower()
    with open(chemin, encoding="utf-8-sig") as f:
        texte = f.read()
    if ext in (".lua", ".luau", ".txt") and "ab(" in texte:
        return lire_luau(texte)
    if ext == ".json":
        d = json.loads(texte)
        if isinstance(d, dict):   # { "Bombe": { "Rarity": .., "Abilities": { "Z": {...} } } }
            out = []
            for fid, f in d.items():
                for touche, t in (f.get("Abilities") or {}).items():
                    l = {"fruit": f.get("Id", fid), "rarete": f.get("Rarity", ""), "touche": touche}
                    l.update(t); out.append(l)
            return out
        return d
    sep = ";" if texte.count(";") > texte.count(",") else ","
    return list(csv.DictReader(texte.splitlines(), delimiter=sep))


def techniques(lignes):
    fruits = {}
    for l in lignes:
        fid = champ(l, "fruit", "?")
        t = {"touche": champ(l, "touche", "?"), "nom": champ(l, "nom", ""),
             "degats": nombre(champ(l, "degats")), "coups": max(1, nombre(champ(l, "coups"), 1)),
             "intervalle": nombre(champ(l, "intervalle"), 0.0), "delai": nombre(champ(l, "delai"), 0.0),
             "recharge": max(0.1, nombre(champ(l, "recharge"), 1.0)), "energie": nombre(champ(l, "energie"), 0.0),
             "statut": sans_accent(champ(l, "statut", "") or "")}
        t["lancer"] = t["delai"] + (t["coups"] - 1) * t["intervalle"] + 0.25          # temps où le joueur est occupé
        t["total"] = t["degats"] * t["coups"] * (1 + BONUS_STATUT.get(t["statut"], 0))
        f = fruits.setdefault(fid, {"rarete": sans_accent(champ(l, "rarete", "") or ""), "tech": []})
        f["tech"].append(t)
    return fruits


def combat(tech, duree, energie_max, regen):
    """Combat simulé au dixième de seconde. Rend (dégâts par seconde, dégâts des 5 premières s, journal de lancers)."""
    pret = {i: 0.0 for i in range(len(tech))}
    en, libre, t, total, rafale, lancers = energie_max, 0.0, 0.0, 0.0, 0.0, []
    pas = 0.1
    while t < duree:
        en = min(energie_max, en + regen * pas)
        if t >= libre:
            dispo = [i for i, x in enumerate(tech) if pret[i] <= t and x["energie"] <= en]
            if dispo:
                i = max(dispo, key=lambda k: tech[k]["total"])
                x = tech[i]
                en -= x["energie"]; pret[i] = t + x["recharge"]; libre = t + x["lancer"]
                total += x["total"]; lancers.append((round(t, 1), x["touche"]))
                if t < 5:
                    rafale += x["total"]
        t += pas
    return total / duree, rafale, lancers


def mediane(v):
    return statistics.median(v) if v else 0.0


def analyser(fruits, boss, a):
    res = {}
    for fid, f in fruits.items():
        dps, rafale, lancers = combat(f["tech"], a.duree, a.energie, a.regen)
        r = {"fruit": fid, "rarete": f["rarete"], "dps": dps, "rafale": rafale, "lancers": len(lancers), "tech": f["tech"]}
        for b in boss:
            r["ttk_" + b["nom"]] = b["pv"] / dps if dps > 0 else float("inf")
        res[fid] = r
    # courbe attendue : médiane de tous les fruits, ramenée à chaque rareté par un pas géométrique
    tous = [r["dps"] for r in res.values() if r["dps"] > 0]
    rangs = {r: RARETES.index(r) for r in RARETES}
    connus = [r for r in res.values() if r["rarete"] in rangs]
    if connus:
        # ajuste le centre pour que la médiane des « ratios au rang » vaille 1
        ratios = [r["dps"] / (a.pas_rarete ** rangs[r["rarete"]]) for r in connus]
        centre = mediane(ratios)
    else:
        centre = mediane(tous)
    alertes = []
    for r in res.values():
        attendu = centre * (a.pas_rarete ** rangs.get(r["rarete"], 2))
        r["attendu"] = attendu
        r["ecart"] = r["dps"] / attendu - 1 if attendu else 0
        if r["ecart"] > a.tolerance:
            alertes.append(("TROP FORT", r["fruit"], f"DPS {r['dps']:.0f} pour {attendu:.0f} attendu en {r['rarete'] or '?'} (+{r['ecart']*100:.0f} %)"))
        elif r["ecart"] < -a.tolerance:
            alertes.append(("TROP FAIBLE", r["fruit"], f"DPS {r['dps']:.0f} pour {attendu:.0f} attendu en {r['rarete'] or '?'} ({r['ecart']*100:.0f} %)"))
    # techniques hors norme, comparées à toutes les techniques de la même touche
    par_touche = {}
    for r in res.values():
        for t in r["tech"]:
            t["par_s"] = t["total"] / t["recharge"]
            # ramenée à la rareté Épique, pour comparer un Commun et un Mythique à égalité
            t["par_s_norm"] = t["par_s"] / (a.pas_rarete ** (rangs.get(r["rarete"], 2) - 2))
            t["par_en"] = t["total"] / t["energie"] if t["energie"] > 0 else None
            par_touche.setdefault(t["touche"], []).append(t["par_s_norm"])
    for r in res.values():
        for t in r["tech"]:
            m = mediane(par_touche[t["touche"]])
            n = len(par_touche[t["touche"]])
            if n >= 4 and m > 0 and t["par_s_norm"] > m * (1 + 2 * a.tolerance):
                alertes.append(("TECHNIQUE FORTE", r["fruit"], f"{t['touche']} {t['nom']} : {t['par_s']:.0f} dégâts par seconde de recharge, la médiane des {t['touche']} est {m:.0f} (ramenée à sa rareté : {m * a.pas_rarete ** (rangs.get(r['rarete'], 2) - 2):.0f})"))
            if n >= 4 and m > 0 and t["par_s_norm"] < m * (1 - 1.6 * a.tolerance) and t["degats"] > 0:
                alertes.append(("TECHNIQUE FAIBLE", r["fruit"], f"{t['touche']} {t['nom']} : {t['par_s']:.0f} dégâts par seconde de recharge, la médiane des {t['touche']} est {m:.0f}"))
            if t["energie"] == 0 and t["total"] > 0 and any(x["energie"] > 0 for x in r["tech"]):
                alertes.append(("SANS COÛT", r["fruit"], f"{t['touche']} {t['nom']} ne coûte pas d'énergie"))
        ctrl = [t for t in r["tech"] if t["statut"] in CONTROLE]
        if len(ctrl) >= 2:
            cycle = min(t["recharge"] for t in ctrl)
            couverture = sum(a.duree_controle / t["recharge"] for t in ctrl)
            if couverture >= 0.8:
                alertes.append(("CONTRÔLE ENCHAÎNABLE", r["fruit"], f"{len(ctrl)} techniques qui immobilisent : la cible peut rester bloquée {couverture*100:.0f} % du temps (recharge la plus courte {cycle:.1f} s)"))
    # ordre des raretés
    for i in range(len(RARETES) - 1):
        bas = [r["dps"] for r in res.values() if r["rarete"] == RARETES[i]]
        haut = [r["dps"] for r in res.values() if r["rarete"] == RARETES[i + 1]]
        if bas and haut and mediane(bas) >= mediane(haut):
            alertes.append(("ORDRE DES RARETÉS", RARETES[i] + " / " + RARETES[i + 1],
                            f"la médiane {RARETES[i]} ({mediane(bas):.0f}) dépasse ou égale la médiane {RARETES[i+1]} ({mediane(haut):.0f})"))
    for b in boss:
        vals = [r["ttk_" + b["nom"]] for r in res.values() if r["dps"] > 0]
        if vals:
            m = mediane(vals)
            if b.get("cible") and not (b["cible"] * 0.6 <= m <= b["cible"] * 1.6):
                alertes.append(("BOSS", b["nom"], f"tué en {m:.0f} s en moyenne pour {b['cible']:.0f} s voulus"))
            if b.get("degats") and b.get("recharge"):
                b["dps"] = b["degats"] / b["recharge"]
    return res, alertes


def image(res, chemin):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rs = sorted(res.values(), key=lambda r: (RARETES.index(r["rarete"]) if r["rarete"] in RARETES else 9, r["dps"]))
    coul = {"commun": "#9aa0a6", "rare": "#3b82f6", "epique": "#a855f7", "legendaire": "#f59e0b", "mythique": "#ef4444"}
    fig, ax = plt.subplots(figsize=(max(8, len(rs) * 0.32), 5))
    x = range(len(rs))
    ax.bar(x, [r["dps"] for r in rs], color=[coul.get(r["rarete"], "#555") for r in rs])
    ax.plot(x, [r["attendu"] for r in rs], "k_", markersize=14, label="attendu pour la rareté")
    ax.set_xticks(list(x)); ax.set_xticklabels([r["fruit"] for r in rs], rotation=70, fontsize=8)
    ax.set_ylabel("dégâts par seconde (combat simulé)"); ax.legend(loc="upper left")
    ax.set_title("Puissance des fruits par rareté (gris Commun, bleu Rare, violet Épique, or Légendaire, rouge Mythique)", fontsize=9)
    fig.tight_layout(); fig.savefig(chemin, dpi=110); plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("table", nargs="?", help=".csv, .json ou code Luau (FruitsConfig)")
    p.add_argument("--boss", help="tableau des boss : nom, pv [, degats, recharge, cible = secondes voulues pour le tuer]")
    p.add_argument("--duree", type=float, default=60, help="durée du combat simulé (s)")
    p.add_argument("--energie", type=float, default=100, help="réserve d'énergie")
    p.add_argument("--regen", type=float, default=8, help="énergie regagnée par seconde")
    p.add_argument("--tolerance", type=float, default=0.30, help="écart permis avant alerte (0,30 = 30 %%)")
    p.add_argument("--pas-rarete", type=float, default=1.18, help="puissance en plus d'une rareté à la suivante (1,18 = +18 %%)")
    p.add_argument("--duree-controle", type=float, default=1.5, help="durée moyenne d'un étourdissement (s)")
    p.add_argument("--dossier", default="equilibrage", help="où écrire rapport, image et résultats")
    p.add_argument("--modele", help="écrit un tableau vide à remplir et s'arrête")
    p.add_argument("--json", action="store_true", help="sort aussi les alertes en JSON")
    a = p.parse_args()
    if a.modele:
        with open(a.modele, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fruit", "rarete", "touche", "nom", "degats", "coups", "intervalle", "delai", "recharge", "energie", "statut"])
            w.writerow(["Bombe", "Commun", "V", "Bouquet Final", 60, 4, 0.22, 0.6, 17, 54, "Burn"])
        print("Tableau à remplir :", a.modele); return
    if not a.table:
        p.error("donner un tableau (ou --modele)")
    fruits = techniques(lire_table(a.table))
    boss = []
    if a.boss:
        for l in lire_table(a.boss):
            boss.append({"nom": l.get("nom") or l.get("name"), "pv": nombre(champ(l, "pv")),
                         "degats": nombre(l.get("degats")), "recharge": nombre(l.get("recharge")),
                         "cible": nombre(l.get("cible"))})
    res, alertes = analyser(fruits, boss, a)
    os.makedirs(a.dossier, exist_ok=True)
    try:
        image(res, os.path.join(a.dossier, "puissance.png"))
    except ImportError:
        print("(image sautée : matplotlib absent)")
    with open(os.path.join(a.dossier, "resultats.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["fruit", "rarete", "dps", "attendu", "ecart_%", "rafale_5s"] + ["ttk_" + b["nom"] for b in boss])
        for r in sorted(res.values(), key=lambda r: -r["dps"]):
            w.writerow([r["fruit"], r["rarete"], round(r["dps"], 1), round(r["attendu"], 1), round(r["ecart"] * 100),
                        round(r["rafale"])] + [round(r["ttk_" + b["nom"]], 1) for b in boss])
    lignes = [f"Équilibrage : {len(res)} fruits, {sum(len(f['tech']) for f in fruits.values())} techniques, "
              f"combat simulé de {a.duree:.0f} s (énergie {a.energie:.0f}, +{a.regen:.0f}/s)", ""]
    lignes.append(f"{'fruit':<14}{'rareté':<12}{'DPS':>6}{'attendu':>9}{'écart':>8}{'rafale 5 s':>12}" +
                  "".join(f"{'tue ' + b['nom']:>16}" for b in boss))
    for r in sorted(res.values(), key=lambda r: -r["dps"]):
        lignes.append(f"{r['fruit']:<14}{r['rarete']:<12}{r['dps']:>6.0f}{r['attendu']:>9.0f}{r['ecart']*100:>7.0f}%{r['rafale']:>12.0f}" +
                      "".join(f"{r['ttk_' + b['nom']]:>15.0f}s" for b in boss))
    lignes += ["", f"À regarder ({len(alertes)}) :" if alertes else "Rien d'anormal."]
    for k, q, t in alertes:
        lignes.append(f"  - {k} : {q} : {t}")
    rapport = "\n".join(lignes)
    open(os.path.join(a.dossier, "rapport.txt"), "w", encoding="utf-8").write(rapport + "\n")
    print(rapport)
    print(f"\nImage : {a.dossier}/puissance.png   Tableau : {a.dossier}/resultats.csv")
    if a.json:
        json.dump([{"type": k, "quoi": q, "detail": t} for k, q, t in alertes],
                  open(os.path.join(a.dossier, "alertes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
