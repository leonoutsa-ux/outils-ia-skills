#!/usr/bin/env python3
"""Vérifier, ranger et assembler du code Roblox (Luau) sans ouvrir Studio.

  oia luau verifier <fichier.luau | dossier | jeu.rbxl | modele.rbxm>   erreurs, pièges Roblox, code mal rangé
  oia luau ranger <fichier ou dossier>                                   remet le code en forme (StyLua)
  oia luau extraire <jeu.rbxl> <dossier>                                 sort tous les scripts d'un fichier Roblox
  oia luau construire <dossier> <sortie.rbxm | .rbxl | .rbxlx>           fabrique un fichier Roblox depuis des fichiers (Rojo)

Outils libres : selene, StyLua, Rojo, Lune (MPL 2.0), luau-lsp (MIT). Rien n'est envoyé nulle part.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/outils-roblox/bin"
DEFS = os.path.join(ICI, "roblox", "globalTypes.d.luau")
STD = os.path.join(ICI, "roblox", "roblox.yml")
EXTRAIRE = os.path.join(ICI, "roblox", "extraire.luau")
ROBLOX = (".rbxl", ".rbxlx", ".rbxm", ".rbxmx")

# ce que veut dire chaque alerte, en français simple
SENS = {
    "undefined_variable": "nom jamais créé (faute de frappe ?)",
    "unused_variable": "variable créée mais jamais utilisée",
    "deprecated": "façon de faire abandonnée par Roblox",
    "roblox_incorrect_color3_new_bounds": "Color3.new attend des nombres de 0 à 1 (utiliser Color3.fromRGB)",
    "roblox_incorrect_roact_usage": "mauvais usage de Roact",
    "roblox_suspicious_udim2_new": "UDim2.new mal rempli",
    "roblox_manual_fromscale_or_fromoffset": "UDim2 à écrire avec fromScale / fromOffset",
    "shadowing": "deux variables portent le même nom, l'une cache l'autre",
    "unbalanced_assignments": "pas autant de valeurs que de variables",
    "if_same_then_else": "le « si » et le « sinon » font la même chose",
    "ifs_same_cond": "deux fois la même condition à la suite",
    "almost_swapped": "échange de deux variables raté",
    "divide_by_zero": "division par zéro",
    "empty_if": "« si » vide", "empty_loop": "boucle vide",
    "incorrect_standard_library_use": "fonction appelée avec les mauvaises valeurs",
    "mismatched_arg_count": "pas le bon nombre de valeurs données à la fonction",
    "multiple_statements": "plusieurs instructions sur une ligne",
    "must_use": "résultat calculé puis jeté",
    "parenthese_conditions": "parenthèses inutiles",
    "suspicious_reverse_loop": "boucle à l'envers qui ne tourne jamais",
    "unscoped_variables": "variable globale (oubli de « local »)",
    "global_usage": "usage d'une variable globale",
    "manual_table_clone": "copie de table à la main (table.clone existe)",
    "mixed_table": "table qui mélange liste et dictionnaire",
    "duplicate_keys": "même clé deux fois dans une table",
    "compare_nan": "comparaison avec NaN, toujours fausse",
    "constant_table_comparison": "comparaison de tables toujours fausse",
    "high_cyclomatic_complexity": "fonction trop compliquée",
    "restricted_module_paths": "module interdit",
    "parse_error": "le code ne se lit pas (erreur d'écriture)",
    "Suppose": "le code compte sur un objet créé ailleurs (ou qui peut manquer) : à vérifier",
    "TypeError": "erreur de type : ce nom ou cette valeur ne va pas avec cet objet",
    "SyntaxError": "le code ne se lit pas (erreur d'écriture)",
    "LocalUnused": "variable créée mais jamais utilisée",
    "FunctionUnused": "fonction jamais appelée",
    "ImportUnused": "module chargé mais jamais utilisé",
    "DeprecatedApi": "façon de faire abandonnée par Roblox",
    "DeprecatedGlobal": "fonction abandonnée par Roblox",
    "UnknownGlobal": "nom jamais créé (faute de frappe ?)",
    "GlobalUsedAsLocal": "variable globale qui devrait être « local »",
    "LocalShadow": "deux variables portent le même nom, l'une cache l'autre",
    "SameLineStatement": "deux instructions sur une ligne",
    "MultiLineStatement": "instruction coupée bizarrement",
    "UnreachableCode": "code jamais atteint",
    "ImplicitReturn": "la fonction ne renvoie pas toujours une valeur",
    "DuplicateCondition": "deux fois la même condition",
    "DuplicateLocal": "même nom deux fois",
    "DuplicateFunction": "même fonction deux fois",
    "TableOperations": "mauvaise opération sur une table",
    "UninitializedLocal": "variable lue avant d'avoir une valeur",
    "MisleadingAndOr": "« and / or » qui ne fait pas ce qu'on croit",
    "ForRange": "boucle « for » avec de mauvaises bornes",
    "UnbalancedAssignment": "pas autant de valeurs que de variables",
    "IntegerParsing": "nombre trop grand",
    "ComparisonPrecedence": "comparaison ambiguë, ajouter des parenthèses",
}
GRAVE = {"TypeError", "SyntaxError", "UnknownGlobal", "parse_error", "undefined_variable", "divide_by_zero",
         "roblox_incorrect_color3_new_bounds", "UninitializedLocal", "mismatched_arg_count", "incorrect_standard_library_use"}


def outil(nom):
    chemin = os.path.join(BIN, nom)
    if not os.path.exists(chemin):
        sys.exit(f"Outil « {nom} » absent : lancer  bash {ICI}/installer.sh")
    return chemin


def lancer(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def extraire(source, dossier):
    os.makedirs(dossier, exist_ok=True)
    r = lancer([outil("lune"), "run", EXTRAIRE, os.path.abspath(source), os.path.abspath(dossier)])
    if r.returncode != 0:
        sys.exit("Lecture du fichier Roblox ratée :\n" + (r.stderr or r.stdout)[-800:])
    return json.load(open(os.path.join(dossier, "_liste.json"), encoding="utf-8"))


def fichiers_luau(chemin):
    if os.path.isfile(chemin):
        return [chemin]
    trouves = []
    for racine, _, noms in os.walk(chemin):
        if "Packages" in racine.split(os.sep) or "node_modules" in racine:
            continue
        trouves += [os.path.join(racine, n) for n in sorted(noms) if n.endswith((".luau", ".lua"))]
    return sorted(trouves)


def verifier(chemin, noms=None, strict=False):
    """Rend la liste des alertes : dict(fichier, ligne, regle, grave, sens, message)."""
    fichiers = fichiers_luau(chemin)
    if not fichiers:
        sys.exit("Aucun fichier .luau ou .lua ici : " + chemin)
    alertes = []
    # 1) selene : pièges et mauvaises habitudes, avec les règles propres à Roblox
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(STD, os.path.join(tmp, "roblox.yml"))
        open(os.path.join(tmp, "selene.toml"), "w").write('std = "roblox"\n[lints]\nmultiple_statements = "allow"\nmixed_table = "allow"\n')
        r = lancer([outil("selene"), "--config", os.path.join(tmp, "selene.toml"), "--display-style", "Json2"] + [os.path.abspath(f) for f in fichiers], cwd=tmp)
        for ligne in r.stdout.splitlines():
            try:
                d = json.loads(ligne)
            except ValueError:
                continue
            if d.get("type") != "Diagnostic":
                continue
            lab = d.get("primary_label", {})
            message = d.get("message", "")
            for note in d.get("notes", []):
                message += " (" + note + ")"
            alertes.append(dict(fichier=os.path.normpath(os.path.join(tmp, lab.get("filename", ""))), ligne=lab.get("span", {}).get("start_line", 0) + 1,
                                regle=d.get("code", ""), message=message, source="selene"))
    # 2) luau-lsp : les types, avec la vraie liste des objets Roblox
    for i in range(0, len(fichiers), 200):
        cmd = [outil("luau-lsp"), "analyze", "--definitions=" + DEFS]
        if not strict:
            cmd.append("--no-strict-dm-types")
        r = lancer(cmd + [os.path.abspath(f) for f in fichiers[i:i + 200]])
        for ligne in (r.stdout + "\n" + r.stderr).splitlines():
            m = re.match(r"^(.*)\((\d+),(\d+)\): (\w+): (.*)$", ligne)
            if m:
                regle, message = m.group(4), m.group(5)
                if regle == "TypeError" and message.startswith("Unknown global"):
                    regle = "UnknownGlobal"
                elif regle == "TypeError" and ("not found in external type" in message or "could be nil" in message):
                    regle = "Suppose"  # le code compte sur un objet créé ailleurs dans le jeu : pas forcément une erreur
                alertes.append(dict(fichier=os.path.abspath(m.group(1)), ligne=int(m.group(2)), regle=regle, message=message, source="luau"))
    # même défaut vu par les deux outils : on garde une seule ligne
    vus, propres = set(), []
    for a in sorted(alertes, key=lambda a: (a["fichier"], a["ligne"], a["source"] != "selene")):
        a["sens"] = SENS.get(a["regle"], a["regle"])
        a["grave"] = a["regle"] in GRAVE
        cle = (a["fichier"], a["ligne"], a["sens"])
        if cle in vus:
            continue
        vus.add(cle)
        propres.append(a)
    # 3) StyLua : le code est-il rangé ?
    r = lancer([outil("stylua"), "--check", "--output-format", "summary"] + [os.path.abspath(f) for f in fichiers])
    mal_ranges = sorted({l.strip() for l in (r.stdout + r.stderr).splitlines() if l.strip().endswith((".luau", ".lua"))})
    return fichiers, propres, mal_ranges


def afficher(fichiers, alertes, mal_ranges, base, noms=None, limite=60):
    def nom(f):
        if noms and f in noms:
            return noms[f]
        return os.path.relpath(f, base) if os.path.isdir(base) else os.path.basename(f)
    graves = [a for a in alertes if a["grave"]]
    autres = [a for a in alertes if not a["grave"]]
    print(f"{len(fichiers)} script(s) lus : {len(graves)} erreur(s) qui peuvent casser le jeu, {len(autres)} remarque(s), {len(mal_ranges)} fichier(s) mal rangé(s).")
    for titre, groupe in (("ERREURS", graves), ("REMARQUES", autres)):
        if not groupe:
            continue
        print(f"\n{titre}")
        for a in groupe[:limite]:
            print(f"  {nom(a['fichier'])} ligne {a['ligne']} : {a['sens']}\n      {a['message']}")
        if len(groupe) > limite:
            print(f"  … et {len(groupe) - limite} de plus (--tout pour tout voir)")
    if mal_ranges:
        print("\nMAL RANGÉS (oia luau ranger les remet en forme) : " + ", ".join(nom(f) for f in mal_ranges[:12]) + (" …" if len(mal_ranges) > 12 else ""))
    if not alertes and not mal_ranges:
        print("Rien à redire.")
    return 1 if graves else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="action", required=True)
    v = sp.add_parser("verifier", help="chercher les erreurs dans du code Luau ou dans un fichier Roblox")
    v.add_argument("chemin")
    v.add_argument("--strict", action="store_true", help="types très stricts (signale aussi les objets que le code suppose présents dans le jeu)")
    v.add_argument("--tout", action="store_true", help="montrer toutes les alertes")
    v.add_argument("--json", help="écrire aussi le détail dans ce fichier")
    r = sp.add_parser("ranger", help="remettre le code en forme")
    r.add_argument("chemin")
    e = sp.add_parser("extraire", help="sortir les scripts d'un fichier Roblox")
    e.add_argument("source"); e.add_argument("dossier")
    c = sp.add_parser("construire", help="fabriquer un fichier Roblox depuis un dossier de scripts")
    c.add_argument("dossier"); c.add_argument("sortie")
    c.add_argument("--dans", default="ServerScriptService", help="pour un .rbxl : le service qui reçoit le dossier (ServerScriptService par défaut)")
    a = p.parse_args()

    if a.action == "verifier":
        noms, base, tmp = None, a.chemin, None
        if a.chemin.lower().endswith(ROBLOX):
            tmp = tempfile.mkdtemp(prefix="oia_luau_")
            liste = extraire(a.chemin, tmp)
            noms = {s["fichier"]: s["ou"] for s in liste["scripts"]}
            print(f"Fichier Roblox lu : {liste['objets']} objets, {len(liste['scripts'])} scripts.")
            if not liste["scripts"]:
                return 0
            base = tmp
        fichiers, alertes, mal = verifier(base, strict=a.strict)
        code = afficher(fichiers, alertes, mal, base, noms, limite=10**6 if a.tout else 60)
        if a.json:
            json.dump(dict(fichiers=len(fichiers), alertes=alertes, mal_ranges=mal), open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        return code
    if a.action == "ranger":
        r = lancer([outil("stylua"), a.chemin])
        print((r.stdout + r.stderr).strip() or "Code remis en forme.")
        return r.returncode
    if a.action == "extraire":
        liste = extraire(a.source, a.dossier)
        print(f"{len(liste['scripts'])} scripts sortis dans {a.dossier} ({liste['objets']} objets lus).")
        return 0
    if a.action == "construire":
        dossier = os.path.abspath(a.dossier)
        projet = os.path.join(dossier, "default.project.json")
        tmp = None
        if not os.path.exists(projet):  # pas de plan Rojo : on en écrit un, hors du dossier
            tmp = tempfile.mkdtemp(prefix="oia_rojo_")
            projet = os.path.join(tmp, "default.project.json")
            nom = os.path.basename(dossier.rstrip("/")) or "Projet"
            if a.sortie.lower().endswith((".rbxl", ".rbxlx")):
                arbre = {"$className": "DataModel", a.dans: {"$className": a.dans, nom: {"$path": dossier}}}
            else:
                arbre = {"$path": dossier}
            json.dump({"name": nom, "tree": arbre}, open(projet, "w"), indent=1)
        r = lancer([outil("rojo"), "build", projet, "-o", os.path.abspath(a.sortie)])
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        print((r.stdout + r.stderr).strip())
        if r.returncode == 0:
            print(f"Fichier prêt : {a.sortie} ({os.path.getsize(a.sortie)} octets). À glisser dans Studio.")
        return r.returncode


if __name__ == "__main__":
    sys.exit(main())
