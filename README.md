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
| `oia-musique-couches` | musique de jeu en trois états (calme, exploration, combat) qui se fondent sans coupure, module Luau compris |
| `oia-voix-pnj` | une voix fixe par personnage (marchand, pirate, boss…), 31 langues, registre des voix |
| `oia-traducteur` | textes d'un jeu → LocalizationTable Roblox en anglais, espagnol, portugais, noms propres gardés |
| `oia-equilibrage` | simule dégâts, recharges et PV des fruits et boss, signale le trop fort et le trop faible |
| `oia-perf-mobile` | repère dans le code Luau et les modèles ce qui ralentit un téléphone |
| `oia-miniature` | note une miniature ou une icône de jeu (lisible en petit, contraste, sujet), compare des variantes |
| `bac-a-sable-roblox` | fait tourner le code d'un jeu Roblox sans Studio : serveur et joueurs simulés, exploration automatique, tricheur, scénarios, rapport d'erreurs |
| `oia-journal-tests` | résume la sortie d'un test en Play : erreurs regroupées, cause probable, script et ligne |
| `oia-bande-annonce` | images et clips + textes + musique → Short vertical de 15 à 30 s, coupes sur le tempo |
| `oia-pistes` | sépare batterie, basse, instruments et voix d'un son ou d'une vidéo |
| `oia-video-fluide` | invente les images intermédiaires (24 → 48 ou 60 images/s, ralenti sans saccades) |
| `oia-agrandir-video` | agrandit une vidéo, plus nette et fidèle, son gardé |
| `oia-lire-texte` | lit le texte d'une capture ou d'une vidéo, sa taille sur téléphone, textes non traduits |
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
