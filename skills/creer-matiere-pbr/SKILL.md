---
name: creer-matiere-pbr
description: Crée une matière PBR raccordable (couleur, relief, rugosité, métal, hauteur) à partir d'un texte ou d'une photo, avec les noms de cases de Roblox Studio (SurfaceAppearance, MaterialVariant). À utiliser pour texturer bois, pierre, métal, sol ou mur d'un jeu.
---

# Matière PBR (texte ou photo → 5 textures)

Modèle : StableMaterials (OpenRAIL). 1024 px en ~66 s, 512 px en ~27 s. Moteur requis : skill `installer-boite-outils-ia`.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia materiau "weathered wooden ship deck planks" --sortie pont_bois
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia materiau --image photo_mur.jpg --sortie mur
```
- Écrit `ColorMap.png`, `NormalMap.png`, `RoughnessMap.png`, `MetalnessMap.png`, `HeightMap.png` et `apercu.jpg`.
- Les quatre premières portent le nom des cases d'un SurfaceAppearance ou d'un MaterialVariant dans Roblox Studio.
- Les bords se raccordent : la texture se répète sans couture. Relief creusé à l'envers dans Studio : `--inverser-normale`.
- Description en anglais. Détail natif 512 px (le 1024 est agrandi).
