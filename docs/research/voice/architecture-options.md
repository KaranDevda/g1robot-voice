# Voice architecture options (Phase 1)
Three pipelines compared. Latency figures are **estimates** until measured on the Pi 4 (Mac measured: 0.7-1.0 s speech-end to first audio, local Llama 3B).

| | A. Cloud | B. On-device (offline) | C. Hybrid (recommended) |
|---|---|---|---|
| Wake word | on device | on device | on device (ESP32-S3 or Pi) |
| VAD | on device | on device | on device |
| STT | Sarvam / Groq | whisper.cpp tiny/base, Vosk | cloud first, local tiny/base fallback |
| TTS | Sarvam / ElevenLabs | Piper | cloud first, Piper fallback |
| Hindi / Hinglish quality | best | weak on Pi 4 | cloud normally, EN + basic HI offline |
| Speech end to first audio | ~1.5-3 s (est.) | ~5-10 s (est.) | 2-4 s |
| Works with Wi-Fi off | no | yes | yes, reduced |
| Cost | ~Rs 900/month heavy use (est.) | free | mostly cloud cost |
| Main risk | internet, privacy | speed, Hindi accuracy | complexity of switching |

## Where the ESP32 stops and the Pi begins
| Option | ESP32-S3 does | Pi 4 does | Verdict |
|---|---|---|---|
| 1. Thin ESP32 | mic + speaker + wake word, streams audio | VAD, STT, TTS, brain | **Prototype first** |
| 2. Pi only | nothing | everything with XVF3800 + speaker | **Robot candidate** (hardware AEC) |
| 3. Fat ESP32 | wake word + AFE + commands | STT/TTS/brain | Only English offline commands |

## Offline behaviour to demonstrate
Keeps working: wake word, VAD, local STT (English, basic Hindi), Piper, simple commands, local "stop". Degrades: Hindi/Hinglish accuracy, open-ended AI answers (rules or small local model).

## Key risks
1. ESP-SR has no Hindi; Hindi wake word/commands must run on Pi or cloud.
2. openWakeWord models are non-commercial; Piper is GPL-3.0; ESP-SR custom words are a paid, negotiated service.
3. Self-echo: hardware AEC (XVF3800) is the lowest-risk fix.
4. No Pi 4 numbers exist yet; published figures conflict.
5. Piper hi_IN: `pratham` may have been removed from the official voices repo (unconfirmed). We already hold local copies of pratham and priyamvada; confirm `rohan` as the official voice.
