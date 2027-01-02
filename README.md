<p align="center">
  <img src="docs/media/banner.webp" width="100%" alt="G1 Robot Voice banner: it listens and talks back, offline">
</p>

# G1 Robot Voice 🎙️🤖

**A robot that listens, understands and talks back, in English and Hindi, with no internet.**
Voice part of the G1 robot R&D (Karan Devda). Built and measured on a Mac (Apple silicon, Python 3.12); the target hardware is a Raspberry Pi 4 (8 GB) with an ESP32-S3, camera, Pico 2 W and Arduino (no Jetson), so there is a small-model Pi profile too (not yet tried on a real Pi; a Pi 4 is about 2x slower than a Pi 5, so offline expect 4-6 s per reply).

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

![Did the 21 Dec speech-to-text rebuild help?](docs/img/stt_rebuild.svg)

| | |
|---|---|
| 🗣️ **English** | automated chain **1.5 s**; live on the laptop, median **0.75-0.8 s** from your last word to the first sound (under 1 s not every turn). Auto mode: **3.5 %** word errors |
| 🇮🇳 **Hindi** | automated **2.9 s**; live median about **1.2 s** (0.8-1.6 s). Auto mode with the Hindi hint and large-v3 fallback: **7.9 %** word errors (was 21.9 %). Too heavy for a Pi 4 offline |
| 🌐 **Auto language** | two dedicated recognisers decided by confidence: **20/20 English, 20/20 Hindi** on clean clips; **14/18** on real live clips |
| 🧠 **Memory** | 3.3 GB for the whole offline chain |
| ✋ **Talk-over (barge-in)** | earbuds: **7/7** caught (218-246 ms). Laptop speakers with macOS echo cancellation (`./run_g1.sh`), clean test 22 Dec: **5/5 caught, median 125 ms, but 2 of 3 silent trials stopped by themselves** |
| 🧍 **Only my voice** | speaker check on a 5.7 MB ONNX model, 12 ms, no PyTorch. TV test: **0 false wakes** in 6.3 min. Fails on the echo-cancelled laptop mic (scores 0.50-0.61), so `run_g1.sh` uses `--anyone` |
| 📋 **Rules layer** | exact answers for maths, time/date, robot facts, 46 typical questions (English + Hindi); light on/off; movement refused unless whitelisted |
| 📴 **Offline** | live test with Wi-Fi off answered normally; no process opened a connection outside the Mac |

## Update 21 Dec
- **Speech-to-text rebuilt twice.** Whisper's own language guess called Hindi English, so the robot answered in the wrong language. Now an English recogniser (small.en) and a Hindi one (turbo + hint, large-v3 only when unsure) run one after the other and the more credible one wins. Noise gate and a filter for phantom phrases ("Thank you", "Bye" on faint audio) stop answers to nothing.
- **Barge-in on the laptop speakers works** with macOS voice-processing echo cancellation (`native/vpcap`): robot quiet in 108-223 ms. The earlier "not reliable" finding (18-19 Dec) applied to the old numpy canceller.
- **Rules for common robot questions** stop the local AI inventing facts (battery 92 %, wrong date, "I can dance").
- **ESP32-S3 path:** `integration/xiaozhi_server.py` lets a xiaozhi-firmware ESP32 talk to our pipeline (first sound 0.87 s with real models, fake device tests 10/10). **No real ESP32 run yet.**
- **Cloud brain** (`--brain cloud`) built, **never run against the real API** (no key).
- **Trained "Hey G1" model** exists but is only a secondary gate (look-alikes still pass 20 %); the phrase check plus speaker check do the work.
- **One command:** `./run_g1.sh`. Every turn is logged to `out/live/conversation_<date>.jsonl`.
## Update 2 Jan 2027: live test on the laptop mic
- **Hindi is understood much better:** large-v3 with fast settings is now the Hindi model (22 Dec recordings: 52 % -> 23 % word errors; about 1.8 s per sentence). Live: 8/12 Hindi and 3/3 English answers right; 11/12 Hindi on the same recordings after further fixes.
- **Interrupting:** 5/5 caught live, in Hindi and English. He turns his volume down at once and stops fully after about 0.6 s. He stopped by himself in 1 of 4 silent rounds, probably because of a voice nearby.
- Test it yourself: `scripts/live_check.py`. Numbers and open points: [STATUS.md](STATUS.md). Where older sections below disagree, this one is right.

