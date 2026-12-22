---
name: juger-interface-vfx-jeu
description: Juge en directeur artistique une capture d'interface de jeu (note sur 100, textes trop petits, contraste, boutons trop petits pour le doigt, encoche) ou un effet visuel VFX (rythme, flash, couleurs, part d'écran, lisibilité). À utiliser avant de livrer une interface ou un effet de combat, surtout pour téléphone.
---

# Les yeux de directeur artistique (interface, vfx)

Mesures, sans IA obligatoire. Moteur requis : skill `installer-boite-outils-ia`. Planches dans /tmp/oia_yeux.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia interface capture.png [autre.png ...]      # note /100, liste à corriger, planche annotée
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia interface capture.png --ecran 390          # hauteur d'écran visée en points (390 = téléphone couché)
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia vfx clip.mp4                               # rythme, couverture, couleurs, flash, clignotement, lisibilité
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia vfx dossier_rafale/ --ips 10               # rafale de captures prises 10 fois par seconde, caméra fixe
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia vfx clip.mp4 --ultime                      # règles d'une attaque ultime (jusqu'à 2 s)
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia vfx image.png                              # image seule : forme, taille, couleurs, sans note
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia calibrer_yeux --n 8 --decors mes_fonds/    # refait le réglage sur des exemples bons et abîmés exprès
```
`--ia` ajoute un deuxième avis écrit par Qwen3-VL 2B (~1 min) ; il compte peu, les mesures décident.

- **Interface** : lit chaque texte (OCR), mesure sa taille en points sur téléphone, son contraste (WCAG 4,5:1), les boutons
  (44 points minimum), l'alignement, les bords d'écran, le nombre de mots et de tailles, le centre laissé libre pour le jeu.
- **VFX** : sépare l'effet du décor, puis mesure durée, montée, retombée, flash d'impact, clignotement, couleurs (1 couleur + blanc),
  blanc brûlé, part d'écran couverte, temps où le joueur est caché, teinte plein écran, contraste avec le décor.
- Pour une note VFX : une rafale à 10 images par seconde, caméra fixe, 0,5 s de calme avant et après.
- Barème : `outils/bareme_yeux.json` du skill `installer-boite-outils-ia` (repères tirés d'un jeu Roblox de référence ; à adapter à sa charte).
- Fiabilité (réglage du 18 déc. 2026) : 160 défauts abîmés exprès trouvés sur 160 ; aucune fausse alerte VFX sur 8 bons clips.
- `calibrer_yeux` a besoin d'images de fond (captures de jeu) dans `--decors` ou `$OIA_DECORS` ; le dépôt n'en fournit pas.
