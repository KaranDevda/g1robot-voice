# G1 Voice: research report (Karan Devda, 16 Dec 2026)

Full web research with source links: `research/web-findings.md`. Code: `demos/`, `g1voice.py`, `README.md`.

## 1. What was actually run, and what was not
| Item | Status |
|---|---|
| Microphone recording demo (01) | RAN on MacBook Air mic: sound captured |
| Speaker output demo (02) | RAN: tone, English and Hindi speech played |
| Speech-to-text and language benchmark (06) | RAN, numbers below |
| Whole chain speak -> text -> AI -> speech (07) | RAN with synthetic speech and a local AI: works, 0.7 to 1.0 s |
| Live voice loop with a human voice (03), wake word (04), offline assistant (05) | Run live on the Mac with a real voice (see STATUS.md, 17-21 Dec); not yet run on the Pi or ESP32 |
| Anything on Raspberry Pi 4, ESP32-S3, Pico or Arduino | NOT done: no hardware in hand yet. All numbers below are from a Mac, not from the robot |

## 2. Measured on this Mac (not the Pi)
| Test | Result |
|---|---|
| Whisper small.en (English only), 1.5 to 2.5 s of speech | 0.25 s, words exactly right |
| Whisper large-v3-turbo, English | 1.2 s, words exactly right |
| Whisper large-v3-turbo, Hindi | 1.25 to 1.4 s; first sentence exact, second had 2 wrong letters ("प्रिपया", "रुख") |
| Piper voice, English and Hindi | 0.4 s to make 3 to 4 s of audio (real-time factor 0.10 to 0.15) |
| Local AI (Llama 3.2 3B) | 0.4 to 0.6 s for a one-line answer |
| Chain, speech end to first sound, nothing streamed | 0.7 to 1.0 s |
The Pi 4 is far slower than this Mac. Expect several times these numbers; measure it before promising anything.

## 3. Hardware (approximate INR, from search snippets, check before buying)
| Part | Use | INR |
|---|---|---|
| INMP441 I2S mic | ESP32-S3 mic, cheapest | 130 to 420 |
| ReSpeaker XVF3800 4-mic USB array | Best for the Pi: echo cancellation and noise reduction in hardware | 6,250 to 7,150 |
| ReSpeaker 2-Mic HAT | Pi, simple | 1,100 to 1,800 |
| MAX98357A I2S amp + 3W speaker | ESP32-S3 or Pi speaker | 130 to 213 + speaker |
| ESP32-S3 N16R8 board | ears and mouth, wake word | 930 to 1,300 |
| ESP32-S3-BOX-3 | all-in-one test unit (mics, speaker, screen) | about 5,000 |
| Pico 2 W and Arduino | no voice; sensors and motors | n/a |

## 4. Architecture options
| | Cloud | On the Pi (offline) | Hybrid (recommended) |
|---|---|---|---|
| Quality, Hindi and Hinglish | Best (Sarvam, Whisper large via Groq) | Weak: Pi 4 only runs tiny/base Whisper in time; Hindi poor | Cloud normally |
| Speech to first sound | about 1.5 to 3 s (estimate) | about 5 to 10 s (estimate) | 2 to 4 s |
| Works without Wi-Fi | No | Yes | Yes, reduced |
| Cost | Pay per hour: Groq about USD 0.04/h, Sarvam about Rs 30/h | Free | Mostly cloud cost |

Recommended: ESP32-S3 or the Pi keeps wake word, voice detection and a simple English command set always on. The Pi streams audio to our voice server, which already does speech, AskG1 and voice (WebSocket, 16 kHz audio). When Wi-Fi drops, the Pi keeps wake word, local Whisper and Piper and answers from local rules or a small local model. Robot movement commands go to the Arduino over serial and never wait for the cloud, and a local "stop" word is mandatory.

## 5. Repos checked (details and licenses in research file)
ESP-SR (English and Chinese only, no Hindi), whisper.cpp (MIT), openWakeWord, Piper, WebRTC VAD, Wyoming, Sherpa-ONNX, Vosk (small Hindi model), Silero VAD, Home Assistant Voice PE and xiaozhi-esp32 as reference builds.

## 6. Risks to tell the CEO
- **Licences:** openWakeWord's ready-made wake-word models are non-commercial (CC BY-NC-SA). The maintained Piper (`piper-tts` 1.9.2) is GPL-3.0. Both matter if G1 is sold.
- **ESP-SR has no Hindi.** A Hindi or Hinglish wake word and Hindi commands must be done on the Pi or the cloud.
- **No Pi 4 speed numbers exist from us yet.** The research found conflicting figures online.
- **Echo:** the robot hears its own speaker. Hardware echo cancellation (XVF3800) is the safest fix.
- **Hinglish** has no verified open-source option; our cloud route handles it today.

## 7. Next steps (need hardware)
1. Run demos 01, 02, 06 on the Pi 4 and record real numbers.
2. Run 03, 04, 05 with a human voice on the Mac, then the Pi.
3. Train a custom "Hey G1" wake word.
4. ESP32-S3 mic and speaker test (INMP441 + MAX98357A) streaming to the Pi.
5. Wi-Fi-off test; record a short video.
