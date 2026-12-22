---
name: monter-bande-annonce
description: Assemble des captures, des clips, des textes, une musique et une voix off en une vidéo verticale de 15 à 30 s (1080×1920) prête pour un Short, un TikTok ou la bande-annonce d'un jeu Roblox : plans rythmés, zoom lent, fondus, textes lisibles, écran de fin, son à -14 LUFS. Vérifiée ensuite par les yeux (oia regarder).
---

# Bande-annonce / Short

Moteur requis : skill `installer-boite-outils-ia`. ~40 s pour 20 s de vidéo.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia bande_annonce captures/ --textes "Pars en mer|Mange un fruit|Bats les boss" \
   --musique combat.mp3 --fin "MON JEU" --duree 20 --sortie short.mp4
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia bande_annonce a.png b.mp4 c.png --voix voix.mp3 --duree 15
```
Musique : sortie de `oia musique` ou `oia musique_couches` ; voix : sortie de `oia voix`.

## Ce qu'il rend
Un MP4 H.264 vertical, son AAC à -14 LUFS (niveau des plateformes), puis l'avis des yeux sur la vidéo.
Mesuré : vidéo de 20,3 s fabriquée en 37 s.
