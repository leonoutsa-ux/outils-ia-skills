---
name: preparer-modele-3d-roblox
description: Atelier 3D pour Roblox : fiche d'un modèle (triangles, textures, taille, squelette), allègement sous la limite de 20 000 triangles avec versions de loin, dépliage UV, conversion .glb/.gltf/.fbx/.obj/.stl/.ply et extraction des 4 textures SurfaceAppearance. À utiliser avant d'importer un modèle 3D (Meshy, Blender, etc.) dans Roblox Studio.
---

# Atelier 3D (mesh)

Moteur : Blender piloté sans fenêtre (GPL-3, sert d'outil, rien n'est redistribué) et xatlas (MIT). 5 à 60 s selon le modèle. Moteur requis : skill `installer-boite-outils-ia` (partie « Outils Roblox » de l'installeur, qui crée `venv-blender`).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia mesh info modele.glb            # ou un dossier entier ; --json fiche.json
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia mesh alleger modele.glb --triangles 5000 --niveaux 2
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia mesh alleger modele.glb --sortie leger.fbx
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia mesh deplier modele.obj          # --forcer pour refaire un dépliage existant
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia mesh convertir modele.glb modele.fbx
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia mesh textures modele.glb dossier_textures/
```

## Règles
- Toujours `info` d'abord. Limite Roblox : 20 000 triangles par objet ; `alleger` vise 18 000 par défaut.
- `alleger` garde textures et dépliage, recoud les bords et fabrique une image avant/après : la regarder pour juger si la forme tient (`--sans-photo` pour s'en passer). `--niveaux N` ajoute des versions de loin, chacune moitié moins lourde.
- `textures` sort ColorMap, NormalMap, RoughnessMap, MetalnessMap.

## Import dans Studio
1. Onglet Accueil ou Modèle > Importer 3D (Import 3D), choisir le .fbx/.glb/.obj ; vérifier l'échelle dans l'aperçu, puis Importer.
2. Pour les textures : glisser un SurfaceAppearance sous le MeshPart, puis mettre chaque image dans la propriété du même nom (ColorMap, NormalMap, RoughnessMap, MetalnessMap).
3. Versions de loin : les importer à part et les afficher selon la distance (ou laisser RenderFidelity = Automatic sur l'objet principal).

## Exemple
Un repère d'île Meshy de 15 000 triangles ramené à 4 900, avec deux versions de loin (2 449 et 1 568), forme correcte à l'œil.
