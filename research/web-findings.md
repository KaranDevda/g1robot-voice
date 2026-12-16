# G1 Voice: Web Findings (research date: 16 Dec 2026)

Scope: microphone, speaker, STT, TTS, wake word, English/Hindi/Hinglish, noise handling for G1 (Pi 4 8GB + ESP32-S3 + Pico 2 W + Arduino).
Conventions: every price/benchmark is "as of Dec 2026" and can be stale (Indian store prices change weekly, many listings showed "out of stock"). "(BK)" = background knowledge, not re-verified by a web fetch this session. "UNVERIFIED" = could not confirm. INR figures for Indian stores come from search snippets, not live carts; GST inclusion varies per store. Approx FX used: 1 USD = about 85-90 INR (assumption).

---------------------------------------------------------------------

## 1. Microphones (ESP32-S3 and Raspberry Pi 4)

| Mic | Interface | Works on | Pros | Cons | INR (store, Dec 2026 snippets) |
|---|---|---|---|---|---|
| INMP441 | I2S MEMS, mono | ESP32-S3 (native I2S), Pi 4 (I2S GPIO, needs overlay) | Cheapest, good SNR, well documented | Bare module, no AEC/beam, tends to be noisy if wiring long; 3.3V | Rs 129 (Robobazar), Rs 150+GST (Hubtronics), Rs 198 (Robocraze), Rs 415 (Probots, high). Range about Rs 130-420 |
| SPH0645 | I2S MEMS | ESP32 / Pi | Adafruit-grade breakout | I2S timing quirk (needs bit-shift on ESP32); pricey in India | UNVERIFIED (no Indian listing found) |
| ICS-43434 | I2S MEMS | ESP32 / Pi | Good SNR, low noise | Rare in India, mostly import | UNVERIFIED |
| MAX9814 | Analog, AGC amp | ESP32 ADC (poor), Pico/Arduino ADC | Auto gain, trivial wiring | Analog ADC on ESP32 is noisy; poor for STT; no digital | UNVERIFIED (search returned no MAX9814 price) |
| ReSpeaker 2-Mic Pi HAT | I2S codec (WM8960) on Pi GPIO | Pi 4 only | Plug-on HAT, also has speaker out + LEDs | Driver/kernel overlay pain on newer Pi OS; only 2 mics close together | Rs 1,100+GST to Rs 1,500 (Hubtronics, ThinkRobotics), up to Rs 1,818 (Tanotis) |
| ReSpeaker XVF3800 4-mic array | USB (UAC) or I2S, XMOS DSP | Pi 4 (USB), ESP32-S3 (I2S/ XIAO variant) | Hardware AEC, beamforming, noise suppression, DoA; best option for robot with own speaker | Costly | Rs 6,249 (Robocraze); Rs 7,149 with XIAO ESP32S3 (ThinkRobotics) |
| ReSpeaker Mic Array v3.0 (XVF3000, 4-mic USB) | USB | Pi 4 | Plug-and-play USB, onboard DSP | Older, costly | Rs 8,999 (Robocraze) |
| Cheap USB mic / USB conference puck | USB audio class | Pi 4 | Zero driver work, good for first demos | No DSP; quality varies | UNVERIFIED (no search done on specific model); typically a few hundred rupees (BK, unconfirmed) |
| ESP32-S3-BOX-3 (2 mics + speaker + screen) | Onboard I2S codecs | ESP32-S3 | All-in-one, ESP-SR/AEC reference hardware | Closed form factor, hard to mount on a robot; Hindi not in ESP-SR | Rs 4,999 (ThinkRobotics-tracked via cheapestinindia), Rs 5,015 + 18% GST (Electronicscomp) |

