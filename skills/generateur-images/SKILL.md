---
name: generateur-images
description: Génère des images PNG à partir d'un texte (anglais) ou modifie une image, sur une machine sans carte graphique : décors, miniatures YouTube, images de départ pour une vidéo, icônes, visuels de jeu. À utiliser quand il faut une image et qu'aucun service d'image payant n'est voulu.
---

# Générateur d'images (texte → PNG)

| Moteur | Modèle | Licence | Temps (CPU 4 cœurs) |
|---|---|---|---|
| `qualite` (défaut) | FLUX.2 [klein] 4B, 4 étapes | Apache 2.0 | ~80-100 s par image ; ~3,5 min avec `--image` |
| `rapide` | SANA-Sprint 1.6B, 2 étapes | Apache 2.0 | ~15-20 s |

## Installer (une fois, ≈ 35 Go)
```
bash ~/.claude/skills/generateur-images/scripts/installer.sh     # GEN_IMG_VENV (défaut ~/img), GEN_IMG_MODELES (défaut ~/models)
```

## Lancer
```
P=~/img/bin/python; G=~/.claude/skills/generateur-images/scripts/generer.py
$P $G "pirate ship near an island at sunset, no text, no logo" --format carre
$P $G "..." --format vertical --nombre 3 --graine 7 --moteur rapide
$P $G --fichier ~/.claude/skills/generateur-images/scripts/exemple_prompts.txt --dossier sorties --nom decor
$P $G "same scene at night" --image depart.png        # modifier une image (moteur qualite)
```
Formats : `carre`, `vertical`/`short` (768x1344), `horizontal`, `miniature` (1280x720), `icone`, ou `LxH`.
Même `--graine` + même texte = même image.

## Conseils
- Prompts en anglais. Ajouter « no text, no logo » : le moteur qualité invente parfois un faux logo dans un coin.
- Le moteur qualité suit mieux le texte, écrit des titres lisibles et sait modifier une image ; le rapide sert aux brouillons.
- Ne pas lancer en même temps que generateur-video ou un outil oia lourd (mémoire 16 Go).
- Vérifier chaque image avec le skill `oia-regarder` (coins pour les faux logos).
