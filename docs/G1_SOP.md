# G1 Robot – R&D Standard Operating Procedure (SOP)

| | |
|---|---|
| **Document** | SOP-G1-001, v1.0 (draft for team review) |
| **Date issued** | 16 December 2026 |
| **Team** | Tarun Kayat (AI/APIs), Karan Devda (Voice), Naveen Vashist (Vision) |
| **Applies to** | All research, experiments, code, demos and reports for G1 |
| **Source** | R&D Agenda dated 16 Dec 2026 |

> Items marked **[DECIDE]** are open decisions the team must settle at kickoff. Dates are proposed as relative weeks (W1, W2…) because the agenda gives no deadline. Replace them with calendar dates once agreed.

---

## 1. Purpose and Objective

Identify the best architecture for **G1**, an AI robot that can see, listen, speak, think and act, built on low-cost edge hardware (Raspberry Pi, ESP32-S3, Arduino, Pico 2 W, cameras, mics, speakers).

The decision criteria, in priority order, are:
1. Works end-to-end in the final integrated demo.
2. Degrades gracefully with no Wi-Fi (known offline capability set).
3. Hardware cost (INR).
4. Latency and performance on the actual hardware.
5. Future scalability (swap models, add sensors, add motors).

**Output of this programme is evidence, not opinion.** Every claim in a report must be backed by working code, a measurement or a demo video.

## 2. Scope

**In scope:** hardware comparison, software and repository evaluation, cloud / offline / hybrid designs, working experiments, performance measurement, cost estimates, integrated demo, final recommendation.

**Out of scope (for now):** motors/locomotion design, enclosure/industrial design, production firmware, mass-manufacture costing, app/UI beyond a debug dashboard. **[DECIDE]** whether "execute approved commands" means GPIO/servo/LED actions on a bench rig. Recommended: yes, simple actuators only.

## 3. Roles and Ownership

| Member | Domain | Owns | Primary hardware |
|---|---|---|---|
| **Tarun Kayat** | AI brain | LLM/API selection, local LLMs, memory/context, tool-calling, orchestration architecture, offline/cloud fallback logic | Raspberry Pi 4 (8 GB) |
| **Karan Devda** | Voice | Mic, speaker, wake word, VAD, STT, TTS, EN/HI/Hinglish, noise/interruption handling | Pi 4, ESP32-S3, mics, I2S amp + speaker |
| **Naveen Vashist** | Vision | Cameras, detection, tracking, face/gesture, depth/distance, edge vs cloud vision | Pi 4, Pi Camera/USB cam, ESP32-S3-CAM |
| **All three** | Common | Hardware architecture, inter-board comms, integration, final demo | All |

**Integration owner:** Tarun (the AI brain is the orchestrator). **Demo director and report editor [DECIDE]:** suggest rotating; Karan owns the audio capture of the demo video.

Cross-dependencies:
- Voice → Brain: transcribed text + language tag + timestamps.
- Vision → Brain: compact scene JSON (never raw frames unless cloud-vision is explicitly chosen).
- Brain → Voice: response text + language tag (+ emotion/priority flag optional).
- Brain → Actuators: approved command whitelist only.

## 4. Timeline and Gates

| Phase | When | Goal | Gate to pass |
|---|---|---|---|
| **P0 Setup** | W1 | Hardware inventory, repo, OS images, accounts/API keys, baseline "hello world" on every board | G0: every member can SSH into the Pi and flash the ESP32 |
| **P1 Research** | W1–W2 | Component and repo survey, shortlist, comparison tables | G1: shortlist reviewed by team, experiments chosen |
| **P2 Experiments** | W2–W5 | Minimum 3 experiments per member, measured | G2: each experiment has code, data, and a clip |
| **P3 Report drafts** | W5–W6 | Full report per member in the mandatory format | G3: peer review done |
| **P4 Integration** | W6–W8 | Combine voice + vision + brain on shared hardware, offline test | G4: integrated demo runs 5 times in a row |
| **P5 Final** | W8–W9 | Final demo video, joint recommendation, handover | G5: sign-off |

