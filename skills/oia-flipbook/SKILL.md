---
name: oia-flipbook
description: Transforme une vidéo d'effet (feu, explosion, fumée sur fond noir) en planche de vignettes (flipbook) pour un ParticleEmitter Roblox. À utiliser pour fabriquer la texture animée d'une particule.
---

# Flipbook (vidéo d'effet → planche de particules)

Sans IA (ffmpeg), ~1 s. Moteur requis : skill `oia-moteur` (paquets Python seulement, pas de modèle).

```
bash ~/.claude/skills/oia-moteur/outils/oia flipbook explosion.mp4                    # 16 vignettes dans une image 1024 x 1024
bash ~/.claude/skills/oia-moteur/outils/oia flipbook feu.mp4 --grille 8 --boucle
```
- L'effet doit être sur fond noir : le noir devient transparent.
- Dans Studio : ParticleEmitter → Texture, FlipbookLayout = Grid4x4 (ou 2x2, 8x8 selon `--grille`).
- La vidéo peut venir du skill `generateur-video` (« fire explosion on pure black background »).