## Update 22 Dec: live test with the real voice
- **Barge-in on the laptop speakers:** **5 of 5** planned interruptions caught, robot quiet in **median 125 ms** (116-220 ms). **2 of 3 silent trials stopped by themselves**, so it is not clean yet.
- **Real-voice speech-to-text on the echo-cancelled laptop mic is weaker than the studio-clip numbers:** auto language picked the right language 9/10 + 9/10, but word errors were **35 % English / 48 % Hindi**. Hindi commands by voice: **4/10** answered right (the rules work, the hearing is the problem).
- **Only-my-voice check let a colleague in** (2 of 5 wake phrases, 2 of 3 sentences): not a safe gate on the echo-cancelled mic until the voiceprint is re-enrolled through it.
- **Wake word:** look-alikes "Hey Jeevan / Gigi / Jim" still wake it (3/5); retrained model with more real clips did not improve (recall 0.97, look-alike false accepts about 7 %).
- Runner: `scripts/agenda_22dec.py` (full per-sentence tables stay local in `benchmarks/results/agenda_22dec.md`; they include a colleague's name).

- **Plan:** day-by-day plan to Sat 26 Dec in [docs/G1_voice_plan_26dec.pdf](docs/G1_voice_plan_26dec.pdf).

## Update 18 Dec (older, some points superseded by 21 Dec)
- **Voice:** Maya 2 (open source, Hindi + English, runs on the Mac with no GPU) streams the reply, so the first word starts in about 0.35 s and the voice has no gaps. Kokoro and Piper are fallbacks.
- **Wake word:** now "Hey G1" only (checked on the speech-to-text text, not a trained model yet).
- **Hearing:** the transcript is made while you are still finishing, so the answer starts sooner. Replies come back in the language you spoke (Hindi in Devanagari, English in English).
- **Speed (Mac):** about 1.4 to 1.7 s from your last word to the first sound. **Under 1 s is not reached yet.**
- **Raspberry Pi profile** (`--profile pi`, `scripts/pi_setup.sh`): small models (Whisper small, Llama 3.2 1B, Piper), about 3 GB RAM. Measured on the Mac CPU only; estimate on a Pi 5 is 2.6 to 3 s. **Not tested on a real Pi.**
- **Talk-over (barge-in) was NOT reliable on the laptop speakers on 18 Dec (fixed 21 Dec, see above).** The speaker is right next to the mic, so the robot hears itself at about your voice level. The new design (pause and listen) works in simulation but was never confirmed with a real voice. Real fixes: headset or wired earphones, or a mic array with hardware echo cancellation.
- **Open:** Hinglish speech-to-text, precise answers (the small local AI is weak; needs an online brain), a trained "Hey G1" model.

## Progress

| | Task | Status | Headline |
|---|---|---|---|
| P0 / P1 | Repo, research, architecture | ✅ | hybrid design: cloud when online, offline fallback |
| V01 | Microphone | ✅ | quiet-room noise floor -41 dBFS |
| V02 | Speaker | ✅ | tone 22 dB, speech 11.5 dB above the noise |
| V03 | Wake word | ✅ Mac | "Hey G1" phrase check: 25/25 real hits, 0 false on look-alikes; speaker check gives 0 TV false wakes; trained model is a secondary gate only |
| V04 | Speech to text | ✅ Mac | auto language rebuilt 21 Dec: English 3.5 %, Hindi 7.9 % errors; Hinglish 18.4 % with turbo `-l hi` (usable, Pi speed untested) |
| V05 | Text to speech | ✅ | Piper about 14x faster than Kokoro; Kokoro sounds better in English |
| V06 | Full voice loop | ✅ | live: English median 0.75-0.8 s, Hindi about 1.2 s (last word to first sound, 0.45 s end-of-speech wait included) |
| V07 | Offline assistant | ✅ Mac | works with Wi-Fi off |
| V08 | Noise and talk-over | ✅ Mac | Silero beats WebRTC in noise; barge-in works on earbuds (7/7) and on laptop speakers with echo cancellation (16 interruptions, 108-223 ms); clean count test still open |
| V09 | ESP32 front end | ⏳ | xiaozhi-protocol server built and tested with a fake device (10/10); needs real hardware |
| V10 | Rules + only-my-voice + cloud brain | ✅ Mac | rules 28/28 checks, ONNX speaker check, cloud brain untested on the real API |
| | Raspberry Pi 6/8 GB runs | ⏳ | Pi profile and setup script written, untested on a Pi |

Details and every number: [STATUS.md](STATUS.md) and [docs/research/voice/phase2-results.md](docs/research/voice/phase2-results.md).

## What we learned
- **Hindi and Hinglish are the hard part.** English works with small models; Hindi needs a large one; Hinglish gets garbled offline. Likely answer: cloud speech-to-text for Hindi, offline as the fallback.
- **The small local AI (3B) makes things up** (maths, time, weather) and cannot control the robot by chat. Commands need tool calling with an approved list.
- **WebRTC voice detection fails in steady noise**; Silero keeps working. Fixed in the recorder.
- **A plain voice detector cannot do talk-over**: the robot hears itself. An echo gate that learns the speaker-to-mic delay fixes it on the Mac; real echo cancellation is the next step.
- **The wake word alone is not voice-specific.** The speaker check fixed the TV false wake (0 in 6.3 min) but does not work through the echo-cancelled laptop mic yet; other real people are untested.
- **Auto language needs two recognisers.** One model guessing the language fails on Hindi; separate English and Hindi passes decided by confidence work (20/20 each on clean clips).
- **Under 1 s for Hindi is not reachable offline on this laptop** (speech-to-text alone about 1.2 s); it needs cloud speech-to-text.
- Not measured on a Pi yet: speed and memory there will be worse than the Mac numbers.

## Run it

```
python demos/05_offline_assistant.py --device MacBook                # English, offline assistant
python demos/05_offline_assistant.py --lang auto --device MacBook    # Hindi / English / Hinglish (slower)
python demos/05_offline_assistant.py --barge-in --device MacBook     # you can talk over the robot
./run_g1.sh                                                          # one command: auto language, laptop mic + echo cancellation, barge-in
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
| ../scripts/agenda_22dec.py | 22 Dec live session with pop-ups: barge-in count, auto language, Hindi rules by voice, colleague voice check, new wake clips (`--dry` to check without a mic) |

Record your own test set with pop-ups: `python scripts/record_testset.py --gui --redo`. Redraw the charts above: `python scripts/make_charts.py`.

## Folders
`demos/` runnable demos · `rules.py` exact answers · `speaker.py` only-my-voice check · `integration/` xiaozhi (ESP32) server · `native/` macOS echo-cancel helper · `tests/` · `benchmarks/` measurements and datasets · `docs/` SOP, research, charts · `voice/` Pi and ESP32 code · `g1voice.py` shared helpers · `STATUS.md` task board
