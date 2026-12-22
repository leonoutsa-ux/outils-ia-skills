---
name: ecouter-juger-son
description: Écoute un son, une voix ou une musique et rend un avis (BON / À REFAIRE), une note sur 10, des mesures et une image du son ; classe plusieurs essais. À utiliser avant de livrer tout fichier audio, pour vérifier qu'un son est le bon, qu'une voix est bien prononcée ou qu'une musique joue juste.
---

# L'oreille (ecouter)

Moteur requis : skill `installer-boite-outils-ia`. ~2 min 30 de chargement, puis 5 à 15 s par fichier (un seul chargement pour plusieurs fichiers).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ecouter bruitage.mp3 --description "sword fight, steel blades clashing"
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ecouter voix.mp3 --texte "Bienvenue à bord, moussaillon." --langue fr
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ecouter boucle.ogg --description "calm island village, marimba" --bpm 100 --boucle
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia ecouter a.mp3 b.mp3 c.mp3 --description "ocean waves"        # classe plusieurs essais
```
Options : `--rapide` (sans notes de qualité), `--json`, `--sans-image`, `--image dossier` (défaut /tmp/oia_ecoute).
Description en anglais ; une description à virgules est comprise morceau par morceau.

## Ce qu'elle rend
Niveau, saturation, silences, graves/aigus, raccord de boucle, tempo ; étiquettes entendues et une phrase écrite par un juge ;
vote d'un jury de 4 juges (CLAP LAION ×3, CLAP Microsoft) avec le rang de la description parmi une cinquantaine ;
note sur 10 selon la sorte de son ; avis ; image du son (forme d'onde + spectrogramme).

## Fiabilité mesurée
- Bon son ? Sur 400 vrais bruits de 50 sortes, bonne description en tête 95,5 fois sur 100, dans les 3 premières 99,8 fois sur 100.
- Bruitage : un original professionnel est préféré à sa copie abîmée 218 fois sur 236.
- Musique : vraie musique préférée à sa copie abîmée 60/60 ; vrai air préféré à des notes au hasard 36/36.
- Voix française : voix propre préférée à sa copie avec accent, robotique, trop rapide ou lente dans 99 à 100 cas sur 100.

Modèles : AST (BSD-3), 4 CLAP (Apache 2.0 ; poids Microsoft MS-PL), Audiobox Aesthetics (CC-BY 4.0), DNSMOS et UTMOS (MIT),
Whisper (MIT), wav2vec2 français (Apache 2.0). Ils notent seulement : rien d'eux ne finit dans un jeu.
