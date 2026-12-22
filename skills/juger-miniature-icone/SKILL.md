---
name: juger-miniature-icone
description: Juge une miniature ou une icône de jeu Roblox (ou de Short) avec des yeux : lisibilité en tout petit comme dans la liste des jeux, contraste, taille du sujet, couleurs, texte, texte lu sur l'image. Note sur 100 et classe plusieurs variantes. À utiliser avant de choisir ou de livrer une miniature.
---

# Testeur de miniatures

Moteur requis : skill `installer-boite-outils-ia`. ~20 s par image.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia miniature icone_a.png icone_b.png icone_c.png --genre icone
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia miniature miniature.png --modele precis
```

## Ce qu'il rend
Pour chaque image : note sur 100, avis, points forts et défauts en français, aperçu tel qu'il apparaît en 150 px
et en 50 px sur téléphone (`/tmp/oia_miniature`), puis le classement des variantes.

## Fiabilité mesurée
Sur 72 paires (miniature lisible contre la même abîmée : sujet trop petit, contraste faible, texte minuscule,
flou) : la bonne gagne 69 fois sur 72.

`--genre icone` (carrée, vue à 150 px) ou `miniature` (16:9, vue à 320×180) ; deviné d'après le format sinon.
Modèles : détourage du sujet (rembg : IS-Net Apache 2.0, BiRefNet MIT), lecture du texte (RapidOCR, Apache 2.0) ; rien d'eux ne finit dans l'image.
