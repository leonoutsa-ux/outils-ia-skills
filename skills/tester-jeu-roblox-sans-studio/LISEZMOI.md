# Bac à sable Roblox

Fait tourner le **code Luau** d'un jeu Roblox sur une machine Linux sans écran, sans Roblox Studio.
Ce n'est pas un nouveau Studio : il n'y a ni dessin à l'écran ni vraie physique. C'est un moteur d'essai qui
exécute les scripts serveur et joueurs, avec un monde simplifié, pour trouver les erreurs avant d'ouvrir Studio.

## Lancer

```
bash ~/.claude/skills/tester-jeu-roblox-sans-studio/bas <place.rbxl | projet.project.json> [options]
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia bac <place.rbxl | projet.project.json> [options]   (même chose)
```

- Sans scénario : **exploration automatique**. Deux joueurs arrivent, cliquent sur tous les boutons visibles,
  appuient sur les touches courantes (E, Q, R, F, Z, X, C, V, 1-5, espace, Maj, clic), prennent leurs outils,
  parlent à tous les PNJ (ProximityPrompt, ClickDetector), marchent sur les zones à contact, se battent,
  l'un meurt et réapparaît, l'autre quitte puis revient (sauvegarde), puis le serveur ferme (BindToClose).
- `--tricheur` : un faux joueur envoie des valeurs bizarres (vide, nil, texte, -1, énorme, NaN, tables,
  Instances) à chaque RemoteEvent / RemoteFunction écouté par le serveur, y compris après les mots que le vrai jeu
  envoie (« M1 », « Acheter »…). Les erreurs serveur qui en sortent sont des failles à corriger.
- `--scenario fichier.luau` : un scénario écrit à la main (exemples dans `scenarios/`).
- `--rapport f.md` : où écrire le rapport (par défaut `/tmp/bac-a-sable/rapport-<jeu>.md`).
- `--donnees sauvegarde.json` : garde les DataStore entre deux lancements.
- `--studio` (RunService:IsStudio() vrai), `--mobile` (écran tactile), `--immediat` (événements immédiats
  au lieu de différés), `--prints` (montre les print du jeu), `--bavard`, `--duree s`, `--hz n`, `--seul X`.

Un projet Rojo est construit tout seul avec Rojo. Une place `.rbxl`/`.rbxlx` et un modèle `.rbxm` se lisent directement.

## Le rapport

1. **Erreurs** : message exact, script et ligne, contexte (serveur ou joueur), moment et étape du scénario, pile d'appels.
2. **Avertissements** : `warn()` du jeu et pièges repérés par le bac à sable (WaitForChild sans fin, Remote qui
   envoie une fonction ou une Instance que l'autre côté ne voit pas, table mixte, DataStore trop sollicité,
   changement fait côté joueur que le serveur ne verra pas, Kick, animation sans AnimationId…).
3. **Vérifications** du scénario (✅ / ❌).
4. **Tricheur** et **achats simulés**.
5. **API non simulées rencontrées** : tout ce que le jeu appelle et que le bac à sable ne reproduit pas
   (listé, jamais ignoré en silence).
6. **Journal** : arrivées, morts, réapparitions, achats, badges, téléportations, étapes du scénario.

## Ce qui est simulé

- Arbre d'Instances complet d'après la liste officielle des API Roblox (970 classes) : propriétés et valeurs par
  défaut, héritage, IsA, FindFirstChild, WaitForChild (avec l'avertissement « Infinite yield »), Clone (références
  remises), Destroy, attributs, étiquettes, Changed / GetPropertyChangedSignal, ChildAdded, DescendantAdded…
  Un nom ou une propriété qui n'existe pas donne la même erreur que Roblox.
- Types : Vector3, CFrame, Color3, UDim2, Enum (complété par la liste officielle), TweenInfo, RaycastParams,
  OverlapParams, Random, DateTime, BrickColor, NumberSequence…
- Horloge simulée : task.spawn/defer/delay/wait/cancel, wait/spawn/delay, os.clock, tick. Une minute de jeu passe
  en quelques secondes. Événements **différés** comme Roblox (SignalBehavior par défaut).
- Un serveur et plusieurs joueurs, chacun avec son contexte : `Players.LocalPlayer`, `RunService:IsClient()`,
  `require` séparé, `_G` séparé. ServerStorage et ServerScriptService invisibles côté joueur.
  **Ce qu'un joueur change chez lui reste chez lui** (comme le FilteringEnabled de Roblox) ; seul le mouvement de
  son propre personnage part au serveur.
