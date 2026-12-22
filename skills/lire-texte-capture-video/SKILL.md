---
name: lire-texte-capture-video
description: Lit tout le texte d'une capture d'écran ou d'une vidéo (interface de jeu, Short, fenêtre d'erreurs), avec sa place et sa taille sur téléphone ; signale les textes du jeu absents de la table de traduction. Pour relire une interface sans l'ouvrir, retrouver une erreur dans une vidéo de test.
---

# Lire le texte d'une image ou d'une vidéo

Moteur requis : skill `installer-boite-outils-ia`. ~2 s par image, ~15 s avec `--ia`.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia lire_texte capture.png                          # chaque texte, sa place, sa taille
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia lire_texte capture.png --ia                     # accents et lettres corrigés par l'IA d'image
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia lire_texte partie.mp4 --pas 2                   # une image toutes les 2 s, sans doublons
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia lire_texte captures/ --table LocalizationTable.csv   # textes non traduits
```

## Ce qu'il rend
`textes.txt` et `textes.json` : chaque texte, sa boîte, sa taille une fois sur téléphone (trop petit = signalé),
et pour une vidéo le moment où il apparaît.

## Fiabilité mesurée
4 captures de jeu en français (24 textes) avec `--ia` : 22 textes exacts, 98,5 % des lettres justes, 66 s au total
(11 exacts sans `--ia`).

Modèles : RapidOCR / PP-OCR (Apache 2.0), Qwen3-VL 2B (Qwen, Apache 2.0).
