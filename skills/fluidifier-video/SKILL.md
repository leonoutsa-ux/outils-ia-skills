---
name: fluidifier-video
description: Rend une vidéo plus fluide en inventant les images intermédiaires (24 → 48 ou 60 images/s) ou en fait un ralenti sans saccades. Pour des Shorts et bandes-annonces plus doux, ou un clip généré à peu d'images par seconde. Vérifié par les yeux.
---

# Vidéo plus fluide

Moteur requis : skill `installer-boite-outils-ia`. ~0,3 s de calcul par image créée (720p).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia video_fluide clip.mp4                 # 2 fois plus d'images
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia video_fluide clip.mp4 --ips 60        # vise 60 images/s
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia video_fluide clip.mp4 --ralenti 2     # ralenti x2, aussi fluide
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia video_fluide clip.mp4 --verifier      # mesure la qualité des images inventées
```

## Ce qu'il rend
La vidéo plus fluide, son gardé (étiré sans changer de hauteur en ralenti) ; les changements de plan sont détectés,
on n'invente rien entre deux plans. Les yeux (`regarder`) donnent leur avis.

## Fiabilité mesurée
Navire qui file, 24 → 48 images/s : 241 images en 78 s ; images inventées à 38,4 dB de la vraie image contre
26,8 dB en mélangeant simplement deux images (presque 12 dB plus fidèle). Avis des yeux : bon.

Modèle : RIFE v4 (Megvii, MIT), poids TensorForger/RIFE-safetensors.
