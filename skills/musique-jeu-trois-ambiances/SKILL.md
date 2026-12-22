---
name: musique-jeu-trois-ambiances
description: Fabrique une musique de jeu en trois états (calme, exploration, combat) de même tempo, même tonalité et même longueur, qui se fondent sans coupure quand un combat commence ou finit. Rend trois pistes en boucle à importer dans Roblox et le module Luau qui règle leurs volumes. Jugée par l'oreille.
---

# Musique en couches (musique adaptative)

Moteur requis : skill `installer-boite-outils-ia`. Outil lourd : seul sur la machine. Description en anglais.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique_couches "pirate sea adventure, accordion, fiddle, cello" --bpm 110 --tonalite "D minor"
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique_couches "dark cursed island, low strings, choir" --bpm 96 --mesures 16 --dossier ile_maudite
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia musique_couches --depuis morceau.wav --bpm 120          # découpe une musique déjà faite
```

## Comment
La version combat (tout l'orchestre, batterie franche) est fabriquée par l'outil `musique` en plusieurs essais ;
l'oreille garde la meilleure. Elle est séparée (HTDemucs) en trois pistes calées à l'échantillon près :
harmonie, basse, rythme. Les trois additionnées redonnent exactement la musique de combat. La boucle démarre sur
la mesure où la reprise ne s'entend pas (saut de niveau au raccord ≤ 2 dB).

Dans le jeu, les trois pistes jouent ensemble en boucle et seul leur volume change :
calme = harmonie adoucie ; exploration = harmonie + basse + un peu de rythme ; combat = tout.

## Ce qu'il rend
`piste_harmonie.ogg`, `piste_basse.ogg`, `piste_rythme.ogg` (à importer comme Sound), un aperçu mp3 par état, un aperçu des
transitions, `MusiqueCouches.lua` (ModuleScript : `musique:Etat("combat")`, fondu de 1,5 s vers le combat et 4 s au retour) et `NOTICE.txt`
(où placer les Sound, volumes par état). L'oreille note chaque état.

## Fiabilité mesurée
Musique de port pirate, boucle de 24 s : calme 81/100, exploration 73/100, combat 63/100 (« bon ») ; l'intensité
monte d'un état à l'autre ; parts rythme 22 %, basse 20 %, harmonie 58 % ; somme exacte ; ~6 min de calcul pour 3 essais.

Modèles : ACE-Step (MIT) pour la musique, HTDemucs (Meta, MIT) pour la séparation.
