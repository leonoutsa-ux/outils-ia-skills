#!/bin/bash
# Remet toute la boîte à outils IA en place sur une machine remise à neuf.
# Environ 6 Go de programmes + 30 Go de modèles, 15 à 30 minutes selon le réseau.
#   bash installer.sh              installe ce qui manque (on peut le relancer sans risque)
#   bash installer.sh --verifier   vérifie seulement que chaque fichier est encore en ligne
# Tout va dans $OIA (défaut ~/oia). Rien n est installé ailleurs.
set -e
ICI="$(cd "$(dirname "$0")" && pwd)"
OIA="${OIA:-$HOME/oia}"; export OIA
M=$OIA/modeles
VERIF=0; [ "$1" = "--verifier" ] && VERIF=1
HF=https://huggingface.co
MANQUE=0

# un fichier de Hugging Face, par lien direct (sans passer par leur API, qui limite vite les machines sans compte)
hf() {  # hf <dépôt> <version> <fichier> <dossier local>
  local url="$HF/$1/resolve/$2/$3" dest="$4/$3"
  if [ $VERIF = 1 ]; then
    local code; code=$(curl -sIL -o /dev/null -w '%{http_code}' "$url")
    [ "$code" = 200 ] && echo "ok   $1/$3" || { echo "ABSENT ($code) $1/$3"; MANQUE=1; }
    return 0
  fi
  [ -s "$dest" ] && return 0
  mkdir -p "$(dirname "$dest")"
  echo "  télécharge $1/$3"
  curl -sL --fail --retry 4 --retry-delay 5 -o "$dest.part" "$url" && mv "$dest.part" "$dest"
}

if [ $VERIF = 0 ]; then
  echo "== Programmes"
  command -v uv >/dev/null || python3 -m pip install -q uv
  [ -x $OIA/venv/bin/python ] || uv venv $OIA/venv --python 3.12
  # torch vient de PyPI : le dépôt officiel « CPU seulement » de PyTorch est fermé par le réseau de cette machine
  uv pip install -q --python $OIA/venv/bin/python \
    torch==2.16.0 torchaudio==2.11.1 torchvision==0.29.2 numpy==2.5.5 \
    faster-whisper==1.2.1 av==15.1.0 kokoro==0.9.4 misaki==0.9.4 supertonic==1.3.1 \
    spandrel==0.4.2 "rembg[cpu]==2.0.93" opencv-python-headless onnxruntime \
    diffusers==0.43.0 transformers==5.27.1 accelerate safetensors sentencepiece protobuf \
    einops scipy soundfile pillow pyyaml tqdm \
    alias_free_torch librosa pandas vector_quantize_pytorch julius torch_stoi flatten-dict \
    randomname argbind ffmpy importlib_resources markdown2 pyloudnorm rich ipython \
    audiobox-aesthetics==0.0.4 speechmos==0.0.1.1 matplotlib==3.11.2 scikit-image==0.26.0 \
    rapidocr-onnxruntime qwen-vl-utils num2words \
    "en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"
  # ces deux paquets cassent Kokoro avec ce torch
  uv pip uninstall -q --python $OIA/venv/bin/python curated-transformers spacy-curated-transformers 2>/dev/null || true
  mkdir -p $OIA/src $M
  if [ ! -d $OIA/src/EzAudio/src ]; then
    git clone -q https://github.com/haidog-yaqub/EzAudio $OIA/src/EzAudio
    git -C $OIA/src/EzAudio checkout -q 86f18268117dde73bb274401c610e639e4a8fae1
  fi
  # code du noteur de voix UTMOS (MIT), pour l'oreille
  if [ ! -d $OIA/src/SpeechMOS/speechmos ]; then
    git clone -q https://github.com/tarepan/SpeechMOS $OIA/src/SpeechMOS
    git -C $OIA/src/SpeechMOS checkout -q ed25eacbfa42b99156c36ebec67a733b5dbb9b79
  fi
  # quatrième juge de l'oreille : CLAP de Microsoft (code MIT), rangé à part pour ne pas toucher aux autres paquets
  [ -d $OIA/src/msclap_pkg/msclap ] || uv pip install -q --python $OIA/venv/bin/python --target $OIA/src/msclap_pkg --no-deps msclap==1.3.4 torchlibrosa==0.1.0
  # banque de 320 bruitages professionnels libres (CC0 1.0), pour « oia banque » et comme sons de référence de l'oreille
  if [ ! -d $OIA/src/sfx-kit/sounds ]; then
    git clone -q https://github.com/wyzowl/sfx-kit $OIA/src/sfx-kit
    git -C $OIA/src/sfx-kit checkout -q 92780e7ab0cdfb557497a988089c47f46e8c7412
  fi
