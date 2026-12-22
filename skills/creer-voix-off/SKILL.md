---
name: creer-voix-off
description: Transforme un texte en voix off (mp3 ou wav) en français ou en anglais, sur la machine, sans service payant. À utiliser pour une narration de Short, une voix de PNJ, un tutoriel parlé ou toute voix off.
---

# Voix off (texte → voix)

Modèles : Supertonic-3 pour le français (10 voix, OpenRAIL), Kokoro pour l'anglais (8 voix, Apache 2.0). 11 s de voix en ~3 s.
Moteur requis : skill `installer-boite-outils-ia` (installé une fois).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix "Bienvenue à bord, moussaillon." --sortie voix.mp3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix "The storm is coming." --langue en --voix am_michael --sortie voice.mp3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix --fichier texte.txt --voix M2 --vitesse 1.1 --sortie narration.mp3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix --liste
```
- Français : voix F1 à F5 (femmes) et M1 à M5 (hommes). Anglais : af_heart, af_bella, af_nicole, am_michael, am_fenrir, am_puck, bf_emma, bm_george.
- Écrire les noms étrangers comme ils se prononcent en français (« Rouine Sise » pour « Ruin Seas »).
- Ensuite, faire écouter par l'oreille : `bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ecouter voix.mp3 --texte "le texte" --langue fr` (skill `ecouter-juger-son`).
