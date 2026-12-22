#!/usr/bin/env python3
"""Traducteur du jeu : sort les textes d'un jeu Roblox (scripts Luau, configs, listes) et les traduit en anglais,
espagnol et portugais en gardant le ton pirate et les noms propres. Sortie : un tableau de traduction Roblox
(LocalizationTable, CSV) prêt à importer dans Studio.

  traducteur.py FruitsConfig.lua                       # -> traductions/LocalizationTable.csv + rapport.txt
  traducteur.py dossier_du_jeu/ --langues en,es,pt,de  # tous les .lua/.luau/.json/.md/.txt du dossier
  traducteur.py textes.txt --garder "Croc-de-Fer,Grand Cap"   # noms à ne jamais traduire
  traducteur.py ancien.csv                             # complète un tableau Roblox existant (langues manquantes)
  traducteur.py ... --verifier                         # retraduit vers le français et note chaque ligne (plus lent)
  traducteur.py --extraire-seulement FruitsConfig.lua  # montre les textes trouvés, sans traduire

Le modèle : Qwen3-4B Instruct 2507 (Apache 2.0), sur l'ordi, sans internet ni clé. Les traductions déjà faites
sont gardées dans un cache : relancer ne refait que les textes nouveaux ou changés.
Glossaire : glossaire.csv (colonnes fr,en,es,pt ; une case vide = ne pas traduire) à côté de ce script ou --glossaire.
"""
import argparse, csv, hashlib, json, os, re, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))
_M = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/traduction/"
MODELES = {"fort": _M + "qwen3-8b-q4_k_m.gguf",                    # Qwen3-8B, Apache 2.0
           "rapide": _M + "qwen3-4b-instruct-2507-q4_k_m.gguf"}    # Qwen3-4B 2507, Apache 2.0
PY_LLM = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/venv-llm/bin/python"
CACHE = os.path.expanduser("~/.cache/oia_traducteur.json")
NOMS_LANGUES = {"en": "anglais", "es": "espagnol", "pt": "portugais (Brésil)", "de": "allemand", "it": "italien",
                "fr": "français", "ru": "russe", "tr": "turc", "id": "indonésien", "ja": "japonais", "ko": "coréen",
                "zh-hans": "chinois simplifié", "th": "thaï", "pl": "polonais", "vi": "vietnamien", "ar": "arabe"}
# Noms propres gardés tels quels dans toutes les langues (le glossaire peut en ajouter)
GARDER = ["Ruin Seas", "Roblox", "Robux"]
# Glossaire de base : termes du jeu traduits toujours de la même façon (ton pirate)
GLOSSAIRE_BASE = {
    "Volonté des Rois": {"en": "Will of Kings", "es": "Voluntad de los Reyes", "pt": "Vontade dos Reis"},
    "Volonté de l'Observation": {"en": "Will of Observation", "es": "Voluntad de Observación", "pt": "Vontade da Observação"},
    "Volonté de l'Armement": {"en": "Will of Armament", "es": "Voluntad de Armadura", "pt": "Vontade do Armamento"},
    "prime": {"en": "bounty", "es": "recompensa", "pt": "recompensa"},
    "équipage": {"en": "crew", "es": "tripulación", "pt": "tripulação"},
    "capitaine": {"en": "captain", "es": "capitán", "pt": "capitão"},
    "navire": {"en": "ship", "es": "barco", "pt": "navio"},
    "cible": {"en": "target", "es": "objetivo", "pt": "o alvo (masculin : « do alvo », « ao alvo »)"},
    "en éventail": {"en": "in a fan", "es": "en abanico", "pt": "em leque"},
    "crocs": {"en": "fangs", "es": "colmillos", "pt": "presas"},
    "Tempête": {"en": "Storm", "es": "Tormenta", "pt": "Tempestade"},
    "poudre": {"en": "gunpowder", "es": "pólvora", "pt": "pólvora"},
}
CLES_TEXTE = r"(?:Name|DisplayName|ShortName|Title|Titre|Nom|Desc|Description|PassiveDesc|Text|Texte|Message|Tooltip|Hint|Label|Subtitle|Dialogue|Dialog|Line|Quest|Objective|Reward|Prompt|ActionText|ObjectText)"


