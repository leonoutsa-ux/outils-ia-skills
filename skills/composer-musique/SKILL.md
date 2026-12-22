---
name: composer-musique
description: Compose une musique à partir d'une description (anglais), ou une boucle sans coupure pour un jeu, et garde la meilleure de plusieurs variantes grâce à l'oreille. À utiliser pour un thème, une musique de zone, de combat ou de menu, ou un fond de Short.
---

# Musique (texte → musique)

Modèle : ACE-Step 1.5 XL turbo (MIT). 26 s de musique en ~51 s ; boucle de 19 s en ~78 s. Moteur requis : skill `installer-boite-outils-ia`.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique "epic pirate adventure, orchestra, drums" --duree 30 --sortie theme.mp3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique "calm village, flute and guitar" --boucle --mesures 8 --bpm 100 --sortie village.ogg
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique "epic pirate adventure, orchestra, drums" --duree 30 --essais 4 --sortie theme.mp3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique "pop rock" --paroles "[verse] ..." --duree 60
```
- Description en anglais. Instrumental par défaut.
- `--boucle` coupe un nombre exact de mesures et fond la fin dans le début : le .ogg se répète sans couture dans un jeu.
- `--essais N` : N variantes, l'oreille note chacune (bonne musique demandée, joue juste, agréable, bon tempo) et garde la meilleure.
  `--cible "…"` : ce que l'oreille doit reconnaître, si ce n'est pas la description.
- Sorties en MP3 320 k ou OGG qualité 7.
