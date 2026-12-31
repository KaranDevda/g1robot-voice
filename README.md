<p align="center">
  <img src="docs/media/banner.webp" width="100%" alt="G1 Robot Voice banner: it listens and talks back, offline">
</p>

# G1 Robot Voice 🎙️🤖

**A robot that listens, understands and talks back, in English and Hindi, with no internet.**
Voice part of the G1 robot R&D (Karan Devda). Built and measured on a Mac (Apple silicon, Python 3.12); the target hardware is a Raspberry Pi 4 (8 GB) with an ESP32-S3, camera, Pico 2 W and Arduino (no Jetson), so there is a small-model Pi profile too (not yet tried on a real Pi; a Pi 4 is about 2x slower than a Pi 5, so offline expect 4-6 s per reply).

G1 is a three-person R&D project run by [docs/G1_SOP.md](docs/G1_SOP.md): Tarun owns the AI brain, Naveen the vision, Karan the voice (this repo). **Every measured number below comes from a MacBook (Pi figures are estimates). Nothing has run on the Pi, the ESP32-S3 or the robot yet.**

![offline](https://img.shields.io/badge/works-offline-2ea44f) ![languages](https://img.shields.io/badge/languages-English%20%7C%20Hindi-257de0) ![python](https://img.shields.io/badge/python-3.12-3776ab) ![mac](https://img.shields.io/badge/Mac-verified-2ea44f) ![pi](https://img.shields.io/badge/Raspberry%20Pi-waiting%20for%20hardware-f2a600)

## How it works

```mermaid
flowchart LR
    subgraph LISTEN["1 Listen"]
        MIC["Microphone<br/>macOS echo cancellation"]
        VAD["Silero VAD<br/>finds speech"]
        WAKE["Wake check<br/>model gate + Hey G1 text"]
        VOICEID["Only my voice<br/>ONNX speaker check"]
    end
    subgraph THINK["2 Understand and answer"]
        STT["Speech to text<br/>whisper.cpp, English + Hindi"]
        RULES["Rules layer<br/>maths, time, robot facts"]
        LLM["Local AI<br/>Llama 3.2 3B, Pi 1B"]
        CLOUD["Cloud brain<br/>optional, not run yet"]
    end
    subgraph SPEAK["3 Speak"]
        TTS["Text to speech, streamed<br/>Maya 2, Kokoro or Piper"]
        SPEAKER["Speaker"]
    end
    subgraph LATER["4 Next, needs hardware or the team"]
        ESP["ESP32-S3 front end<br/>xiaozhi server, fake device only"]
        TEAM["Brain and vision<br/>MQTT topics, draft"]
    end
    MIC --> VAD
    VAD -->|"short phrase"| WAKE
    WAKE -->|"Hey G1"| VOICEID
    VOICEID -->|"awake"| STT
    STT -->|"text + language"| RULES
    RULES -->|"exact answer"| TTS
    RULES -->|"open question"| LLM
    RULES -.->|"or with an API key"| CLOUD
    LLM -->|"sentence by sentence"| TTS
    CLOUD -.-> TTS
    TTS --> SPEAKER
    SPEAKER -.->|"you talk over it, it stops"| VAD
    ESP -.->|"Opus audio over WebSocket"| VOICEID
    RULES -.->|"approved command"| TEAM

    classDef listen fill:#dbeafe,stroke:#2563eb,stroke-width:1px,color:#0f172a
    classDef think fill:#ede9fe,stroke:#7c3aed,stroke-width:1px,color:#1e1b4b
    classDef optional fill:#f1f5f9,stroke:#64748b,stroke-width:1px,color:#0f172a,stroke-dasharray: 5 3
    classDef speak fill:#dcfce7,stroke:#16a34a,stroke-width:1px,color:#052e16
    classDef later fill:#fef3c7,stroke:#d97706,stroke-width:1px,color:#422006,stroke-dasharray: 5 3
    class MIC,VAD,WAKE,VOICEID listen
    class STT,RULES,LLM think
    class CLOUD optional
    class TTS,SPEAKER speak
    class ESP,TEAM later
```

Say **"Hey G1"** once, then keep talking. It sleeps on "stop", "sleep" or 10 seconds of quiet, and switches fully off on "turn off". You can talk over it and it stops.

- **Wake:** a short speech segment first passes the trained "Hey G1" model (`models/wake_g1.npz`, a secondary gate), then Whisper must hear "Hey G1", then the only-my-voice check must accept it (`--anyone` turns that check off).
- **Speech to text:** two whisper.cpp recognisers, English (small.en) and Hindi (large-v3-turbo with a Hindi hint, large-v3 only when unsure); the more credible one wins, so the reply comes back in the language you spoke.
- **Answer:** `rules.py` answers maths, time/date, robot facts and light/nod commands exactly (commands only if listed in `common/commands.yaml`); everything else goes to the local Llama 3.2 3B through `llama-server` (1B on the Pi profile), or to the cloud brain (`--brain cloud`, Claude) if an API key is set.
- **Speak:** Maya 2 streams the reply sentence by sentence; Kokoro and Piper are the fallbacks (Piper on the Pi). Every turn is logged to `out/live/conversation_<date>.jsonl`.

## Where it fits in G1

| Part | Owner | How voice connects |
|---|---|---|
| Voice (this repo) | Karan | wake word, speech to text, text to speech, talk-over |
| AI brain | Tarun | `{"text","lang"}` in and out, MQTT broker on the Pi: **not available yet**, requested in [docs/team_asks_22dec.md](docs/team_asks_22dec.md) |
| Vision | Naveen | `g1/vision/scene` and a "person approached" event: **not available yet** |
| Shared contracts | all | MQTT topics draft in [common/topics.md](common/topics.md), approved command list in [common/commands.yaml](common/commands.yaml) |

The voice code does not publish MQTT yet: a rule that produces an approved command only records it (`rules.LAST_COMMAND`) for the brain side to pick up.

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

## Status board

| | Task | Status | Headline |
|---|---|---|---|
| P0 / P1 | Repo, research, architecture | ✅ | hybrid design: cloud when online, offline fallback |
| V01 | Microphone | ✅ Mac | quiet-room noise floor -41 dBFS |
| V02 | Speaker | ✅ Mac | tone 22 dB, speech 11.5 dB above the noise |
| V03 | Wake word | ✅ Mac | "Hey G1" phrase check: 25/25 real hits, 0 false on look-alikes; speaker check gives 0 TV false wakes; trained model is a secondary gate only |
| V04 | Speech to text | ✅ Mac | auto language rebuilt 21 Dec: English 3.5 %, Hindi 7.9 % errors; Hinglish 18.4 % with turbo `-l hi` (usable, Pi speed untested) |
| V05 | Text to speech | ✅ | Piper about 14x faster than Kokoro; Kokoro sounds better in English |
| V06 | Full voice loop | ✅ Mac | live: English median 0.75-0.8 s, Hindi about 1.2 s (last word to first sound, 0.45 s end-of-speech wait included) |
| V07 | Offline assistant | ✅ Mac | works with Wi-Fi off |
| V08 | Noise and talk-over | ✅ Mac | Silero beats WebRTC in noise; barge-in works on earbuds (7/7) and on laptop speakers with echo cancellation (16 interruptions, 108-223 ms); clean count test still open |
| V09 | ESP32 front end | ⏳ blocked | xiaozhi-protocol server built and tested with a fake device (10/10); needs real hardware |
| V10 | Rules + only-my-voice + cloud brain | ✅ Mac | rules checks pass, ONNX speaker check, cloud brain untested on the real API |
| | 22 Dec live test session | ⏳ | guided runner `scripts/agenda_22dec.py` built; live results pending |
| | Raspberry Pi 4 runs | ⏳ blocked | Pi profile and setup script written, untested on a Pi |

✅ Mac = done on the MacBook only; the SOP exit criteria also ask for the Pi. Details and every number: [STATUS.md](STATUS.md) and [docs/research/voice/phase2-results.md](docs/research/voice/phase2-results.md).

## Not done yet (honest list)

- **Hardware:** nothing has run on the Raspberry Pi 4, ESP32-S3, Pico 2 W, Arduino or the robot. Pi numbers are estimates.
- **Team hand-over:** no brain endpoint, MQTT broker or vision events yet; the MQTT topics are a draft.
- **Cloud brain** (`--brain cloud`) is built but has never run against the real API (no key).
- **ESP32-S3 path:** `integration/xiaozhi_server.py` is tested only with a fake device.
- **Talk-over on laptop speakers:** 16 interruptions logged, but not yet a clean "N of N caught, 0 false" count (that is what the 22 Dec runner measures).
- **Only my voice:** fails through the echo-cancelled laptop mic and is untested with other real people.
- **Hinglish:** only a lenient sound-key score exists (18.4 % word errors with turbo `-l hi`, `benchmarks/hinglish_score.py`); the 21 Dec speech-to-text rebuild has not been scored on Hinglish.
- **SOP deliverables not in the repo yet:** the 11-section voice report (`docs/research/voice/REPORT.md`; the root `REPORT.md` is the 16 Dec research report), V01-V08 demo videos (`docs/demos/`) and the daily log (`docs/research/voice/LOG.md`).

## Update 22 Dec
- **Guided live-test runner** `scripts/agenda_22dec.py`: pop-ups on the same audio path as `./run_g1.sh` for 8 barge-in trials (5 planned interruptions, 3 silent), 10 English + 10 Hindi sentences in auto mode, 10 Hindi rule commands by voice, a colleague test of the only-my-voice check, and new wake clips with an optional retrain that keeps the old model if the new one is worse. Results go to `benchmarks/results/agenda_22dec.md/.json`; `--dry` checks it without a mic. **Live results pending.**
- **Hindi rule fixes** for common mishearings (prime minister / president questions, "साथ" read as 7 next to a maths word, short nod command).
- **Team messages** for the brain stub and broker, API key, vision events and hardware dates: [docs/team_asks_22dec.md](docs/team_asks_22dec.md).

## Update 21 Dec
- **Speech-to-text rebuilt twice.** Whisper's own language guess called Hindi English, so the robot answered in the wrong language. Now an English recogniser (small.en) and a Hindi one (turbo + hint, large-v3 only when unsure) run one after the other and the more credible one wins. Noise gate and a filter for phantom phrases ("Thank you", "Bye" on faint audio) stop answers to nothing.
- **Barge-in on the laptop speakers works** with macOS voice-processing echo cancellation (`native/vpcap`): robot quiet in 108-223 ms. The earlier "not reliable" finding (18-19 Dec) applied to the old numpy canceller.
- **Rules for common robot questions** stop the local AI inventing facts (battery 92 %, wrong date, "I can dance").
- **ESP32-S3 path:** `integration/xiaozhi_server.py` lets a xiaozhi-firmware ESP32 talk to our pipeline (first sound 0.87 s with real models, fake device tests 10/10). **No real ESP32 run yet.**
- **Cloud brain** (`--brain cloud`) built, **never run against the real API** (no key).
- **Trained "Hey G1" model** exists but is only a secondary gate (look-alikes still pass 20 %); the phrase check plus speaker check do the work.
- **One command:** `./run_g1.sh`. Every turn is logged to `out/live/conversation_<date>.jsonl`.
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

## What we learned
- **Hindi and Hinglish are the hard part.** English works with small models; Hindi needs a large one; Hinglish gets garbled offline. Likely answer: cloud speech-to-text for Hindi, offline as the fallback.
- **The small local AI (3B) makes things up** (maths, time, weather) and cannot control the robot by chat. Commands need tool calling with an approved list.
- **WebRTC voice detection fails in steady noise**; Silero keeps working. Fixed in the recorder.
- **A plain voice detector cannot do talk-over**: the robot hears itself. An echo gate that learns the speaker-to-mic delay fixes it on the Mac; real echo cancellation is the next step.
- **The wake word alone is not voice-specific.** The speaker check fixed the TV false wake (0 in 6.3 min) but does not work through the echo-cancelled laptop mic yet; other real people are untested.
- **Auto language needs two recognisers.** One model guessing the language fails on Hindi; separate English and Hindi passes decided by confidence work (20/20 each on clean clips).
- **Under 1 s for Hindi is not reachable offline on this laptop** (speech-to-text alone about 1.2 s); it needs cloud speech-to-text.
- Not measured on a Pi yet: speed and memory there will be worse than the Mac numbers.

## Tech stack

| Stage | Used here | Notes |
|---|---|---|
| Mic capture | sounddevice, `native/vpcap.swift` | macOS voice processing for echo cancellation on laptop speakers |
| Voice detection | Silero VAD (bundled with openWakeWord), WebRTC VAD as an option | Silero kept working in fan/TV noise |
| Wake word | Whisper phrase check, openWakeWord embedding + small classifier | `wake_g1.py`, trained by `scripts/train_wake_g1.py` |
| Speaker check | ONNX d-vector model + onnxruntime | `speaker.py`, no PyTorch at run time |
| Speech to text | whisper.cpp `whisper-server` | small.en, large-v3-turbo, large-v3 |
| Brain | llama.cpp `llama-server` with Llama 3.2 3B / 1B GGUF; optional Claude API | `rules.py` answers first |
| Text to speech | Maya 2, Kokoro, Piper | optional cloud voices with `G1_TTS=elevenlabs` or `sarvam` and a key |
| ESP32-S3 link | xiaozhi-esp32 WebSocket protocol, Opus via system libopus | `integration/` |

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
uv pip install --python .venv/bin/python -r requirements.txt scipy
.venv/bin/python -m piper.download_voices --download-dir models en_US-lessac-medium hi_IN-pratham-medium
.venv/bin/python -c "from openwakeword import utils; utils.download_models()"
```
Needs whisper.cpp (`whisper-server`) with a model and `llama-server` (brew install llama.cpp) with a GGUF model. Paths are at the top of `g1voice.py` (`VOICEAI_REPO` env var). On a Pi: build whisper.cpp, use `ggml-tiny.en` or `ggml-base.en`, and a small GGUF such as Llama 3.2 1B (`scripts/pi_setup.sh` is written but not yet run on a Pi).
The Maya 2 voice is optional: if `.maya-venv/bin/maya-server` exists it is started automatically, otherwise the voice falls back to Kokoro (when its model files are present) or Piper.
Optional settings are environment variables (for example `VOICEAI_REPO`, `ASKG1_BASE_URL`, `ASKG1_API_KEY`, `ANTHROPIC_API_KEY`, `G1_TTS`); `.env.example` lists placeholders. The scripts read the environment and do not load `.env` themselves, so export them in your shell. Never commit `.env`.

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
| hinglish_score.py | V04 Hinglish word errors with lenient sound-key scoring (Roman references vs Devanagari output) |
| tts_bench.py | V05 text-to-speech speed and quality |
| wake_bench.py, wake_live.py, wake_other_voices.py, wake_phrase_real.py, tv_false_accept.py | V03 wake word: cost, false accepts, live hits, other voices, real "Hey G1" clips, TV false wakes |
| v06_loop.py, v07_offline.py | V06 / V07 full loop timing, CPU, memory, network check |
| v08_vad.py | V08 voice detection in noise and talk-over simulation |
| v01_v02_audio_check.py | V01 / V02 mic noise floor and speaker loopback |
| hindi_answers.py | Hindi fact answers from the local AI |
| ../scripts/agenda_22dec.py | 22 Dec live session with pop-ups: barge-in count, auto language, Hindi rules by voice, colleague voice check, new wake clips (`--dry` to check without a mic) |

Record your own test set with pop-ups: `python scripts/record_testset.py --gui --redo`. Redraw the charts above: `python scripts/make_charts.py`.

## Tests (no pytest needed: `.venv/bin/python tests/<file>`)
| File | Checks |
|---|---|
| test_rules.py | rules layer answers and commands, English and Hindi |
| test_intent.py | sleep / stop / off words in English, Hindi and Hinglish |
| test_xiaozhi.py | xiaozhi server with a fake ESP32 device (`--live` uses the real models and a recording) |
| test_cloud_stream.py | cloud-brain stream parser and fallback against a fake server (no key needed) |
| test_speaker.py | only-my-voice check (needs the enrolled voiceprint, which is not committed) |
| test_barge.py | live barge-in through the laptop speaker (run it in a quiet room) |

## Repository layout

```
g1robot-voice/
├── g1voice.py       shared pipeline: mic, VAD, wake phrase, speech to text, brain, voice, barge-in
├── rules.py         exact answers and approved commands (English + Hindi)
├── speaker.py       only-my-voice check (ONNX, no PyTorch)
├── wake_g1.py       trained "Hey G1" gate
├── aec.py           numpy echo canceller (first barge-in attempt)
├── run_g1.sh        one-command live demo
├── demos/           01-07 runnable demos
├── benchmarks/      measurement scripts, datasets/, results/
├── scripts/         enrol voice, record test set, train wake model, charts, Pi setup, 22 Dec runner
├── tests/           stand-alone test scripts
├── integration/     xiaozhi-protocol server for an ESP32-S3, Opus wrapper
├── native/          macOS echo-cancelled mic capture (Swift)
├── common/          shared contracts: MQTT topics draft, approved commands, Hindi word list
├── docs/            SOP, plan PDFs, research/voice, charts, team messages
├── research/        web research notes with sources
├── hardware/        inventory.csv
├── models/          small committed models and voice configs (big models are downloaded)
├── out/             live conversation logs and wake-phrase clips
├── STATUS.md        detailed task board with every number
└── REPORT.md        16 Dec research report
```

There is no Pi or ESP32 firmware code in this repo yet: the Pi side is `--profile pi` plus `scripts/pi_setup.sh`, and the ESP32-S3 side reuses the xiaozhi-esp32 firmware pointed at `integration/xiaozhi_server.py`.
