---
name: verifier-code-luau-roblox
description: Vérifie, range, extrait et assemble du code Roblox (Luau) sans ouvrir Studio, avec des explications en français. À utiliser avant de livrer un script Roblox, pour trouver les erreurs d'un jeu (.rbxl, .rbxm, dossier de scripts) ou pour fabriquer un fichier Roblox depuis des fichiers (Rojo).
---

# Code Luau (vérifier, ranger, extraire, construire)

Outils libres, rien n'est envoyé nulle part : selene (pièges Roblox), luau-lsp (types, avec les définitions officielles de Roblox), StyLua (mise en forme), Rojo (assemblage), Lune (lecture des fichiers Roblox). Moteur requis : skill `installer-boite-outils-ia` (partie « Outils Roblox » de l'installeur).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia luau verifier dossier_de_scripts/     # ou un .luau, un jeu.rbxl, un modele.rbxm
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia luau verifier jeu.rbxl --strict --json rapport.json
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia luau ranger dossier_de_scripts/
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia luau extraire jeu.rbxl scripts/       # sort tous les scripts du fichier
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia luau construire scripts/ sortie.rbxm  # ou .rbxl (--dans ServerScriptService)
```

## Quand l'utiliser
- Avant de livrer ou coller un script dans Studio : `verifier`, corriger, revérifier jusqu'à zéro erreur.
- Pour relire le code d'un jeu existant sans Studio : `extraire`, puis `verifier` sur le dossier.
- `--tout` montre toutes les alertes ; `--strict` signale aussi les objets que le code suppose présents dans le jeu.

## Dans Roblox Studio
- Un `.rbxm` fabriqué par `construire` se glisse dans la fenêtre 3D ou se charge par clic droit sur un service > Insert from File.
- Un `.rbxl` s'ouvre par Fichier > Ouvrir.

## Exemple
Un script de boutique piégé exprès : 5 erreurs et 6 remarques trouvées, chacune expliquée en français ; la version corrigée passe sans rien.
