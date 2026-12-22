---
name: voix-pnj-jeu
description: Fait parler les PNJ d'un jeu (marchands, pirates, boss, vieux marins…) avec une voix propre à chaque personnage, toujours la même, en français, anglais et 29 autres langues. Une réplique par ligne dans un fichier texte ; un registre garde la voix de chacun. Chaque réplique est jugée par l'oreille et refaite si elle est ratée.
---

# Voix de PNJ

Moteur requis : skill `installer-boite-outils-ia`. ~10 s de calcul par réplique.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix_pnj repliques.txt                         # -> voix_pnj/<Personnage>/<langue>_<n>.ogg
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix_pnj repliques.txt --langues fr,en,es,pt   # traductions manquantes faites par « traducteur »
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix_pnj --registre                            # qui a quelle voix
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia voix_pnj --essai "Capitaine Rouille" boss       # entendre un personnage
```

Format de `repliques.txt`, une réplique par ligne :
```
Bao (marchand, homme) : Bienvenue à bord, matelot !
Bao : Reviens quand tu auras des Berry.
Capitaine Rouille (boss) : Tu n'aurais jamais dû poser le pied sur mon navire.
Capitaine Rouille [en] : You should never have set foot on my ship.
```
Rôles : marchand, pirate, boss, capitaine, marin, vieux, mousse, garde, sirène, fantôme, narrateur, villageois.

## Ce qu'il rend
Un fichier son par réplique et par langue, rangé par personnage, et `registre_voix.json` : voix de base, débit et
traitement du rôle (le boss a une voix plus pleine et un léger écho). Un nouveau personnage ne prend jamais le
réglage d'un autre, et la voix d'un personnage ne change plus.

## Fiabilité mesurée
14 répliques (7 personnages, français et anglais) : note moyenne de l'oreille 93/100, toutes les phrases bien dites,
6 voix différentes, 2 min 25 au total.

Modèle : Supertonic-3 (Supertone, OpenRAIL, usage commercial permis).
