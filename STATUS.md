# G1 Voice – Status board (Karan)
_Updated 19 Dec. Target hardware (confirmed by Karan 19 Dec): Raspberry Pi 4 (8 GB), ESP32-S3, camera (vision), Raspberry Pi Pico 2 W, Arduino. No Jetson, no Pi 5._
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