# ---------------------------------------------------------------- extraction
def est_texte(s):
    s = s.strip()
    if len(s) < 2 or not re.search(r"[A-Za-zÀ-ÿ]", s):
        return False
    if re.fullmatch(r"[\w./:-]+", s) and (" " not in s) and (s.islower() or s.isupper() or "_" in s or "/" in s or "." in s):
        return False                                   # identifiant, chemin, nom d'animation…
    if re.match(r"^(rbxasset|rbxassetid|http|https)://", s):
        return False
    return True


def ligne_de(texte, pos):
    return texte.count("\n", 0, pos) + 1


def extraire_luau(chemin):
    src = open(chemin, encoding="utf-8", errors="replace").read()
    base = os.path.splitext(os.path.basename(chemin))[0]
    sortie, vus = [], set()
    chaine = r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\''
    contexte_id = []
    for m in re.finditer(r'\bId\s*=\s*"([^"]+)"', src):
        contexte_id.append((m.start(), m.group(1)))

    def id_avant(pos):
        cur = ""
        for p, i in contexte_id:
            if p <= pos:
                cur = i
        return cur

    def ajoute(t, pos, champ):
        t = t.encode().decode("unicode_escape").encode("latin-1").decode("utf-8") if "\\" in t else t
        if not est_texte(t):
            return
        ident = id_avant(pos)
        cle = ".".join(x for x in [base, ident, champ] if x)
        k = cle
        n = 2
        while k in vus:
            k = f"{cle}.{n}"; n += 1
        vus.add(k)
        sortie.append({"cle": k, "source": t, "contexte": f"{os.path.basename(chemin)}:{ligne_de(src, pos)}", "champ": champ})

    # 1. ab("Z", "Nom", "Desc", ...)  — attaques
    for m in re.finditer(r'\bab\s*\(\s*"(\w+)"\s*,\s*"((?:[^"\\\n]|\\.)*)"\s*,\s*"((?:[^"\\\n]|\\.)*)"', src):
        ajoute(m.group(2), m.start(2), f"{m.group(1)}.Nom")
        ajoute(m.group(3), m.start(3), f"{m.group(1)}.Desc")
    # 2. Champ = "texte"
    for m in re.finditer(r'\b([A-Za-z]*?' + CLES_TEXTE + r'(?:_?\d+)?)\s*=\s*(?:' + chaine + ')', src):
        t = m.group(2) if m.group(2) is not None else m.group(3)
        ajoute(t, m.start(2) if m.group(2) is not None else m.start(3), m.group(1))
    # 3. .Text = "…" sur des objets d'interface, et fonctions d'affichage courantes
    for m in re.finditer(r'(?:\.Text|\.PlaceholderText|notify|Notify|toast|Toast|afficher|annoncer|message)\s*(?:=|\()\s*(?:' + chaine + ')', src):
        t = m.group(1) if m.group(1) is not None else m.group(2)
        ajoute(t, m.start(1) if m.group(1) is not None else m.start(2), "Text")
    return sortie


def extraire_cle_valeur(chemin):
    """Format « Champ=valeur » (dumps de config) et JSON."""
    base = os.path.splitext(os.path.basename(chemin))[0]
    src = open(chemin, encoding="utf-8", errors="replace").read()
    sortie = []
    if chemin.endswith(".json"):
        def parcours(o, chemin_cle):
            if isinstance(o, dict):
                for k, v in o.items():
                    parcours(v, chemin_cle + [str(k)])
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    parcours(v, chemin_cle + [str(i)])
            elif isinstance(o, str) and est_texte(o) and (" " in o or re.search(CLES_TEXTE, chemin_cle[-1] if chemin_cle else "")):
                sortie.append({"cle": ".".join([base] + chemin_cle), "source": o, "contexte": os.path.basename(chemin), "champ": chemin_cle[-1] if chemin_cle else ""})
        parcours(json.load(open(chemin, encoding="utf-8")), [])
        return sortie
    for i, l in enumerate(src.splitlines(), 1):
        m = re.match(r"^\s*(" + CLES_TEXTE + r")\s*=\s*(.+?)\s*$", l)
        if m and est_texte(m.group(2)) and not m.group(2).startswith(("{", "(")):
            sortie.append({"cle": f"{base}.{m.group(1)}.{i}", "source": m.group(2).strip('"'), "contexte": f"{os.path.basename(chemin)}:{i}", "champ": m.group(1)})
    return sortie


