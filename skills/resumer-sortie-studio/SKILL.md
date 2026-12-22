---
name: resumer-sortie-studio
description: Lit la fenêtre Output (Sortie) de Roblox Studio après un test en Play et la résume en français : erreurs et alertes regroupées, comptées, classées, avec le script et la ligne, la cause probable et la correction ; mesures de mémoire et d'images par seconde. Avec le dossier des scripts, montre la ligne fautive. À utiliser après chaque test en Play.
---

# Résumé de tests en Play

Moteur requis : skill `installer-boite-outils-ia`. Quelques secondes ; `--ia` ajoute un résumé écrit par un petit modèle local (~1 min).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia journal_tests sortie_play.txt
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia journal_tests sortie_play.txt --code src/          # montre la ligne fautive de chaque erreur
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia journal_tests log1.txt log2.txt --ia --dossier resume
```
Copier la fenêtre Output de Studio (clic droit > Tout sélectionner, copier) dans un fichier texte.

## Ce qu'il rend
`rapport.md` et `rapport.json` : un groupe par problème (les noms de joueurs et les nombres sont fusionnés),
nombre de fois, gravité, endroit (script, ligne), explication de 17 erreurs Roblox courantes (Humanoid absent,
file d'attente de Remote pleine, DataStore saturé, timeout de script…) et quoi faire.

## Fiabilité mesurée
Sur 5 journaux de 1 500 lignes avec 10 problèmes cachés dans du bruit : 10 groupes sur 10 à chaque fois,
comptes exacts, aucun faux problème.

Modèle de `--ia` : Qwen3-4B-Instruct-2507 (Apache 2.0), sur le processeur.
