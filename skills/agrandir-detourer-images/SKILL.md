---
name: agrandir-detourer-images
description: Agrandit une image sans flou (×2 à ×4), enlève le fond (PNG transparent) ou fabrique une icône carrée détourée et centrée. À utiliser pour préparer une miniature, un visuel, une icône de jeu ou d'objet, ou détourer un personnage.
---

# Images : agrandir, détourer, icône

Modèles : Real-ESRGAN (BSD) pour agrandir, BiRefNet / ISNet (MIT / Apache 2.0) pour détourer. Moteur requis : skill `installer-boite-outils-ia`.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia agrandir image.png --facteur 4 --modele photo|dessin|rapide
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia detourer perso.png --modele precis|leger|simple --rogner
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia icone epee.png --taille 512 --contour 6
```
- agrandir : 256→1024 px en 4 à 12 s ; 1024→2048 px en ~3 min. Léger effet « peint » sur les détails fins.
- detourer : `precis` garde les objets fins (une épée) ; `simple` est 8 fois plus rapide mais laisse parfois des restes.
- icone (~22 s) : bonne à partir d'une image de 500 px ou plus ; sous ça, les objets fins disparaissent.
- Vérifier le résultat avec `bash ~/.claude/skills/installer-boite-outils-ia/outils/oia regarder image.png` (skill `regarder-juger-video`).