Notes:
- For the final robot, the XVF3800 USB array on the Pi 4 is the most robust choice because it does AEC in hardware. INMP441 is the cheapest ESP32-S3 mic for wake word / experiments.
- Pi 4 has no onboard mic input. USB mic or I2S MEMS or HAT is required.
- Sources: https://robocraze.com/products/inmp441-mems-high-precision-omnidirectional-microphone-module-i2s , https://robobazar.in/product/inmp441-mems-microphone-module-i2s/ , https://hubtronics.in/seeed-studio/respeaker-2-mics-pi-hat , https://thinkrobotics.com/products/respeaker-2-mics-pi-hat-for-raspberry-pi-online , https://robocraze.com/products/seeed-studio-respeaker-xmos-xvf3800 , https://robocraze.com/products/respeaker-mic-array-v3-0-with-4-mic-array-and-xvf3000-voice-processor-seeed-studio , https://electronicscomp.com/esp32-s3-box-3-the-next-generation-open-source-aiot-kit
- Robu.in listing prices for INMP441 were not captured by search (UNVERIFIED).

---------------------------------------------------------------------

## 2. Speakers, amplifiers, audio interfaces

| Item | Interface | Power | Pros | Cons | INR (store) |
|---|---|---|---|---|---|
| MAX98357A I2S amp (3W class D) | I2S digital in, mono | 3.3-5V, 3W into 4 ohm | Best match for ESP32-S3 and also works on Pi I2S; no DAC needed; clean | Mono; Pi needs overlay (googlevoicehat/hifiberry-dac) | About Rs 130 (Robu SmartElex, price read from a staging page, confirm), Rs 213 (Robocraze SmartElex), Rs 650-800 (Adafruit boards via Zbotic/Robozar) |
| PAM8403 | Analog in, stereo 3W+3W | 5V | Dirt cheap, loud enough | Needs analog source (Pi jack / ESP32 DAC is poor); hiss; no I2S | Rs 19-65 per module (Flyrobo, Zbotic, Robocraze) |
| 3W 4/8 ohm speaker (40-50mm) | passive | | Pairs with MAX98357A | Small enclosure = thin bass | UNVERIFIED (no price captured; typically Rs 50-200, BK) |
| USB speaker / USB sound card | USB audio | 5V | Plug and play on Pi 4, cleaner than 3.5mm jack, can pair with USB mic | Extra USB bandwidth/power | UNVERIFIED (no Indian price found) |
| Pi 4 3.5mm jack | Analog PWM-derived | | Zero parts | Noisy, shares pins with composite; quality low (BK) | Included |
| Raspberry Pi DAC+ (ex IQaudIO) HAT | I2S | HAT | Good audio, on-HAT headphone amp | Overkill for voice; occupies GPIO header | Rs 1,634 + GST (Electropi), Rs 1,897 (Hubtronics) |
| HiFiBerry DAC+ Light / DSP | I2S | HAT | Audiophile | Import only in India | Rs 7,400 (Cart2India, imported), Rs 14,168 (Ubuy) |

Notes:
- Recommended: MAX98357A + 3W 4 ohm speaker on the ESP32-S3 (cheap, digital); USB speaker or the XVF3800's audio out path on the Pi.
- Keep speaker and mic physically separated and decoupled (foam) to ease echo cancellation.
- Sources: https://stgaws.robu.in/product/smartelex-i2s-audio-breakout-max98357a , https://robocraze.com/products/smartelex-max98357a-i2s-audio-breakout-amplifier-for-raspberry-pi-and-microcontrollers , https://robocraze.com/products/smartelex-pam8403-5v-two-channel-stereo-mini-class-d-audio-amplifier , https://zbotic.in/product/pam8403-5v-two-channel-stereo-mini-class-d-3w3w-audio-amplifier/ , https://hubtronics.in/raspberry-pi-dac-plus , https://www.electropi.in/raspberry-pi-iqaudio-dac , https://www.cart2india.com/internal-sound-cards/hifiberry-dac-light-controller-card-high-resolution-digitalanalog-sound-card-for-raspberry-pi/00000000004399476422

---------------------------------------------------------------------

## 3. What the ESP32-S3 can do (ESP-SR / ESP-ADF)

