---
name: video-en-flipbook-particules
description: Transforme une vidéo d'effet (feu, explosion, fumée sur fond noir) en planche de vignettes (flipbook) pour un ParticleEmitter Roblox. À utiliser pour fabriquer la texture animée d'une particule.
---

# Flipbook (vidéo d'effet → planche de particules)

Sans IA (ffmpeg), ~1 s. Moteur requis : skill `installer-boite-outils-ia` (paquets Python seulement, pas de modèle).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia flipbook explosion.mp4                    # 16 vignettes dans une image 1024 x 1024
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia flipbook feu.mp4 --grille 8 --boucle
```
- L'effet doit être sur fond noir : le noir devient transparent.
- Dans Studio : ParticleEmitter → Texture, FlipbookLayout = Grid4x4 (ou 2x2, 8x8 selon `--grille`).
- La vidéo peut venir du skill `generer-video` (« fire explosion on pure black background »).
