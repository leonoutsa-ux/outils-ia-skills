---
name: separer-pistes-audio
description: Sépare un son ou une vidéo en pistes (batterie, basse, instruments, voix) et garde ce qu'on veut : la musique sans la voix, la voix seule, la musique sans batterie. Pour réutiliser une musique sous une voix off, enlever une voix d'un clip, nettoyer un enregistrement. Vérifié par l'oreille.
---

# Séparer les pistes

Moteur requis : skill `installer-boite-outils-ia`. ~6 s de calcul par seconde de son.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia separer_pistes chanson.mp3                       # les 4 pistes
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia separer_pistes clip.mp4 --garder musique         # même vidéo, sans la voix
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia separer_pistes podcast.wav --garder voix
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia separer_pistes boucle.ogg --garder batterie,basse
```

## Ce qu'il rend
Les pistes dans le dossier, la part de chaque piste dans le son, la fidélité (les pistes recollées redonnent
l'original), et l'avis de l'oreille sur le résultat ; une vidéo garde son image avec le nouveau son.

## Fiabilité mesurée
Voix mêlée à une musique (20 s) : voix retrouvée à 11,3 dB, musique à 13,0 dB, soit environ 15 dB de
gêne en moins ; pistes recollées fidèles à 30,7 dB ; 20 s séparées en 2 min.

Modèle : HTDemucs (Meta, MIT), poids de adefossez/HTDemucs.