| Feature | Status (from github.com/espressif/esp-sr README, fetched Dec 2026) |
|---|---|
| Chips | WakeNet on ESP32/S2/S3/P4/C3/C5/C6 etc.; MultiNet on ESP32-S3, P4, S31 only; AFE on ESP32, S3, P4, S31 |
| Wake word | WakeNet9, 9s, 9l, WakeNet10 / 10s (v2.6.0 news dated 2026/10/09). Built-in phrases: "Hi ESP", "Alexa", etc. (BK); custom words are a paid Espressif service (BK, UNVERIFIED) |
| Languages | WakeNet10: Chinese, English, Japanese, French, German, Spanish, Portuguese, Russian. MultiNet: Chinese and English only (up to 300 commands). Hindi NOT supported |
| AFE | AEC (incl. full-duplex AEC), NS, NSNET deep NS, VAD / VADNet, BSS, GSC beamforming, DOA |
| PSRAM | README excerpt does not state a general requirement; WakeNet9s runs without PSRAM on C3/C5. AFE + MultiNet on S3 in practice needs PSRAM (BK; N8R2/N16R8 boards used) |
| License | Not stated in the fetched page (UNVERIFIED; check LICENSE file; Espressif says commercial terms apply to some models, BK) |
| ESP-ADF | Espressif audio framework (pipelines, codecs, I2S, Bluetooth, HTTP); Apache-2.0 (BK, not re-verified) |

Dev boards and INR:
- ESP32-S3-DevKitC-1 N16R8 (16MB flash, 8MB octal PSRAM): Rs 1,265 (Mouser India, official), Rs 1,100 (IndiaMART), clones about Rs 926-999 (price tracker). Range Rs 930-1,300.
- ESP32-S3-BOX-3: about Rs 5,000 (see section 1).
- Caveat: PSRAM on N16R8 is octal, which uses GPIO 35-37; avoid those pins for I2S.
- Hindi note: ESP-SR cannot do Hindi commands/wake words. On ESP32-S3, use ESP-SR only for English wake word + AEC/VAD front-end, then stream audio to the Pi.
- Sources: https://github.com/espressif/esp-sr , https://docs.espressif.com/projects/esp-sr/ , https://www.mouser.in/en/c/?marcom=158108677 , https://m.indiamart.com/proddetail/esp32-s3-devkitc-1-n16r8-type-c-esp32-s3-development-board-wi-fi-ble-mcu-module-2856307778633.html

---------------------------------------------------------------------

## 4. Software repositories

