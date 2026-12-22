---
name: creer-sous-titres
description: Écrit les sous-titres (.srt) d'un audio ou d'une vidéo et peut les graver dans la vidéo, style Shorts / TikTok. À utiliser pour sous-titrer un clip, transcrire une voix ou vérifier ce qui est dit.
---

# Sous-titres (audio ou vidéo → .srt)

Modèle : Whisper large-v3-turbo (MIT). ~12 s pour un Short de 5 s. Moteur requis : skill `installer-boite-outils-ia`.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia soustitres short.mp4 --langue fr --incruster      # short_soustitre.mp4 + short.srt
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia soustitres voix.mp3 --mots 4 --taille 14
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia soustitres clip.mp4 --texte                         # seulement le texte
```
- `--mots` : nombre de mots par ligne (3 à 4 pour un Short). `--taille` : taille du texte gravé.
- Relire le .srt pour les noms propres avant de graver.
