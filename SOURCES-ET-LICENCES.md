# Sources et licences

Aucun modèle n'est redistribué ici : les installeurs téléchargent chaque fichier depuis la source officielle ci-dessous.
Toutes ces licences permettent un usage commercial (jeux monétisés, vidéos), avec les conditions notées.

| Usage | Modèle ou ressource | Source | Licence |
|---|---|---|---|
| voix FR | Supertonic-3 | huggingface.co/Supertone/supertonic-3 | OpenRAIL (liste d'usages interdits : tromperie, harcèlement…) |
| voix EN | Kokoro-82M | huggingface.co/hexgrad/Kokoro-82M | Apache 2.0 |
| sous-titres, oreille | Whisper large-v3-turbo (faster-whisper) | huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo | MIT |
| agrandir | Real-ESRGAN | github.com/xinntao/Real-ESRGAN | BSD-3 |
| détourer | BiRefNet, ISNet (via rembg) | github.com/danielgatis/rembg | MIT / Apache 2.0 |
| musique | ACE-Step 1.5 XL turbo | huggingface.co/ACE-Music/acestep-v15-xl-turbo-diffusers | MIT |
| bruitages IA | EzAudio XL | github.com/haidog-yaqub/EzAudio, huggingface.co/OpenSound/EzAudio | MIT |
| lecteur de texte | FLAN-T5 XL | huggingface.co/google/flan-t5-xl | Apache 2.0 |
| matières | StableMaterials | huggingface.co/gvecchio/StableMaterials | OpenRAIL |
| banque de sons | sfx-kit (320 sons) | github.com/wyzowl/sfx-kit | CC0 1.0 (domaine public), texte dans `skills/installer-boite-outils-ia/outils/banque/` |
| oreille | AST | huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593 | BSD-3 |
| oreille | CLAP LAION (3 juges) | huggingface.co/laion/larger_clap_general, larger_clap_music_and_speech, clap-htsat-unfused | Apache 2.0 |
| oreille | CLAP Microsoft | huggingface.co/microsoft/msclap, pypi msclap | code MIT, poids MS-PL |
| oreille | Audiobox Aesthetics | huggingface.co/facebook/audiobox-aesthetics | CC-BY 4.0 (citer Meta si on redistribue le modèle) |
| oreille | UTMOS (SpeechMOS) | github.com/tarepan/SpeechMOS | MIT |
| oreille | DNSMOS (speechmos) | pypi speechmos | MIT |
| oreille | wav2vec2 français | huggingface.co/facebook/wav2vec2-large-xlsr-53-french | Apache 2.0 |
| oreille | GPT-2 (pour CLAP Microsoft) | huggingface.co/openai-community/gpt2 | MIT |
| yeux (avis facultatif) | Qwen3-VL 2B Instruct | huggingface.co/Qwen/Qwen3-VL-2B-Instruct | Apache 2.0 |
| yeux | OCR RapidOCR | pypi rapidocr-onnxruntime | Apache 2.0 |
| images | FLUX.2 [klein] 4B | huggingface.co/black-forest-labs/FLUX.2-klein-4B | Apache 2.0 |
| images | SANA-Sprint 1.6B | huggingface.co/Efficient-Large-Model/Sana_Sprint_1.6B_1024px_diffusers | Apache 2.0 |
| vidéo | LTX-Video 2B 0.9.8 distillée | huggingface.co/Lightricks/LTX-Video | LTX-Video Open Weights License : libre, y compris commercial, sous 10 M$ de chiffre d'affaires annuel |
| traducteur, journal de tests | Qwen3-4B-Instruct-2507 et Qwen3-8B (GGUF Q4_K_M) | huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF, unsloth/Qwen3-8B-GGUF ; moteur llama-cpp-python | Apache 2.0 (moteur MIT) |
| pistes, musique en couches | HTDemucs | huggingface.co/adefossez/HTDemucs ; code pypi demucs 4.0.1 | MIT |
| vidéo fluide | RIFE v4 | huggingface.co/TensorForger/RIFE-safetensors | MIT |
| vidéo agrandie | Real-ESRGAN realesr-general-x4v3, realesr-animevideov3 | github.com/xinntao/Real-ESRGAN | BSD-3 |
| voix de PNJ | Supertonic-3 (même modèle que la voix FR) | huggingface.co/Supertone/supertonic-3 | OpenRAIL |
| lire le texte | RapidOCR (PP-OCR) + Qwen3-VL 2B | pypi rapidocr-onnxruntime, huggingface.co/Qwen/Qwen3-VL-2B-Instruct | Apache 2.0 |
| code Luau | selene, StyLua, Rojo, Lune, Wally | github.com/Kampfkarren/selene, JohnnyMorganz/StyLua, rojo-rbx/rojo, lune-org/lune, UpliftGames/wally | MPL 2.0 |
| code Luau | luau-lsp, darklua | github.com/JohnnyMorganz/luau-lsp, seaofvoices/darklua | MIT |
| code Luau | définitions des types Roblox (`roblox/globalTypes.d.luau`, `roblox/roblox.yml`) | générées par luau-lsp et selene (generate-roblox-std) depuis l'API publique de Roblox | MIT / MPL 2.0 (outils générateurs) |
| atelier 3D | Blender (bpy 5.3.1, utilisé comme outil, non redistribué) | pypi bpy, blender.org | GPL-3 |
| atelier 3D | xatlas | pypi xatlas, github.com/jpcy/xatlas | MIT |
| animation | MediaPipe Pose Landmarker (heavy) | storage.googleapis.com/mediapipe-models, pypi mediapipe | Apache 2.0 |

Terrain et ciel sont calculés (aucun modèle) : les images produites appartiennent à l'utilisateur.
Les modèles de l'oreille et des yeux servent seulement à noter : rien de ce qu'ils produisent ne finit dans un jeu ou une vidéo.
Le réglage de l'oreille a utilisé ESC-50 et FLEURS (CC-BY 4.0) pour mesurer ; aucun de ces fichiers n'est inclus ni nécessaire.