Cadence: 15-min daily async stand-up (what I did, what's next, blocked?), a 45-min weekly sync with live demos of that week's work, and a gate review at the end of each phase.

## 5. Environment and Repository Standards

### 5.1 Repository layout (one shared monorepo)

```
g1-robot/
├── README.md                    # quickstart, hardware list, status board
├── docs/
│   ├── architecture/            # system diagram, comms matrix, topic map
│   ├── research/
│   │   ├── ai-brain/            # Tarun's report
│   │   ├── voice/               # Karan's report
│   │   └── vision/              # Naveen's report
│   ├── comparison/              # hardware & cost tables (CSV + md)
│   └── demos/                   # videos or links, with a demo log
├── common/                      # shared contracts: schemas, MQTT topics, config
├── brain/                       # Tarun
├── voice/                       # Karan
│   ├── pi/                      # Python on Raspberry Pi
│   ├── esp32/                   # ESP-IDF / Arduino firmware
│   └── experiments/             # exp-v01-..., one folder each
├── vision/                      # Naveen
├── integration/                 # final demo orchestrator, launch scripts
├── benchmarks/                  # raw results (CSV/JSON) + plotting scripts
└── hardware/                    # wiring diagrams, BOM, photos
```

Each experiment folder must be self-contained and follow this shape:

```
exp-v02-whisper-cpp-pi4/
├── README.md        # goal, setup, how to run, results, conclusion
├── requirements.txt # pinned versions
├── run.sh or main.py
├── results/         # raw logs/CSV, screenshots
└── demo.mp4 (or link)
```

### 5.2 Git workflow
- `main` is always runnable. Work happens in branches named `<member>/<topic>` (e.g. `karan/openwakeword`).
- Commits: imperative, small, one concern. Open a pull request into `main`; **one teammate reviews** before merge (checks it actually runs from the README).
- Tag each gate: `g0-setup`, `g1-research`, …
- Never commit: API keys, Wi-Fi passwords, model files over about 50 MB (record the download command or use Git LFS / external storage), personal audio or video of third parties.

### 5.3 Secrets and configuration
- Keys live in `.env` (git-ignored). Commit `.env.example` with placeholders only.
- Wi-Fi credentials in a local `secrets.h` / `config.local.yaml`, git-ignored.
- Rotate any key that was ever committed, even briefly.

### 5.4 Software baseline **[DECIDE]**
- Raspberry Pi OS 64-bit (Bookworm or the current Debian release), Python 3.11+, a virtualenv per component.
- ESP32-S3: ESP-IDF (needed for ESP-SR) with Arduino as a fallback for quick tests.
- Pin every dependency version; record OS image and firmware versions in each experiment README.

## 6. Reference Hardware Architecture (working hypothesis)

This is the starting hypothesis to be **confirmed or rejected by experiments**.

| Board | Proposed role | Why |
|---|---|---|
| **Raspberry Pi 4 (8 GB)** | Main compute: orchestrator, STT, TTS, local LLM, vision models, MQTT broker | Only board with the RAM/CPU for ML |
| **ESP32-S3** | Always-on edge front end: mic array, wake word (ESP-SR), speaker amp, optionally camera node | Low power, I2S, built-in Wi-Fi/BT, ESP-SR/ESP-WHO support |
| **Pico 2 W** | Sensor/actuator node (distance sensors, servos, LEDs) | Cheap, real-time GPIO, Wi-Fi/MQTT |
| **Arduino** | Motor/servo driver or legacy sensors, UART slave | Simple, robust; evaluate whether it is needed at all |
| **USB pendrive / SSD** | Model storage, logs, boot (SSD preferred over SD for reliability) | Models are large; SD cards wear out |

Communication options to evaluate and finally assign (a matrix to be completed in `docs/architecture/comms-matrix.md`):

| Link | Typical use | Evaluate |
|---|---|---|
| Wi-Fi + MQTT | Control/events between all nodes | Latency, reliability, broker location (on Pi) |
| Wi-Fi + WebSocket/UDP/HTTP | Audio or video streaming | Bandwidth, jitter |
| UART | Pi ↔ Arduino/Pico commands | Baud rate, framing |
| I2C / SPI | Sensors, displays, codecs | Wiring length, speed |
| USB | Cameras, USB mics/soundcards, storage | Power budget |
| Bluetooth/BLE | Provisioning, remote, optional audio | Range, throughput |

**Power budget:** list every device's draw (Pi 4 peak ≈ 3 A at 5 V with peripherals; speaker amps spike). Use a proper 5V/3A+ supply and measure with a USB power meter. Brownouts are a common cause of "random" failures; log them.

**Common deliverable (all three):** one architecture diagram, one comms matrix, and one "who handles what" table (mic, speaker, camera, sensors, AI processing). Reviewed together at G1.

## 7. Integration Contracts (agree early; avoid rework)

Define these in `common/` by end of W2. Suggested defaults:

**MQTT topics** (broker on Pi):
```
g1/voice/wake            {"ts":..., "word":"hey_g1", "conf":0.93}
g1/voice/transcript      {"ts":..., "text":"...", "lang":"hi|en|hinglish", "conf":0.9, "stt_ms":850}
g1/voice/speak           {"text":"...", "lang":"en", "priority":"normal|interrupt"}
g1/voice/state           {"state":"idle|listening|thinking|speaking"}
g1/vision/scene          {"ts":..., "persons":[{"id":1,"bbox":[...],"dist_m":1.8}], "objects":[{"label":"cup","conf":0.82}]}
g1/brain/command         {"cmd":"led_on","args":{}, "approved":true}
g1/system/health         {"node":"esp32s3-a","rssi":-55,"uptime":1234}
g1/system/connectivity   {"internet":true|false}
```
**Audio format standard:** 16 kHz, 16-bit, mono PCM for STT/wake word; TTS output resampled to the speaker's native rate.
**Time:** all nodes log UTC epoch milliseconds (NTP on Pi; ESP32 SNTP) so latency can be traced across boards.
**Command safety:** the brain may only emit commands from a whitelist in `common/commands.yaml`. Anything else is logged and rejected.

## 8. Standard Research Procedure (applies to every member)

For each topic in your area (e.g. "speech-to-text"), do these steps in order:

1. **Define requirements.** Write the target in numbers (e.g. "STT latency < 2 s on Pi 4 for a 5 s utterance; Hindi WER < 25 %").
2. **Survey broadly.** Hardware, open-source repos, commercial/cloud services. Aim for at least **5 candidates** per category, covering cloud, offline and hybrid.
3. **Screen** with a quick checklist per repo: licence, last commit date (< 12 months?), stars/issues, Pi 4 / ESP32-S3 support, language support, install effort, model size. Log it in the comparison sheet.
4. **Shortlist 2–3** per category and justify the rejections in one line each.
5. **Run experiments** (Section 9) on the shortlist, on the real target hardware.
6. **Compare** using the same measurement method (Section 10).
7. **Recommend** one primary and one alternative, with the conditions under which the alternative wins.
8. **Document as you go** (Section 11). Do not leave writing to the end.

Source quality rules: prefer official docs and repos; mark vendor claims as "claimed" until you measure them; note the date of any price or version; never copy code without recording the licence.

## 9. Experiment Standard

**Minimum: 3 experiments per member, plus the mandatory demos listed in Section 12.** An experiment is "done" only when all items below exist.

| # | Required element |
|---|---|
| 1 | **Hypothesis / question** (one sentence) |
| 2 | **Hardware and software versions** (board, OS, Python, library, model, firmware) |
| 3 | **Reproducible steps** (a fresh teammate can run it in under 30 min) |
| 4 | **Raw results saved** to `results/` (CSV/JSON/logs) |
| 5 | **Measured metrics** (Section 10) |
| 6 | **Failure notes**, including what did not work and why |
| 7 | **Demo clip**, 30–90 s, screen + hardware visible |
| 8 | **Conclusion**: keep, reject, or needs more work |

Rules:
- Change one variable at a time (model size, quantisation, mic, etc.).
- Run each measurement **at least 10 times** (30 for latency) and report median and p95, not only the best run.
- Test in **realistic conditions**: quiet room *and* noisy room; bright *and* dim light; Wi-Fi good *and* weak.
- A failed experiment is a valid deliverable if it is documented with its cause.

## 10. Measurement Protocol

Use the same methods across members so results can be combined.

**Common metrics (all):** end-to-end latency (median/p95), CPU % (per core), RAM (MB), temperature (°C) and throttling, power draw (W), model/disk size, cold-start time, failure rate over N runs, and offline capability (yes/no).

**Tools:** `htop`/`psutil` (CPU/RAM), `vcgencmd measure_temp` and `vcgencmd get_throttled`, USB power meter, `time.perf_counter()` in code, and a CSV logger from `benchmarks/`.

**Always** run the Pi with the same cooling (heatsink/fan) and power supply, and note the clock/governor. Warm up the model once before timing.

**Domain-specific metrics:**
- *Voice:* wake-word true-accept and false-accept (per hour), wake latency; STT word error rate on a fixed test set per language, real-time factor (RTF), STT latency; TTS time-to-first-audio and RTF; mic SNR/noise floor; barge-in (interruption) response time; speaker loudness (SPL) and distortion notes.
- *Vision:* FPS, per-frame inference ms, mAP or a simple accuracy check on a fixed test clip, tracking ID switches, distance estimation error (cm vs measured tape), glass-to-glass latency.
- *AI:* time-to-first-token, tokens/s, total response time, cost per 1,000 requests, context length used, tool-call success rate, behaviour on API failure.

**Fixed test sets:** create a small shared dataset early (`benchmarks/datasets/`): about 30 utterances each in English/Hindi/Hinglish (recorded by team members, with consent and with ground-truth transcripts), a short scene video, and a prompt suite for the LLM. All candidates are tested against the same inputs.

## 11. Mandatory Research Report Format

Every member submits one report in `docs/research/<area>/REPORT.md` (exported to PDF) with these 11 sections, in this order. This mirrors the agenda.

1. **Available hardware solutions**: comparison table with specs, interface, availability in India.
2. **Available software and GitHub repositories**: table with link, licence, last commit, stars, platforms.
3. **Existing open-source and commercial solutions**: including at least one commercial benchmark (e.g. Alexa/Google-class devices or a commercial cloud service).
4. **Cloud, offline and hybrid implementation possibilities**: a diagram for each.
5. **Pros and cons** of each solution.
6. **Hardware requirements and approximate INR cost**: a BOM table (Section 13).
7. **Installation and configuration steps**: copy-paste-able, tested on a clean image.
8. **Working source code**: links to repo paths, with a tag/commit hash.
9. **Actual demo/video**: links to files in `docs/demos/`.
10. **Performance measurements**: tables and charts from `benchmarks/`.
11. **Recommended solution and alternatives**: with the decision rationale and the conditions for switching.

Each report begins with a one-page **executive summary** (recommendation, cost, key numbers, risks). Writing style: tables over paragraphs, units on every number, dates on every price.

## 12. Per-Member Work Packages

Each package lists the tasks in order and the exit criteria. "Exp" numbers are the suggested minimum experiments.

### 12.1 Karan Devda: Voice, Microphone and Speaker

**Goal:** G1 listens and speaks like Alexa, in English, Hindi and Hinglish, online and offline.

**Step 1: Hardware survey (W1)**
- Microphones: I2S MEMS (INMP441, SPH0645, ICS-43434), PDM mics, USB mics, and mic arrays/boards with onboard DSP (ReSpeaker 2-mic/4-mic/USB array, ESP32-S3 box/korvo-style boards). Compare SNR, interface, beamforming/AEC support, ESP32-S3 vs Pi compatibility, price in INR.
- Speakers and amplifiers: MAX98357A (I2S class-D), PAM8403, USB sound cards, Pi DAC HATs; speaker sizes (3 W/4 Ω etc.). Compare loudness, noise, power draw, wiring.
- Output: `hardware-comparison.md` and a recommended mic + amp + speaker kit per board.

**Step 2: Architecture options (W1–W2)**
Draw and compare three pipelines: (A) fully cloud, (B) fully on-device, (C) hybrid (on-device wake word and VAD, cloud STT/TTS, local fallback). Include a split decision for *where* the ESP32 stops and the Pi begins (e.g., ESP32 does wake word + streams audio over Wi-Fi to the Pi).

**Step 3: Repository evaluation (W2)** (mandatory list)

| Repo | Evaluate for | Key question |
|---|---|---|
| **ESP-SR** | Wake word (WakeNet), speech commands (MultiNet), AEC, noise suppression, VAD on ESP32-S3 | Can custom wake word/Hindi commands be trained? Licence and cost for custom words? |
| **whisper.cpp** | Offline STT on Pi 4 | Which model size (tiny/base/small, quantised) gives acceptable latency and Hindi accuracy? |
| **openWakeWord** | Wake word on Pi | CPU use, false-accept rate, custom wake-word training effort |
| **Piper** | Offline TTS | Voice quality, Hindi voice availability, time-to-first-audio |
| **WebRTC** | VAD, noise suppression, AEC (e.g. webrtcvad / audio processing module) and possibly streaming | Which part is actually needed? |
| **Wyoming** | Protocol to connect wake/STT/TTS services (Home Assistant ecosystem) | Is it worth adopting for modularity vs. custom MQTT? |

Also survey: Vosk, faster-whisper, Silero VAD, Porcupine, Coqui/other TTS, Indic models (e.g. AI4Bharat), Rhasspy/Home Assistant Voice, plus cloud STT/TTS (Google, Azure, AWS, Sarvam/other Indic-focused providers, ElevenLabs, OpenAI) with pricing and Hinglish behaviour. Verify current pricing and availability before quoting.

**Step 4: Experiments (W2–W5)**: required experiment list

| Exp | Title | Method | Exit criteria |
|---|---|---|---|
| **V01** | Microphone recording | Record 16 kHz mono WAV on Pi (USB/I2S) and via ESP32-S3 I2S; plot waveform; measure noise floor | Clean WAV files, documented wiring/config |
| **V02** | Speaker output | Play WAV/TTS through the amp + speaker on Pi and ESP32-S3 | Audible, no clipping/hum; volume control |
| **V03** | Wake word | openWakeWord on Pi and ESP-SR WakeNet on ESP32-S3; measure true/false-accept, latency, CPU | Metrics in a table for both |
| **V04** | STT comparison | whisper.cpp (tiny/base/small, q5/q8), faster-whisper/Vosk, and 1–2 cloud APIs on the shared test set in EN/HI/Hinglish | WER, RTF and latency table per language |
| **V05** | TTS comparison | Piper (EN/HI voices) vs cloud TTS vs an alternative | TTFA, quality (blind 1–5 rating by 3 people) |
| **V06** | Speak → STT → AI → TTS (the mandatory demo) | Wake word → VAD → STT → call Tarun's API (or a stub) → TTS → speaker | Works 10 times in a row; stage-by-stage latency breakdown |
| **V07** | Offline voice assistant | Wi-Fi off: wake word + whisper.cpp + local LLM (or rule-based intents) + Piper | Works with no internet; list what degrades |
| **V08** | VAD, noise and interruption | Silero/WebRTC VAD thresholds; barge-in by stopping TTS on user speech; test with TV/fan noise; AEC feasibility | End-of-speech detection error and barge-in latency |
| **V09** | ESP32 front-end | ESP32-S3: wake word + audio stream (UDP/WebSocket) to Pi | Stable stream, packet loss measured |

V01–V08 satisfy the agenda's mandatory demos. V09 depends on the architecture chosen.

**Step 5: Language support (W3–W4)**: test Hinglish explicitly (code-mixed sentences such as "G1, kal ka weather kya hai?"). Record which STT/TTS handle it, whether transliteration is needed, and how the language tag is passed to the brain.

**Step 6: Comparison deliverables (W4–W5):** latency table (per stage and end to end), language support matrix, cloud vs on-device matrix, hardware kit recommendation with INR cost, final recommendation.

**Exit criteria for Karan's package:** all 11 report sections complete; V01–V08 demos on video; code runs from the README on a clean Pi; recommendation covers primary + alternative + offline fallback.

### 12.2 Tarun Kayat: AI, APIs and Robot Intelligence

**Goal:** design the AI "brain" and prove it on the real board, with cloud, local and hybrid modes.

**Tasks:** compare cloud LLM APIs (cost, latency, limits, privacy, tool-calling, multilingual quality) with local LLMs on Pi 4 (llama.cpp / Ollama; small quantised models in the 0.5–4 B class; confirm current best candidates); define memory (short-term window, summaries, long-term store), context management and the tool-calling interface to the command whitelist; define how voice text and vision JSON enter the prompt; design routing logic (online → cloud, offline/slow → local, trivial intents → rules).

**Required experiments:**

| Exp | Title | Exit criteria |
|---|---|---|
| **A01** | Text → AI API → response (laptop) | Script + logs, error handling |
| **A02** | Raspberry Pi → Wi-Fi → AI API → response | Latency, retry and timeout behaviour |
| **A03** | Local LLM on Pi 4 | Tokens/s, TTFT, RAM, temperature for 2–3 models and quantisations |
| **A04** | Tool-calling / command whitelist | Success rate on a 30-prompt suite |
| **A05** | Hybrid router with cloud fallback | Automatic switch on Wi-Fi loss, with timing |

**Also deliver:** cloud vs on-device vs hybrid comparison, model/API list with cost and limits, architecture document and sample Python, repo catalogue.

### 12.3 Naveen Vashist: Vision, Camera and Object Detection

**Goal:** G1 detects and tracks people, identifies objects, estimates distance, on edge hardware.

**Tasks:** compare cameras (Pi Camera Module, USB webcams, ESP32-S3 camera modules such as OV2640/OV5640) for resolution, FPS, field of view, latency, cost; compare on-device and cloud vision; evaluate the mandatory repos: **Ultralytics YOLO, OpenCV, Picamera2, MediaPipe, ESP-WHO, ESP-DL, Depth Anything**, plus alternatives (TFLite, NCNN, ONNX Runtime, NanoDet, optional Hailo/Coral accelerators for scalability notes). Cover face detection, gesture recognition, scene understanding (VLM, possibly via cloud), obstacle detection and distance estimation (monocular depth vs ultrasonic/ToF sensor).

**Required experiments:**

| Exp | Title | Exit criteria |
|---|---|---|
| **N01** | Live camera feed (Pi + ESP32-CAM stream) | Resolution, FPS, latency measured |
| **N02** | Object detection with boxes and labels (YOLO nano/small, MediaPipe, TFLite) | FPS/CPU/RAM table per model and input size |
| **N03** | Person detection and tracking | ID stability, FPS, behaviour with multiple people |
| **N04** | ESP32 camera / ESP-WHO or ESP-DL experiment | Face/person detect FPS on ESP32-S3 |
| **N05** | Distance/obstacle estimation | Error in cm vs measured ground truth; Depth Anything feasibility on Pi |
| **N06** | Edge vs cloud vision | Latency and cost comparison |

**Output contract:** publish scene JSON (Section 7) at a steady rate and expose a "person approached" event for the demo trigger.

## 13. Cost Estimation Standard (INR)

Each report's BOM table uses this format, and all three combine into one master BOM:

| Item | Model | Qty | Unit price ₹ | Total ₹ | Source/link | Date checked | Alternative |
|---|---|---|---|---|---|---|---|

Rules: record the vendor and link (Indian suppliers where possible), price including GST and shipping, and the date. Show three totals: **Minimum viable**, **Recommended**, **Premium**. Add recurring cloud cost per 1,000 interactions/day. Estimates without a source link are not accepted.

## 14. Final Integrated Demonstration Procedure

### 14.1 Scenario script

| Step | Event | Owner | Success criterion |
|---|---|---|---|
| 1 | User approaches G1 | Naveen | Person detected within the set range |
| 2 | Camera detects the person | Naveen | `vision/scene` shows the person; optional greeting/LED |
| 3 | User says the wake word | Karan | Wake detected, LED/chime acknowledges |
| 4 | Robot listens | Karan | VAD captures the full utterance |
| 5 | Speech → text | Karan | Correct transcript and language tag |
| 6 | Vision identifies objects ahead | Naveen | Objects listed in scene JSON |
| 7 | AI processes voice + vision | Tarun | Response references both ("I see a cup…") |
| 8 | Intelligent response generated | Tarun | Coherent, in the user's language |
| 9 | Speaker delivers the response | Karan | Audible and clear, with barge-in working |
| 10 | Robot executes an approved command | Tarun | Whitelisted action performed (e.g. LED/servo) and rejected if unapproved |

### 14.2 Offline demonstration (mandatory)
Disconnect the Wi-Fi/internet **during** the demo (keep the local network/broker if used, and test the case with the router fully off too). Show and record which capabilities continue. Fill in this matrix with measured results:

| Capability | Online | Offline | Component used offline | Quality drop |
|---|---|---|---|---|
| Wake word | | | | |
| STT EN / HI / Hinglish | | | | |
| LLM response | | | | |
| TTS | | | | |
| Person/object detection | | | | |
| Distance sensing | | | | |
| Approved commands | | | | |
| Cloud vision/scene description | | | | |

### 14.3 Demo readiness checklist
- [ ] Single launch script (`integration/run_demo.sh`) starts everything; no manual steps
- [ ] All services auto-restart (systemd) and the boot-to-ready time is recorded
- [ ] Dry run ×5 consecutive successes, plus a log of every failure and fix
- [ ] Offline switch tested ×3 (cable pull/Wi-Fi off)
- [ ] Fallback plan: pre-recorded video and spare SD/SSD image
- [ ] Spares: second SD/SSD, power supply, cables, speaker, USB mic
- [ ] Demo recorded in one take with audio and a side-by-side log overlay

## 15. Quality, Review and Acceptance

**Peer review (before each gate):** a teammate follows the README on a clean setup and signs off using this checklist:
- [ ] Runs without undocumented steps
- [ ] Versions pinned, no secrets committed
- [ ] Metrics reproduced within about 15 %
- [ ] Every claim in the report has a source, a measurement or a demo
- [ ] All 11 report sections present, units and dates included

**Definition of Done (per member):** detailed report, working code in repo, at least 3 experiments (plus the mandatory demos), repository links, demo video, performance comparison, final recommendation.

**Joint deliverable (team):** architecture diagram, comms matrix, master BOM (three tiers), integrated demo video including the offline segment, and a one-page final recommendation (**Recommended G1 architecture**, why, cost, offline behaviour, scale-up path).

## 16. Documentation and Demo Evidence Rules
- Videos: 1080p if possible, show hardware and terminal/log together, state the setup and date in the first seconds, keep each clip under about 2 minutes. Store in `docs/demos/` (or link to cloud storage with a note in the README if the file is large).
- Photos of wiring in `hardware/` with a labelled diagram (Fritzing, draw.io or hand-drawn scans are fine).
- Keep a **daily research log** (`docs/research/<area>/LOG.md`): date, what was tried, the result, links. It is the raw material for the report.
- Maintain the **status board** in the root README (per experiment: Not started / In progress / Done / Blocked).

## 17. Risk Register

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Pi 4 too slow for STT + LLM + vision at once | High | High | Benchmark each alone first, then combined; use smaller models; offload to cloud; schedule vision at lower FPS; consider an accelerator as a recommendation only |
| R2 | Pi overheating/throttling | Med | Med | Heatsink and fan; log `get_throttled` |
| R3 | Power brownouts (speaker spikes, camera, Pi) | Med | High | Separate/adequate supplies, measure rails |
| R4 | Poor Hindi/Hinglish accuracy offline | High | Med | Test multiple models; allow cloud for HI, offline EN; document the limit |
| R5 | Mic noise from the robot's own speaker/motors | High | High | Physical isolation, AEC/NS, barge-in tests, push-to-talk fallback |
| R6 | ESP-SR custom wake word restrictions (licence/tooling) | Med | Med | Compare against openWakeWord on the Pi; decide where wake word runs |
| R7 | Wi-Fi instability in demo venue | Med | High | Local broker, dedicated hotspot/router, offline mode rehearsed |
| R8 | API cost overrun or key leakage | Low | Med | Budget caps, `.env`, key rotation |
| R9 | Hardware not delivered/damaged | Med | High | Order spares early, track in the inventory sheet |
| R10 | Integration surprises (formats, timing) | High | High | Agree contracts by W2, integrate a skeleton end to end (stubs) by W3 |
| R11 | Scope creep ("beyond individual components") | Med | Med | Gate reviews; features not in Section 14 are optional |
| R12 | Privacy of recorded voices/faces | Low | Med | Consent from participants; test sets stay in the private repo; no cloud upload of third-party data |

## 18. Escalation and Decisions
- Blocked more than **1 working day** → post in the group with what you tried; a teammate pairs within a day.
- Cross-domain decisions (message formats, board roles, hardware purchases) → decided at the weekly sync and recorded in `docs/architecture/DECISIONS.md` (date, decision, reason, owner).
- Purchases: post the item, price, link and reason; one person owns ordering and the inventory sheet.

## 19. Week 1 Kickoff Checklist

**Team:**
- [ ] Confirm the deadline and the demo date; convert W1–W9 to calendar dates
- [ ] Resolve the **[DECIDE]** items (OS/tooling, "approved commands" scope, demo roles)
- [ ] Create the repo with the Section 5.1 structure and add the `.env.example`
- [ ] Inventory sheet: owned vs needed hardware, with order links
- [ ] Shared test dataset plan (voices, clips, prompts)
- [ ] Draft the architecture diagram and the comms matrix

**Karan (voice), first 5 days:**
- [ ] Day 1: flash Pi OS, enable SSH, test audio devices (`arecord -l`, `aplay -l`), flash ESP32-S3 "blink" and "Wi-Fi connect"
- [ ] Day 2: record and play back a WAV on the Pi (V01 and V02 baseline) with whatever mic/speaker is available
- [ ] Day 3: complete the mic/speaker/amp comparison table; produce the order list
- [ ] Day 4: build whisper.cpp and Piper on the Pi; run one clip each; note the time
- [ ] Day 5: repo evaluation table for ESP-SR, whisper.cpp, openWakeWord, Piper, WebRTC and Wyoming; propose the first architecture (A/B/C) for the team review

## 20. Revision History

| Version | Date | Change | Author |
|---|---|---|---|
| 1.0 | 2026-12-16 | Initial SOP from the R&D agenda | Draft |

---
### Appendix A: Experiment README template

```markdown
# <exp-id> <title>
**Owner:** · **Date:** · **Status:** Done / In progress / Failed
## Question
## Hardware & software versions
## Setup (steps)
## How to run
## Results (table + link to results/)
## Observations & failures
## Conclusion (keep / reject / revisit) and next step
## Demo: <link>
```

### Appendix B: Comparison table template

| Option | Type (cloud/offline/hybrid) | Latency (median/p95) | Accuracy | CPU/RAM | Languages | Offline? | Cost ₹ (one-time / monthly) | Licence | Verdict |
|---|---|---|---|---|---|---|---|---|---|

### Appendix C: Latency budget target (voice pipeline, to be validated)

| Stage | Target | Measured |
|---|---|---|
| Wake word detection | < 300 ms | |
| End-of-speech detection (VAD tail) | < 500 ms | |
| STT | < 1.5 s | |
| LLM first token | < 1.5 s (cloud) | |
| TTS time-to-first-audio | < 500 ms | |
| **End to end (speech end → first audio)** | **< 3–4 s** | |

These are starting targets, not facts; revise after V06 data.
