#!/usr/bin/env python3
"""Performance mobile : repère ce qui fait ramer un jeu Roblox sur téléphone, dans le code Luau et dans les modèles.

  performance.py dossier_de_scripts/          # tous les .luau / .lua du dossier
  performance.py jeu.rbxl                     # les scripts ET les objets du jeu (pièces, particules, lumières…)
  performance.py modele.rbxm --json rapport.json

Dans le code, il cherche (en suivant les blocs, pas seulement les mots) :
  - le travail fait à chaque image (RenderStepped, Heartbeat, Stepped, BindToRenderStep) : créer des objets,
    parcourir tout le jeu, cloner, chercher des enfants, créer des tweens, envoyer des messages réseau ;
  - les boucles sans pause ou avec une pause trop courte, wait / spawn / delay anciens ;
  - les connexions ouvertes dans une boucle (fuite de mémoire), Instance.new("X", parent) ;
  - les envois réseau dans une boucle, beaucoup de particules lancées d'un coup (:Emit(200)).
Dans un .rbxl / .rbxm (lu sans Studio, avec Lune), il compte : pièces, pièces non ancrées, ombres projetées,
collisions précises, particules à l'écran (débit x durée de vie), lumières à ombres, textures, interfaces 3D, sons en boucle,
et les modèles faits de trop de pièces. Les seuils sont ceux d'un téléphone moyen (voir SEUILS).
Chaque point a une gravité (GRAVE / MOYEN / PETIT), l'endroit (fichier:ligne) et ce qu'il faut faire, en français.
"""
import argparse, json, os, re, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("OIA", os.path.expanduser("~/oia")) + "/outils-roblox/bin"
INVENTAIRE = os.path.join(ICI, "roblox", "inventaire.luau")
EXTRAIRE = os.path.join(ICI, "roblox", "extraire.luau")

# budgets pour un téléphone moyen (mesures Roblox et usage courant des studios ; pensés pour la zone visible à la fois)
SEUILS = {"pieces": 15000, "pieces_libres": 600, "ombres": 4000, "precises": 150, "particules": 2500,
          "par_emetteur": 400, "lumieres_ombre": 6, "lumieres": 60, "textures": 2500, "guis_surface": 120,
          "sons_boucle": 12, "pieces_modele": 1500}

PAR_IMAGE = re.compile(r"(RenderStepped|Heartbeat|Stepped|PreRender|PreSimulation|PostSimulation|PreAnimation)\s*:\s*Connect\s*\(|BindToRenderStep\s*\(")
DANS_IMAGE = [
    (r"Instance\.new\s*\(", "GRAVE", "crée un objet à chaque image", "créer l'objet une fois avant, puis le réutiliser (ou un pool d'objets)"),
    (r":\s*GetDescendants\s*\(", "GRAVE", "parcourt tous les descendants à chaque image", "garder une liste à jour avec CollectionService ou DescendantAdded"),
    (r":\s*GetChildren\s*\(", "MOYEN", "liste des enfants à chaque image", "garder la liste en mémoire et la mettre à jour sur ChildAdded/ChildRemoved"),
    (r":\s*Clone\s*\(", "GRAVE", "clone un objet à chaque image", "cloner à l'avance ou réutiliser"),
    (r":\s*FindFirstChild\w*\s*\(|:\s*WaitForChild\s*\(", "PETIT", "cherche un enfant à chaque image", "chercher une fois hors de la boucle et garder la référence"),
    (r"TweenService\s*:\s*Create|:\s*Create\s*\(.*TweenInfo", "MOYEN", "crée un tween à chaque image", "créer le tween une fois, ou calculer la position directement"),
    (r":\s*(FireServer|FireClient|FireAllClients|InvokeServer)\s*\(", "GRAVE", "envoie un message réseau à chaque image (60 par seconde)", "n'envoyer que quand la valeur change, ou 5 à 10 fois par seconde au plus"),
    (r":\s*Emit\s*\(", "MOYEN", "lance des particules à chaque image", "un ParticleEmitter avec un débit (Rate) fait le même effet bien moins cher"),
    (r"workspace\s*:\s*(GetPartBoundsInBox|GetPartBoundsInRadius|GetPartsInPart)\s*\(", "MOYEN", "recherche de pièces dans une zone à chaque image", "la faire 5 à 10 fois par seconde, ou avec des filtres OverlapParams étroits"),
]
PARTOUT = [
    (r"(?<![\w.])wait\s*\(", "PETIT", "wait() ancien et imprécis", "remplacer par task.wait()"),
    (r"(?<![\w.])(spawn|delay)\s*\(", "PETIT", "spawn/delay anciens", "remplacer par task.spawn / task.delay"),
    (r"Instance\.new\s*\(\s*['\"][^'\"]+['\"]\s*,\s*[^)\s]", "MOYEN", "Instance.new avec parent en 2e argument (lent : chaque propriété est envoyée une à une)", "créer l'objet, régler ses propriétés, puis mettre .Parent en dernier"),
    (r":\s*Emit\s*\(\s*(\d{3,})", "MOYEN", "lance plus de 100 particules d'un coup", "rester sous 50 par effet sur téléphone"),
    (r"FindPartsInRegion3|FindPartOnRay", "PETIT", "fonction de recherche retirée par Roblox", "utiliser workspace:Raycast ou GetPartBoundsInBox"),
    (r"\bShadows\s*=\s*true", "MOYEN", "lumière qui projette des ombres (chère sur téléphone)", "laisser les ombres à la lumière principale seulement"),
    (r"\bRate\s*=\s*(\d{3,})", "MOYEN", "débit de particules de 100 ou plus par seconde", "baisser le débit et grossir les particules"),
]