fi

echo "== Sous-titres : Whisper large-v3-turbo (MIT)"
for f in config.json model.bin preprocessor_config.json tokenizer.json vocabulary.json; do
  hf mobiuslabsgmbh/faster-whisper-large-v3-turbo main $f $M/whisper-turbo; done

echo "== Voix : Supertonic-3 (OpenRAIL) et Kokoro (Apache 2.0)"
ST=724fb5abbf5502583fb520898d45929e62f02c0b
for f in config.json LICENSE onnx/duration_predictor.onnx onnx/text_encoder.onnx onnx/vector_estimator.onnx \
         onnx/vocoder.onnx onnx/tts.json onnx/unicode_indexer.json; do hf Supertone/supertonic-3 $ST $f $M/supertonic3; done
for v in F1 F2 F3 F4 F5 M1 M2 M3 M4 M5; do hf Supertone/supertonic-3 $ST voice_styles/$v.json $M/supertonic3; done
hf hexgrad/Kokoro-82M main config.json $M/kokoro
hf hexgrad/Kokoro-82M main kokoro-v1_0.pth $M/kokoro
for v in af_heart af_bella af_nicole am_michael am_fenrir am_puck bf_emma bm_george ff_siwis; do
  hf hexgrad/Kokoro-82M main voices/$v.pt $M/kokoro; done

echo "== Musique : ACE-Step 1.5 XL turbo (MIT)"
for f in model_index.json silence_latent.pt condition_encoder/config.json condition_encoder/diffusion_pytorch_model.safetensors \
         scheduler/scheduler_config.json text_encoder/config.json text_encoder/model.safetensors \
         tokenizer/added_tokens.json tokenizer/tokenizer.json tokenizer/tokenizer_config.json tokenizer/special_tokens_map.json \
         tokenizer/chat_template.jinja tokenizer/merges.txt tokenizer/vocab.json \
         transformer/config.json transformer/diffusion_pytorch_model.safetensors.index.json \
         transformer/diffusion_pytorch_model-00001-of-00002.safetensors transformer/diffusion_pytorch_model-00002-of-00002.safetensors \
         vae/config.json vae/diffusion_pytorch_model.safetensors; do
  hf ACE-Music/acestep-v15-xl-turbo-diffusers main $f $M/acestep-xl-turbo; done

echo "== Bruitages : EzAudio XL (MIT) + lecteur de texte FLAN-T5 XL (Apache 2.0)"
hf OpenSound/EzAudio main ckpts/s3/ezaudio_s3_xl.pt $M/ezaudio
hf OpenSound/EzAudio main ckpts/vae/1m.pt $M/ezaudio
if [ $VERIF = 0 ]; then [ -f $M/ezaudio/ckpts/vae/config.json ] || cp $OIA/src/EzAudio/ckpts/vae/config.json $M/ezaudio/ckpts/vae/config.json; fi
if [ $VERIF = 1 ] || [ ! -s $M/flan-t5-xl-encodeur/model.safetensors ]; then
  for f in config.json tokenizer.json tokenizer_config.json special_tokens_map.json spiece.model \
           model.safetensors.index.json model-00001-of-00002.safetensors model-00002-of-00002.safetensors; do
    hf google/flan-t5-xl main $f $M/flan-t5-xl-complet; done
  if [ $VERIF = 0 ]; then
    echo "  allège le lecteur de texte (11 Go -> 2,8 Go)"
    $OIA/venv/bin/python - <<'EOF'
import torch
from transformers import AutoTokenizer, T5EncoderModel
import os; src, dst = os.environ["OIA"] + "/modeles/flan-t5-xl-complet", os.environ["OIA"] + "/modeles/flan-t5-xl-encodeur"
T5EncoderModel.from_pretrained(src, torch_dtype=torch.float16).save_pretrained(dst)
AutoTokenizer.from_pretrained(src).save_pretrained(dst)
EOF
    rm -rf "$OIA/modeles/flan-t5-xl-complet"
  fi
fi

