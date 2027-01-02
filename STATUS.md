# G1 Voice – Status board (Karan)
_Updated 2 Jan 2027 (newest section at the end). Target hardware (confirmed by Karan 19 Dec): Raspberry Pi 4 (8 GB), ESP32-S3, camera (vision), Raspberry Pi Pico 2 W, Arduino. No Jetson, no Pi 5._
| ID | Task | Status |
|---|---|---|
| P0 | Repo, env, contracts, Mac baseline | Done on Mac (Pi/ESP32 steps wait for hardware) |
| P1 | Voice research, shortlist, architecture | Done, awaiting team review (docs/research/voice/phase1-gate.md) |
| V01 | Mic recording (Mac) | Done: quiet-room noise floor -41.4 dBFS |
| V02 | Speaker output (Mac) | Done: tone 22.5 dB, speech 11.5 dB above noise at 70 % volume |
| V03 | Wake word | Done on Mac: 9/10 hits, 0 false in 90 s, ~2% CPU; other voices wake it 26/30 (not voice-specific), 0 wake-ups in 8 min of speech; look-alikes (Hello Jarvis) also wake it; custom "Hey G1", real TV and Pi pending |
| V04 | STT comparison | Done on real voice (17 Dec): EN small.en 3.1 %, large 1.0 %; HI large 14.5 % (too heavy for Pi 4); Hinglish not solved offline (needs fair scoring); Pi numbers pending |
| V05 | TTS comparison | Done: Piper about 14x faster than Kokoro and works offline in English and Hindi; Kokoro sounds better in English (blind rating) |
| V06 | Speak→STT→AI→TTS | Done on Mac: automated (EN 1.6 s, HI 3.0 s) and live English with real mic (median ~1.0 s + 0.9 s wait); Hindi live done (heard ~85 %, 2-2.8 s, weak Hindi answers, sleep word unreliable) |
| V07 | Offline assistant | Done on Mac: automated (EN 1.5 s, HI 2.9 s, 3.3 GB RAM, no outside connections) and live with Wi-Fi off (confirmed by Karan, 17 Dec); Pi run pending |
| V08 | VAD/noise/interruption | Done on Mac: simulation plus live (Silero recorder; talk-over 5/5 caught, quiet-voice interruption and speech over fan/TV worked per Karan; 90 ms stop). Wake word is not voice-specific; long-run TV false-accept test and Pi run pending |
| V09 | ESP32 front end | Needs hardware |

