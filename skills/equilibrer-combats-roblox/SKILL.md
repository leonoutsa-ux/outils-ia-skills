---
name: equilibrer-combats-roblox
description: Simule les combats d'un jeu Roblox (fruits, armes, sorts, boss) à partir d'un tableau ou du code Luau de config, et signale ce qui est trop fort ou trop faible (dégâts par seconde, rapport à la rareté, recharge, énergie, contrôle, temps pour tuer un boss), avec une image. À utiliser avant de toucher aux chiffres d'équilibrage ou pour vérifier une nouvelle attaque.
---

# Équilibrage

Moteur requis : skill `installer-boite-outils-ia`. Calcul pur, quelques secondes, aucun modèle.

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia equilibrage --modele fruits.csv                  # écrit un tableau vide à remplir
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia equilibrage fruits.csv --boss boss.csv
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia equilibrage FruitsConfig.luau --duree 60 --tolerance 0.3
```
Colonnes : fruit, rarete, attaque, degats, recharge, energie, portee, zone, controle (s), coups. Le code Luau
d'une table de config (Damage, Cooldown, Rarity…) est lu directement.
Boss : nom, pv, degats, recharge, cible (secondes voulues pour le battre).

## Ce qu'il rend
`rapport.md` (alertes classées, en français), `resultats.csv`, `puissance.png` (puissance de chaque fruit
face à ce qu'attend sa rareté). Chaque fruit est joué 60 s en combo optimal sous contrainte d'énergie.

## Fiabilité mesurée
Sur 8 tableaux de 30 fruits avec 6 erreurs cachées chacun : 48 erreurs trouvées sur 48, aucune fausse alerte.
