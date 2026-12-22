---
name: tester-jeu-roblox-sans-studio
description: Fait tourner le code Luau d'un jeu Roblox (place .rbxl/.rbxlx, modèle .rbxm ou projet Rojo) sans Roblox Studio, sur une machine Linux sans écran : serveur et joueurs simulés, exploration automatique, faux tricheur sur les Remotes, scénarios écrits en Luau, rapport d'erreurs. À utiliser pour tester un jeu Roblox quand Studio n'est pas disponible, avant de le donner à essayer dans Studio.
---

# Bac à sable Roblox

Moteur d'essai (pas un clone de Studio) : il exécute les scripts serveur et joueurs avec un monde simplifié et
liste tout ce qui casse. Lune 0.11.2 et Rojo 7.8.0 (MPL 2.0) sont téléchargés au premier lancement.

## Lancer
```
B=~/.claude/skills/tester-jeu-roblox-sans-studio
bash $B/bas jeu.rbxl                              # exploration automatique : 2 joueurs qui touchent à tout
bash $B/bas default.project.json --tricheur       # + valeurs bizarres envoyées à chaque Remote
bash $B/bas jeu.rbxl --scenario mon-test.luau     # scénario à la main (voir scenarios/exemple.luau)
```
Options : `--rapport f.md`, `--donnees sauvegarde.json` (DataStore gardés entre deux lancements), `--studio`,
`--mobile`, `--immediat`, `--prints`, `--bavard`, `--duree s`, `--hz n`.

## Le rapport
Erreurs (message exact, script, ligne, côté serveur ou joueur, étape du scénario, pile), avertissements
(`warn` du jeu, WaitForChild sans fin, Remote qui perd une Instance ou une fonction, table mixte, changement fait
côté joueur que le serveur ne voit pas, DataStore trop sollicité…), vérifications du scénario, résultat du
tricheur, achats, API non simulées rencontrées (toujours listées), journal.

## Ce qui est simulé
Arbre d'Instances d'après l'API-Dump officiel (propriétés, défauts, erreurs « is not a valid member »),
événements différés comme Roblox, horloge simulée (task, wait, os.clock), un contexte par joueur (LocalPlayer,
require et _G séparés, changements locaux qui restent locaux, ServerStorage invisible côté joueur), RemoteEvent /
RemoteFunction avec copie des arguments, personnage R15 approximatif, Humanoid (vie, mort, réapparition, MoveTo,
saut, gravité), animations, outils, clavier, souris, ProximityPrompt, ClickDetector, boutons d'interface,
TweenService, DataStoreService en mémoire, MarketplaceService, CollectionService, HttpService (JSON), Raycast,
GetPartBoundsInRadius/InBox, Touched, soudures, vitesses, Terrain:Fill… comme sol.

La physique et le rendu restent approximatifs (pas de collisions latérales, pas de dessin, forces ignorées,
relief sculpté absent) : Studio reste le juge pour l'affichage et le ressenti.

## Scénario (extrait)
```lua
S.attendre(2)
local j = S.connecter("Testeur")
j:cliquer("Jouer")
j:parler("Workspace.PNJ.Marchand")
j:viser("Workspace.Ennemis.Bandit") j:touche("clic")
S.verifier(j:stat("Gold") >= 10, "Le joueur gagne de l'or")
```
Toutes les commandes : `LISEZMOI.md`.