def extraire_texte(chemin):
    """.md / .txt : une ligne = un texte ; « Nom : description » donne deux textes ; la mise en forme est retirée."""
    base = os.path.splitext(os.path.basename(chemin))[0]
    sortie, n = [], 0
    for i, l in enumerate(open(chemin, encoding="utf-8", errors="replace").read().splitlines(), 1):
        t = l.strip()
        if not t or t.startswith(("---", "|", "```")):
            continue
        t = re.sub(r"^#+\s*", "", t)
        t = re.sub(r"^[-*+]\s+", "", t)
        t = re.sub(r"^\d+\.\s+", "", t)
        t = t.replace("**", "").replace("__", "").replace("`", "")
        if not est_texte(t):
            continue
        morceaux = [t]
        m = re.match(r"^(?:Coup de base|Passif|Idée|Ultime|Éveil)\s*:\s*(.+)$", t)
        if m:
            morceaux = [m.group(1).strip()]
        else:
            m = re.match(r"^(?:[ZXCVFG]\s+)?([^:]{2,48}?)\s:\s(.+)$", t)
            if m and len(m.group(1).split()) <= 6:
                morceaux = [m.group(1).strip(), m.group(2).strip()]
        for j, mo in enumerate(morceaux):
            n += 1
            sortie.append({"cle": f"{base}.{i}" + (f".{j+1}" if len(morceaux) > 1 else ""), "source": mo,
                           "contexte": f"{os.path.basename(chemin)}:{i}", "champ": "Nom" if (len(morceaux) > 1 and j == 0) else "Texte"})
    return sortie


def lire_table_roblox(chemin):
    lignes = list(csv.DictReader(open(chemin, encoding="utf-8-sig")))
    return [{"cle": r.get("Key", ""), "source": r.get("Source", ""), "contexte": r.get("Context", ""),
             "exemple": r.get("Example", ""), "deja": {k: v for k, v in r.items() if k not in ("Key", "Source", "Context", "Example") and v},
             "champ": ""} for r in lignes if r.get("Source")]


def extraire(chemins):
    tout = []
    for c in chemins:
        fichiers = [c]
        if os.path.isdir(c):
            fichiers = sorted(os.path.join(r, f) for r, _, fs in os.walk(c) for f in fs
                              if f.lower().endswith((".lua", ".luau", ".json", ".md", ".txt", ".csv")))
        for f in fichiers:
            fl = f.lower()
            if fl.endswith(".csv"):
                tout += lire_table_roblox(f)
            elif fl.endswith((".lua", ".luau")):
                tout += extraire_luau(f)
            elif fl.endswith(".json"):
                tout += extraire_cle_valeur(f)
            else:
                brut = open(f, encoding="utf-8", errors="replace").read()
                if re.search(r"^\s*" + CLES_TEXTE + r"\s*=", brut, re.M) and not fl.endswith(".md"):
                    tout += extraire_cle_valeur(f) + extraire_luau(f)
                else:
                    tout += extraire_texte(f)
    # un même texte n'est traduit qu'une fois (Roblox remplace par le texte source)
    vus, uniques = {}, []
    for e in tout:
        if e["source"] in vus:
            continue
        vus[e["source"]] = 1
        uniques.append(e)
    return uniques


