---
name: creer-bruitages-jeu
description: Fabrique ou trouve des bruitages (sound effects) de jeu : épée, coup, explosion, pièce, sifflement, vagues, interface… par IA, par recette calculée ou dans une banque de 320 sons du domaine public, et laisse l'oreille garder le meilleur. À utiliser pour tout son de jeu ou de vidéo.
---

# Bruitages : son, bruiteur, decouper, banque

Moteur requis : skill `installer-boite-outils-ia`. Pour chaque besoin, faire jouer les trois sources et laisser l'oreille trancher.

## son : IA texte → bruitage (EzAudio XL, MIT)
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia son "Ocean waves crashing against a wooden ship hull" --duree 8 --sortie vagues.mp3
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia son "Metal clanging loudly several times" --duree 10 --essais 6 --coup \
      --cible "sword fight, steel blades clashing" --sortie epees.mp3
```
- Phrase simple en anglais. `--essais N` : N variantes jugées par l'oreille (~1 min 30 par variante de 10 s).
- `--cible` : ce que le son doit évoquer si ce n'est pas la phrase. `--coup` : le son démarre sur son choc le plus fort.
- Épées : le modèle comprend mal « sword » ; demander du métal qui s'entrechoque et juger avec `--cible`, comme ci-dessus.

## bruiteur : recettes calculées, sans IA (libres de droits)
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia bruiteur --liste                                  # epee, combat, sifflement, coup, explosion, piece, vagues
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia bruiteur piece --sortie piece.ogg                 # 16 variantes calculées, l'oreille garde la meilleure
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia bruiteur vagues --duree 12 --sortie mer.ogg       # ambiance en boucle exacte
```

## decouper : garder le meilleur coup isolé
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia decouper combat.mp3 --cible "sword clash, two metal blades hitting each other" --resonance epee --sortie coup.ogg
```
Coupe à chaque choc, fait écouter chaque morceau, garde le meilleur ; `--resonance` ajoute dessous la résonance d'une recette.

## banque : 320 bruitages professionnels du domaine public (sfx-kit, CC0)
```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia banque "sword swing whoosh" --combien 5           # les 5 plus proches
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia banque "sword swing whoosh" --sortie sifflement.ogg
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia banque --categories
```
Riche en interface, sifflements, impacts, réussites, alarmes ; pauvre en combat (utiliser son, bruiteur, decouper).
