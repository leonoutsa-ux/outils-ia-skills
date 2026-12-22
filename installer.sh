#!/bin/bash
# Installe les skills de ce dépôt pour Claude Code.
#   bash installer.sh                    copie les skills dans ~/.claude/skills
#   bash installer.sh --cible DOSSIER    les copie ailleurs (ex. .claude/skills d'un projet)
#   bash installer.sh --moteur           installe aussi les programmes et modèles des outils oia (≈ 36 Go)
#   bash installer.sh --images --video   installe aussi les générateurs d'images (≈ 35 Go) et de vidéo (≈ 15 Go)
set -e
ICI="$(cd "$(dirname "$0")" && pwd)"
CIBLE="$HOME/.claude/skills"; MOTEUR=0; IMAGES=0; VIDEO=0
while [ $# -gt 0 ]; do
  case "$1" in
    --cible) CIBLE="$2"; shift ;;
    --moteur) MOTEUR=1 ;;
    --images) IMAGES=1 ;;
    --video) VIDEO=1 ;;
    -h|--help) sed -n 2,6p "$0"; exit 0 ;;
    *) echo "Option inconnue : $1"; exit 1 ;;
  esac; shift
done
mkdir -p "$CIBLE"
# anciens noms des skills (avant le 22 déc. 2026) : retirés pour ne pas avoir chaque skill en double
for v in bac-a-sable-roblox generateur-images generateur-video oia-agrandir-video oia-animation oia-atelier-3d oia-bande-annonce oia-bruitages oia-equilibrage oia-flipbook oia-images oia-journal-tests oia-lire-texte oia-luau oia-materiau oia-miniature oia-moteur oia-musique-couches oia-musique oia-oreille oia-perf-mobile oia-pistes oia-regarder oia-soustitres oia-terrain-ciel oia-traducteur oia-video-fluide oia-voix-pnj oia-voix oia-yeux-da; do [ -d "$CIBLE/$v" ] && rm -rf "$CIBLE/$v" && echo "ancien nom retiré : $v"; done
for s in "$ICI"/skills/*/; do
  n=$(basename "$s")
  rm -rf "$CIBLE/$n"; cp -r "$s" "$CIBLE/$n"
  echo "skill installé : $n"
done
if [ "$CIBLE" != "$HOME/.claude/skills" ]; then
  echo "Attention : les SKILL.md citent ~/.claude/skills ; remplacer ce chemin par $CIBLE en les lisant."
fi
[ $MOTEUR = 1 ] && bash "$CIBLE/installer-boite-outils-ia/outils/installer.sh"
[ $IMAGES = 1 ] && bash "$CIBLE/generer-images/scripts/installer.sh"
[ $VIDEO = 1 ] && bash "$CIBLE/generer-video/scripts/installer.sh"
echo "Fini. Les skills sont pris en compte au prochain démarrage de Claude Code."
[ $MOTEUR = 0 ] && echo "Programmes et modèles oia : bash $CIBLE/installer-boite-outils-ia/outils/installer.sh (une fois par machine)."
exit 0