## 18 Dec
| Item | Status |
|---|---|
| Streaming voice (Maya 2, Hindi + English) | Done on Mac: first chunk ~0.35 s, no gaps |
| Wake phrase "Hey G1" | Done, real voice (19 Dec): 25/25 hits (normal, fast, quiet, 1.5 m away, name only, Indian accent), 0 false wakes on look-alikes (Jarvis, Siri, Google) and normal speech. Weak spot: "Hey Jeevan" wakes it (sounds the same). Phrase check on text, not a trained model; Karan's voice only |
| Reply language matches spoken language | Rebuilt 19 Dec after a live test failed (Hindi answered in English/Urdu): two-pass speech-to-text (auto, then Hindi when unsure), voice lock ("speak Hindi" / "speak English" / "automatic"), noise rejection. Offline check on real recordings: English 20/20, Hindi 18/20. Live 19 Dec: auto mode waits 1.1-2.2 s and Hindi is weaker than fixed Hindi mode; use `--lang en` / `--lang hi` or the spoken lock for the demo |
| Rules layer (`rules.py`, `tests/test_rules.py`) | Done 19 Dec: exact answers for maths, time/date, name, how are you, jokes, weather (no internet), light on/off, nod; movement refused (not on whitelist); English and Hindi; 28 checks pass. Live check done for English; Hindi live check pending |
| Speed, last word to first sound (Mac, live, 19 Dec) | English fast (small.en): median **0.75 s**, 5/7 under 1 s. English default (large-v3-turbo): median **0.80 s**, 4/6 under 1 s. Hindi: median **1.16 s**, 3/12 under 1 s (0.82-1.60 s). Under 1 s reached for English only, not every turn; Hindi not reached |
| Barge-in on laptop speaker | **Not reliable** (echo). Needs headset or hardware echo cancellation; never confirmed with a real voice |
| Pi profile (small models, ~3 GB RAM) | Written and benchmarked on Mac CPU; est. 2.6-3 s on Pi 5; **not run on a Pi** |
| Hinglish speech-to-text | Fair score done (19 Dec, `benchmarks/hinglish_score.py`): large-v3-turbo `-l hi` **18.4 %**, small 49.8 %, base 70.6 %. Usable with large-v3-turbo; Pi speed untested (0.8 RTF on Mac) |
| Precise answers | Not done. Hindi test 19 Dec: speech-to-text mostly right, but the local 3B AI gave wrong answers (2+2=3, 5+6=7, nonsense jokes, commands answered as chat). Needs rules for maths/commands or an online brain |
| Real-voice accuracy check | Not done (needs Karan's logs) |

Pi / ESP32 steps wait for hardware.

## 19 Dec, evening
| Item | Status |
|---|---|
| Only my voice (speaker verification) | Built: `speaker.py` (small ONNX model, 5.7 MB, onnxruntime only, **no PyTorch, 12 ms per check on the Mac**, ready for the Pi 4), `scripts/enroll_voice.py`; the one-time export is `scripts/export_speaker_onnx.py`; ONNX output matches the torch model (cosine 0.97-0.999). Voiceprint from 158 of Karan's clips. Against 72 synthetic voices: Karan lowest score 0.60, others highest 0.58, threshold 0.62 (Karan rejected 0.6 %, 60/60 real clips accepted in `tests/test_speaker.py`). **Real other people not tested yet.** On by default in demo 05 (`--anyone` turns it off). The voiceprint file is not committed |
| Cloud brain (accurate answers) | Built: `--brain cloud` (Claude via ANTHROPIC_API_KEY, falls back to local). Parser checked with a fake server (`tests/test_cloud_stream.py`). **Not tested against the real API: no key yet.** Questions leave the machine in this mode |

## Hardware confirmed 19 Dec: Pi 4 (8 GB), ESP32-S3, camera, Pico 2 W, Arduino
- The Pi profile was sized for a Pi 5 (est. 2.6-3 s). A **Pi 4 is about 2x slower** than a Pi 5, so offline on the Pi 4 expect roughly 4-6 s per reply; under 1 s needs cloud speech-to-text and a cloud brain over Wi-Fi.
- Voice, vision (camera) and the brain share the one Pi 4: RAM 8 GB is enough, CPU is the limit. Run only small models on it (whisper tiny/base or small, Piper voice, 1B AI).
- ESP32-S3 = microphone/speaker front end (V09) sending 16 kHz audio to the Pi. Pico 2 W and Arduino = actuators/sensors (LED, servo) behind the approved command list.
- Speaker verification uses PyTorch (heavy for a Pi 4): switch to a small ONNX speaker model before moving to the Pi.

## 19 Dec, night: barge-in on the MacBook speakers (tested, does not work reliably)
- Clean voice playback works (0 underruns). Barge-in with the robot's own voice in the same room: an echo canceller (`aec.py`, numpy) removes only about 6 dB on this MacBook (speaker/mic path is not linear enough), and the speaker check cannot separate Karan from the robot's own echo (robot alone scored up to 0.59, Karan 0.58-0.63): `tests/test_barge.py` showed a false self-interruption.
- So: barge-in is **off on the MacBook speakers** and **on with earbuds/headset** (no echo into the mic). The earbuds path is built (`_speak_plain(barge=True)`) but **not tested with real earbuds yet**.
- Removed the 4 s noise at start-up (echo training); it was not helping.

## 19 Dec, night: barge-in with earbuds (Airdopes Ultra Plus as speaker, MacBook mic) - WORKS
Live test, Karan: 7 of 7 interruptions caught ("Stop", "Wait", "Hey stop", a new question). The robot went quiet **218-246 ms** after the first sound of the voice (one at 451 ms), voice match 0.55-0.65. No self-interruptions. Run: `demos/05_offline_assistant.py --mic MacBook --speaker Airdopes`.
Found and fixed in the same test: after an interruption "Stop"/"Wait" was treated as "go to sleep" or as a new question (the AI answered it at length); now it only stops talking and keeps listening. One short sentence was rejected by the speaker check (0.53): in conversation the threshold is 0.55 (wake phrase stays 0.62). Still not working on the MacBook's own speakers.

## 19 Dec, night: xiaozhi-protocol server (so an ESP32-S3 can talk to OUR pipeline) - built, tested without hardware
Analysed `78/xiaozhi-esp32` (MIT, firmware) and `espressif/esp-sr` (wake word + AEC front end). We reuse only what helps and is safe: the **device firmware + its WebSocket protocol**, and later **ESP-SR AEC/wake word on the ESP32-S3** (the real fix for barge-in: the echo is removed on the device). We do NOT use xiaozhi.me (cloud) or their Chinese-first server (no Hindi tuning); our Whisper/rules/speaker check/Maya/brain stay.
- `integration/xiaozhi_server.py`: speaks the xiaozhi protocol (hello, listen start/stop/detect, abort, stt/tts/sentence_start messages, binary v1/v2/v3, Opus 16 kHz in / 24 kHz out, 60 ms frames). Pipeline = speaker check (0.55) -> Whisper -> rules -> local/cloud brain -> Maya. Stops talking on device `abort`, on a new `listen start`, and (device in `realtime` mode with its own echo cancellation) after 300 ms of your voice.
- Safety: listens on 127.0.0.1 only; for the LAN `--host 0.0.0.0` needs `G1_DEVICE_TOKEN` (device sends it as Bearer token) or it refuses to start. Device commands over MCP only if in `common/commands.yaml` AND mapped in `common/xiaozhi_tools.json` AND advertised by the device (the file is empty on purpose: fill in the tool names the log prints after "device tools:").
- `integration/opus_ctypes.py`: Opus through the system libopus (`brew install opus` / `apt install libopus0`), no extra pip package.
- Tests (`tests/test_xiaozhi.py`, fake device, no hardware): 9/9 pass (3 protocol versions, command gating, click ignored, token ok/wrong). `--live` with a real recording and the real models: heard "Tell me about the planet Mars.", 14 s of spoken answer came back, first sound 2.1 s after the last audio frame (cold, no early-STT yet: slower than the laptop demo's ~0.8-1.1 s).
- **Not tested: real ESP32 hardware, the device's real MCP tool names, the device's AEC barge-in.** Hardware is on hold.
- Next when hardware is back: flash xiaozhi firmware pointed at `ws://<laptop/Pi>:8765/`, read the "device tools:" log, fill `xiaozhi_tools.json`, turn on ESP-SR AEC, test barge-in. Open: early speculative STT in the server to match the demo's latency.
- **Early speech-to-text added to the xiaozhi server** (same idea as the demo): after 200 ms of quiet the transcript + speaker check start; if you stay quiet to 450 ms the answer is already there; if you talk again it is thrown away. Fake device (0.4 s stub transcription): first sound 0.13 s vs 0.37 s without. **Real models, "Tell me about the planet Mars.": first sound 0.87 s after the end of speech (0.45 s of that is the end-of-speech wait)** vs 2.1 s before. One warm run on the Mac over a local WebSocket; the Wi-Fi hop to a real ESP32 is not included. `tests/test_xiaozhi.py` 10/10.

## 21 Dec: benchmarks checked, tests re-run on the Mac
- **Tests:** rules 28/28, intent (all), xiaozhi server 10/10 with fake device, cloud-stream parser (fake server) all pass.
- **TV false wake** (6.3 min, 15 look-alikes played, 53 speech segments): the phrase check alone would wake on 1; the speaker check rejected it (score 0.55 vs 0.62 needed), so **0 false wakes**.
- **Trained "Hey G1" model** (`models/wake_g1.npz`, used only as an extra gate; `G1_WAKE_MODEL=off` disables it): real "Hey G1" held-out recall 97 %, but look-alike words still pass 20 % of the time (other speech 0 %). Small training set (13 real positives, 12 real test). So it is NOT better than the phrase check on look-alikes; it stays a secondary gate. More real recordings would improve it.
- **Hindi answers, local 3B model** (`benchmarks/hindi_answers.py`, 12 plain-fact questions): fact correct **10/12**, Devanagari **12/12**; the 2 wrong are months in a year and national bird (invented answers). 3 more are correct but short (under 12 words). Local Hindi is acceptable for simple facts, not reliable; the cloud brain is the fix.
- **Still open (needs people, hardware or keys):** Pi 4 run, ESP32-S3 run, Pico/Arduino, Tarun's brain endpoint/broker, Naveen's vision events, API keys (cloud brain never run against the real API), speaker check with other real people, barge-in on laptop speakers with a real voice.

## 21 Dec: common-question check (46 typical robot questions, English + Hindi, text-only through rules + local AI)
- Found the local AI inventing robot facts: battery 92 %, "factory in California", "Cybernetic Systems", a washroom location, today's date as 2023, a stale US president, "I can walk/dance/sing".
- Fixed with exact rules in `rules.py` (`_faq`): who made you, what can you do, gender, age, where from, battery, internet, building directions (says it does not know, ask staff), dance/sing/fetch (refused), feelings, are you a robot, help, goodbye, company, office-holders (says it cannot check, no guessing); "what is today's date" now works. English and Hindi. `tests/test_rules.py` extended; the old test that sent "Who is the president of India" to the AI was changed on purpose.
- General knowledge (capital, AI, how the moon/robots work) still comes from the local AI and was correct in this run; Hindi general facts 10/12 (see above). Cloud brain would improve this. Not checked by voice, text only.

## 21 Dec, afternoon: live Hindi test findings and fixes
- **Root cause of "Hindi not understood":** an old English-only whisper server (small.en) from Saturday was reused even with `--lang hi`. `ensure_whisper` now restarts the server if the running model differs.
- Hindi hint prompt for conversation turns (`stt_talk`, `HI_PROMPT`): "एक चुटक लास नौग" -> "एक चुटकुला सुनाओ"; quiet/whispered speech is boosted before recognition (`_boost_quiet`, up to 21 dB; tested on a quieted copy of a normal clip, not real whispering).
- Spoken lead-in ("okay / accha") is now off by default (`--lead-in` turns it on).
- Conversation log: `out/live/conversation_<date>.jsonl` (heard, replied, audio file) for every turn.
- `run_g1.sh`: one command, `--lang auto`, laptop mic + echo cancellation, `--anyone`.
- Bugs found and fixed: `rules.would_answer` was missing (the demo crashed on the first open question since the lead-in commit); the office-holder rule wrongly caught "भारत के पहले प्रधानमंत्री कौन थे" (history); `re` not imported in a new helper.
- Tested Ollama `qwen2.5:7b` as the local brain (`G1_LOCAL_URL` / `G1_LOCAL_MODEL`): Hindi facts 6/12, worse than Llama 3B (10/12). Not used.
- Still weak: Hindi speech-to-text on real speech with the laptop mic + echo cancellation (e.g. "बत्ती जलाओ" heard as "दीनी जलाओ"), auto-language mode (misdetects), Hindi answers from the 3B model. Full whisper large-v3 downloaded for a comparison that was not finished. Earbuds + laptop mic (no echo cancellation) should give cleaner audio.

## 21 Dec, evening: speech-to-text rebuilt (auto language + Hindi accuracy), measured on the 40 real English/Hindi test clips
- Full Whisper large-v3 (downloaded, 1.1 GB, kept next to the other models) with the Hindi hint: **2.7 %** Hindi word errors vs 10.9 % for turbo (turbo without hint 10.9, with hint 11.3). But 4-6 s per sentence on this MacBook Air.
- New cascade (`g1voice._hi_pass`, `_stt_auto`): fast turbo pass with the hint (about 1.2-2 s); large-v3 only when turbo's confidence is below -0.10 (about 1 sentence in 4). Language choice by confidence: forced-Hindi confidence is >= -0.16 on Hindi speech and <= -0.34 on English; Whisper's own detection called Hindi English/Korean/Urdu. Guards against the hint making Whisper invent sentences on noise/short English (hint echo, repeated words).
- Result (auto mode): language right **20/20 English and 20/20 Hindi**; word errors **English 3.5 % (was 6.0), Hindi 7.9 % (was 21.9)**. Typical Hindi turn 1.2 s when already speaking Hindi; unsure sentences ~5 s.
- Every new wake-up starts in the language you speak (a leftover "speak Hindi" lock no longer carries over).
- Not yet re-tested by voice live (clean studio-style test clips only; the laptop mic with echo cancellation is noisier). Hinglish still scored unfairly (Latin reference vs Devanagari output).

## 21 Dec, late evening: auto language rebuilt a second time (live test on the real voice failed)
- **What failed live:** Whisper's own language guess called Hindi sentences English with high confidence ("बारत में कितने राज्य हैं" -> "How many kings in bharat are in bharat?"), the small English model invents fluent English on Hindi ("I play golf."), so the robot answered in the wrong language and sometimes spoke when nothing was said (noise turned into "Thank you"/"Bye"). STT also queued behind unused speculative jobs and the Hindi fallback model ran on English (3-11 s).
- **Now (`g1voice._stt_auto`):** two dedicated recognisers (English small.en port 8769 ~0.3 s, Hindi turbo + hint ~1.2 s), run one after the other (they share the GPU; in parallel each was 3x slower), the language spoken last first, early exit when sure (English first-person "hallucination" openings never exit early). Otherwise the more credible wins: confidence, +0.4 if the Hindi text has real Hindi words (`common/hindi_words.txt`, top 4000 of the wordfreq Hindi list), -0.25 if it is only English spelled in Devanagari, +0.1 for the language spoken last. Wake phrase uses the English model.
- **Measured:** clean test clips 77/80 right language; the 9 real-voice live clips 14/18 (started from both languages; two of the four misses are the same 1-second Hindi clip). English sure-exit ~0.5 s; Hindi sentence ~1.5 s of speech-to-text (turbo itself is ~1.1-1.2 s on this Air; small models are faster but 32 % Hindi word errors, base unusable; shorter audio window `-ac` breaks turbo).
- **Noise gate:** a recording needs >= 240 ms of speech and a level above -52 dBFS, and short polite phrases on faint audio ("Thank you", "Bye", "धन्यवाद") are ignored. Speculative STT starts after 250 ms of quiet.
- **Honest limits:** under 1 s from last word to first sound for Hindi is not reachable on this laptop with these models (STT alone ~1.2 s, partly hidden behind the 0.45 s end-of-speech wait); it needs cloud speech-to-text. 49 labelled clips is a small test set; real mic conditions will still produce mistakes. Fixed `./run_g1.sh` language choice is more reliable than auto for a scripted demo.

## 21 Dec: barge-in on the MacBook's own speakers (macOS echo cancellation), live test with Karan's voice
- **Setup:** `./run_g1.sh` (laptop mic + macOS voice-processing echo cancellation, laptop speakers, barge-in on, only-my-voice check OFF with `--anyone`).
- **Result:** across the live sessions of the day the log shows **16 interruptions; the robot went quiet 108-223 ms after the first sound of the voice** (median about 125 ms; earlier laptop-speaker result with the old echo canceller was "not reliable").
- **Not counted:** the log does not say which of the 16 were intended ("Stop", "Wait", a new question) and which were the robot's own echo, so this is **not** a clean "N of N caught, 0 false" figure. A dedicated test (5+ planned interruptions plus 3 silent long answers, written count) is still open.
- **Only-my-voice check on this path fails:** with echo cancellation the enrolled voice scores **0.50-0.61** against thresholds 0.62 (wake) / 0.55 (talking), so Karan was rejected ("NOT your voice, 0.59") and the tests were run with `--anyone`. Needs either a lower threshold for this mode or re-enrolling through the same echo-cancelled microphone path.
- **Other live findings the same day:** wrong-language replies and answers to noise (fixed, see the entries above); `rules.would_answer` crash; weather rule too greedy (fixed).

## 22 Dec: agenda runner built, rules fixes; live results pending
- **`scripts/agenda_22dec.py`**: one guided pop-up session for today's live tests, on the same audio path as `./run_g1.sh`. It covers 8 barge-in trials (5 planned interruptions you confirm, 3 silent), 10 English + 10 Hindi new sentences in auto mode, 10 Hindi rule commands by voice, a colleague test of the only-my-voice check, and 15 + 5 new wake clips with an optional retrain (the old model is kept if the new one is worse). Results go to `benchmarks/results/agenda_22dec.md/.json`. The colleague's recordings go to `out/other_voices/` and are never committed.
- **Dry run** (`--dry`: the Maya voice instead of a person, so not a real result):
  - Rules: 7/10 → **9/10** after the fixes below.
  - Auto language: **3 of 20 in the wrong language**. Hindi "थोड़ा धीरे बोलो" was heard as English "Turn on the light.", Hindi "आसमान नीला क्यों दिखता है" as "Ask your doctor.", and English "How far is the moon" (said after a Hindi sentence) came out as Hindi words copied from the hint. The English early exit and the Hindi hint are the weak spots; the live test will show whether this happens with a real voice.
  - Colleague stand-in (Maya voice): voice match 0.44-0.52, rejected 8/8.
- **Rules fixed:**
  - The polite "प्रधानमंत्री / राष्ट्रपति कौन **हैं**" went to the AI, which guesses an outdated name. Whisper's spelling "प्रधान मंतरी" is now matched too.
  - "साथ" next to a maths word is read as 7 ("साथ गुणा आठ" → 56).
  - Short "स… हिलाओ" ("सेघ हिलाओ") counts as a nod; "हाथ हिलाओ" (wave) does not.
  - `tests/test_rules.py`: all checks pass.
- **Team messages:** `docs/team_asks_22dec.md` (brain stub and broker, API key, vision events, hardware dates).
- **Live results (Karan's real voice, `./run_g1.sh` audio path: laptop mic + echo cancellation + laptop speakers; full per-sentence tables stay local in `benchmarks/results/agenda_22dec.md`):**
  - **Barge-in:** **5 of 5** planned interruptions caught ("Stop", "Wait", a new question, "Hey stop", quiet "Stop"); robot quiet **median 125 ms (116-220 ms)** after the voice. **But 2 of 3 silent trials stopped by itself** (at 9.7 s and 2.1 s): false stops, so barge-in is **not clean on the laptop speakers**. Likely the robot's own voice getting through the echo canceller; to investigate (clips in `out/agenda_22dec/barge/`, kept local).
  - **Auto language, 10 English + 10 Hindi new sentences:** language right 9/10 and 9/10, but word errors **35 % English and 48 % Hindi** (21 Dec on studio-style clips: 3.5 % / 7.9 %). English sentence 2 is not a scoring error: the recording itself contains sentence 1 again (a recording mix-up). One English sentence came out as Devanagari copied from the Hindi hint ("एक राज़ा क्या है?" repeated). Hindi misses: "थोड़ा धीरे बोलो" -> "Put a dire boliv.". So real-voice Hindi on the echo-cancelled laptop mic is still weak.
  - **Hindi rules by voice, 10 commands:** **4/10** right. Rules are fine; the speech-to-text misheard ("बत्ती जलाओ" -> "But", "समय क्या हुआ है" -> "So make it worth", "आगे चलो" -> "Agree Chalo"). Same root cause as above.
  - **Colleague (Tarun) vs the only-my-voice check:** let in on **2 of 5 wake phrases** and **2 of 3 sentences** (voice match 0.53-0.64 against 0.62 / 0.55). Karan on this path scored 0.50-0.61, so the speaker check **cannot separate Karan from a colleague** here; it is not a safe gate with echo cancellation. Needs a voiceprint enrolled through the same echo-cancelled mic and more voices.
  - **New "Hey G1" clips** (15 + 5 look-alikes): phrase check wakes on 12/15; misses were far (1), after a pause (1), and one clip heard as "Is even". Look-alikes **"Hey Jeevan", "Hey Gigi", "Hey Jim" were all heard as "Hey G1" and woke it (3/5)**. Retrained wake model (now 20 real training positives): held-out real "Hey G1" recall 0.967, look-alike/speech false accepts 0.074 (before 0.972 / 0.077; the held-out set grew, so not exactly comparable): **no real improvement**; look-alike false accepts still 13 %.
- **Open after today:** fix the false stops while silent; Hindi speech-to-text on the real laptop mic; speaker check through the echo-cancelled path; look-alike wake words. **Team check (22 Dec): no blockers reported by any team member**, so the drafted messages in `docs/team_asks_22dec.md` were not needed. Today's agenda is complete.

## 2 Jan 2027: live test, better hearing on the laptop mic, no more stopping by himself
Live test with Karan's voice (`scripts/live_check.py`, results `benchmarks/results/live_20270102.md`), sound path of `./run_g1.sh`.
- **Hearing, live (14 Hindi + 6 English sentences):** language right 19/20; word errors Hindi 29 %, English 6 %; right answers Hindi 8/12, English 3/3. The same sentences from the plain microphone (no echo cancellation): language 20/20, Hindi 20 %, answers 9/12.
- **Fixed after that test, re-scored on the same recordings (not a new live test):** Hindi answers 11/12, language 20/20, English recognised in 0.3 s (was 2.2 s, sometimes 8-10 s). Part of the gain is spelling fixes made from these very sentences.
- **What changed in hearing:** Hindi model large-v3 with the fast settings (22 Dec clips: word errors 52 % -> 23 %, 1.2 s -> 1.8 s); English recogniser always first; the surer recogniser wins (large-v3 translates English into Hindi, so "it is real Hindi" proves nothing); the plain microphone is used for understanding while G1 is silent; a click no longer uses up the recording; pieces of our own Hindi hint are thrown away.
- **Interrupting, live:** 5/5 caught ("Stop", "रुक जाओ", "Wait", a Hindi question, quiet "Stop"). Full stop after a median 569 ms (299-869); his volume drops to 10 % first. Slower than 22 Dec (125 ms) on purpose: he now waits to see whether the voice goes on once he is quiet.
- **Stopping by himself, live:** 1 of 4 silent rounds (22 Dec: 2 of 3). That one was probably not his echo: the sound went on 0.6 s after he was quiet and did not match his text. Probably a voice nearby; with `--anyone` every voice may interrupt him.
- **No false claims:** timer (Hindi + English), music, walking and seeing all refused correctly, live.
- **Tests:** new `tests/test_recorder.py`, `tests/test_demo_run.py` (whole robot on recordings, no sound), own-voice-leak cases in `tests/test_barge_sim.py` (3 of 3 false stops with the old code, 0 of 3 now). All pass, also rules, intent, xiaozhi.
- **Open:** Hindi takes about 2.2 s from last word to first sound (English about 0.6 s); long Hindi words ("प्रधानमंत्री") still misheard; voices nearby can interrupt (needs a voiceprint made through this microphone); look-alike wake words; the fixes made after the live test need a short live re-check.
