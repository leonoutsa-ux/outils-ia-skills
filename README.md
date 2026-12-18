# outils-ia-skills

Des skills Claude Code, en français, pour fabriquer et juger des médias de jeu et de vidéo avec des IA gratuites qui
tournent sur une machine Linux sans carte graphique (4 cœurs, 16 Go suffisent) : voix off, sous-titres, images, musique,
bruitages, matières PBR, flipbooks, outils Roblox (code Luau, terrain, ciel, 3D, animation), et une oreille et des yeux pour vérifier le résultat avant de le livrer.

## Les skills
| Skill | Ce qu'il fait |
|---|---|
| `oia-moteur` | le code commun, l'installeur et les règles d'usage (à installer en premier) |
| `oia-voix` | texte → voix off, français (10 voix) et anglais (8 voix) |
| `oia-soustitres` | audio ou vidéo → .srt, gravure style Shorts |
| `oia-images` | agrandir ×2 à ×4, détourer, icône carrée |
| `oia-musique` | texte → musique ou boucle sans coupure, meilleure variante gardée par l'oreille |
| `oia-bruitages` | bruitages par IA, par recette calculée, découpe du meilleur coup, banque de 320 sons CC0 |
| `oia-materiau` | texte ou photo → 5 textures PBR raccordables (noms des cases Roblox Studio) |
| `oia-flipbook` | vidéo d'effet → planche de particules Roblox |
| `oia-oreille` | juge un son, une voix ou une musique : avis, note sur 10, image du son, classement d'essais |
| `oia-regarder` | juge une vidéo ou une image : planche horodatée, défauts, avant/après |
| `oia-yeux-da` | juge une interface de jeu (note /100) ou un effet VFX, comme un directeur artistique |
| `oia-luau` | vérifie, range, extrait et assemble du code Roblox (selene, luau-lsp, StyLua, Rojo) |
| `oia-terrain-ciel` | terrain Roblox (5 genres) et ciel à 360° en 6 images Skybox, avec notice d'import |
| `oia-atelier-3d` | fiche, allègement sous 20 000 triangles, dépliage UV, conversion, textures SurfaceAppearance |
| `oia-animation` | vidéo ou photo d'une personne → animation R15 (.rbxm) avec aperçu et notice Studio |
| `generateur-images` | texte → image (FLUX.2 klein 4B, SANA-Sprint), modification d'image |
| `generateur-video` | texte ou image → clip MP4 (LTX-Video 2B), file d'attente |

## Installer
```
git clone https://github.com/leonoutsa-ux/outils-ia-skills.git
cd outils-ia-skills
bash installer.sh                 # copie les skills dans ~/.claude/skills
bash installer.sh --moteur        # + programmes et modèles des outils oia (≈ 36 Go, 15 à 30 min)
bash installer.sh --images --video   # + générateurs d'images et de vidéo (≈ 50 Go)
```
Ensuite, dans Claude Code, il suffit de demander (« fais-moi une voix off… », « écoute ce son… ») : le bon skill se charge.
Tout s'installe dans le dossier personnel (`~/oia`, `~/img`, `~/ltx`, `~/models`) ; rien n'est installé ailleurs.
`bash ~/.claude/skills/oia-moteur/outils/installer.sh --verifier` contrôle que chaque modèle est encore en ligne.

## Ce que le dépôt ne contient pas
Aucun poids de modèle (téléchargés à l'installation depuis leurs sources officielles, versions figées), aucun son, image ou
vidéo générés, aucune clé ni jeton. Seule exception : l'index de la banque de sons (`oia-moteur/outils/banque/`), qui décrit
les 320 sons CC0 de sfx-kit ; les sons eux-mêmes sont téléchargés à l'installation.

Sources et licences : [SOURCES-ET-LICENCES.md](SOURCES-ET-LICENCES.md).