# ---------------------------------------------------------------- protection des balises et noms
def proteger(texte, garder):
    jetons = []
    def rem(m):
        jetons.append(m.group(0)); return f"⟦{len(jetons)-1}⟧"
    t = re.sub(r"\{[^{}]*\}|%[-\d.]*[sdif%]|<[^<>]+>|\\n|\$\w+", rem, texte)
    for nom in sorted(garder, key=len, reverse=True):
        if nom and nom in t:
            t = t.replace(nom, f"⟦{len(jetons)}⟧"); jetons.append(nom)
    return t, jetons


def ponctuation_es(t):
    """Ajoute ¡ et ¿ d'ouverture qui manquent en espagnol."""
    morceaux_ = re.split(r"(?<=[.!?:;])\s+", t)
    out = []
    for m in morceaux_:
        for fin, debut in (("!", "¡"), ("?", "¿")):
            if m.rstrip().endswith(fin) and debut not in m:
                k = len(m) - len(m.lstrip(" \"«“-—"))
                m = m[:k] + debut + m[k:]
        out.append(m)
    return " ".join(out)


def restaurer(texte, jetons):
    for i, j in enumerate(jetons):
        texte = texte.replace(f"⟦{i}⟧", j)
    return texte


# ---------------------------------------------------------------- modèle
class Traducteur:
    def __init__(self, modele="fort", fils=4):
        from llama_cpp import Llama
        chemin = MODELES[modele] if os.path.exists(MODELES[modele]) else MODELES["rapide"]
        self.llm = Llama(model_path=chemin, n_ctx=4096, n_threads=fils, n_batch=256, verbose=False, seed=7)

    def demander(self, systeme, utilisateur, max_tokens=1500):
        r = self.llm.create_chat_completion(messages=[{"role": "system", "content": systeme + "\n/no_think"}, {"role": "user", "content": utilisateur}],
                                            temperature=0.15, top_p=0.9, max_tokens=max_tokens, repeat_penalty=1.08,
                                            response_format={"type": "json_object"})
        return r["choices"][0]["message"]["content"]


EXEMPLES = {
    "en": [("Fruit de la Bombe", "Bomb Fruit"), ("Tu poses une mine : armée en 0,6 s, elle saute dès qu'un ennemi approche.",
            "Plant a mine: armed in 0.6 s, it blows the moment a foe gets close."), ("Bouquet Final", "Grand Finale"),
           ("Gouffre d'Obscurité", "Abyss of Darkness"), ("brise-garde", "guard-breaking"), ("Lancée en cloche.", "Lobbed in an arc.")],
    "es": [("Fruit de la Bombe", "Fruta Bomba"), ("Tu poses une mine : armée en 0,6 s, elle saute dès qu'un ennemi approche.",
            "Pones una mina: armada en 0,6 s, revienta en cuanto se acerca un enemigo."), ("Bouquet Final", "Gran Final"),
           ("Gouffre d'Obscurité", "Abismo de Oscuridad"), ("brise-garde", "rompeguardias"), ("Lancée en cloche.", "Lanzada en parábola.")],
    "pt": [("Fruit de la Bombe", "Fruta da Bomba"), ("Tu poses une mine : armée en 0,6 s, elle saute dès qu'un ennemi approche.",
            "Você planta uma mina: armada em 0,6 s, ela explode assim que um inimigo chega perto."), ("Bouquet Final", "Grande Final"),
           ("Gouffre d'Obscurité", "Abismo da Escuridão"), ("brise-garde", "quebra-guarda"), ("Lancée en cloche.", "Lançada em arco.")],
}


