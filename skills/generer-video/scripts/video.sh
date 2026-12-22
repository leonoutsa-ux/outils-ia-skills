#!/usr/bin/env bash
# Lance le générateur ; installe d'abord tout si l'ordi cloud a été remis à neuf.
ICI="$(cd "$(dirname "$0")" && pwd)"
VENV="${GV_VENV:-$HOME/ltx}"; M="${GV_MODELES:-$HOME/models}"
if [ ! -x "$VENV/bin/python" ] || [ ! -f "$M/t5_bf16/.complet" ] || [ ! -s "$M/ltx2b/ltxv-2b-0.9.8-distilled.safetensors" ]; then
  echo "Générateur pas installé sur cet ordi : installation d'abord."
  bash "$ICI/installer.sh" || exit 1
fi
export GV_MODELES="$M"
exec "$VENV/bin/python" "$ICI/generer.py" "$@"
