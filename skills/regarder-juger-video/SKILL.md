---
name: regarder-juger-video
description: Regarde une vidéo ou une image et en sort une planche d'images horodatées, des mesures (flou, sombre, saccades, coupures, bandes noires) et un avis, ou compare deux versions côte à côte. À utiliser avant de livrer un clip, un Short, une miniature ou pour vérifier un avant/après.
---

# Les yeux (regarder)

Sans IA (ffmpeg, OpenCV) : l'outil découpe, mesure et marque ; Claude ouvre ensuite la planche (outil Read sur le PNG) et juge.
Moteur requis : skill `installer-boite-outils-ia` (paquets Python seulement). ~5 s pour un clip de 5 s.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder clip.mp4                                 # planche de 12 images + mesures + avis
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder clip.mp4 --pas 0.25                      # une image toutes les 0,25 s
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder clip.mp4 --debut 2 --fin 3 --pas 0.1     # un passage de près
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder clip.mp4 --instant 2.5                   # une image en pleine taille
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder a.mp4 b.mp4 --comparer                   # deux clips côte à côte
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder image.png                                # mesures + les 4 coins en gros (logo, signature)
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder avant.png apres.png --comparer           # avant / après / différences
```
Planches dans /tmp/oia_regard (ou `--dossier`). Si la vidéo a du son, la piste part à l'oreille ; `--sans-son` l'évite (6 s au lieu de 1 min 30).

## Vu par les mesures / vu par Claude sur la planche
- Mesures : flou, trop sombre, blanc brûlé, lumière qui bat, saccades (images en double), image figée, coupure, éclair d'une image, bandes noires, rayures.
- Planche seulement : mains ou visages déformés, objet qui change de forme, texte bizarre, fondu, cadrage, intérêt de la scène.
  Resserrer avec `--pas` pour les défauts brefs. Un logo sur une image fixe : regarder les 4 coins sortis en gros.