OUVRE = re.compile(r"\b(function|do|then|repeat)\b")
FERME = re.compile(r"\b(end|until)\b")


def sans_textes(code):
    """Remplace commentaires et chaînes par des espaces (garde les numéros de ligne)."""
    out, i, n = [], 0, len(code)
    while i < n:
        if code.startswith("--[[", i) or code.startswith("--[=[", i):
            fin = code.find("]]", i); fin = n if fin < 0 else fin + 2
            out.append(re.sub(r"[^\n]", " ", code[i:fin])); i = fin
        elif code.startswith("--", i):
            fin = code.find("\n", i); fin = n if fin < 0 else fin
            out.append(" " * (fin - i)); i = fin
        elif code[i] in "\"'`":
            q, j = code[i], i + 1
            while j < n and code[j] != q and code[j] != "\n":
                j += 2 if code[j] == "\\" else 1
            out.append(q + " " * (min(j, n) - i - 1) + (q if j < n else "")); i = j + 1
        elif code.startswith("[[", i):
            fin = code.find("]]", i); fin = n if fin < 0 else fin + 2
            out.append(re.sub(r"[^\n]", " ", code[i:fin])); i = fin
        else:
            out.append(code[i]); i += 1
    return "".join(out)


def bloc(code, debut):
    """À partir d'un « function » (ou do/then), rend la fin du bloc qui s'y ouvre."""
    prof, pos = 0, debut
    jetons = re.finditer(r"\b(function|do|then|repeat|end|until|elseif)\b", code[debut:])
    for m in jetons:
        mot = m.group(1)
        if mot == "elseif":
            prof -= 1  # « elseif ... then » ouvre sans fermer
        elif mot in ("function", "do", "then", "repeat"):
            prof += 1
        else:
            prof -= 1
        if prof == 0:
            return debut + m.end()
    return len(code)


def ligne(code, pos):
    return code.count("\n", 0, pos) + 1


