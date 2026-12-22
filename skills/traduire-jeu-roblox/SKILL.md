---
name: traduire-jeu-roblox
description: Traduit tous les textes d'un jeu Roblox (scripts Luau, configs, listes de fruits, CSV) en anglais, espagnol et portugais en gardant le ton du jeu et les noms propres, puis écrit un tableau LocalizationTable prêt à importer dans Studio et une page à relire. À utiliser pour rendre un jeu jouable dans d'autres langues.
---

# Traducteur du jeu

Moteur requis : skill `installer-boite-outils-ia`. Modèle local sur le processeur : ~30 s par texte et par langue avec
`--modele fort` (défaut), deux fois plus vite avec `--modele rapide`. Les traductions déjà faites sont gardées en cache.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia traducteur src/ --garder "Ruin Seas,Croc-de-Fer"          # tous les scripts d'un dossier
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia traducteur FruitsConfig.luau --langues en,es,pt --verifier
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia traducteur textes.csv --glossaire glossaire.csv --ton "épique et sombre"
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia traducteur src/ --extraire-seulement                     # liste les textes sans traduire
```
Textes trouvés : chaînes affichées (Name, Desc, Text, titres, dialogues…) ; les identifiants, chemins, couleurs et
noms d'animations sont laissés de côté. Nombres, unités, balises <font> et {variables} sont protégés.

## Ce qu'il rend
`LocalizationTable.csv` (colonnes Key, Source, Context, Example, en, es, pt) à importer dans Studio
(Fenêtre Localisation > Tableaux > Importer CSV), `a_relire.md` (tableau côte à côte) et `rapport.txt`.
`--verifier` retraduit vers le français et signale les lignes dont le sens a pu changer ; `--relire` fait relire chaque ligne.

## Fiabilité mesurée
22 textes d'un vrai config de fruits traduits en 3 langues en 13 min, chiffres et unités intacts dans 66 traductions sur 66.

Modèles : Qwen3-8B et Qwen3-4B-Instruct-2507 (Apache 2.0), format GGUF via llama.cpp (MIT).
