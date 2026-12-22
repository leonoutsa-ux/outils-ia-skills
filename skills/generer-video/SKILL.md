---
name: generer-video
description: Génère un clip vidéo MP4 muet à partir d'un texte (anglais) ou anime une image, sur une machine sans carte graphique (LTX-Video 2B), en format Shorts vertical, horizontal ou carré, un par un ou en file d'attente. À utiliser pour un Short, une bande-annonce, un plan d'ambiance ou une vidéo d'effet pour un flipbook.
---

# Générateur de vidéo (texte ou image → MP4)

Modèle : LTX-Video 2B 0.9.8 distillée (Lightricks, licence « LTX-Video Open Weights » : usage commercial libre pour les
entreprises sous 10 M$ de chiffre d'affaires annuel). Calculé sur le processeur. Pas de son.

## Lancer (installe tout seul la première fois, ≈ 15 Go, 10 à 20 min)
```
V=~/.claude/skills/generer-video/scripts/video.sh
bash $V --texte "A pirate ship sails into a storm, lightning, huge waves"
bash $V --image capture.png --texte "The camera slowly moves forward, waves sparkle" --format horizontal
bash $V --file ~/.claude/skills/generer-video/scripts/exemple_file.txt --dossier mes_clips/ --qualite express
```
| Option | Valeurs | Défaut |
|---|---|---|
| `--texte` | description en anglais | obligatoire sauf `--file` |
| `--image` | image à animer (recadrée au centre, jamais déformée) | aucune |
| `--format` | `shorts` (480x832), `horizontal` (832x480), `carre` (576x576) | `shorts` |
| `--duree` | secondes | 5 |
| `--qualite` | `express` (~1 min 40-2 min), `rapide` (~3 min), `normale` (~4 min) pour 5 s | `rapide` |
| `--sortie`, `--graine` | fichier MP4, tirage | `clip.mp4`, 42 |

File d'attente : une ligne par clip, `texte` ou `image | texte | format | durée` ; `#` = commentaire.
Variables : `GV_VENV` (défaut ~/ltx), `GV_MODELES` (défaut ~/models).

## Conseils
- Petit modèle : visages, mains et texte écrit dans l'image souvent ratés ; préférer décors, mer, ciel, effets, objets.
- Le premier clip d'une nouvelle taille prend ~30 s de plus.
- Ne pas lancer en même temps que generer-images ou un outil oia lourd.
- Après : `oia regarder clip.mp4` (skill `regarder-juger-video`), sous-titres et voix avec `creer-sous-titres` et `creer-voix-off`.
