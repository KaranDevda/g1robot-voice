# Phase 1 gate (G1): voice research summary, 16 Dec 2026
Gate rule (SOP s4): shortlist reviewed by the team, experiments chosen.

## What was done
- Hardware survey: mics, amps, speakers, 3 kits with INR cost (`hardware-comparison.md`)
- Repo screening with licences and shortlist/rejections (`repo-screening.md`)
- Cloud/offline/hybrid architecture comparison and ESP32/Pi split (`architecture-options.md`)
- Open "UNVERIFIED" items rechecked on 16 Dec: ESP-SR licence, Pi 4 Whisper numbers, Sarvam Hinglish, Piper Hindi voices, openWakeWord

## Findings from the recheck
| Item | Result |
|---|---|
| ESP-SR licence | Custom, tied to Espressif chips; custom wake words are a one-time negotiated fee (sales). Check LICENSE file before shipping |
| Pi 4 Whisper speed | Still no clean tiny/base/small table; only anecdotes (tiny.en streams in real time on 3-4 threads). **Must be measured by us (V04 on Pi)** |
| Sarvam Hinglish | Saaras v4 docs list code-mixed (Hinglish) output; price conflicts across pages (about Rs 30/h on a marketplace listing; other pages higher). Confirm on dashboard |
| Piper Hindi | rohan present in official repo; pratham possibly removed (unconfirmed); we hold local copies of pratham + priyamvada |
| openWakeWord | English only; no Pi 4 CPU figure published; custom words via Colab |

## Experiments chosen for Phase 2 (order)
| Order | Exp | Runs on | Needs hardware |
|---|---|---|---|
| 1 | V01/V02 formal measured runs | Mac | no |
| 2 | V04 STT comparison (whisper small.en, large-v3-turbo, + Sarvam/Groq) on shared EN/HI/Hinglish set | Mac | no (Pi re-run later) |
| 3 | V05 TTS comparison (Piper en/hi vs cloud) | Mac | no |
| 4 | V03 wake word (openWakeWord; custom "Hey G1") | Mac | no (ESP-SR half needs ESP32) |
| 5 | V06 / V07 with a real voice | Mac | no |
| 6 | V08 VAD, noise, barge-in | Mac | no |
| 7 | All of the above re-run for Pi 4 numbers; V09 ESP32 stream | Pi, ESP32 | **yes** |

## Decisions needed from the team
1. Hybrid (C) as the working architecture? 2. Wake word runs on ESP32 (English only) or Pi? 3. Is licence risk (openWakeWord models, Piper GPL, ESP-SR custom words) acceptable for a commercial G1? 4. Shared test-set owner/date.

## Not done / blocked
- No Pi 4 or ESP32 measurements (no hardware).
- Prices are search snippets, not live carts.
- Hinglish open-source quality still unverified; needs our own test set (Phase 2).

## Sources
See `research/web-findings.md`, plus: espressif ESP-SR docs (wake word customization), whisper.cpp discussion #166, Home Assistant wake-word docs, Sarvam docs, rhasspy/piper-voices on Hugging Face.
