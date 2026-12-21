# G1 Robot Voice 🎙️🤖

**A robot that listens, understands and talks back, in English and Hindi, with no internet.**
Voice part of the G1 robot R&D (Karan Devda). Built and measured on a Mac (Apple silicon, Python 3.12); the target hardware is a Raspberry Pi 4 (8 GB) with an ESP32-S3, camera, Pico 2 W and Arduino (no Jetson), so there is a small-model Pi profile too (not yet tried on a real Pi).

![offline](https://img.shields.io/badge/works-offline-2ea44f) ![languages](https://img.shields.io/badge/languages-English%20%7C%20Hindi-257de0) ![python](https://img.shields.io/badge/python-3.12-3776ab) ![mac](https://img.shields.io/badge/Mac-verified-2ea44f) ![pi](https://img.shields.io/badge/Raspberry%20Pi-waiting%20for%20hardware-f2a600)

## How it works

```mermaid
flowchart LR
    mic([🎤 Mic]) --> wake["Wake word<br/>openWakeWord"]
    wake -- "Hey G1" --> rec["Record until you stop<br/>Silero VAD"]
    rec --> stt["Speech to text<br/>whisper.cpp"]
    stt --> ai["AI reply<br/>Llama 3.2 3B (Pi: 1B)"]
    ai --> tts["Voice, streamed<br/>Maya 2 / Kokoro / Piper"]
    tts --> spk([🔊 Speaker])
    spk -- "stays awake" --> rec
    spk -. "you talk over it" .-> rec
    rec -- "stop / sleep / 10 s quiet" --> wake
```

Say **"Hey G1"** once, then keep talking. It sleeps on "stop", "sleep" or 10 seconds of quiet, and switches fully off on "turn off". You can talk over it and it stops.

## Results so far (all measured on a MacBook, no internet)

![How fast does the robot answer?](docs/img/latency.svg)

![How well does it understand you?](docs/img/accuracy.svg)

| | |
|---|---|
| 🗣️ **English** | answers start in about **1.5 s** after you stop talking; small speech model, **3.1 %** word errors |
| 🇮🇳 **Hindi** | about **2.9 s**; needs the large speech model (**14.5 %** errors), too heavy for a Pi 4 |
| 🧠 **Memory** | 3.3 GB for the whole offline chain |
| ✋ **Talk-over (barge-in)** | worked in the 17 Dec live test; **not reliable on 18 Dec** with the laptop speaker (echo), see update above |
| 📴 **Offline** | live test with Wi-Fi off answered normally; no process opened a connection outside the Mac |

## Update 18 Dec
- **Voice:** Maya 2 (open source, Hindi + English, runs on the Mac with no GPU) streams the reply, so the first word starts in about 0.35 s and the voice has no gaps. Kokoro and Piper are fallbacks.
- **Wake word:** now "Hey G1" only (checked on the speech-to-text text, not a trained model yet).
- **Hearing:** the transcript is made while you are still finishing, so the answer starts sooner. Replies come back in the language you spoke (Hindi in Devanagari, English in English).
- **Speed (Mac):** about 1.4 to 1.7 s from your last word to the first sound. **Under 1 s is not reached yet.**
- **Raspberry Pi profile** (`--profile pi`, `scripts/pi_setup.sh`): small models (Whisper small, Llama 3.2 1B, Piper), about 3 GB RAM. Measured on the Mac CPU only; estimate on a Pi 5 is 2.6 to 3 s. **Not tested on a real Pi.**
- **Talk-over (barge-in) is NOT reliable on the laptop.** The speaker is right next to the mic, so the robot hears itself at about your voice level. The new design (pause and listen) works in simulation but was never confirmed with a real voice. Real fixes: headset or wired earphones, or a mic array with hardware echo cancellation.
- **Open:** Hinglish speech-to-text, precise answers (the small local AI is weak; needs an online brain), a trained "Hey G1" model.

## Progress

| | Task | Status | Headline |
|---|---|---|---|
| P0 / P1 | Repo, research, architecture | ✅ | hybrid design: cloud when online, offline fallback |
| V01 | Microphone | ✅ | quiet-room noise floor -41 dBFS |
| V02 | Speaker | ✅ | tone 22 dB, speech 11.5 dB above the noise |
| V03 | Wake word | ✅ Mac | "Hey G1" phrase check added 18 Dec (simulated voice only); **any voice wakes it**; trained model still to do |
| V04 | Speech to text | ✅ | English good, Hindi needs the big model, **Hinglish not solved offline** |
| V05 | Text to speech | ✅ | Piper about 14x faster than Kokoro; Kokoro sounds better in English |
| V06 | Full voice loop | ✅ | live with real voice: English about 1 s, Hindi about 2.5 s (not counting the 0.9 s end-of-speech wait) |
| V07 | Offline assistant | ✅ Mac | works with Wi-Fi off |
| V08 | Noise and talk-over | ⚠️ Mac | Silero beats WebRTC in noise; **talk-over on the laptop speaker is not reliable** (see Update 18 Dec) |
| V09 | ESP32 front end | ⏳ | needs hardware |
| | Raspberry Pi 6/8 GB runs | ⏳ | Pi profile and setup script written, untested on a Pi |

Details and every number: [STATUS.md](STATUS.md) and [docs/research/voice/phase2-results.md](docs/research/voice/phase2-results.md).

## What we learned
- **Hindi and Hinglish are the hard part.** English works with small models; Hindi needs a large one; Hinglish gets garbled offline. Likely answer: cloud speech-to-text for Hindi, offline as the fallback.
- **The small local AI (3B) makes things up** (maths, time, weather) and cannot control the robot by chat. Commands need tool calling with an approved list.
- **WebRTC voice detection fails in steady noise**; Silero keeps working. Fixed in the recorder.
- **A plain voice detector cannot do talk-over**: the robot hears itself. An echo gate that learns the speaker-to-mic delay fixes it on the Mac; real echo cancellation is the next step.
- **The wake word is not voice-specific.** A TV or colleague saying it wakes the robot; a custom "Hey G1" model or speaker check is planned.
- Not measured on a Pi yet: speed and memory there will be worse than the Mac numbers.

## Run it

```
python demos/05_offline_assistant.py --device MacBook                # English, offline assistant
python demos/05_offline_assistant.py --lang auto --device MacBook    # Hindi / English / Hinglish (slower)
python demos/05_offline_assistant.py --barge-in --device MacBook     # you can talk over the robot (best with a headset)
python demos/05_offline_assistant.py --profile pi                    # small models for a Raspberry Pi
```
`--device MacBook` picks the MacBook mic and speakers by name, so Bluetooth earbuds cannot silently take over the mic. Say "Hey G1", talk, say "stop" to sleep or "turn off" to quit (the mic is closed and the model servers stop).

## Setup (once)
```
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python sounddevice soundfile numpy requests openwakeword webrtcvad-wheels piper-tts websockets scipy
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
| 05_offline_assistant.py | Wake word + local Whisper + local Llama + Piper, no internet. Stays awake, `--lang en/hi/auto`, `--barge-in`, `--device` | mic, speaker |
| 06_benchmark.py | Speech-to-text speed and accuracy per model and language, TTS speed, writes out/benchmark.json | none |
| 07_selftest.py | Whole chain with synthetic speech, timings per stage | none |

## Benchmarks (`benchmarks/`, results in `benchmarks/results/`)
| Script | Measures |
|---|---|
| stt_bench.py | V04 speech-to-text accuracy and speed (`--set real` uses your recordings) |
| tts_bench.py | V05 text-to-speech speed and quality |
| wake_bench.py, wake_live.py, wake_other_voices.py | V03 wake word: cost, false accepts, live hits, other voices |
| v06_loop.py, v07_offline.py | V06 / V07 full loop timing, CPU, memory, network check |
| v08_vad.py | V08 voice detection in noise and talk-over simulation |
| v01_v02_audio_check.py | V01 / V02 mic noise floor and speaker loopback |

Record your own test set with pop-ups: `python scripts/record_testset.py --gui --redo`. Redraw the charts above: `python scripts/make_charts.py`.

## Folders
`demos/` runnable demos · `benchmarks/` measurements and datasets · `docs/` SOP, research, charts · `voice/` Pi and ESP32 code · `g1voice.py` shared helpers · `STATUS.md` task board