| Repo | URL | License | Activity | What | Pi 4 | ESP32 |
|---|---|---|---|---|---|---|
| ESP-SR | https://github.com/espressif/esp-sr | UNVERIFIED (see sec. 3) | News item 2026/10/09 (v2.6.0); 885 commits | Wake word, MultiNet, AFE | n/a | Yes (S3) |
| whisper.cpp | https://github.com/ggml-org/whisper.cpp | MIT | Very active (6,213 commits, 56k stars) | C++ Whisper STT, quantized | Yes (listed in discussion #166) | No |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | MIT (BK) | Active (BK) | CTranslate2 Whisper, int8 | Yes (int8) | No |
| openWakeWord | https://github.com/dscripka/openWakeWord | Code Apache-2.0; pretrained models CC BY-NC-SA 4.0 (non-commercial) | Last dated release v0.6.0 on 2024-02-11 (stale-ish) | Wake word, custom training via Colab | Yes | No |
| Piper TTS | https://github.com/OHF-Voice/piper1-gpl (original rhasspy/piper archived 6 Oct 2025) | GPL-3.0 (new repo) ; voices repo MIT per HF | OHF "looking for maintainers" | Fast offline neural TTS, ONNX | Yes | No |
| Silero VAD | https://github.com/snakers4/silero-vad | MIT (BK) | Active (BK) | Accurate small VAD (ONNX) | Yes | No |
| WebRTC VAD / AEC3 | py-webrtcvad (https://github.com/wiseman/py-webrtcvad), webrtc-audio-processing (https://gitlab.freedesktop.org/pulseaudio/webrtc-audio-processing) | BSD-style (BK) | BK | VAD, AEC, NS, AGC | Yes | AEC3 too heavy (BK) |
| Wyoming protocol | https://github.com/OHF-Voice/wyoming ; satellite https://github.com/OHF-Voice/wyoming-satellite ; wyoming-faster-whisper (PyPI) ; wyoming-piper ; wyoming-openwakeword | MIT (BK) | Maintained by Open Home Foundation (BK) | Simple TCP/JSONL protocol for mic/wake/STT/TTS services; satellite on Pi with optional noise suppression/AGC/AEC hooks (BK) | Yes | No |
| Vosk | https://github.com/alphacep/vosk-api | Apache-2.0 | Active (BK) | Offline streaming STT; vosk-model-small-hi-0.22 about 44.5 MB | Yes | No |
| Sherpa-ONNX | https://github.com/k2-fsa/sherpa-onnx | Apache-2.0 | Very active (2,409 commits) | STT (streaming/offline), TTS, VAD, keyword spotting, diarization; Pi listed as supported | Yes | Not listed (only via server) |
| Moonshine (small edge STT) | https://github.com/moonshine-ai/moonshine | UNVERIFIED | Appears in 2026 Pi benchmarks | Tiny STT for edge | Likely | No |
| IndicConformer / IndicWhisper | https://github.com/AI4Bharat/IndicConformerASR ; paper https://ar5iv.labs.arxiv.org/html/2305.15386 | MIT (IndicConformer repo) | 2023-2026 | Hindi/Indic ASR | Too heavy for Pi 4 (600M params); cloud/GPU | No |
| Sarvam | https://docs.sarvam.ai | Commercial API | Active | Indic STT/TTS | Cloud | Cloud |
| OVOS / Open Voice OS | https://github.com/OpenVoiceOS ; installer https://openvoiceos.github.io/ovos-installer | Apache-2.0 (BK) | Installer v11.0.0 reported 29 Aug 2026 (secondary source) | Full assistant stack, skills | Pi 3/4/5 supported | No |
| Willow | https://github.com/toverainc/willow | Apache-2.0 (BK) | UNVERIFIED (could not confirm if still maintained) | ESP32-S3-BOX voice front-end + inference server; supports AEC, WakeNet | n/a | Yes (BOX/BOX-3) |
| HA Voice Preview Edition | https://www.home-assistant.io/voice-pe/ | Firmware open source (ESPHome + XMOS) | Shipped Dec 2024 | Reference hardware: ESP32-S3 (8MB octal PSRAM, 16MB flash) + XMOS XU316, 2 mics, speaker, AEC/NS/AGC; USD 59 | n/a | Yes |
| ESPHome micro_wake_word / voice_assistant | https://esphome.io/components/micro_wake_word/ | Apache/MIT-ish (BK) | ESPHome 2026.10.x current | On-device wake word (TFLite) on ESP32-S3 w/ PSRAM; custom training via microWakeWord repo | n/a | Yes (S3 + PSRAM) |
| Coqui TTS / Mycroft | https://github.com/coqui-ai/TTS | MPL/CPML | Coqui company shut down (BK); treat as unmaintained | | | |

Key details:
- whisper.cpp model sizes (disk / RAM): tiny 75 MiB / ~273 MB; base 142 MiB / ~388 MB; small 466 MiB / ~852 MB. Pi 4 speed: I found NO clean tiny/base/small table. Evidence: tiny.en streams in near real time on Pi 4 using 3-4 threads (discussion #166); one article measured 11 s for a short clip with tiny.en (clip length unstated). Reference only: RK3588 board RTF 0.10 tiny / 0.16 base / 0.47 small (not Pi 4). Pi 4 numbers must be measured by us with `whisper-bench`. Small on Pi 4 is expected to be slower than real time (BK, UNVERIFIED).
- faster-whisper on Pi 4: no direct numbers found (UNVERIFIED). Pi 5 proxy: tiny about 2-3 s for 10 s audio. A SEC25 paper/slides benchmark Whisper on Pi 4 and 5 (https://botyue.github.io/docs_25/paper_slides/SEC25_RaspPi_slides.pdf) as a lead.
- Hindi quality: Whisper tiny/base are weak on Hindi (BK); Whisper small and above recommended, or Indic-specific models. Hindi quality numbers for whisper.cpp specifically: UNVERIFIED. IndicWhisper had lowest WER on 39 of 59 Vistaar benchmarks; community-reported Hindi IndicConformer 12-13.5% WER (self-reported). Hinglish (code-mixed Roman script): no direct evidence found for any open model (UNVERIFIED).
- openWakeWord: English only; Pi 3 single core can run 15-20 models in real time (README); a Pi 4 CPU % figure was not published (UNVERIFIED). Custom wake words via Colab notebook (about under an hour, synthetic TTS data). A Hindi wake word ("Namaste G1") is not officially supported; one can try English-phoneme approximations ("hey G one") (BK).
- Piper: official Hindi voices in rhasspy/piper-voices `hi/hi_IN` (names seen: rohan medium, pratham medium; confirm exact files on Hugging Face). Pi 4 real-time factor: sources conflict (RTF 1-2 for medium voices vs "near real time"; low-quality voices recommended on Pi 4). Pi 5 RTF about 0.19. Measure ourselves. Piper handles Hinglish poorly in Roman script (BK); write Hindi words in Devanagari.
- Vosk Hindi: small model 44.5 MB, license likely Apache-2.0 but unconfirmed for Hindi, WER not found (UNVERIFIED).
- Sherpa-ONNX: Apache-2.0, includes streaming Zipformer, VAD (silero), KWS, TTS; actively released. Good "single toolkit" option on Pi 4.
- Rhasspy 3: current status UNVERIFIED (Piper original repo archived Oct 2025; the project effectively moved under Open Home Foundation / Wyoming).
- Willow: could not verify current activity; do not depend on it.

Sources: https://github.com/ggml-org/whisper.cpp/discussions/166 , https://github.com/OHF-Voice/piper1-gpl , https://huggingface.co/rhasspy/piper-voices , https://huggingface.co/datasets/rhasspy/piper-checkpoints/tree/main/hi , https://github.com/dscripka/openWakeWord , https://github.com/k2-fsa/sherpa-onnx , https://github.com/OHF-Voice/wyoming-satellite (fetched URL returned 404 on first try via a different path; page not verified), https://huggingface.co/rhasspy/vosk-models/tree/e7ac2109d134b5f2404ba95389b2fb51916d4cab/hi , https://github.com/AI4Bharat/IndicConformerASR , https://openvoiceos.github.io/ovos-installer , https://github.com/toverainc/willow , https://www.home-assistant.io/voice-pe/ , https://www.cnx-software.com/2024/12/20/59-voice-preview-edition-adds-an-offline-smart-speaker-to-your-home-assistant-server , https://esphome.io/components/micro_wake_word/ , https://turingpi.com/?p=721971

---------------------------------------------------------------------

## 5. Cloud vs offline STT / TTS (price as of Dec 2026, from search snippets)

| Provider | STT price | TTS price | Hindi | Hinglish | Notes |
|---|---|---|---|---|---|
| Sarvam AI (Saaras STT, Bulbul TTS) | Rs 30/hour (about USD 0.35/h) pay-as-you-go; Rs 45/h with diarization; pricing page also shows Rs 0.49/min tier (conflict) | Bulbul v3 Rs 30 per 10K chars; v2 Rs 15 per 10K; Bulbul v4 Flash Rs 2.00 per 1K chars on main pricing page (conflict) | Yes (11 Indian languages incl. Indian English) | Bulbul reads mixed Hindi-English text (Indic words best in Devanagari); Saaras Hinglish handling UNVERIFIED | Rs 1,000 free credits; check dashboard for real rate. Best for India |
| Deepgram Nova-3 | about USD 0.0048/min streaming (promo) vs 0.0077/min regular; multilingual about USD 0.35/h (monolingual figure 0.29/h on official page, conflicting) | Aura TTS (price UNVERIFIED) | Nova-3 multilingual lists Hindi (BK, UNVERIFIED this session) | Nova-3 code-switching claims (BK, UNVERIFIED) | Low latency streaming |
| Google Cloud STT | USD 0.016/min (V2 with data logging, 60+ min tier); up to 0.078 without logging (sources conflict) | Cloud TTS (UNVERIFIED) | Yes (hi-IN) | Partial (BK) | |
| Azure AI Speech | UNVERIFIED (about USD 1/h standard, BK) | Neural TTS about USD 16 per 1M chars (BK, UNVERIFIED) | Yes (hi-IN, SwaraNeural) (BK) | Hindi voices can speak English words (BK) | |
| OpenAI | Whisper API USD 0.006/min is the long-standing price (BK); one 2026 guide said 0.02/min (conflict); gpt-4o-transcribe prices UNVERIFIED | gpt-4o-mini-tts UNVERIFIED | Yes | Good code-mixed handling (BK) | Not streaming-first |
| Groq (whisper-large-v3-turbo) | USD 0.04/hour, 10 s min per request (groq.com/pricing); large-v3 USD 0.111/h | none (PlayAI TTS BK, UNVERIFIED) | Yes (Whisper large) | Whisper large-class; moderate | Very fast (216x); best cheap cloud STT |
| ElevenLabs | Scribe v3 USD 0.20/h (some pages 0.22/h); realtime 0.39/h | Flash v2.5 about USD 0.04-0.05 per 1K chars (sources conflict) | Scribe 90+ languages; Flash 32 languages, Hindi inclusion UNVERIFIED | UNVERIFIED | Highest naturalness; costliest TTS |
| Offline: whisper.cpp / faster-whisper / Vosk / Sherpa | Free | Piper / Sherpa-TTS free | Whisper small+ OK, Vosk-hi small | Weak | Pi 4 limited to tiny/base in real time |

Rough monthly feel (our estimate): 1 hour/day of STT on Groq about USD 1.2/month; Sarvam about Rs 900/month; ElevenLabs TTS of 100K chars/month about USD 4-5.
Sources: https://sarvam.ai/api-pricing , https://sarvam.ai/pricing , https://docs.sarvam.ai/api/getting-started/pricing , https://docs.sarvam.ai/api/getting-started/models/bulbul , https://deepgram.com/pricing , https://cloud.google.com/speech-to-text/pricing/ , https://groq.com/pricing , https://elevenlabs.io/pricing/api , https://developer.puter.com/tutorials/elevenlabs-api-pricing/ , https://smallest.ai/blog/sarvam-ai-speech-to-text-pricing

---------------------------------------------------------------------

## 6. Noise cancellation, VAD, echo cancellation, barge-in

| Technique | What | Runs on | Notes |
|---|---|---|---|
| ESP-SR AFE (AEC, NS/NSNET, VAD/VADNet, BSS, GSC beamforming) | Full front-end on ESP32-S3 | ESP32-S3 | Needs I2S reference signal of speaker output; English/Chinese oriented but AFE itself is language-agnostic. Source: github.com/espressif/esp-sr |
| XMOS XVF3800 / XU316 hardware DSP | AEC, beamforming, NS, AGC, DoA on chip | USB mic array / HA Voice PE | Offloads CPU; best for Pi 4. Source: robocraze XVF3800 page, cnx-software HA PE article |
| WebRTC AEC3 / NS / AGC (webrtc-audio-processing) | Software AEC, NS | Pi 4 | Good quality; Pi 4 CPU figure UNVERIFIED; requires speaker reference stream |
| speexdsp echo cancel | Light AEC | Pi 4 | Cheaper but weaker; Mycroft users reported high CPU and trouble interrupting via PulseAudio echo-cancel (anecdote) |
| RNNoise | Tiny RNN noise suppression, BSD | Pi | About 40% of one Pi 3 core (talk) ; 48 kHz only |
| DeepFilterNet2/3 | Neural speech enhancement | Pi 4 | RTF 0.42 on Pi 4 per DeepFilterNet2 paper; heavy when sharing CPU with STT |
| Silero VAD / WebRTC VAD | Speech/no-speech endpointing | Pi 4 | Silero more accurate; WebRTC VAD cheaper (BK) |
| Beamforming mic array | Directional pickup | XVF3800, ESP-SR BSS | Needs 2+ mics spaced apart |

Barge-in approach (design guidance, partly BK): (1) play TTS in chunks; (2) feed playback as AEC reference; (3) run VAD + wake word on AEC output during playback; (4) on detection stop playback immediately, flush audio queue, and start listening; (5) fall back to half-duplex (mute mic while speaking) if AEC fails. Hardware AEC (XVF3800) is the lowest-risk path.
Sources: https://hacks.mozilla.org/2017/09/rnnoise-deep-learning-noise-suppression/ , https://arxiv.org/pdf/2205.05474 , https://www.github.com/MycroftAI/mycroft-core/issues/1478

---------------------------------------------------------------------

## 7. Reference builds

| Project | URL | Hardware | Learn from it |
|---|---|---|---|
| Home Assistant Voice PE | https://www.home-assistant.io/voice-pe/ | ESP32-S3 + XMOS XU316, USD 59 | Reference hardware design; open firmware; AEC via XMOS; uses Wyoming/Assist pipeline |
| Willow | https://github.com/toverainc/willow | ESP32-S3-BOX / BOX-3 | Wake word + AEC on device, streams to inference server; maintenance status UNVERIFIED |
| xiaozhi-esp32 | https://github.com/78/xiaozhi-esp32 | ESP32-C3/S3/P4, many boards | MIT; MCP-based voice chatbot; cloud-LLM client with wake word, OPUS streaming over websocket/MQTT; Espressif ships an official port (esp_xiaozhi component, docs.espressif.com/projects/esp-iot-solution/en/latest/ai/xiaozhi.html). Shows the "thin ESP32 client + server brain" pattern. Chinese-first servers; Hindi needs custom backend |
| ESPHome voice_assistant + micro_wake_word | https://esphome.io/components/micro_wake_word/ | ESP32-S3 + PSRAM | Easy YAML way to get on-device wake word + streaming to HA; some PDM-mic boards report wake word not triggering |
| Wyoming satellite | https://github.com/OHF-Voice/wyoming-satellite | Pi (e.g. Pi Zero 2 / Pi 4) + ReSpeaker 2-mic | Pi satellite pattern: openWakeWord + remote STT/TTS |
| OVOS / raspOVOS | https://openvoiceos.github.io/raspOVOS | Pi 3/4/5 | Full skills framework; heavy; "expect bugs" on dev images; offline needs Vosk etc. |
| Rhasspy | https://github.com/rhasspy | Pi | Legacy modular toolkit; status UNVERIFIED |
| DhamuVkl ESP32S3 AI Voice Assistant | https://github.com/DhamuVkl/ESP32S3-AI-Voice-Assistant | ESP32-S3 | Small DIY example built on Xiaozhi |

---------------------------------------------------------------------

## 8. Latency expectations per stage (estimates; MEASURE on our hardware)

Mostly estimates from BK and the numbers above; only marked ones are source-backed.

| Stage | Pi 4 offline | Cloud | Hybrid (recommended) |
|---|---|---|---|
| Wake word | 20-100 ms (openWakeWord); on ESP32-S3 WakeNet < 100 ms (BK) | same | same, on ESP32-S3 or Pi |
| VAD / endpointing | 30-500 ms (silence timeout dominates) | same | same |
| STT | tiny/base: about 1-4 s per 5 s utterance (UNVERIFIED, no clean Pi 4 numbers); small: slower than real time likely | Groq about 0.3-0.8 s (216x speed per Groq); Deepgram streaming < 0.5 s (BK) | Cloud first; local tiny/Vosk fallback |
| LLM | Local small LLM on Pi 4: several seconds (Tarun's part) | 0.5-2 s first token | cloud, fallback local |
| TTS | Piper: about RTF 1-2 for medium on Pi 4 (sources conflict), start playback after first sentence | 0.3-1 s time to first audio (Sarvam/ElevenLabs Flash, BK) | cloud, Piper fallback |
| Total speak to first audio | about 5-10 s | about 1.5-3 s | about 2-4 s |

Targets: under 3 s cloud/hybrid, under 8 s offline. Stream TTS sentence by sentence to hide latency.

---------------------------------------------------------------------

## Recommended architecture for G1 voice (hybrid)

1. Audio front-end: XVF3800 USB 4-mic array on the Pi 4 (hardware AEC/beamforming) plus USB or MAX98357A speaker; optional INMP441 + MAX98357A on the ESP32-S3 for a head-unit prototype.
2. Wake word: openWakeWord on Pi (custom "Hey G1" via Colab; note non-commercial model license) or WakeNet/microWakeWord on ESP32-S3.
3. VAD: Silero VAD, endpoint on 600-800 ms silence.
4. STT online: Sarvam Saaras (Hindi/Hinglish) with Groq Whisper turbo as an English/cheap alternative.
5. STT offline fallback: whisper.cpp base/small or Sherpa-ONNX/Vosk-hi on Pi 4 (English plus basic Hindi).
6. TTS online: Sarvam Bulbul (Hindi/Hinglish), ElevenLabs Flash for English polish.
7. TTS offline fallback: Piper (en + hi_IN voice).
8. Plumbing: Wyoming protocol or plain WebSocket between ESP32/Pi services; MQTT to Pico/Arduino for motion commands.
9. Barge-in: hardware AEC plus VAD during playback; flush audio queue on detection.
10. Offline mode: wake word, VAD, local STT, small local commands, Piper keep working; cloud LLM replaced by rules/local model.
11. Measure every stage (latency, CPU, RAM) on the actual Pi 4 and record in the report.

---------------------------------------------------------------------

## UNVERIFIED items
- Pi 4 whisper.cpp tiny/base/small real-time factors; faster-whisper Pi 4 numbers; Whisper Hindi WER by model size.
- Hinglish (Roman-script code-mixed) quality for Saaras, Whisper, Vosk, Deepgram, ElevenLabs.
- ESP-SR license text; whether PSRAM is mandatory for AFE+MultiNet (likely yes in practice); custom wake word cost.
- Willow and Rhasspy 3 current maintenance status; Moonshine license.
- openWakeWord Pi 4 CPU percentage; Hindi/custom non-English wake-word accuracy.
- Piper Pi 4 real-time factor (sources conflict) and exact hi_IN voice file names.
- Vosk Hindi WER and license confirmation.
- Prices: Robu.in INMP441/PAM8403/speaker, MAX9814, SPH0645, ICS-43434, USB mic, USB speaker, 3W speaker; Robu MAX98357A (staging page ~Rs 130).
- Cloud: Deepgram promo vs regular and Hindi/code-switch support; Azure Speech and OpenAI transcription/TTS prices; ElevenLabs Flash price (USD 0.04 vs 0.05) and Hindi coverage; Sarvam TTS rate conflict (v3 Rs 30/10K vs v4 Flash Rs 20/10K) and STT Rs 30/h vs Rs 0.49/min.
- WebRTC AEC3 CPU on Pi 4; wyoming-satellite page (fetch 404'd, details from background knowledge).
