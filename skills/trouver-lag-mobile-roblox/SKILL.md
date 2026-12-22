---
name: trouver-lag-mobile-roblox
description: Repère dans des scripts Luau et des fichiers Roblox (.rbxl, .rbxm) ce qui fait ramer un téléphone : boucles à chaque image, Instance.new en boucle, connexions jamais coupées, trop de particules, de pièces, de lumières ou de triangles. Note sur 100 avec la ligne fautive et la correction. À utiliser avant un test sur mobile ou une livraison.
---

# Performance mobile

Moteur requis : skill `installer-boite-outils-ia`. Quelques secondes, aucun modèle.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia performance src/                 # dossier de scripts
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia performance MonJeu.rbxl --tout   # fichier Roblox complet (scripts + modèles)
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia performance src/ --json detail.json
```

## Ce qu'il rend
Une note sur 100, puis chaque point : fichier, ligne, gravité, explication et correction en français.
Modèles : nombre de pièces, pièces non ancrées, particules (taux × durée), lumières avec ombres, triangles des maillages.

## Fiabilité mesurée
Sur un jeu d'essai avec 12 défauts posés exprès : 12 trouvés sur 12 ; un code propre garde 100/100.