echo "== Matières Roblox : StableMaterials (OpenRAIL)"
for f in model_index.json pipeline.py scheduler/scheduler_config.json unet/config.json \
         processor/merges.txt processor/preprocessor_config.json processor/special_tokens_map.json \
         processor/tokenizer.json processor/tokenizer_config.json processor/vocab.json \
         tokenizer/merges.txt tokenizer/special_tokens_map.json tokenizer/tokenizer.json tokenizer/tokenizer_config.json tokenizer/vocab.json \
         text_encoder/config.json text_encoder/model.safetensors unet_lcm/config.json unet_lcm/diffusion_pytorch_model.safetensors \
         vae/config.json vae/diffusion_pytorch_model.safetensors vision_encoder/config.json vision_encoder/model.safetensors; do
  hf gvecchio/StableMaterials main $f $M/stablematerials; done

echo "== Oreille : reconnaître (AST, BSD-3), jury de 4 juges qui comparent le son à une description (CLAP), noter la qualité (Audiobox, CC-BY 4.0), noter une voix (UTMOS, MIT), prononciation française (wav2vec2)"
for f in config.json model.safetensors preprocessor_config.json; do
  hf MIT/ast-finetuned-audioset-10-10-0.4593 main $f $M/oreille/ast; done
for f in config.json pytorch_model.bin preprocessor_config.json tokenizer.json tokenizer_config.json vocab.json merges.txt special_tokens_map.json; do
  hf laion/larger_clap_general main $f $M/oreille/clap-general
  hf laion/larger_clap_music_and_speech main $f $M/oreille/clap-musique
done
hf facebook/audiobox-aesthetics main checkpoint.pt $M/oreille/audiobox
# le jury : deux juges de plus (CLAP d'origine, Apache 2.0 ; CLAP de Microsoft, poids sous licence MS-PL) et celui qui décrit le son avec des mots
for f in config.json pytorch_model.bin preprocessor_config.json tokenizer.json tokenizer_config.json vocab.json merges.txt special_tokens_map.json; do
  hf laion/clap-htsat-unfused main $f $M/oreille/clap-unfused; done
hf microsoft/msclap main CLAP_weights_2023.pth $M/oreille/msclap
hf microsoft/msclap main clapcap_weights_2023.pth $M/oreille/msclap
# le juge de prononciation française (wav2vec2, Apache 2.0)
for f in config.json pytorch_model.bin preprocessor_config.json tokenizer_config.json vocab.json special_tokens_map.json; do
  hf facebook/wav2vec2-large-xlsr-53-french main $f $M/oreille/fr-phon; done
# les yeux VFX / interface : deuxième avis facultatif (Qwen3-VL 2B, Apache 2.0)
for f in chat_template.json config.json generation_config.json merges.txt preprocessor_config.json tokenizer.json tokenizer_config.json video_preprocessor_config.json vocab.json model.safetensors; do
  hf Qwen/Qwen3-VL-2B-Instruct 89644892e4d85e24eaac8bacfd4f463576704203 $f $M/qwen3-vl-2b; done
# petit modèle de texte dont le CLAP de Microsoft a besoin (GPT-2, MIT), rangé dans le cache habituel
if [ $VERIF = 1 ]; then hf openai-community/gpt2 main model.safetensors /tmp
else HF_HUB_DISABLE_XET=1 $OIA/venv/bin/python -c "
from huggingface_hub import snapshot_download
for d in ('gpt2', 'openai-community/gpt2'):
    snapshot_download(d, allow_patterns=['config.json', 'generation_config.json', 'merges.txt', 'model.safetensors', 'tokenizer.json', 'tokenizer_config.json', 'vocab.json'])
"; fi
UTMOS=https://github.com/tarepan/SpeechMOS/releases/download/v1.0.0/utmos22_strong_step7459_v1.pt
if [ $VERIF = 0 ] && [ ! -s $M/oreille/utmos/utmos22_strong_step7459_v1.pt ]; then
  mkdir -p $M/oreille/utmos; echo "  télécharge le noteur de voix UTMOS"
  curl -sL --fail --retry 4 --retry-delay 5 -o $M/oreille/utmos/utmos.part "$UTMOS" && mv $M/oreille/utmos/utmos.part $M/oreille/utmos/utmos22_strong_step7459_v1.pt
fi
# les yeux (regarder) n'ont besoin d'aucun modèle : ffmpeg + OpenCV + Pillow + scikit-image, déjà installés plus haut

