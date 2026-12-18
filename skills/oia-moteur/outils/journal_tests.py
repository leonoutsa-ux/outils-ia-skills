#!/usr/bin/env python3
"""Résume un journal d'essai en Play de Roblox Studio (fenêtre Output, ou fichier de log Roblox).

  journal_tests.py sortie.txt                 -> erreurs regroupées, classées, expliquées en français
  journal_tests.py sortie.txt --ia            -> + un résumé écrit par un petit modèle local (Qwen3)
  journal_tests.py dossier_de_logs/           -> tous les .log/.txt du dossier
  journal_tests.py sortie.txt --code src/     -> montre la ligne de code fautive quand le script est fourni

Repère : erreurs, avertissements, « Infinite yield », pile d'appels (Script/Line), requêtes refusées,
données (DataStore), mémoire et images/s quand ils sont écrits. Sortie : rapport.md et rapport.json.
"""
import argparse, collections, glob, json, os, re, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))

# Motifs connus : (regex, cause en français simple, piste de correction)
CONNUS = [
    (r"attempt to index nil with '?(\w+)'?", "un objet attendu n'existe pas (nil) au moment où on lit « {0} »",
     "vérifier que l'objet existe (FindFirstChild / WaitForChild) avant de lire « {0} »"),
    (r"attempt to (?:perform arithmetic|compare).*nil", "un calcul utilise une valeur vide (nil)",
     "donner une valeur par défaut à la variable avant le calcul"),
    (r"attempt to call a nil value", "on appelle une fonction qui n'existe pas (nom mal écrit ou module pas chargé)",
     "vérifier le nom de la fonction et le require du module"),
    (r"Infinite yield possible on '([^']+)'", "le script attend un objet qui n'arrive jamais : {0}",
     "vérifier le nom et l'endroit de l'objet, ou mettre un délai à WaitForChild"),
    (r"is not a valid member of (\w+) \"([^\"]+)\"", "on cherche un enfant qui n'existe pas dans {1}",
     "vérifier le nom exact (majuscules comprises) ou attendre qu'il soit créé"),
    (r"(\S+) is not a valid member of", "on cherche « {0} » qui n'existe pas",
     "vérifier le nom exact (majuscules comprises)"),
    (r"DataStore.*(?:throttl|queue|budget|Request was throttled)", "trop de sauvegardes en peu de temps",
     "regrouper les sauvegardes (toutes les 60 s et à la sortie) au lieu de sauver à chaque action"),
    (r"DataStore|GetAsync|SetAsync|UpdateAsync", "souci de sauvegarde des données",
     "entourer l'appel d'un pcall et réessayer avec une pause"),
    (r"HTTP (\d{3})|HttpService", "requête web refusée ou en échec ({0})",
     "vérifier que HttpService est activé et l'adresse appelée"),
    (r"Remote event invocation queue exhausted|exhausted", "un RemoteEvent est envoyé sans personne pour l'écouter",
     "brancher l'écoute (OnServerEvent/OnClientEvent) avant le premier envoi"),
    (r"Animation.*(?:failed|not loaded|sanitized)|LoadAnimation", "une animation ne se charge pas",
     "vérifier que l'animation appartient au compte ou au groupe qui publie le jeu"),
    (r"Failed to load sound|Sound.*failed", "un son ne se charge pas",
     "vérifier l'identifiant du son et ses droits d'usage"),
    (r"Asset.*(?:not approved|failed to load|is not trusted)", "un objet (image, modèle) ne se charge pas",
     "vérifier qu'il est approuvé et appartient au bon compte"),
    (r"stack overflow|recursion", "une fonction s'appelle elle-même sans fin",
     "ajouter une condition d'arrêt"),
    (r"Script timeout|exhausted allowed execution time", "une boucle tourne sans pause et bloque le jeu",
     "ajouter task.wait() dans la boucle"),
    (r"Unable to cast|Expected (\w+), got (\w+)", "mauvais type de valeur passé à une fonction",
     "vérifier ce qui est passé (nombre, texte, objet)"),
    (r"(?:Not running script because|disabled)", "un script est désactivé ou ne démarre pas", "vérifier sa propriété Enabled"),
]
NIVEAUX = [("erreur", re.compile(r"\b(error|erreur|Stack Begin|attempt to|is not a valid member|failed|exception|"
                                  r"Script timeout|exhausted|stack overflow)\b", re.I)),
           ("alerte", re.compile(r"\b(warn|warning|Infinite yield|deprecated|throttl)\w*", re.I))]
