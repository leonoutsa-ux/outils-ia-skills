---
name: creer-terrain-ciel-roblox
description: Fabrique un terrain Roblox (île, archipel, volcan, montagne, canyon) en carte de hauteur et carte de matières, et un ciel à 360° (jour, couchant, aube, nuit, orage, ou depuis un panorama) en 6 images Skybox sans raccord. À utiliser pour poser le relief ou le ciel d'un jeu Roblox.
---

# Terrain et ciel pour Roblox

Calcul pur, sans IA ni licence : les images sont à toi. Terrain 3 à 4 s, ciel ~40 s. Moteur requis : skill `installer-boite-outils-ia` (paquets Python seulement).

## Terrain
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia terrain ile --dossier mon-jeu/terrain     # aussi : archipel, volcan, montagne, canyon
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia terrain volcan --taille 768 --hauteur 400 --graine 7 --nom volcan_nord
```
- `--taille` : côté de l'image (512 = terrain de 2048 studs, maximum 4096). `--hauteur` : studs du point le plus bas au plus haut (0 = selon le genre). `--graine` : autre nombre, autre terrain.
- Fichiers : `<nom>_hauteur.png` (16 bits), `<nom>_matieres.png`, `<nom>_apercu.png`, `<nom>_import.txt`.

**Import dans Studio** : Éditeur de terrain > Créer > Importer. Mettre la carte de hauteur, puis la carte de matières (couleurs que l'éditeur reconnaît), saisir la position et la taille écrites dans `<nom>_import.txt`, puis Générer.

## Ciel
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ciel couchant --dossier mon-jeu/ciel   # aussi : jour, aube, nuit, orage
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ciel nuit --graine 4 --nuages 0.3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ciel depuis --panorama panorama.jpg    # image 2:1 (par ex. du skill generer-images)
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ciel reperes                           # ciel de contrôle : N, E, S, O écrits sur les faces
```
- Fichiers : 6 faces `SkyboxBk/Dn/Ft/Lf/Rt/Up.png`, deux aperçus, `ciel_import.txt`. `--taille` 1024 par défaut (le maximum utile dans Roblox).

**Import dans Studio** : importer les 6 images (Gestionnaire d'assets > Importer), ajouter un objet Sky dans Lighting, puis mettre chaque image dans la propriété du même nom (SkyboxBk, SkyboxDn, …). En cas de doute sur l'orientation, poser d'abord le ciel `reperes`.
