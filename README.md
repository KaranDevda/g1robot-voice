# G1 voice demos (Karan Devda)

Runs on a Mac (Apple silicon) with Python 3.12. The same files are meant to run on the Raspberry Pi 4 to compare speed.

## Setup (once)
```
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python sounddevice soundfile numpy requests openwakeword webrtcvad-wheels piper-tts websockets
.venv/bin/python -m piper.download_voices --download-dir models en_US-lessac-medium hi_IN-pratham-medium
.venv/bin/python -c "from openwakeword import utils; utils.download_models()"
```
Needs whisper.cpp (`whisper-server`) with a model and `llama-server` (brew install llama.cpp) with a GGUF model. Paths are at the top of `g1voice.py` (`VOICEAI_REPO` env var). On a Pi: build whisper.cpp, use `ggml-tiny.en` or `ggml-base.en`, and a small GGUF such as Llama 3.2 1B.

## Demos (run from this folder: `.venv/bin/python demos/<file>`)
| File | What | Needs |
|---|---|---|
| 01_record.py | Record from the mic with a level meter, saves out/record.wav | mic |
| 02_speaker.py | Tone, then English and Hindi speech (Piper) | speaker |
| 03_voice_loop.py | Speak, text, AI answer, spoken reply, repeating. `--ai askg1` uses AskG1 (env ASKG1_BASE_URL, ASKG1_API_KEY); `--lang hi` for Hindi | mic, speaker |
| 04_wake_word.py | Wake word: "alexa", "hey jarvis", "hey mycroft" | mic |
| 05_offline_assistant.py | Wake word + local Whisper + local Llama + Piper, no internet | mic, speaker |
| 06_benchmark.py | Speech-to-text speed and accuracy per model and language, TTS speed, writes out/benchmark.json | none |
| 07_selftest.py | Whole chain with synthetic speech, timings per stage | none |
