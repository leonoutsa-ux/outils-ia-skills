# outils-ia-skills

Des skills Claude Code, en français, pour fabriquer et juger des médias de jeu et de vidéo avec des IA gratuites qui
tournent sur une machine Linux sans carte graphique (4 cœurs, 16 Go suffisent) : voix off, sous-titres, images, musique,
bruitages, matières PBR, flipbooks, outils Roblox (code Luau, terrain, ciel, 3D, animation), et une oreille et des yeux pour vérifier le résultat avant de le livrer.

## Les skills
| Skill | Ce qu'il fait |
|---|---|
| `installer-boite-outils-ia` | le code commun, l'installeur et les règles d'usage (à installer en premier) |
| `creer-voix-off` | texte → voix off, français (10 voix) et anglais (8 voix) |
| `creer-sous-titres` | audio ou vidéo → .srt, gravure style Shorts |
| `agrandir-detourer-images` | agrandir ×2 à ×4, détourer, icône carrée |
| `composer-musique` | texte → musique ou boucle sans coupure, meilleure variante gardée par l'oreille |
| `creer-bruitages-jeu` | bruitages par IA, par recette calculée, découpe du meilleur coup, banque de 320 sons CC0 |
| `creer-matiere-pbr` | texte ou photo → 5 textures PBR raccordables (noms des cases Roblox Studio) |
| `video-en-flipbook-particules` | vidéo d'effet → planche de particules Roblox |
| `ecouter-juger-son` | juge un son, une voix ou une musique : avis, note sur 10, image du son, classement d'essais |
| `regarder-juger-video` | juge une vidéo ou une image : planche horodatée, défauts, avant/après |
| `juger-interface-vfx-jeu` | juge une interface de jeu (note /100) ou un effet VFX, comme un directeur artistique |
| `verifier-code-luau-roblox` | vérifie, range, extrait et assemble du code Roblox (selene, luau-lsp, StyLua, Rojo) |
| `creer-terrain-ciel-roblox` | terrain Roblox (5 genres) et ciel à 360° en 6 images Skybox, avec notice d'import |
| `preparer-modele-3d-roblox` | fiche, allègement sous 20 000 triangles, dépliage UV, conversion, textures SurfaceAppearance |
| `video-en-animation-roblox-r15` | vidéo ou photo d'une personne → animation R15 (.rbxm) avec aperçu et notice Studio |
| `musique-jeu-trois-ambiances` | musique de jeu en trois états (calme, exploration, combat) qui se fondent sans coupure, module Luau compris |
| `voix-pnj-jeu` | une voix fixe par personnage (marchand, pirate, boss…), 31 langues, registre des voix |
| `traduire-jeu-roblox` | textes d'un jeu → LocalizationTable Roblox en anglais, espagnol, portugais, noms propres gardés |
| `equilibrer-combats-roblox` | simule dégâts, recharges et PV des fruits et boss, signale le trop fort et le trop faible |
| `trouver-lag-mobile-roblox` | repère dans le code Luau et les modèles ce qui ralentit un téléphone |
| `juger-miniature-icone` | note une miniature ou une icône de jeu (lisible en petit, contraste, sujet), compare des variantes |
| `tester-jeu-roblox-sans-studio` | fait tourner le code d'un jeu Roblox sans Studio : serveur et joueurs simulés, exploration automatique, tricheur, scénarios, rapport d'erreurs |
| `resumer-sortie-studio` | résume la sortie d'un test en Play : erreurs regroupées, cause probable, script et ligne |
| `monter-bande-annonce` | images et clips + textes + musique → Short vertical de 15 à 30 s, coupes sur le tempo |
| `separer-pistes-audio` | sépare batterie, basse, instruments et voix d'un son ou d'une vidéo |
| `fluidifier-video` | invente les images intermédiaires (24 → 48 ou 60 images/s, ralenti sans saccades) |
| `agrandir-video-nette` | agrandit une vidéo, plus nette et fidèle, son gardé |
| `lire-texte-capture-video` | lit le texte d'une capture ou d'une vidéo, sa taille sur téléphone, textes non traduits |
| `generer-images` | texte → image (FLUX.2 klein 4B, SANA-Sprint), modification d'image |
| `generer-video` | texte ou image → clip MP4 (LTX-Video 2B), file d'attente |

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
`bash ~/.claude/skills/installer-boite-outils-ia/outils/installer.sh --verifier` contrôle que chaque modèle est encore en ligne.

## Ce que le dépôt ne contient pas
Aucun poids de modèle (téléchargés à l'installation depuis leurs sources officielles, versions figées), aucun son, image ou
vidéo générés, aucune clé ni jeton. Seule exception : l'index de la banque de sons (`installer-boite-outils-ia/outils/banque/`), qui décrit
les 320 sons CC0 de sfx-kit ; les sons eux-mêmes sont téléchargés à l'installation.

Sources et licences : [SOURCES-ET-LICENCES.md](SOURCES-ET-LICENCES.md).
