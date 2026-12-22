---
name: agrandir-video-nette
description: Agrandit une vidéo (par exemple 540x960 → 1080x1920 pour un Short) en la rendant plus nette, image par image, avec un réglage qui reste fidèle à l'original. Le son est gardé. Vérifié par les yeux.
---

# Agrandir une vidéo

Moteur requis : skill `installer-boite-outils-ia`. ~1 s de calcul par image en 480p (modèle photo), 3 fois moins en modèle vidéo.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia agrandir_video clip.mp4                   # 2 fois plus grand
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia agrandir_video clip.mp4 --hauteur 1920    # hauteur d'un Short
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia agrandir_video clip.mp4 --modele video    # plus rapide, plus piqué
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia agrandir_video clip.mp4 --verifier        # compare avec un agrandissement classique
```

`--force` (défaut 0,4) mêle l'IA à un agrandissement doux : assez pour la netteté, sans l'aspect « trop piqué ».

## Fiabilité mesurée
Navire 480x832 → 960x1664 : 35,1 dB de fidélité contre 34,3 dB pour un agrandissement classique, et une netteté
au niveau de l'original (94 % contre 39 %). Avis des yeux : bon.

Modèles : Real-ESRGAN realesr-general-x4v3 et realesr-animevideov3 (Xintao Wang, BSD-3).