def analyser_code(chemin, nom_affiche):
    brut = open(chemin, encoding="utf-8", errors="replace").read()
    code = sans_textes(brut)
    alertes = []
    zones = []
    for m in PAR_IMAGE.finditer(code):
        f = code.find("function", m.end())
        if f < 0 or f - m.end() > 80:
            continue   # connecté à une fonction nommée : on la cherche
        fin = bloc(code, f)
        zones.append((f, fin))
        corps = code[f:fin]
        for motif, grav, quoi, faire in DANS_IMAGE:
            for x in re.finditer(motif, corps):
                alertes.append((grav, f"{nom_affiche}:{ligne(code, f + x.start())}", quoi, faire))
        if ligne(code, fin) - ligne(code, f) > 120:
            alertes.append(("MOYEN", f"{nom_affiche}:{ligne(code, f)}", f"fonction lancée à chaque image très longue ({ligne(code, fin) - ligne(code, f)} lignes)",
                            "ne garder à chaque image que ce qui doit bouger à l'écran ; le reste sur un minuteur"))
    # fonctions nommées connectées à chaque image : Heartbeat:Connect(maj)
    for m in re.finditer(r"(RenderStepped|Heartbeat|Stepped|PreRender|PreSimulation)\s*:\s*Connect\s*\(\s*([A-Za-z_]\w*)\s*\)", code):
        nom = m.group(2)
        d = re.search(r"(?:local\s+)?function\s+" + re.escape(nom) + r"\s*\(", code)
        if d:
            f = d.start() + code[d.start():].find("function")
            fin = bloc(code, f)
            corps = code[f:fin]
            for motif, grav, quoi, faire in DANS_IMAGE:
                for x in re.finditer(motif, corps):
                    alertes.append((grav, f"{nom_affiche}:{ligne(code, f + x.start())}", quoi + f" (dans {nom})", faire))
    # boucles
    for m in re.finditer(r"\bwhile\b(.*?)\bdo\b", code, re.S):
        fin = bloc(code, m.end() - 2)
        corps = code[m.end():fin]
        cond = m.group(1)
        attente = re.search(r"(task\.)?wait\s*\(\s*([\d.]*)\s*\)", corps + cond)
        if not attente and not re.search(r"\b(break|return|:Wait\s*\()", corps):
            if re.search(r"\btrue\b", cond):
                alertes.append(("GRAVE", f"{nom_affiche}:{ligne(code, m.start())}", "boucle « while true » sans aucune pause : le jeu gèle",
                                "ajouter task.wait() dans la boucle, ou passer par un événement"))
        elif attente:
            v = attente.group(2)
            if v == "" or (v and float(v or 0) < 0.05):
                alertes.append(("MOYEN", f"{nom_affiche}:{ligne(code, m.start())}", "boucle qui tourne à chaque image (pause nulle ou très courte)",
                                "espacer (task.wait(0.1) ou plus) ou passer par un événement"))
        for motif, grav, quoi, faire in [(r":\s*Connect\s*\(", "GRAVE", "connexion ouverte dans une boucle : elle s'ajoute à chaque tour (fuite de mémoire)", "connecter une fois hors de la boucle, ou garder la connexion et la couper (:Disconnect)"),
                                         (r":\s*(FireServer|FireClient|FireAllClients)\s*\(", "MOYEN", "message réseau envoyé dans une boucle", "regrouper les données et envoyer moins souvent")]:
            for x in re.finditer(motif, corps):
                alertes.append((grav, f"{nom_affiche}:{ligne(code, m.end() + x.start())}", quoi, faire))
    for m in re.finditer(r"\bfor\b[^\n]*\bdo\b", code):
        fin = bloc(code, m.end() - 2)
        corps = code[m.end():fin]
        for x in re.finditer(r":\s*Connect\s*\(", corps):
            # une connexion par objet parcouru est normale ; dans une boucle imbriquée dans une boucle par image, non
            if any(a <= m.start() <= b for a, b in zones):
                alertes.append(("GRAVE", f"{nom_affiche}:{ligne(code, m.end() + x.start())}", "connexion ouverte à chaque image", "connecter une fois, à l'arrivée de l'objet"))
        if re.search(r":\s*GetDescendants\s*\(", m.group(0)) and re.search(r"\bworkspace\b|game\b", m.group(0)):
            alertes.append(("PETIT", f"{nom_affiche}:{ligne(code, m.start())}", "parcourt tout le jeu (GetDescendants sur workspace)",
                            "acceptable au démarrage ; ailleurs, utiliser CollectionService (étiquettes)"))
    for motif, grav, quoi, faire in PARTOUT:
        for x in re.finditer(motif, code if "Instance.new" not in motif else brut):
            alertes.append((grav, f"{nom_affiche}:{ligne(code, x.start())}", quoi, faire))
    vus, uniques = set(), []
    for a in alertes:
        if (a[1], a[2]) not in vus:
            vus.add((a[1], a[2])); uniques.append(a)
    return uniques


def lune():
    chemin = os.path.join(BIN, "lune")
    if not os.path.exists(chemin):
        sys.exit(f"Lune absent : lancer  bash {ICI}/installer.sh")
    return chemin


