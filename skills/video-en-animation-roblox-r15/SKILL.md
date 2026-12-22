---
name: video-en-animation-roblox-r15
description: Transforme une vidéo (ou une photo) d'une personne en animation R15 pour Roblox (KeyframeSequence .rbxm), avec un aperçu vidéo et une notice d'import Studio ; rejoue aussi n'importe quelle animation R15 en vidéo. À utiliser pour une emote, une garde, un coup ou une marche à partir d'un film.
---

# Animation R15 (vidéo → Roblox)

Suivi du corps : MediaPipe Pose (Google, Apache 2.0), sans carte graphique, ~6 s. Fichier relu par Lune pour prouver que Studio saura l'ouvrir. Moteur requis : skill `installer-boite-outils-ia` (partie « Outils Roblox » de l'installeur, qui crée `venv-pose` et télécharge le modèle de pose).

```
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia animation video danse.mp4 --nom Danse
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia animation video coup.mp4 --debut 1 --fin 3 --nom CoupDeSabre
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia animation video marche.mp4 --boucle --priorite deplacement
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia animation photo pose.jpg --nom Victoire
bash ~/.claude/skills/installer-boite-outils-ia/outils/oia animation apercu fichier.rbxm      # rejouer une animation R15 en vidéo
```
- Options : `--sortie` (nom des fichiers), `--ips` (24 par défaut), `--priorite repos|deplacement|action`, `--lissage 0..1`, `--garder-orientation`.
- La personne doit être visible en entier. Bras pointé vers la caméra = geste le moins fidèle : finir dans l'Éditeur d'animation.
- Fichiers : `<nom>.rbxm`, `<nom>_apercu.mp4` (vidéo + squelette + avatar de face et de profil), `<nom>_notice.txt`. Regarder l'aperçu avant de livrer.

## Import dans Studio (la notice le redit)
1. Glisser le `.rbxm` dans la fenêtre 3D : un KeyframeSequence apparaît dans l'Explorateur.
2. Essai sur un avatar R15 sans rien envoyer (barre de commandes) :
   ```lua
   local seq = workspace:FindFirstChild("Danse", true)
   local id = game:GetService("AnimationClipProvider"):RegisterAnimationClip(seq)
   local anim = Instance.new("Animation"); anim.AnimationId = id
   workspace.Rig.Humanoid.Animator:LoadAnimation(anim):Play()   -- « Rig » = l'avatar d'essai
   ```
3. Pour le jeu publié : ouvrir dans l'Éditeur d'animation, « … » > Publish to Roblox, puis mettre le numéro obtenu dans un objet Animation. Cet envoi passe par la modération du compte : c'est le propriétaire du jeu qui le fait.