HORODATE = re.compile(r"^\s*(?:\d{1,2}:\d{2}:\d{2}(?:\.\d+)?\s*(?:-\s*)?|\d{4}-\d{2}-\d{2}T[\d:.]+Z?,?[\d.]*,?\w*,?\d*\s*)")
PLACE = re.compile(r"((?:ServerScriptService|ReplicatedStorage|StarterPlayer|StarterGui|Workspace|ServerStorage|"
                   r"StarterCharacterScripts|StarterPlayerScripts|Players)[\w.]*?)(?::(\d+))|Script '([^']+)', Line (\d+)")
MESURES = re.compile(r"(\d+(?:[.,]\d+)?)\s*(MB|Mo|FPS|fps|ms)\b")


def normaliser(msg):
    m = HORODATE.sub("", msg).strip()
    m = re.sub(r"Players\.\w+", "Players.<joueur>", m)
    m = re.sub(r"0x[0-9a-fA-F]+", "#", m)
    m = re.sub(r"\d+(?:\.\d+)?", "#", m)
    m = re.sub(r"Key = \S+", "Key = #", m)
    return m[:220]


def lire(chemins):
    lignes = []
    for c in chemins:
        fichiers = [c] if os.path.isfile(c) else sorted(glob.glob(os.path.join(c, "**", "*.log"), recursive=True) +
                                                       glob.glob(os.path.join(c, "**", "*.txt"), recursive=True))
        for f in fichiers:
            with open(f, encoding="utf-8", errors="replace") as h:
                lignes += [(os.path.basename(f), i + 1, l.rstrip("\n")) for i, l in enumerate(h)]
    return lignes


def niveau(l):
    for nom, rx in NIVEAUX:
        if rx.search(l):
            return nom
    return None


def expliquer(msg):
    for rx, cause, piste in CONNUS:
        m = re.search(rx, msg, re.I)
        if m:
            g = [x or "" for x in m.groups()] + ["", ""]
            return cause.format(*g), piste.format(*g)
    return None, None


def ligne_de_code(dossier, script, num):
    if not dossier or not script:
        return None
    nom = script.split(".")[-1]
    for f in glob.glob(os.path.join(dossier, "**", nom + "*.lua*"), recursive=True):
        try:
            l = open(f, encoding="utf-8", errors="replace").read().splitlines()
            if 0 < num <= len(l):
                return f"{os.path.basename(f)}:{num}  {l[num - 1].strip()}"
        except OSError:
            pass
    return None


def analyser(lignes, dossier_code=None):
    groupes = collections.OrderedDict()
    pile_de = None
    mesures = collections.defaultdict(list)
    for fichier, num, l in lignes:
        for v, u in MESURES.findall(l):
            mesures[u.lower().replace("mo", "mb")].append(float(v.replace(",", ".")))
        if not l.strip():
            continue
        if pile_de is not None and re.search(r"Script '|Stack End|^\s*(?:ServerScriptService|ReplicatedStorage|Starter)", l):
            p = PLACE.search(l)
            if p and not groupes[pile_de]["place"]:
                groupes[pile_de]["place"] = (p.group(1) or p.group(3), int(p.group(2) or p.group(4)))
            if "Stack End" in l:
                pile_de = None
            continue
        if "Stack Begin" in l:
            continue
        n = niveau(l)
        if not n:
            pile_de = None
            continue
        cle = normaliser(l)
        g = groupes.get(cle)
        if not g:
            p = PLACE.search(l)
            cause, piste = expliquer(l)
            g = groupes[cle] = {"niveau": n, "message": HORODATE.sub("", l).strip()[:300], "fois": 0,
                                "premiere": f"{fichier}:{num}", "cause": cause, "piste": piste,
                                "place": (p.group(1) or p.group(3), int(p.group(2) or p.group(4))) if p else None}
        g["fois"] += 1
        pile_de = cle if n == "erreur" else None
    res = []
    for g in groupes.values():
        if g["place"]:
            g["code"] = ligne_de_code(dossier_code, *g["place"])
            g["place"] = f"{g['place'][0]} ligne {g['place'][1]}"
        res.append(g)
    res.sort(key=lambda g: (g["niveau"] != "erreur", -g["fois"]))
    resume_mesures = {u: {"min": min(v), "max": max(v), "moyenne": round(sum(v) / len(v), 1)} for u, v in mesures.items()}
    return res, resume_mesures