echo "== Nouveaux outils : traducteur et journal de tests (Qwen3 4B et 8B en GGUF, Apache 2.0), pistes séparées (HTDemucs, MIT), vidéo fluide (RIFE v4, MIT), vidéo agrandie (Real-ESRGAN animevideov3, BSD-3)"
if [ $VERIF = 0 ]; then
  # petit moteur de modèles de texte, à part pour ne rien casser chez les autres outils (compilé sur place, ~5 min)
  [ -x $OIA/venv-llm/bin/python ] || uv venv $OIA/venv-llm --python 3.12
  $OIA/venv-llm/bin/python -c "import llama_cpp" 2>/dev/null || CMAKE_ARGS="-DGGML_NATIVE=OFF" uv pip install -q --python $OIA/venv-llm/bin/python llama-cpp-python==0.3.16 numpy
  # séparation de pistes : code Demucs (MIT) sans ses outils d'entraînement
  $OIA/venv/bin/python -c "import demucs.htdemucs" 2>/dev/null || uv pip install -q --python $OIA/venv/bin/python --no-deps \
    demucs==4.0.1 openunmix==1.3.0 omegaconf dora-search==0.1.13 retrying treetable submitit cloudpickle
fi
gguf() {  # gguf <dépôt> <version> <fichier distant> <nom local>
  local url="$HF/$1/resolve/$2/$3" dest="$M/traduction/$4"
  if [ $VERIF = 1 ]; then local code; code=$(curl -sIL -o /dev/null -w '%{http_code}' "$url")
    [ "$code" = 200 ] && echo "ok   $1/$3" || { echo "ABSENT ($code) $1/$3"; MANQUE=1; }; return 0; fi
  [ -s "$dest" ] && return 0
  mkdir -p $M/traduction; echo "  télécharge $1/$3"
  curl -sL --fail --retry 4 --retry-delay 5 -o "$dest.part" "$url" && mv "$dest.part" "$dest"
}
gguf unsloth/Qwen3-4B-Instruct-2507-GGUF a06e946bb6b655725eafa393f4a9745d460374c9 Qwen3-4B-Instruct-2507-Q4_K_M.gguf qwen3-4b-instruct-2507-q4_k_m.gguf
gguf unsloth/Qwen3-8B-GGUF a6adef130ffb23ddaf1a62fec9dced968c9bc482 Qwen3-8B-Q4_K_M.gguf qwen3-8b-q4_k_m.gguf
for f in 955717e8.safetensors 955717e8.json htdemucs.yaml README.md; do
  hf adefossez/HTDemucs cbc8a9b1a87023b7fd74e7b3412e6321c0eab003 $f $M/demucs; done
for f in flownet.safetensors LICENSE README.md; do
  hf TensorForger/RIFE-safetensors 78a62b7c2dd910536432d6c2c3a25e76f14fbf78 $f $M/rife; done

echo "== Outils Roblox : code Luau (selene, StyLua, Rojo, Lune, Wally : MPL 2.0 ; luau-lsp, Luau, darklua : MIT), atelier 3D (Blender, GPL-3 ; xatlas, MIT), animation (MediaPipe Pose, Apache 2.0)"
RB=$OIA/outils-roblox/bin
GH=https://github.com
POSE=https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task
# fichiers de version officiels de chaque projet (les pages web de GitHub sont fermées ici, pas ces liens directs)
ZIPS="$GH/Kampfkarren/selene/releases/download/0.33.0/selene-0.33.0-linux.zip
$GH/JohnnyMorganz/StyLua/releases/download/v2.7.0/stylua-linux-x86_64.zip
$GH/JohnnyMorganz/luau-lsp/releases/download/1.71.0/luau-lsp-linux-x86_64.zip
$GH/luau-lang/luau/releases/download/696/luau-ubuntu.zip
$GH/rojo-rbx/rojo/releases/download/v7.8.0/rojo-7.8.0-linux-x86_64.zip
$GH/lune-org/lune/releases/download/v0.11.2/lune-0.11.2-linux-x86_64.zip
$GH/UpliftGames/wally/releases/download/v0.3.2/wally-v0.3.2-linux.zip
$GH/seaofvoices/darklua/releases/download/v0.19.0/darklua-linux-x86_64.zip"
if [ $VERIF = 1 ]; then
  for u in $ZIPS $POSE https://pypi.org/pypi/bpy/5.3.1/json https://pypi.org/pypi/mediapipe/0.10.21/json https://pypi.org/pypi/xatlas/0.0.11/json; do
    code=$(curl -sIL -o /dev/null -w '%{http_code}' "$u"); [ "$code" = 200 ] && echo "ok   $u" || { echo "ABSENT ($code) $u"; MANQUE=1; }
  done
