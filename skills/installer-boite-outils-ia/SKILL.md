---
name: installer-boite-outils-ia
description: Installe, vérifie et lance la boîte à outils IA « oia » (voix, sous-titres, images, musique, bruitages, matières PBR, flipbooks, outils Roblox : code Luau, terrain, ciel, atelier 3D, animation R15, musique en couches, voix de PNJ, traducteur, équilibrage, performance mobile, miniatures, journal de tests ; vidéo : bande-annonce, vidéo fluide, vidéo agrandie, pistes séparées, lecture de texte ; oreille, yeux) sur une machine Linux sans carte graphique. À charger avant le premier usage d'un skill oia-*, quand la commande oia répond « pas installée », ou pour vérifier que les modèles sont encore en ligne.
---

# Moteur de la boîte à outils IA (oia)

Tous les skills `oia-*` lancent le même programme : `outils/oia`, qui choisit l'outil et l'exécute avec le Python de `$OIA/venv`
(par défaut `~/oia`). Ce skill contient tout le code ; les autres skills ne disent que comment s'en servir.

## Lancer un outil
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia                 # liste des outils
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia <outil> --help  # réglages d'un outil
```
Si le dépôt a été installé ailleurs que dans `~/.claude/skills`, remplacer ce chemin par le bon.

## Installer (une fois par machine)
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/installer.sh              # ≈ 6 Go de programmes + ≈ 30 Go de modèles, 15 à 30 min (outils Roblox compris : Blender, MediaPipe, selene, Rojo…)
bash ~/.claude/skills/installer-boite-outils-ia/outils/installer.sh --verifier   # vérifie seulement que chaque fichier est encore en ligne
OIA=/autre/dossier bash .../installer.sh                          # installer ailleurs que ~/oia (garder la même variable OIA ensuite)
```
- Prérequis : Linux, Python 3.12 (installé par `uv` si absent), `ffmpeg`, `git`, `curl`, ~40 Go de disque, 16 Go de mémoire.
- On peut relancer l'installeur sans risque : il ne télécharge que ce qui manque.
- Tout vient de sources officielles : PyPI, Hugging Face (liens directs des fichiers, versions figées), GitHub (commits figés).
- Les yeux `regarder`, `interface`, `vfx` et le `flipbook` n'ont besoin d'aucun modèle, seulement des paquets Python.

## Règles d'usage
- Un seul outil lourd à la fois (musique, musique_couches, voix_pnj, traducteur, journal_tests, separer_pistes, video_fluide, agrandir_video, son, matériau, ecouter, bruiteur, decouper, mesh alleger, animation) : la machine visée a 16 Go.
  Jamais en même temps que les skills generer-images ou generer-video.
- `regarder --sans-son`, `flipbook`, `interface` et `vfx` sont légers et peuvent tourner à côté.
- Descriptions en anglais pour musique, son, matériau et l'oreille.
- Les outils de son passent par l'oreille (`ecouter`) : ils fabriquent plusieurs variantes et gardent la meilleure.
- Avant de livrer un son, une voix, une musique, une interface ou un effet, le faire juger par l'oreille ou les yeux.

## Variables
`OIA` (dossier d'installation, défaut `~/oia`), `OIA_MODELES` (défaut `$OIA/modeles`), `OIA_KIT` (banque de sons,
défaut `$OIA/src/sfx-kit`), `OIA_DECORS` (images de fond pour `calibrer_yeux`, défaut `$OIA/references/roblox`).

Sources et licences de chaque modèle : `SOURCES-ET-LICENCES.md` à la racine du dépôt.