def resume_ia(groupes):
    """Résumé de quelques lignes par Qwen3 (local, Apache 2.0)."""
    sys.path.insert(0, ICI)
    from traducteur import MODELES
    from llama_cpp import Llama
    llm = Llama(model_path=MODELES["rapide"], n_ctx=4096, n_threads=os.cpu_count() or 4, verbose=False)
    liste = "\n".join(f"- {g['niveau']} x{g['fois']} : {g['message'][:160]} ({g.get('place') or 'endroit inconnu'})"
                      for g in groupes[:25])
    r = llm.create_chat_completion(messages=[
        {"role": "system", "content": "Tu aides un créateur de jeu Roblox qui ne code pas. Réponds en français simple, "
                                      "5 phrases au plus, sans jargon. /no_think"},
        {"role": "user", "content": "Voici les problèmes d'un essai en Play. Dis lesquels corriger en premier et "
                                    "pourquoi, en une phrase chacun.\n" + liste}], temperature=0.2, max_tokens=400)
    t = r["choices"][0]["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("journaux", nargs="+")
    p.add_argument("--code", help="dossier des scripts (.lua/.luau) pour citer la ligne fautive")
    p.add_argument("--ia", action="store_true")
    p.add_argument("--dossier", default="journal_resume")
    a = p.parse_args()
    lignes = lire(a.journaux)
    groupes, mesures = analyser(lignes, a.code)
    os.makedirs(a.dossier, exist_ok=True)
    err = [g for g in groupes if g["niveau"] == "erreur"]
    al = [g for g in groupes if g["niveau"] == "alerte"]
    out = [f"# Essai en Play : {len(err)} erreurs différentes ({sum(g['fois'] for g in err)} fois), "
           f"{len(al)} alertes ({sum(g['fois'] for g in al)} fois)", ""]
    if mesures:
        out.append("Mesures lues : " + ", ".join(f"{u} {m['min']}–{m['max']} (moy. {m['moyenne']})" for u, m in mesures.items()))
        out.append("")
    resume = None
    if a.ia and groupes:
        try:
            resume = resume_ia(groupes)
            out += ["## En bref", resume, ""]
        except Exception as e:
            out += [f"(résumé IA indisponible : {e})", ""]
    for titre, liste in (("Erreurs", err), ("Alertes", al)):
        if not liste:
            continue
        out.append(f"## {titre}")
        for i, g in enumerate(liste, 1):
            out.append(f"{i}. **{g['message'][:160]}** ({g['fois']} fois, d'abord {g['premiere']})")
            if g.get("place"):
                out.append(f"   - Où : {g['place']}" + (f" → `{g['code']}`" if g.get("code") else ""))
            if g["cause"]:
                out.append(f"   - Pourquoi : {g['cause']}")
                out.append(f"   - Correction : {g['piste']}")
        out.append("")
    open(os.path.join(a.dossier, "rapport.md"), "w").write("\n".join(out))
    json.dump({"erreurs": err, "alertes": al, "mesures": mesures, "resume": resume, "lignes_lues": len(lignes)},
              open(os.path.join(a.dossier, "rapport.json"), "w"), ensure_ascii=False, indent=2)
    print("\n".join(out[:40]))
    print(f"\nRapport : {os.path.join(a.dossier, 'rapport.md')}")


if __name__ == "__main__":
    main()
