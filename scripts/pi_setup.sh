#!/usr/bin/env bash
# Raspberry Pi 5 (6-8 GB, 64-bit Raspberry Pi OS) setup for the G1 voice, small CPU-only models. NOT TESTED ON A PI YET (written from the Mac measurements).
# Memory on the Mac stand-in with the same models: about 3 GB in total (whisper 0.75, brain 1.8, python 0.4).
set -e
sudo apt update && sudo apt install -y git cmake build-essential python3-venv python3-dev libportaudio2 portaudio19-dev alsa-utils ffmpeg
cd ~ && [ -d whisper.cpp ] || git clone https://github.com/ggml-org/whisper.cpp && (cd whisper.cpp && cmake -B build -DGGML_NATIVE=ON && cmake --build build -j4 --config Release)
cd ~ && [ -d llama.cpp ] || git clone https://github.com/ggml-org/llama.cpp && (cd llama.cpp && cmake -B build -DGGML_NATIVE=ON && cmake --build build -j4 --config Release -t llama-server)
sudo ln -sf ~/llama.cpp/build/bin/llama-server /usr/local/bin/llama-server
cd ~/g1robot-voice && python3 -m venv .venv && .venv/bin/pip install numpy scipy requests sounddevice soundfile piper-tts openwakeword psutil
mkdir -p models/pi && cd models/pi
[ -s ggml-small.en-q5_1.bin ] || curl -LO https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-q5_1.bin
[ -s ggml-small-q5_1.bin ] || curl -LO https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin
[ -s Llama-3.2-1B-Instruct-Q4_K_M.gguf ] || curl -LO https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf
echo "Piper voices (en_US-lessac-medium, hi_IN-pratham-medium) go in models/ : copy them from the Mac."
echo "Run:  WHISPER_BIN=~/whisper.cpp/build/bin ~/g1robot-voice/.venv/bin/python demos/05_offline_assistant.py --profile pi --lang en"
