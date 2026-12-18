#!/bin/bash
# Remet le générateur d'images en place sur une machine remise à neuf (~35 Go, quelques minutes).
set -e
VENV=${GEN_IMG_VENV:-$HOME/img}; M=${GEN_IMG_MODELES:-$HOME/models}
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/pip" install -q torch diffusers transformers accelerate sentencepiece protobuf safetensors pillow psutil huggingface_hub hf_xet
mkdir -p "$M"
[ -f "$M/sana_sprint_1.6b/model_index.json" ] || "$VENV/bin/hf" download Efficient-Large-Model/Sana_Sprint_1.6B_1024px_diffusers --local-dir "$M/sana_sprint_1.6b"
[ -f "$M/flux2_klein_4b/transformer/diffusion_pytorch_model.safetensors" ] || "$VENV/bin/hf" download black-forest-labs/FLUX.2-klein-4B --exclude "flux-2-klein-4b.safetensors" --local-dir "$M/flux2_klein_4b"
echo "Prêt : $VENV/bin/python $(dirname "$0")/generer.py \"un texte\""
