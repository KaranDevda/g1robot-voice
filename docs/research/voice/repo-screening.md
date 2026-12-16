# Repo screening and shortlist (Phase 1)
Checklist per repo: licence, activity, Pi 4 / ESP32-S3 support, language, effort. Details in `research/web-findings.md` section 4.

| Repo | Role | Licence | Activity | Pi 4 | ESP32-S3 | Hindi | Verdict |
|---|---|---|---|---|---|---|---|
| ESP-SR | wake word, AEC, NS, VAD | Custom (Espressif-chips only); custom wake words = one-time negotiated fee | Active (v2.6.0, Oct 2026) | n/a | Yes | **No** (EN/ZH only) | SHORTLIST for English wake word + AFE on ESP32 |
| whisper.cpp | offline STT | MIT | Very active | Yes | No | Small+ OK, tiny/base weak | **SHORTLIST** (already running on Mac) |
| faster-whisper | offline STT | MIT | Active | Yes (int8) | No | same models | Reject for now (no benefit over whisper.cpp; Metal on Mac) |
| openWakeWord | wake word | code Apache-2.0, **pretrained models CC BY-NC-SA** | last release Feb 2024 | Yes | No | **English only** | **SHORTLIST** (note non-commercial) |
| Piper | offline TTS | GPL-3.0 (new repo); old repo archived Oct 2025 | needs maintainers | Yes | No | Hindi voices exist | **SHORTLIST** (licence risk) |
| Silero VAD | VAD | MIT | Active | Yes | No | agnostic | SHORTLIST |
| WebRTC VAD / AEC3 | VAD, AEC, NS | BSD-style | Stable | Yes | too heavy | agnostic | SHORTLIST (VAD now, AEC3 if no XVF3800) |
| Wyoming | module protocol | MIT | Maintained (OHF) | Yes | No | agnostic | Evaluate only; plain WebSocket/MQTT preferred for now |
| Sherpa-ONNX | STT+TTS+VAD+KWS toolkit | Apache-2.0 | Very active | Yes | No | models vary | SHORTLIST as the Pi 4 alternative (single toolkit) |
| Vosk | offline STT | Apache-2.0 | Active | Yes | No | small Hindi 44 MB, WER unknown | Backup offline Hindi STT |
| Porcupine | wake word | commercial | active | Yes | Yes | custom words | Reject (licence/cost); note as option |
| Coqui TTS | TTS | - | company shut | - | - | - | Reject (unmaintained) |
| Willow, Rhasspy 3 | frameworks | - | unclear | - | - | - | Reject (status unverified) |
| xiaozhi-esp32 / HA Voice PE / ESPHome | reference builds | MIT / open | active | - | Yes | cloud-dependent | Reference only |
| IndicConformer | Hindi ASR | MIT | 2023+ | too heavy | No | Best Hindi | Cloud/GPU only, not for Pi |

## Cloud services (price as of Dec 2026, snippets)
| Service | Use | Price | Note |
|---|---|---|---|
| Sarvam Saaras/Bulbul | Hindi/Hinglish STT+TTS | STT about Rs 30/h (third-party listing; Sarvam's own pages show other rates, confirm on dashboard) | Saaras v4 docs list code-mixed (Hinglish) output; best India fit |
| Groq Whisper large-v3-turbo | fast cheap STT | USD 0.04/h | English strong, Hindi OK |
| Deepgram, Google, Azure, OpenAI, ElevenLabs | alternatives | see findings section 5 | Several prices unverified |

## Shortlist (2-3 per category) and reasons for rejection
| Category | Shortlist | Rejected (why) |
|---|---|---|
| Wake word | openWakeWord (Pi), ESP-SR WakeNet (ESP32-S3) | Porcupine (licence/cost), Willow (status) |
| STT offline | whisper.cpp (tiny/base/small), Sherpa-ONNX, Vosk-hi | faster-whisper (no gain), IndicConformer (too heavy) |
| STT cloud | Sarvam Saaras, Groq Whisper | Azure/Google (cost, no advantage) pending test |
| TTS offline | Piper en + hi | Coqui (dead) |
| TTS cloud | Sarvam Bulbul, ElevenLabs Flash | - |
| VAD / noise | Silero VAD, WebRTC VAD, XVF3800 hardware AEC | RNNoise/DeepFilterNet (CPU heavy next to STT) |