def consigne(langue, glossaire, ton):
    nom = NOMS_LANGUES.get(langue, langue)
    g = "\n".join(f"- « {fr} » -> « {v[langue]} »" if v.get(langue) else f"- « {fr} » : à garder tel quel"
                  for fr, v in glossaire.items() if langue in v)
    ex = "\n".join(f"- « {a} » -> « {b} »" for a, b in EXEMPLES.get(langue, []))
    return (f"Tu es le traducteur officiel d'un jeu Roblox de pirates (aventure en mer, pouvoirs de fruits), joué surtout par des "
            f"ados sur téléphone. Tu traduis du français vers le {nom}.\n"
            f"Ton : {ton}\n"
            "Règles :\n"
            "1. Traduis le sens dans le contexte d'un jeu de combat, jamais mot à mot. Attention aux faux amis : « armée » = armed (prête), "
            "« cible » = target, « éventail » = en éventail (fan), « bouquet final » = le grand final d'un feu d'artifice, "
            "« brise-garde » = qui casse la garde.\n"
            "2. Les noms (attaques, fruits, lieux) restent courts et percutants, avec des majuscules comme l'original, et sonnent "
            "naturels dans la langue ; ne laisse aucun mot français dedans. « Fruit de la X » se dit comme un nom de fruit du diable "
            "dans la langue (anglais : « X Fruit »).\n"
            "3. Les jetons ⟦0⟧, ⟦1⟧… sont des noms propres ou des balises : recopie-les exactement.\n"
            "4. Longueur proche de l'original. Traduis la phrase en entier, sans rien couper ni ajouter.\n"
            "5. On tutoie le joueur (espagnol « tú », portugais du Brésil « você »).\n"
            "6. Chiffres, unités et pourcentages identiques ; décimales à la façon de la langue.\n"
            + ("Le champ « en » donne la version anglaise déjà validée : sers-t'en pour lever les doutes de sens "
               "(cible, éventail, crocs…), mais traduis depuis le français et garde le ton.\n" if langue != "en" else "")
            + "Le champ « aide » donne le texte voisin (la description d'une attaque pour son nom) : il sert à comprendre, ne le traduis pas.\n"
            f"Exemples :\n{ex}\n"
            + (f"Glossaire à respecter :\n{g}\n" if g else "")
            + 'Réponds uniquement en JSON : {"t": [{"id": <id>, "tr": "..."}]}')


def morceaux(liste, n):
    for i in range(0, len(liste), n):
        yield liste[i:i + n]


