#!/bin/sh
# Instalace Pocket TTS do .cache/tts (v kontejneru pp-dev, spouštět z kořene projektu /work).
# Torch jen CPU (oficiální index PyTorch), ostatní balíčky z PyPI.
set -e
T=/work/.cache/tts
mkdir -p $T/pylib $T/hf $T/pipcache
export PIP_CACHE_DIR=$T/pipcache HF_HOME=$T/hf
pip install --target $T/pylib pocket-tts scipy soundfile --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple
du -sh $T
