#!/usr/bin/env bash
# Remet en place le générateur vidéo sur l'ordi cloud (après une remise à neuf du disque).
# Tout vient de sources officielles : PyPI pour les paquets, Hugging Face (Lightricks) pour le modèle.
# Usage : bash installer.sh          (≈ 15 Go à télécharger, 10 à 20 minutes)
# Variables possibles : GV_VENV (défaut ~/ltx), GV_MODELES (défaut ~/models)
set -euo pipefail
VENV="${GV_VENV:-$HOME/ltx}"
M="${GV_MODELES:-$HOME/models}"
HF="https://huggingface.co"
ICI="$(cd "$(dirname "$0")" && pwd)"
cd "${TMPDIR:-/tmp}"   # travaille hors du dossier partagé

echo "== 1/4 Environnement Python ($VENV)"
if [ ! -x "$VENV/bin/python" ]; then python3 -m venv "$VENV"; fi
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r "$ICI/requirements.txt"

dl() {  # dl <url> <fichier> : télécharge seulement si absent, reprend si coupé
  if [ -s "$2" ] && [ ! -e "$2.part" ]; then return; fi
  mkdir -p "$(dirname "$2")"
  echo "   téléchargement : $(basename "$2")"
  curl -fL -sS --retry 5 --retry-delay 3 -C - -o "$2.part" "$1" && mv "$2.part" "$2"
}

echo "== 2/4 Modèle vidéo LTX-Video 2B 0.9.8 distillée (6 Go)"
dl "$HF/Lightricks/LTX-Video/resolve/main/ltxv-2b-0.9.8-distilled.safetensors" "$M/ltx2b/ltxv-2b-0.9.8-distilled.safetensors"

echo "== 3/4 Lecteur de texte T5, tokenizer et réglages"
R="$HF/Lightricks/LTX-Video-0.9.7-dev/resolve/main"
for f in tokenizer/added_tokens.json tokenizer/spiece.model tokenizer/tokenizer_config.json \
         tokenizer/special_tokens_map.json scheduler/scheduler_config.json; do
  dl "$R/$f" "$M/ltx097/$f"
done
if [ ! -f "$M/t5_bf16/.complet" ]; then
  mkdir -p "$M/t5_bf16"
  dl "$R/text_encoder/config.json" "$M/t5_bf16/config.json"
  dl "$R/text_encoder/model.safetensors.index.json" "$M/t5_bf16/model.safetensors.index.json"
  # 4 morceaux de 4,7 Go en fp32 : chacun est téléchargé, réduit en bf16 (moitié de taille), puis effacé
  for i in 1 2 3 4; do
    f="model-0000$i-of-00004.safetensors"
    [ -s "$M/t5_bf16/$f" ] && continue
    dl "$R/text_encoder/$f" "$M/t5_fp32_tmp/$f"
    "$VENV/bin/python" - "$M/t5_fp32_tmp/$f" "$M/t5_bf16/$f" <<'PY'
import sys, torch
from safetensors.torch import load_file, save_file
d = load_file(sys.argv[1])
save_file({k: v.to(torch.bfloat16).contiguous() for k, v in d.items()}, sys.argv[2], metadata={"format": "pt"})
PY
    rm -f "$M/t5_fp32_tmp/$f"
  done
  rmdir "$M/t5_fp32_tmp" 2>/dev/null || true
  touch "$M/t5_bf16/.complet"
fi

echo "== 4/4 Vérification"
"$VENV/bin/python" - "$M" <<'PY'
import sys, os
M = sys.argv[1]
for p in ["ltx2b/ltxv-2b-0.9.8-distilled.safetensors", "ltx097/tokenizer/spiece.model",
          "ltx097/scheduler/scheduler_config.json", "t5_bf16/config.json", "t5_bf16/.complet"]:
    assert os.path.exists(os.path.join(M, p)), f"manquant : {p}"
import torch, diffusers, transformers
print(f"OK : torch {torch.__version__}, diffusers {diffusers.__version__}, transformers {transformers.__version__}")
PY
echo "Installation terminée. Lance : bash $ICI/video.sh --texte \"...\""