- RemoteEvent, UnreliableRemoteEvent, RemoteFunction (latence d'une image, arguments copiés comme le vrai réseau),
  BindableEvent / BindableFunction.
- Joueurs : Player, PlayerGui (StarterGui copié, ResetOnSpawn), Backpack (StarterPack), PlayerScripts,
  StarterCharacterScripts, StarterCharacter, personnage R15 approximatif (15 pièces, Motor6D, attaches),
  Humanoid (vie, dégâts, mort, réapparition, MoveTo, saut, états), Animator et pistes d'animation (durée 1 s,
  repères au milieu), outils (Equipped, Activated), souris, clavier, ContextActionService, ProximityPrompt,
  ClickDetector, boutons d'interface.
- Services : RunService, TweenService (vrais assouplissements), Debris, CollectionService, DataStoreService
  (en mémoire, limites de taille et de types vérifiées), MarketplaceService (ProcessReceipt, pass), HttpService
  (JSON), TextService, MessagingService, MemoryStoreService, PathfindingService (ligne droite), BadgeService,
  TeleportService, PolicyService, LocalizationService, AssetService (EditableMesh), Sound, Camera…
- Monde : positions, soudures (Weld, Motor6D, WeldConstraint), Touched / TouchEnded, Raycast,
  GetPartBoundsInRadius / InBox, GetPartsInPart, vitesses (BodyVelocity, LinearVelocity, AssemblyLinearVelocity),
  gravité des personnages (ils tombent, sautent, atterrissent), Terrain:Fill… qui sert de sol.

## Ce qui reste approximatif

La physique et le rendu sont approximatifs : les pièces sont des boîtes, il n'y a pas de collisions latérales
(on traverse les murs), seules les personnes ont une gravité, les forces (VectorForce, BodyGyro…) sont ignorées,
rien n'est dessiné (pas de capture d'écran), les animations n'ont pas de vraie durée, le relief déjà sculpté dans
une place (Terrain) n'existe pas, et le réseau n'a pas de vraie latence ni de pertes. Un jeu qui passe le bac à sable
peut encore avoir des soucis d'affichage, de physique ou de ressenti : Studio reste le juge final pour ça.

## Écrire un scénario

Un scénario est un fichier Luau qui reçoit `S` (et `B`, `workspace`, `game`, `Vector3`, `CFrame`, `Enum`…) :

```lua
S.attendre(2)
local leo = S.connecter("Leo")
leo:cliquer("Jouer")                       -- bouton par nom ou par texte
leo:parler("Workspace.PNJ.Marchand")       -- son ProximityPrompt ou ClickDetector
leo:aller("Workspace.Quete.Zone")          -- marche (Touched en chemin) ; leo:teleporter(...) pour sauter
leo:viser("Workspace.Ennemis.Bandit") leo:touche("clic") leo:touche("E") leo:touche("Z", 0.5)
leo:equiper("Epee") leo:activer()
leo:envoyer("ReplicatedStorage.Remotes.Attaque", "M1")   -- comme le client
local recus = leo:espionner("Remotes.Scene")             -- tout ce que ce joueur reçoit
leo:acheterProduit(12345) leo:acheterPass(678)
leo:degats(30) leo:mourir() leo:attendreReapparition()
S.verifier(leo:stat("Gold") >= 10, "Le joueur gagne de l'or")
S.verifier(leo:voitTexte("Quête acceptée"), "La quête s'affiche")
leo:vue(function() ... end)  -- regarder le monde avec les yeux de ce joueur
leo:quitter()
```

Autres outils : `S.trouver(chemin)`, `S.chercher(nom)`, `S.tous(classe)`, `S.serveur(f)`, `S.require(module)`,
`S.creer(classe, props, parent)`, `S.pnj(nom, position, parent, vie)`, `S.phase(nom)`, `S.journal(texte)`,
`S.fichier("chemin")` (fichier lu avant le départ), `S.evaluer(texte)`, `S.fermer()`.

## Fichiers

- `bas` : le lanceur. `moteur/` : le moteur (Luau, exécuté par Lune).
- `donnees/api.json` : liste officielle des classes Roblox (tirée de l'API-Dump de Studio).
- `scenarios/` : scénarios d'exemple (`exemple.luau`).
- Outils : Lune 0.11.2 (MPL 2.0) et Rojo 7.8.0 (MPL 2.0), copiés dans `~/.local/share/bac-a-sable-roblox`
  au premier lancement.