else
  mkdir -p $RB $M/pose
  for u in $ZIPS; do
    z=$(basename $u); [ -f $RB/.$z ] && continue
    echo "  télécharge $z"
    curl -sL --fail --retry 4 --retry-delay 5 -o /tmp/oia_$z "$u" && python3 -m zipfile -e /tmp/oia_$z $RB && touch $RB/.$z && rm -f /tmp/oia_$z
  done
  chmod +x $RB/* 2>/dev/null
  # Blender et le suivi du corps ont chacun leur propre installation : mediapipe remplacerait l'OpenCV des autres outils
  [ -x $OIA/venv-blender/bin/python ] || uv venv $OIA/venv-blender --python 3.13
  uv pip install -q --python $OIA/venv-blender/bin/python bpy==5.3.1 numpy pillow xatlas==0.0.11
  [ -x $OIA/venv-pose/bin/python ] || uv venv $OIA/venv-pose --python 3.12
  uv pip install -q --python $OIA/venv-pose/bin/python mediapipe==0.10.21 scipy
  [ -s $M/pose/pose_landmarker_heavy.task ] || { echo "  télécharge pose_landmarker_heavy.task"; curl -sL --fail --retry 4 --retry-delay 5 -o $M/pose/pose_landmarker_heavy.task.part "$POSE" && mv $M/pose/pose_landmarker_heavy.task.part $M/pose/pose_landmarker_heavy.task; }
fi

if [ $VERIF = 1 ]; then
  for u in $UTMOS https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth \
           https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth \
           https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth \
           https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth \
           https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-epoch_244.onnx; do
    code=$(curl -sIL -o /dev/null -w '%{http_code}' "$u"); [ "$code" = 200 ] && echo "ok   $u" || { echo "ABSENT ($code) $u"; MANQUE=1; }
  done
  git ls-remote -q https://github.com/haidog-yaqub/EzAudio HEAD >/dev/null 2>&1 && echo "ok   github.com/haidog-yaqub/EzAudio" || { echo "ABSENT github.com/haidog-yaqub/EzAudio"; MANQUE=1; }
  git ls-remote -q https://github.com/tarepan/SpeechMOS HEAD >/dev/null 2>&1 && echo "ok   github.com/tarepan/SpeechMOS" || { echo "ABSENT github.com/tarepan/SpeechMOS"; MANQUE=1; }
  git ls-remote -q https://github.com/wyzowl/sfx-kit HEAD >/dev/null 2>&1 && echo "ok   github.com/wyzowl/sfx-kit" || { echo "ABSENT github.com/wyzowl/sfx-kit"; MANQUE=1; }
  code=$(curl -sIL -o /dev/null -w '%{http_code}' https://pypi.org/pypi/msclap/1.3.4/json); [ "$code" = 200 ] && echo "ok   pypi msclap 1.3.4" || { echo "ABSENT ($code) pypi msclap"; MANQUE=1; }
  [ $MANQUE = 0 ] && echo "Tout est encore en ligne." || echo "Des fichiers manquent : voir les lignes ABSENT."
  exit $MANQUE
fi

echo "== Images : Real-ESRGAN (BSD) et détourage BiRefNet / ISNet (MIT, Apache 2.0), depuis GitHub"
cd "$ICI" && OIA_MODELES=$M $OIA/venv/bin/python - <<'EOF'
import agrandir, agrandir_video, detourer
for n in agrandir.MODELES: agrandir.poids(n)
agrandir_video.charger("video"); agrandir_video.charger("photo")
from rembg import new_session
for n in detourer.NOMS.values(): new_session(n)
EOF

echo
echo "Prêt. Exemples :"
echo "  bash $ICI/oia voix \"Bienvenue à bord\" --sortie voix.mp3"
echo "  bash $ICI/oia materiau \"old wooden planks\" --sortie planches"
echo "  bash $ICI/oia ecouter voix.mp3 --texte \"Bienvenue à bord\""
echo "  bash $ICI/oia regarder clip.mp4"
echo "  bash $ICI/oia interface capture.png"
echo "  bash $ICI/oia vfx rafale/ --ips 10"
echo "  bash $ICI/oia banque \"coin pickup\" --sortie piece.ogg"
echo "  bash $ICI/oia bruiteur epee --sortie epee.ogg"
echo "  bash $ICI/oia luau verifier dossier_de_scripts/"
echo "  bash $ICI/oia terrain ile --dossier terrain"
echo "  bash $ICI/oia mesh info modele.glb"
echo "  bash $ICI/oia animation video danse.mp4"
echo "Mode d'emploi : $ICI/LISEZMOI.md"