def chrf(a, b, n=6, beta=2):
    """Ressemblance de deux phrases par n-grammes de caractères (chrF, 0-100)."""
    import collections
    a, b = a.lower(), b.lower()
    p_tot = r_tot = 0.0
    k = 0
    for i in range(1, n + 1):
        ga = collections.Counter(a[j:j + i] for j in range(len(a) - i + 1))
        gb = collections.Counter(b[j:j + i] for j in range(len(b) - i + 1))
        if not ga or not gb:
            continue
        com = sum((ga & gb).values())
        p_tot += com / sum(ga.values()); r_tot += com / sum(gb.values()); k += 1
    if not k:
        return 0.0
    p, r = p_tot / k, r_tot / k
    return 0.0 if p + r == 0 else 100 * (1 + beta ** 2) * p * r / (beta ** 2 * p + r)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fichiers", nargs="+")
    p.add_argument("--langues", default="en,es,pt")
    p.add_argument("--garder", default="", help="noms propres à ne pas traduire, séparés par des virgules")
    p.add_argument("--glossaire", help="CSV fr,en,es,pt (case vide = garder tel quel)")
    p.add_argument("--ton", default="pirate, vivant et direct, comme un vieux loup de mer qui parle à son équipage ; jamais vulgaire")
    p.add_argument("--dossier", default="traductions")
    p.add_argument("--par-lot", type=int, default=8)
    p.add_argument("--verifier", action="store_true", help="retraduit vers le français et note la fidélité de chaque ligne")
    p.add_argument("--relire", action="store_true", help="relecture de chaque ligne par le modèle (plus lent)")
    p.add_argument("--extraire-seulement", action="store_true")
    p.add_argument("--modele", choices=["fort", "rapide"], default="fort", help="fort = Qwen3-8B (meilleur, ~2x plus lent), rapide = Qwen3-4B")
    p.add_argument("--max", type=int, default=0, help="ne traduit que les N premiers textes (essai)")
    a = p.parse_args()

    textes = extraire(a.fichiers)
    if a.max:
        textes = textes[:a.max]
    if a.extraire_seulement:
        for e in textes:
            print(f"{e['cle']:<40} {e['source']}")
        print(f"\n{len(textes)} textes trouvés.")
        return
    if not textes:
        sys.exit("Aucun texte à traduire trouvé.")
    try:
        import llama_cpp  # noqa
    except ImportError:
        if os.path.exists(PY_LLM) and sys.executable != PY_LLM:
            os.execv(PY_LLM, [PY_LLM, os.path.abspath(__file__)] + sys.argv[1:])
        sys.exit("Le moteur du traducteur n'est pas installé : relance installer.sh.")

    langues = [l.strip() for l in a.langues.split(",") if l.strip()]
    if "en" in langues:
        langues = ["en"] + [l for l in langues if l != "en"]
    garder = GARDER + [g.strip() for g in a.garder.split(",") if g.strip()]
    glossaire = dict(GLOSSAIRE_BASE)
    gfile = a.glossaire or os.path.join(ICI, "glossaire.csv")
    if os.path.exists(gfile):
        for r in csv.DictReader(open(gfile, encoding="utf-8-sig")):
            fr = (r.get("fr") or "").strip()
            if not fr:
                continue
            if all(not (r.get(l) or "").strip() for l in langues):
                garder.append(fr)
            else:
                glossaire[fr] = {l: (r.get(l) or "").strip() for l in langues}
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    consignes = {l: consigne(l, glossaire, a.ton) + f"\n(modèle {a.modele})" for l in langues}
    empreintes = {l: hashlib.sha1(consignes[l].encode()).hexdigest()[:10] for l in langues}
    # texte voisin (nom <-> description d'une même attaque) pour aider le sens
    for i, e in enumerate(textes):
        e["id"] = i
        e["trad"] = dict(e.get("deja", {}))
        prefixe = e["cle"].rsplit(".", 1)[0]
        voisins = [x["source"] for x in textes[max(0, i - 1):i + 2] if x is not e and x["cle"].rsplit(".", 1)[0] == prefixe]
        if not voisins and i + 1 < len(textes) and e.get("champ") in ("Nom", "Name"):
            voisins = [textes[i + 1]["source"]]
        e["aide"] = voisins[0][:160] if voisins else ""
        for l in langues:
            c = cache.get(empreintes[l] + "|" + e["source"])
            if not e["trad"].get(l) and c:
                e["trad"][l] = c
    a_faire = {l: [e for e in textes if not e["trad"].get(l)] for l in langues}
    total = sum(len(v) for v in a_faire.values())
    print(f"{len(textes)} textes vers {', '.join(langues)} : {total} traductions à faire, le reste vient du cache.")
    debut = time.time()
    besoin_relecture = a.relire and any(not cache.get("relu|" + empreintes[l] + "|" + e["source"]) for l in langues for e in textes)
    moteur = Traducteur(a.modele) if total or a.verifier or besoin_relecture else None
    fait = 0
    corriges = []
    prot = {e["id"]: proteger(e["source"], garder) for e in textes}
    for l in langues:
        for lot in morceaux(a_faire[l], a.par_lot):
            reste = list(lot)
            for essai in range(3):
                demande = json.dumps([dict({"id": e["id"], "fr": prot[e["id"]][0], "type": e.get("champ") or "", "aide": e["aide"]},
                                           **({"en": proteger(e["trad"]["en"], garder)[0]} if l != "en" and e["trad"].get("en") else {}))
                                      for e in reste], ensure_ascii=False)
                try:
                    budget = 80 + sum(len(prot[e["id"]][0]) for e in reste) * 2 // 3 + 25 * len(reste)
                    rep = json.loads(moteur.demander(consignes[l], demande, max_tokens=min(1500, budget)))
                except (json.JSONDecodeError, KeyError, TypeError):
                    continue
                lignes = rep.get("t", []) if isinstance(rep, dict) else rep
                for r in lignes if isinstance(lignes, list) else []:
                    i = r.get("id") if isinstance(r, dict) else None
                    if i not in prot:
                        continue
                    v = str(r.get("tr") or "").strip().strip("«»\"").strip()
                    if not v or not all(f"⟦{k}⟧" in v for k in range(len(prot[i][1]))):
                        continue                                  # vide ou jeton perdu : on refera
                    textes[i]["trad"][l] = restaurer(v, prot[i][1])
                    cache[empreintes[l] + "|" + textes[i]["source"]] = textes[i]["trad"][l]
                reste = [e for e in reste if not e["trad"].get(l)]
                if not reste:
                    break
            fait += len(lot)
            print(f"  {l} {fait}/{total} ({time.time() - debut:.0f} s)", flush=True)
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(cache, open(CACHE, "w"), ensure_ascii=False)

    # relecture : le modèle relit chaque traduction à côté du français et corrige les contresens
    if a.relire and moteur is not None:
        print("Relecture…", flush=True)
        for l in langues:
            nom = NOMS_LANGUES.get(l, l)
            sys_r = (f"Tu es relecteur pour la version {nom} d'un jeu Roblox de pirates. Pour chaque ligne, compare la traduction "
                     "au français. Corrige seulement les vraies fautes : contresens, mot inventé ou qui n'existe pas, mot français "
                     "resté, faute d'accord ou de genre, phrase coupée, nom d'attaque qui sonne faux. Garde les jetons ⟦0⟧ et le reste "
                     "tel quel. « aide » est le texte voisin, pour le contexte.\n"
                     'Réponds uniquement en JSON : {"t": [{"id": <id>, "ok": true}] } ou {"id": <id>, "ok": false, "corr": "..."} par ligne.')
            relus = [e for e in textes if e["trad"].get(l) and not cache.get("relu|" + empreintes[l] + "|" + e["source"])]
            for lot in morceaux(relus, 8):
                dem = json.dumps([{"id": e["id"], "fr": prot[e["id"]][0], "tr": proteger(e["trad"][l], garder)[0],
                                   "aide": e["aide"]} for e in lot], ensure_ascii=False)
                try:
                    rep = json.loads(moteur.demander(sys_r, dem))
                except Exception:
                    continue
                for r in rep.get("t", []) if isinstance(rep, dict) else []:
                    i = r.get("id") if isinstance(r, dict) else None
                    if i not in prot:
                        continue
                    c = str(r.get("corr") or "").strip().strip("«»\"").strip()
                    if r.get("ok") is False and c and all(f"⟦{k}⟧" in c for k in range(len(prot[i][1]))):
                        avant = textes[i]["trad"][l]
                        textes[i]["trad"][l] = restaurer(c, prot[i][1])
                        if textes[i]["trad"][l] != avant:
                            corriges.append((textes[i]["cle"], l, avant, textes[i]["trad"][l]))
                    cache["relu|" + empreintes[l] + "|" + textes[i]["source"]] = 1
                    cache[empreintes[l] + "|" + textes[i]["source"]] = textes[i]["trad"][l]
                json.dump(cache, open(CACHE, "w"), ensure_ascii=False)
            print(f"  {l} relu ({time.time() - debut:.0f} s)", flush=True)

    # contrôles
    alertes = []
    for e in textes:
        for l in langues:
            v = e["trad"].get(l, "")
            if not v:
                alertes.append((e["cle"], l, "pas traduit")); continue
            if v.strip() == e["source"].strip() and len(e["source"].split()) > 1 and l != "fr":
                alertes.append((e["cle"], l, "identique au français"))
            r = len(v) / max(1, len(e["source"]))
            if len(e["source"]) > 12 and (r > 1.6 or r < 0.45):
                alertes.append((e["cle"], l, f"longueur ×{r:.1f} (peut déborder du bouton)" if r > 1 else f"longueur ×{r:.1f} (trop court ?)"))
            for nom in garder:
                if nom in e["source"] and nom not in v:
                    alertes.append((e["cle"], l, f"nom « {nom} » perdu"))
            for tok in re.findall(r"\{[^{}]*\}|%[-\d.]*[sdif]|<[^<>]+>", e["source"]):
                if tok not in v:
                    alertes.append((e["cle"], l, f"balise {tok} perdue"))
            for nb in re.findall(r"\d+(?:[.,]\d+)?", e["source"]):
                if nb not in v and nb.replace(",", ".") not in v and nb.replace(".", ",") not in v:
                    alertes.append((e["cle"], l, f"chiffre {nb} changé"))
    notes = {}
    if a.verifier:
        print("Vérification par retraduction…")
        sys_r = ("Tu traduis des textes de jeu vers le français, fidèlement, sans rien ajouter. "
                 "Réponds uniquement en JSON : {\"t\": [{\"id\": <id>, \"fr\": \"...\"}]}")
        t0v = time.time()
        for l in langues:
            for k, lot in enumerate(morceaux(textes, 10)):
                dem = json.dumps([{"id": e["id"], "texte": e["trad"].get(l, "")} for e in lot], ensure_ascii=False)
                budget = 80 + sum(len(e["source"]) for e in lot) * 2 // 3 + 25 * len(lot)
                try:
                    rep = json.loads(moteur.demander(sys_r, dem, max_tokens=min(1500, budget)))
                    for r in rep.get("t", []):
                        if r.get("id") in range(len(textes)):
                            notes.setdefault(r["id"], {})[l] = chrf(r.get("fr", ""), textes[r["id"]]["source"])
                except Exception:
                    pass
            print(f"  retraduction {l} faite ({time.time() - t0v:.0f} s)", flush=True)
        for i, d in notes.items():
            for l, s in d.items():
                if s < 35 and len(textes[i]["source"].split()) >= 4:
                    alertes.append((textes[i]["cle"], l, f"sens peut-être changé (fidélité {s:.0f}/100)"))

    for e in textes:
        if e["trad"].get("es"):
            e["trad"]["es"] = ponctuation_es(e["trad"]["es"])
    os.makedirs(a.dossier, exist_ok=True)
    sortie = os.path.join(a.dossier, "LocalizationTable.csv")
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Key", "Source", "Context", "Example"] + langues)
        for e in textes:
            w.writerow([e["cle"], e["source"], "", e.get("exemple", "")] + [e["trad"].get(l, "") for l in langues])
    lisible = os.path.join(a.dossier, "a_relire.md")
    with open(lisible, "w", encoding="utf-8") as f:
        f.write("| Français | " + " | ".join(NOMS_LANGUES.get(l, l) for l in langues) + " |\n|" + "---|" * (len(langues) + 1) + "\n")
        for e in textes:
            f.write("| " + e["source"].replace("|", "/") + " | " + " | ".join(e["trad"].get(l, "").replace("|", "/") for l in langues) + " |\n")
    with open(os.path.join(a.dossier, "rapport.txt"), "w", encoding="utf-8") as f:
        f.write(f"{len(textes)} textes traduits vers {', '.join(langues)} en {time.time() - debut:.0f} s.\n")
        if notes:
            moy = {l: sum(d.get(l, 0) for d in notes.values()) / max(1, len(notes)) for l in langues}
            f.write("Fidélité moyenne (retraduction vers le français, 0-100) : " + ", ".join(f"{l} {v:.0f}" for l, v in moy.items()) + "\n")
        if corriges:
            f.write(f"{len(corriges)} correction(s) faites à la relecture :\n")
            for c, l, av, ap in corriges:
                f.write(f"  {c} [{l}] « {av} » -> « {ap} »\n")
        f.write(f"{len(alertes)} point(s) à regarder :\n")
        for c, l, m in alertes:
            f.write(f"  {c} [{l}] {m}\n")
    print(open(os.path.join(a.dossier, "rapport.txt"), encoding="utf-8").read().rstrip())
    print(f"Tableau Roblox : {sortie}\nÀ relire d'un coup d'œil : {lisible}")
    print("Dans Studio : Fenêtre Localisation > Tableaux > Importer CSV, ou glisser le fichier sur un LocalizationTable.")


if __name__ == "__main__":
    main()