def analyser_objets(fichier):
    with tempfile.TemporaryDirectory() as t:
        sortie = os.path.join(t, "inv.json")
        r = subprocess.run([lune(), "run", INVENTAIRE, os.path.abspath(fichier), sortie], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit("Lecture du fichier Roblox ratée :\n" + (r.stderr or r.stdout)[-800:])
        s = json.load(open(sortie))
    al = []
    def regle(cle, valeur, grav, quoi, faire):
        if valeur > SEUILS[cle]:
            al.append((grav, "objets", f"{quoi} : {valeur} (budget téléphone ~{SEUILS[cle]})", faire))
    regle("pieces", s["pieces"], "GRAVE", "pièces dans le fichier", "fusionner les petites pièces en MeshParts, activer StreamingEnabled, retirer l'invisible")
    regle("pieces_libres", s["pieces_libres"], "MOYEN", "pièces non ancrées (calcul physique)", "ancrer (Anchored) tout le décor qui ne bouge pas")
    regle("ombres", s["ombres"], "PETIT", "pièces qui projettent une ombre", "CastShadow = false sur les petits objets et le décor lointain")
    regle("precises", s["precises"], "MOYEN", "collisions « précises » (PreciseConvexDecomposition)", "Box ou Hull suffit pour le décor ; CanCollide = false s'il ne bloque rien")
    regle("lumieres_ombre", s["lumieres_ombre"], "GRAVE", "lumières qui projettent des ombres", "Shadows = false sauf 1 ou 2 lumières principales")
    regle("lumieres", s["lumieres"], "MOYEN", "lumières", "remplacer les petites lumières par des matériaux Neon ou des textures lumineuses")
    regle("textures", s["textures"], "PETIT", "textures et décalques", "réutiliser les mêmes images (un seul identifiant chargé une fois)")
    regle("guis_surface", s["guis_surface"], "MOYEN", "interfaces dans le monde (SurfaceGui, BillboardGui)", "MaxDistance sur les BillboardGui ; regrouper")
    regle("sons_boucle", s["sons_boucle"], "PETIT", "sons qui tournent en boucle en même temps", "ne jouer que les sons proches du joueur")
    total, gros = 0, []
    for e in s["emetteurs"]:
        if not e["actif"]:
            continue
        n = e["rate"] * e["vie"]; total += n
        if n > SEUILS["par_emetteur"]:
            gros.append((n, e["ou"]))
    if total > SEUILS["particules"]:
        al.append(("GRAVE", "objets", f"particules à l'écran en même temps : ~{total:.0f} (budget ~{SEUILS['particules']})", "baisser Rate ou Lifetime ; moins de particules mais plus grosses"))
    for n, ou in sorted(gros, reverse=True)[:8]:
        al.append(("MOYEN", ou, f"émetteur de particules très chargé : ~{n:.0f} particules vivantes (débit x durée de vie)", "viser 50 à 200 ; grossir les particules plutôt que les multiplier"))
    for m, n in sorted(s["pieces_par_modele"].items(), key=lambda x: -x[1])[:8]:
        if n > SEUILS["pieces_modele"]:
            al.append(("MOYEN", m, f"modèle fait de {n} pièces", "le transformer en une ou quelques MeshParts (union exportée en .fbx, puis « oia mesh alleger »)"))
    return s, al


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("chemin", help="dossier de scripts, fichier .luau, ou fichier Roblox .rbxl/.rbxm")
    p.add_argument("--json", help="écrire aussi le détail dans ce fichier")
    p.add_argument("--tout", action="store_true", help="montrer tous les points (sinon 40 au plus)")
    a = p.parse_args()
    alertes, stats, nb = [], None, 0
    ch = a.chemin
    if ch.endswith((".rbxl", ".rbxlx", ".rbxm", ".rbxmx")):
        stats, al = analyser_objets(ch)
        alertes += al
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run([lune(), "run", EXTRAIRE, os.path.abspath(ch), t], capture_output=True, text=True)
            if r.returncode == 0:
                for s in json.load(open(os.path.join(t, "_liste.json")))["scripts"]:
                    nb += 1
                    alertes += analyser_code(s["fichier"], s["ou"])
    else:
        fichiers = [ch] if os.path.isfile(ch) else sorted(
            os.path.join(r, n) for r, _, ns in os.walk(ch) for n in ns if n.endswith((".luau", ".lua")))
        for f in fichiers:
            nb += 1
            alertes += analyser_code(f, os.path.relpath(f, ch) if os.path.isdir(ch) else os.path.basename(f))
    ordre = {"GRAVE": 0, "MOYEN": 1, "PETIT": 2}
    alertes.sort(key=lambda x: ordre[x[0]])
    cpt = {k: sum(1 for x in alertes if x[0] == k) for k in ordre}
    note = max(0, 100 - 12 * cpt["GRAVE"] - 4 * cpt["MOYEN"] - 1 * cpt["PETIT"])
    print(f"Performance téléphone : {nb} scripts lus" + (f", {stats['objets']} objets, {stats['pieces']} pièces" if stats else ""))
    print(f"Note : {note}/100   ({cpt['GRAVE']} graves, {cpt['MOYEN']} moyens, {cpt['PETIT']} petits)\n")
    for g, ou, quoi, faire in (alertes if a.tout else alertes[:40]):
        print(f"[{g}] {ou} : {quoi}\n        → {faire}")
    if len(alertes) > 40 and not a.tout:
        print(f"\n… {len(alertes) - 40} de plus (--tout)")
    if not alertes:
        print("Rien de coûteux repéré.")
    if a.json:
        json.dump({"note": note, "compte": cpt, "objets": stats,
                   "alertes": [dict(zip(("gravite", "ou", "quoi", "faire"), x)) for x in alertes]},
                  open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
