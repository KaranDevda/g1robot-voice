# Phase 2 results so far (Mac, MacBook Air Apple silicon, 16 Dec 2026)
**All numbers are from this Mac, not the Pi 4. Test audio is SYNTHETIC (Piper voice, clean speech): an upper bound, not real-voice accuracy.** Hinglish and real-voice tests are not run yet (need your recordings). Code: `benchmarks/`, raw data: `benchmarks/results/`.

## V04: speech-to-text (20 sentences per language, 3 runs each, whisper.cpp, 4 threads)
| Model | Lang | WER | Latency median / p95 | RTF | RAM |
|---|---|---|---|---|---|
| base (q5_1) | EN | 0.8 % | 0.08 / 0.08 s | 0.06 | 203 MB |
| small (q5_1) | EN | 0.8 % | 0.27 / 0.29 s | 0.20 | 411 MB |
| small.en (q5_1) | EN | 1.7 % | 0.27 / 0.29 s | 0.20 | 410 MB |
| large-v3-turbo (q5_0) | EN | 0.8 % | 1.22 / 1.25 s | 0.88 | 797 MB |
| base | HI | 100 % (see note) | 0.10 / 0.16 s | 0.06 | 239 MB |
| small | HI | 32.0 % | 0.32 / 0.53 s | 0.20 | 417 MB |
| large-v3-turbo | HI | 12.9 % | 1.31 / 1.36 s | 0.80 | 805 MB |

Note: base prints Hindi in **Urdu script** (e.g. "آج موسم کے ساہے"), so word-matching against Devanagari scores 100 %. The sound is partly right, but it is unusable for Hindi. Small is understandable but has spelling errors; only large-v3-turbo is good for Hindi.

What it means for G1:
- English: base is enough on a clean voice and is the fastest. Check noisy and accented speech next.
- Hindi: base/tiny are not usable. large-v3-turbo (800 MB, RTF 0.8 even on this fast Mac) will not run in real time on a Pi 4, so Hindi needs cloud (Sarvam/Groq) or at best small with errors. This supports the hybrid design.
- Pi 4 is several times slower than these numbers; still to measure.

## V01 / V02: mic and speaker (`benchmarks/v01_v02_audio_check.py`)
| Check | Result | Reading |
|---|---|---|
| Mic noise floor | -38.4 dBFS, peak -12.8 dBFS, no clipping | **High**: the room was not silent (a quiet room should read below about -50). Repeat in a quiet room |
| Speaker tone captured by mic | 1000 Hz peak found at exactly 1000 Hz | Speaker works and the mic hears it |
| Tone level vs noise | -41.5 dBFS, SNR -3 dB | Speaker output was quiet or room noisy: raise the volume and repeat |
Verdict: V01/V02 pass as "works", but are **not valid measurements** yet; redo them in a quiet room with the speaker volume set and noted. I removed the round-trip latency number because my detection method was wrong.

## Still to do in Phase 2
| Item | Needs |
|---|---|
| **Record real test set** (20 sentences each EN/HI/Hinglish): `.venv/bin/python scripts/record_testset.py` then `stt_bench.py --set real` | **You, 15 minutes, quiet room** |
| Cloud STT comparison (Sarvam, Groq) | API keys |
| V05 TTS comparison, V03 wake word metrics, V06/V07 with a real voice, V08 VAD/barge-in | your voice; keys for cloud TTS |
| Pi 4 / ESP32 re-runs, V09 | hardware |

## Real-voice STT run (Karan, MacBook mic, 60 sentences) and a recorder bug
| Model | EN WER | HI WER | Hinglish WER (-l hi / -l en) |
|---|---|---|---|
| base | 68.5 % | 110.8 % | 160 % / 100.5 % |
| small | 56.7 % | 96.4 % | 142 % / 94.2 % |
| small.en | 45.1 % | n/a | n/a |
| large-v3-turbo | 47.6 % | 69.4 % | 131 % / 104 % |

**Do not use these numbers.** They are far worse than the synthetic run (about 1 % English), and the cause is mostly my recorder, not the models: `record_until_silence` started saving only after the VAD fired, so the first syllable or word was cut (32 of 60 files start already loud). Examples: "Turn on the light" became "on the right"; "What is the weather" became "Bye-bye". Also en01 was very quiet (peak 0.03).
Fix: a 450 ms pre-roll buffer in `g1voice.py`. The clipped set is kept as `benchmarks/datasets/audio_real_v1_clipped/`. **The set must be recorded again** with the fixed recorder; the same bug would have hurt the live demos 03-05, so this was worth finding.
Early signal even from clipped audio: Hinglish is the hardest case for every Whisper model on this Mac, as expected.

## Real-voice STT, second run (Karan, MacBook mic, 20 sentences per language, 2 runs, onset fix applied)
Audio was trimmed to the first spoken burst (`audio_realfirst/`): the raw files often hold the sentence twice (about 5.4 s long) and Whisper then prints it twice, which scored 25-45 % WER for English. Cause confirmed by Karan: many sentences were read twice. Not a recorder bug; scoring only the first reading is valid.

| Model | EN WER | HI WER | Hinglish WER | Latency median (p95) | RTF | RAM |
|---|---|---|---|---|---|---|
| base | 3.3 % | 97.5 % (Urdu script) | 66.6 % (-l hi) / 96.6 % (-l en) | 0.09 s (0.11) | 0.04 | 220 MB |
| small | 1.7 % | 33.0 % | 165 % / 101 % | 0.27 s (0.29) | 0.13 | 410 MB |
| small.en | 0.8 % | n/a | n/a | 0.27 s (0.29) | 0.14 | 409 MB |
| large-v3-turbo | 0.0 % | 11.6 % | 160 % / 90 % | 1.5-1.9 s | 0.8-0.96 | 800 MB |

Reading it:
- English with a real voice on a quiet Mac: tiny-to-small models are enough (base 3.3 %, small.en 0.8 %).
- Hindi: only large-v3-turbo is good (11.6 %); small has about a third of the words wrong; base is unusable. large-v3-turbo runs at about real time on this Mac, so it is too heavy for a Pi 4: Hindi needs cloud STT or accepts small's errors.
- Hinglish: not solved by any model. Scores above 100 % are partly a script mismatch (references are Roman letters, `-l hi` outputs Devanagari), so this WER is not a fair measure for Hinglish; need a transliteration-aware metric or Roman-script output (cloud: Sarvam Saaras code-mixed mode). Spot checks with `-l en` show it often hears the meaning but garbles Hindi words.
- These are clean, close-mic numbers on a Mac; the Pi 4 and a noisy room will be worse.

## V05 TTS comparison (Mac, 8 short sentences per language, 3 runs; clean speed numbers, quality rating pending)
| Engine / voice | Lang | RTF (lower = faster) | Time to first audio, median (p95) | RAM (process) | Offline |
|---|---|---|---|---|---|
| piper lessac | en | 0.023 | 25 ms (49) | 375 MB | yes |
| piper pratham | hi | 0.022 | 27 ms (58) | 469 MB | yes |
| kokoro af_heart | en | 0.315 | 350 ms (575) | 839 MB | yes |
| kokoro hf_alpha | hi | 0.311 | 496 ms (797) | 923 MB | yes |

Reading it:
- Piper is about 14x faster than Kokoro on this Mac (RTF 0.02 vs 0.31) and starts speaking in about 25 ms vs 350-500 ms. RAM is lower (375-470 MB vs 840-920 MB).
- Kokoro is far more natural by ear (our first impression, not yet rated), and has Hindi voices (hf_alpha used here).
- On a Pi 4 expect both to be several times slower. Kokoro (~0.3 RTF on a fast Mac) is unlikely to be real-time on a Pi 4; Piper probably is. Not measured yet. Note: RTF here is for short sentences; 'time to first audio' for Piper is its first chunk, for Kokoro the whole sentence.
- RAM column is the whole Python process after loading, so it also includes both Piper voices.
- Cloud voices (Sarvam Bulbul, ElevenLabs) not yet tested: need API keys.

**Quality rating (pending):** 16 shuffled, unlabeled clips are in `~/Desktop/G1_TTS_blind_test/`. Rate each 1-5 for natural and clear in `ratings.csv`; 3 people. Answer key: `benchmarks/results/tts_blind_key.csv` (do not open until rated).

### V05 quality ratings (blind, 16 clips, one ratings sheet from Karan; 4 clips per engine per language)
| Engine / lang | Natural (1-5) | Clear (1-5) |
|---|---|---|
| Kokoro EN | 4.25 | 4.50 |
| Piper EN | 2.75 | 3.25 |
| Kokoro HI | 2.50 | 3.75 |
| Piper HI | 3.00 | 3.75 |
Only 4 clips per cell and one sheet (the SOP asks for 3 raters), so treat as indicative. Raw sheet: `benchmarks/results/tts_ratings_karan.csv`.
Reading: English: Kokoro clearly sounds better (4.25 vs 2.75 natural) but is about 14x slower and heavier. Hindi: no clear winner, Piper is as good or slightly better and far faster, so Piper is the offline Hindi voice. Recommendation for now: Piper as the offline fallback (both languages); a natural voice (Kokoro on a stronger host, or cloud) only for English when speed allows.

## V03 wake word, automated part (openWakeWord onnx, Mac, 3 pretrained models running together)
| Item | Result |
|---|---|
| Compute per 80 ms frame (3 models) | 1.7 ms median, 1.8 ms p95; about 2 % of one core in real time; RAM 220 MB |
| False accepts on your 60 real non-wake sentences (2.5 min) | 0 activations for alexa, hey_jarvis, hey_mycroft (max score 0.001 / 0.04 / 0.0). Far too little audio to claim a per-hour rate |
| Synthetic positives (Piper says the phrase) | alexa, hey_jarvis, hey_mycroft all detected, scores 0.998-1.0. The three runs are the same audio, so this only shows the model and pipeline work |
Pending: live test with your voice (`benchmarks/wake_live.py`: 10 true-accept trials and a 90 s false-accept check) and a custom "Hey G1" model (training needs the openWakeWord Colab pipeline; English phonemes only).

## V03 live result (Karan's voice, "hey jarvis", MacBook mic, quiet room, threshold 0.5)
| Metric | Result |
|---|---|
| True accept | **9 / 10** (trial 8 missed; scores 0.52-0.97, three trials under 0.7) |
| False accepts | **0 in 90 s** of normal talk (about 2.5 min earlier on recorded sentences: also 0) |
| Delay from beep to detection | median 1.2 s, range 1.0-1.5 s (one trial 3.2 s). This includes your reaction time and saying the phrase (about 0.8 s), so it is not model latency; detection fires close to the end of the phrase (synthetic test: about 0 to -270 ms around phrase end) |
Reading: openWakeWord works well enough on a close mic: 90 % hits, no false triggers in 90 s. Scores of 0.5-0.7 on some hits mean the threshold is a tradeoff: lowering it catches more but raises false accepts. Sample is small (10 trials, 90 s); a real false-accept rate needs hours of audio, in noise, with the robot's own speaker playing. Not yet tested: noise, distance, accent variation across people, Pi 4, a custom "Hey G1".

## V06 automated: speech -> STT -> AI -> TTS (Mac, all offline, your recorded voice, 10 EN + 10 HI)
Models: whisper.cpp small.en (EN) / large-v3-turbo (HI), Llama 3.2 3B Q4 (llama-server, Metal), Piper. Script: `benchmarks/v06_loop.py`, raw: `benchmarks/results/v06_loop.json`. "End to first sound" = 0.9 s end-of-speech wait (VAD tail setting) + STT + LLM + Piper first chunk. The reply is not streamed.
| | STT | LLM (60 tokens max) | TTS first chunk | **End of speech to first sound** (median / p95) | Ran |
|---|---|---|---|---|---|
| English | 0.27 s | 0.35 s | 0.05 s | **1.58 s / 1.99 s** | 10/10 |
| Hindi | 1.31 s | 0.77 s | 0.09 s | **3.05 s / 3.45 s** | 10/10 |
Reading:
- On this Mac the loop meets the SOP target (under 3-4 s): English 1.6 s, Hindi 3.0 s. About 0.9 s is the VAD wait; it can be cut to about 0.6 s at some risk of clipping slow speakers.
- Hindi is slower mainly because it needs large-v3-turbo (1.3 s). On a Pi 4 this will be much worse, which is the argument for cloud STT for Hindi.
- STT output quality shows in the replies: small mistakes in Hindi ("करपया", "रुख") but the loop still answered.
- **The AI answers are not good enough yet (Tarun's part):** the local 3B model made things up (invented the time "3:45 PM", the weather), answered an English command in Hinglish (en07), and treated "turn left and then turn right" as chat. Commands must go to tool-calling with the whitelist, not free chat, and time/weather need real data.
- Not covered here: live microphone and speaker, wake word chained in front, interruption. Those are the live demo 03/05 and V08.

## V07 automated: offline chain with CPU, memory and network check (Mac M4, 10 EN + 10 HI of your recorded voice)
Same models as V06 (whisper.cpp small.en / large-v3-turbo, Llama 3.2 3B Q4, Piper). Script: `benchmarks/v07_offline.py`, raw: `benchmarks/results/v07_offline.json`. Every 0.2 s it sampled CPU, memory and open network connections of the script and the model servers.
| | STT | LLM | TTS first chunk | **End of speech to first sound** (median) | CPU avg / peak (100 = 1 core) | Ran |
|---|---|---|---|---|---|---|
| English | 0.25 s | 0.33 s | 0.06 s | **1.54 s** | 40 % / 92 % | 10/10 |
| Hindi | 1.28 s | 0.60 s | 0.07 s | **2.88 s** | 18 % / 171 % | 10/10 |
- **Memory:** peak 3.3 GB for the whole chain (both models loaded). Idle (models loaded, nothing happening): about 0 % CPU.
- **Offline proof (partial):** no process opened any connection except to 127.0.0.1 during the run. This is not a Wi-Fi-off test; do that once in the live demo 05.
- **Same speed as V06** (1.6 s / 3.0 s), so the chain is stable.
- **Do not read the CPU numbers as Pi numbers.** On this Mac the GPU (Metal) does most of the model work, so CPU looks small. The Pi 4 has no such GPU, so expect far higher CPU and slower replies; 3.3 GB RAM would fit in 8 GB but with little room left. Measure on the Pi when it arrives.
- **What degrades offline:** answer quality (3B model invents facts, see V06), no live data (time, weather), Hindi is slowest because it needs the bigger STT model.
- Not covered: wake word and microphone in front of the chain (live demo 05 with Wi-Fi off).

## V08 automated: VAD in noise, end-of-speech, barge-in (Mac, simulated with your 60 recorded clips)
Script: `benchmarks/v08_vad.py`, raw: `benchmarks/results/v08_vad.json` (first 5 frames ignored; `v08_vad_noguard.json` = same run without that guard). Detectors: WebRTC VAD aggressiveness 2 and 3 (what `record_until_silence` uses is 2) and Silero (bundled with openWakeWord), 30 ms frames. Noise is synthetic (fan, white hiss, 3-talker "TV" babble) plus your own 3 s room recording looped. **This is a simulation: no real TV/fan recording and no real speaker-to-mic path were used.** Live checks are still needed.

**Phrase captured correctly** (started within the 450 ms pre-roll, did not stop early, and stopped after the 900 ms silence rule; speech at -26 dBFS, noise set by SNR):
| Detector | SNR 20 dB | 10 dB | 5 dB | 0 dB |
|---|---|---|---|---|
| Fan / hiss / room, WebRTC 2 (current) | 68 % | 55 % | 33 % | 0 % |
| Fan / hiss / room, WebRTC 3 | 75 % | 55 % | 33 % | 0 % |
| Fan / hiss / room, **Silero 0.5** | **100 %** | **100 %** | **95 %** | **77 %** |
| Fan / hiss / room, Silero 0.7 | 92 % | 84 % | 78 % | 45 % |
| TV babble, WebRTC 2 / 3 | 0 % / 50 % | 0 % | 0 % | 0 % |
| TV babble, Silero 0.5 | 100 % | 48 % | 23 % | 7 % |
| TV babble, Silero 0.7 | 92 % | 73 % | 35 % | 23 % |

Reading:
- **WebRTC VAD is weak here.** Its failure is "never stops": steady noise keeps looking like speech, so the recorder waits until its 12 s limit. Your own room recording (-40 dBFS) is called speech 95 % of the time by WebRTC and 0 % by Silero. Loud steady fan/hiss (-25 dBFS) is called speech 100 % of the time.
- **Silero 0.5 is the better choice for fan, hiss and room noise:** the phrase is captured in 95 %+ of cases down to 5 dB SNR. Its cost is a later start (median 270-330 ms after the first sound, still inside the 450 ms pre-roll). Threshold 0.7 clips more starts.
- **TV or other people talking cannot be solved by a VAD.** Both detectors treat it as speech (Silero flags 83-96 % of TV-only frames). Needs a close-talk mic, a wake word gate, or a speaker-aware step (ASR/AI decides). This is the main open risk for a noisy workplace.
- **End of speech:** when it works, the recorder stops within about ±0.3 s of the ideal 0.9 s wait for all detectors.
- **Startup bug found in the recorder:** WebRTC reports the first 3-4 frames of any new stream as speech, even in a silent room. `record_until_silence` builds a fresh detector on every call, so it "hears speech" at once, then stops 0.9 s later with nothing useful (missed phrases 68 % in this test at SNR 20 before the guard). Fix: ignore the first ~5 frames (150 ms). **Fixed on 17 Dec:** `record_until_silence` in `g1voice.py` now ignores the first 5 frames and uses Silero (threshold 0.5) by default; `vad="webrtc"` is still available. Checked without a microphone by feeding 20 recorded clips through the function (silent, -45 and -35 dBFS noise): no failures, median 100 % of each phrase kept, worst case 84 % (loud white noise). Not yet tested with the live mic.

**Barge-in (user interrupts while the robot talks)**, 6 robot replies (EN + HI), 12 interruptions, robot voice as echo in the mic at -40 / -30 / -20 dBFS, user at -26 dBFS:
| Method | False interruptions | Interruption caught | Latency (median) |
|---|---|---|---|
| Plain VAD on the mic, any detector, any echo level | **100 %** | 0 % | n/a |
| VAD plus echo gate (mic must be 6 dB above the expected echo), 3 frames in a row | 0 % | 83-100 % | 135-270 ms (450 ms at -20 dBFS) |
- A plain VAD cannot do barge-in: it hears the robot's own voice and cuts it off every time. Needs echo cancellation (AEC) or at least gating against the known playback.
- The gate used here knows the true echo level, so it is an upper bound, not a real AEC. At -20 dBFS echo (loud speaker next to the mic) the user is only 6 dB louder and success drops to 83 % with 450 ms delay.
- Latency here is detector time only. Add audio buffers and the stop-playback call (roughly 50-100 ms, not measured).
- Small sample (12 interruptions per cell): treat percentages as rough.

**Recommendation for the design (to confirm live):** use Silero (threshold about 0.5) instead of WebRTC for end-of-speech, ignore the first 150 ms, plan AEC (WebRTC audio processing or speexdsp) or half-duplex ("robot does not listen while speaking, except for the wake word") for barge-in, and use a close mic or push-to-talk for noisy rooms.

## V01 / V02 redone (17 Dec, MacBook Air mic and speaker, speaker volume fixed at 70 %)
Script `benchmarks/v01_v02_audio_check.py`, raw `benchmarks/results/v01_v02.json`. A first run at the Mac's 42 % volume (and a noisier room) was not usable (tone not heard, SNR below 0), so volume was fixed at 70 % and the room kept quiet.
| Check | Result |
|---|---|
| V01 mic noise floor | **-41.4 dBFS** (was -40.2 before; -35.4 in the noisy first attempt), no clipping |
| V02 1000 Hz tone through speaker, heard by mic | -18.9 dBFS, **22.5 dB above the noise floor**, peak at 1000 Hz (correct) |
| V02 spoken sentence through speaker, heard by mic | -29.9 dBFS, **11.5 dB above the noise floor**, no clipping |
Reading: mic and speaker both work. Quiet-room noise floor is about -41 dBFS. Result depends strongly on speaker volume and room noise (a 42 % volume gave negative SNR), which also matters for echo and barge-in (V08).

## Live voice loop (demo 05 on the Mac, your real voice and mic, all offline models, English)
About 20 turns, with the Silero recorder. Log numbers are "end of your speech to first sound" (the 0.9 s end-of-speech wait comes on top).
- **Speed:** median about 1.0 s (range 0.5-1.7 s), so about 1.9 s felt including the wait. Matches the automated V06/V07 numbers.
- **Wake word and recorder:** "Hey Jarvis" caught every time it was tried; no false starts from the recorder.
- **Hearing:** most sentences were exact. One real error: "I **eat** one" was heard as "**8** one". Fix applied: a Whisper hint prompt ("spoken English to a robot, numbers as words") and beam size 5 (+0.04 s); the same sentence heard correctly afterwards. Heard audio is saved in `out/live/` (not committed, it is your voice) for replay.
- **AI answers (Tarun's part):** correct for simple facts (capital of India, why the sky is blue, "I don't have real-time information" for the time). Wrong on arithmetic ("3 apples, eat one, buy five" -> "five apples"; "eat one and buy one" -> "four"). "Turn left then turn right" was treated as chat ("You are now facing the opposite direction"): commands must go to tool calling.
- **Behaviour changes made after the first live run:** one "Hey Jarvis" now keeps it awake; "stop/sleep/goodbye" puts it to sleep; "turn off/shut down" closes the mic and quits; 10 s of silence puts it to sleep; non-speech like "[whoosh]" is ignored instead of answered. Mic icon: the Mac shows it whenever the program listens, including for the wake word; the only way to turn it fully off is to quit the program.
- **Not done yet:** Wi-Fi-off proof, Hindi/Hinglish live, interrupting the robot while it talks (needs echo handling, see V08).

## Hindi / Hinglish live option and talk-over (barge-in) in demo 05 (17 Dec, built, live test with your voice pending)
- `python demos/05_offline_assistant.py --lang en|hi|auto` : `en` = small.en (fast, default); `hi` = large-v3-turbo forced to Hindi; `auto` = large-v3-turbo picks the language (Hindi, English, Hinglish; slower, about +1 s; Hinglish is still the weakest case, see V04). The reply is spoken in the language of the answer (Devanagari -> Hindi voice). Stop/sleep/turn-off words also work in Hindi (रुको, सो जाओ, अलविदा, बंद कर दो, शट डाउन); matching fixed for Devanagari vowel marks.
- `--barge-in` : you can talk over the robot and it stops and listens (`play_interruptible` in `g1voice.py`). No real echo cancellation. Measured on this MacBook: the robot's voice reaches the mic **about 0.26 s late at about 11 % of the playback level**; the first live-hardware attempt (gate assumed no delay) interrupted itself in 7 of 8 replies, which is why the delay and echo ratio are now measured from the replies themselves. After that fix: **0 of 28 replies interrupted themselves** (8 at margin 2.0, 10 at 1.5, 10 at 1.3; default margin 1.5, 3 frames in a row, Silero).
- Limits: the user has to speak clearly louder than the echo (roughly -22 dBFS or louder at the mic while the robot is loud); the first reply after start has no barge-in for the first 1.4 s while the echo is measured; a loud speaker next to the mic, headphones or a volume change can break the calibration (it refreshes after every uninterrupted reply). **Whether a real interruption by your voice is caught is not yet tested.** A real fix would be echo cancellation (WebRTC audio processing / speexdsp) or a headset.

## V04 real-voice STT, third run (17 Dec, MacBook mic, 20 sentences per language, recorded with the pop-up recorder, 1 s pre-roll)
Script `benchmarks/stt_bench.py --set real --runs 1`, raw `benchmarks/results/stt_real.json` / `stt_real_summary.csv`. Word error rate (WER, lower is better); latency is per sentence on the Mac (no Pi numbers yet).
| Model | English | Hindi (-l hi) | Hinglish (-l en / -l hi)* | Latency | RAM |
|---|---|---|---|---|---|
| base | 7.2 % | 96 % | 96 % / 79 % | 0.09 s | 0.2 GB |
| small | 3.9 % | 37 % | 93 % / 161 % | 0.27 s | 0.4 GB |
| small.en | **3.1 %** | n/a | n/a | 0.27 s | 0.4 GB |
| large-v3-turbo | **1.0 %** | **14.5 %** | 87.5 % / 161 % | 1.2-1.3 s | 0.8 GB |
- **English:** small models are enough. small.en 3.1 % (one error is only "5 minutes" vs "five minutes", a formatting difference, not a mishearing); large-v3-turbo 1.0 % but 4-5x slower. Fine for the Pi 4 (small.en or base).
- **Hindi:** needs the large model (14.5 %; small is 37 %, base is useless). Typical errors are near-sounds (बत्ती heard as पत्ती/बद्दी, अभी as अबी). large-v3-turbo is too heavy for a Pi 4 (0.8 GB, about 1.3 s on this Mac), so Hindi points to cloud STT or a smaller Hindi-tuned model (to be tested).
- **Hinglish:** not solved offline. The "161 %" with `-l hi` is mostly a **script mismatch**: Whisper writes Devanagari ("लाइट आन कर दो") but the reference is Roman ("Light on kar do"), so the score is not meaningful; the meaning is often right. With `-l en` it garbles the Hindi words ("Light burn, please", "2 step up and then go and go"). The robot's name "G1" is heard as "जीवन" / "Jeevan". A fair Hinglish score needs a transliteration step in the scoring; until then use Hinglish results only as a rough hint.
- **The recorder pre-roll bug (found while doing this):** my switch to Silero started the recording too late for about 12 % of sentences (Silero detects a median 120 ms after speech starts but more than 450 ms late for 7 of 59 sentences with soft starts), so the 450 ms pre-roll cut the first words ("Tell me a short joke" became "short joke"; first set: small.en 7.3 %, large-v3-turbo Hindi 18.2 %). Fix: 1 s pre-roll (cut starts on real recordings went from 5 of 60 to 1 of 60), and the half-second wait after the Record click was shortened. The flawed set and its results are kept as `audio_real_17dec_preroll450` (local only) and `stt_real_17dec_preroll450*.{json,csv}`.
- **Pop-up recording:** `python scripts/record_testset.py --gui --redo` shows each sentence in a pop-up with Record / Redo previous / Stop.

## Live Hindi test (demo 05 `--lang hi`, your real voice and mic, large-v3-turbo + Llama 3.2 3B + Piper Hindi, all offline, 17 Dec)
5 turns, then "बंद कर दो" switched it off correctly (mic closed, model servers stopped).
| You said (intended) | Heard | Reply | First sound |
|---|---|---|---|
| भारत की राजधानी क्या है? | बारत की राजदानी गया है | A condolence message (wrong: the question was not understood) | 2.6 s |
| मुझे एक छोटी सी कहानी सुनाओ | मुझे एक चोटी सी कहानी सुनाओ | A short, odd, dark "story" | 2.8 s |
| बत्ती जला दो | बत्ती जलादो (correct) | "Sure, I will switch on the light soon" (no real action) | 2.0 s |
| (two more turns) | मोट के लिए कमाने हैं / सोच जो जो | Guessed meanings (business advice / "you seem distracted") | 2.5 s, 2.5 s |
- **Speed:** 2.0-2.8 s from end of speech to first sound, plus the 0.9 s end-of-speech wait (about 3-3.7 s felt). Matches the automated V06 (3.0 s) and is about 2x the English experience.
- **Hearing:** words are close but not exact (बारत, राजदानी, चोटी, क्या heard as गया), which is the 14.5 % WER seen in V04. One bad word in a short question is enough to lose the meaning. The last sleep attempt looks like "सो जाओ" heard as "सोच जो जो": **Hindi sleep word not reliable**; "बंद कर दो" (switch off) worked.
- **AI brain (Tarun's part):** the 3B model is weak in Hindi: it answered a misheard question with a condolence, wrote a strange story, and said it would switch on a light it cannot control. Hindi needs a better model or a cloud model, and commands (बत्ती जला दो) must go to tool calling, not chat.
- **Voice (Piper Hindi) played fine** and the stay-awake / switch-off flow worked in Hindi.
- **Ideas to try next (not done):** a Whisper hint prompt with the common Hindi commands and questions (like the English prompt that fixed "eat one"), more variants for the Hindi sleep word, and cloud STT/LLM for Hindi once API keys exist.

### Hindi hint prompt test (17 Dec): no real gain, not applied
Tried the same trick that fixed the English "eat one" (a Whisper initial prompt) for Hindi: a Devanagari sentence naming the robot situation and commands that are **not** in the test set (पंखा चालू करो, दरवाज़ा खोलो, आगे चलो, सो जाओ, रुको, बंद कर दो), with large-v3-turbo `-l hi` on the 20 Hindi test sentences plus your 3 live questions.
| Setting | 20-sentence WER | 3 live questions | Latency |
|---|---|---|---|
| baseline | 24.7 % | 47.8 % | 1.27 s |
| prompt | 24.2 % | 47.8 % | 1.30 s |
| beam search 5 only | 23.0 % | 47.8 % | 1.39 s |
| beam search 8 only | 23.0 % | 47.8 % | 1.47 s |
| prompt + beam 5 | 20.9 % | 47.8 % | 1.44 s |
(These WERs are higher than the V04 table because this scoring is stricter about punctuation and joined words; compare the rows with each other, not with V04.)
- The live mistakes (बारत, राजदानी, चोटी, गया) did not change in any setting, so they are sound-level errors the model makes on your voice, not a missing-vocabulary problem. Differences of 2-4 points on 20 sentences are within noise.
- **Decision:** no prompt, no beam search for Hindi (keeps it about 0.1-0.2 s faster). The prompt idea works for English numbers but not here.
- **What is left for Hindi:** a bigger or Hindi-tuned model (e.g. an IndicWhisper-style fine-tune), cloud STT (needs API keys), or letting the AI brain guess intent from near-sounds. The sleep word needs a looser match or a different command word (a short English "sleep" works).

## Live talk-over (barge-in) test (demo 05 `--barge-in`, English, MacBook speaker and mic, your real voice, 17 Dec)
7 robot replies. The first was a long story, then you interrupted it and the following replies.
- **Interruptions caught: 5 of 5.** Each time the robot stopped talking and listened ("(interrupted: listening)"), and your interrupting sentence was captured from its start ("Repeat that again.", "Hold it, laddie.", "Okay." and so on), so the prefix hand-off works.
- **False interruptions: none seen.** The two short replies after the interruptions played to the end, and every interruption was followed by a real sentence, never by noise. A ringing sound afterwards ("[bell ringing]") was correctly ignored.
- **Not measured:** how fast it stopped (the log has no timing), and how quiet a voice can be and still interrupt (no quiet attempt is visible in the log). Next run should print the time from your first sound to the stop.
- **Bug found: Whisper echoes its own hint prompt.** Two of your interruptions came back as "I eat one apple, move forward two steps." (once repeated twice), which is exactly the example sentence in the English Whisper prompt (`STT_PROMPT`). Short or unclear audio makes Whisper repeat the prompt, and the robot then answered as if you had said it ("You've eaten two apples and moved forward four steps"). If you did not say that sentence, this is a real hallucination. **Fixed (17 Dec):** `stt()` in `g1voice.py` now drops any English result that is only a copy of the prompt's two sentences (`is_prompt_echo`), so the robot keeps listening instead of answering it. Checked on the 8 saved recordings of that session: the two echoed ones now come back empty and all real sentences are unchanged; a real "move forward two steps" still passes. A shorter prompt without the example was tried and rejected: it made real speech worse ("Hold it, laddie" became "It seems...", "Sir" became "It's a great sermon"). Without any prompt the same two clips are "[BLANK_AUDIO]" and "Sir", i.e. they hold almost no speech.
- **Replies were slow and long when the question was long:** first sound 4.2 s (story) and 3.8 s (repeat) against about 1-2 s for short answers, because the reply is generated in full before speaking (not streamed) and the 3B model ignores "one or two short sentences" and calls you "Sir". Streaming the reply sentence by sentence would cut the long-answer wait.
- **Conclusion:** talk-over works on this Mac at normal speaking volume with the echo gate (no false triggers, 5/5 caught). It still needs a timing measurement, a quiet-voice limit test, and a re-test on the Pi's speaker and mic, where the echo path is different.

- **Stop time is now printed** in demo 05 after each interruption ("stopped after N ms of your voice", detector time only, not audio buffers), so the next talk-over run gives the number.

## Live run 3: talk-over, Wi-Fi off and noise (17 Dec, demo 05 `--barge-in --device MacBook`) , partly inconclusive
**What happened first:** the first attempt heard nothing. The Mac's default input had switched to Bluetooth earbuds ("Boat Black"): mic level -62 dBFS, wake-word score 0.00. The MacBook mic reads -41 dBFS. Fix: demo 05 now has `--device MacBook` (picks mic and speaker by name, no change to Mac settings) and prints which mic and speaker it uses. **Check the mic name printed at start; Bluetooth earbuds can silently take over the input.**

Second attempt (MacBook mic and speakers), two wake-ups, three questions:
| Turn | Result |
|---|---|
| "Tell me a long story about robot." | Long reply, first sound 4.15 s, **cut off mid-sentence ("I spent many")** by the 120-token limit; no interruption recorded; 10 s silence then sleep |
| "Tell me something about legal." | Short reply 1.06 s, **interrupted by you: playback stopped after 90 ms of your voice** (the detector minimum is 3 frames = 90 ms; audio buffers add some more, not measured) |
| "Tell me something about lion." | Heard and answered in 1.6 s, then 10 s silence and sleep |
- **Stop time:** 90 ms of detector time on the one interruption seen. Good, but a single sample.
- **Quiet-voice limit: not tested** (no quiet attempt visible). **Fan/TV noise test: not visible in the log** (no noise-triggered answers, no wake-ups from noise, no questions asked over noise). **Wi-Fi-off proof: confirmed by Karan** (Wi-Fi was switched off for the run and back on afterwards; the log itself has no network marker, so this rests on his report). The whole chain (wake word, speech to text, local AI, voice, talk-over) answered 3 questions with no internet.
- **Bug:** long answers are cut at the token limit in the middle of a sentence. Fix: trim to the last full sentence (or raise the limit and keep the answers short).
- The long story did not get interrupted although it lasted about 25 s; if you tried to interrupt it and it did not stop, that is a miss we cannot see in the log (nothing is printed for a missed interruption).
- **Fixed (17 Dec):** `ask()` in `g1voice.py` now trims a reply that was stopped by the 120-token limit back to its last complete sentence (`trim_to_sentence`, also handles the Hindi danda), so the robot no longer speaks half a sentence. Checked on 5 unit cases and 2 real long answers (story, rainbow): both now end on a full stop. Long answers are still slow to start (about 4 s) because the whole reply is generated before speaking.
- **Update (Karan, 17 Dec):** he reports that the fan/TV noise test and the quiet-voice interruption test were both done during run 3. The log shows no turns for them (nothing printed for noise that is ignored, or for a missed interruption), so **there is no measured result**: it is not known whether the robot heard him over the noise, answered the TV, or caught the quiet interruption. Needs a result from him (heard / ignored / answered by itself; stopped / did not stop) or a repeat run.
- **Results from Karan for run 3 (17 Dec, reported, not in the log):** (1) over fan/TV noise **it heard him**; (2) the quiet-voice interruption **stopped the robot**; (3) he did **not** test the TV saying "Hey Jarvis".
- **The wake word is not voice-specific.** openWakeWord listens for the phrase, not for one person: the V03 synthetic test (a text-to-speech voice, not Karan) triggered "hey jarvis" 3/3 with score 0.998 (`wake_auto.json`). So a TV, a colleague or a recording that says "Hey Jarvis" will wake the robot. It is also not tested against a TV playing normal speech for hours (V03 false-accept test was only 2.5 min of room audio, 0 activations). Mitigations if needed: a higher threshold, a custom "Hey G1" model, or speaker verification (not built).

## V03 extra: is the wake word voice-specific? (17 Dec, 10 other voices, software test)
Script `benchmarks/wake_other_voices.py`, raw `benchmarks/results/wake_other_voices.json`. Nine macOS voices (Daniel, Karen, Samantha, Rishi, Lekha, Fred, Ralph, Kathy, Albert) at 3 speeds plus Piper at 3 speeds say "Hey Jarvis"; audio goes straight into openWakeWord ("hey_jarvis"). Synthetic voices only, no real TV, no room acoustics.
| Test | Threshold 0.5 (current) | 0.7 | 0.9 |
|---|---|---|---|
| "Hey Jarvis" by other voices (30 clips) | **26/30 wake it** | 25/30 | 23/30 |
| 8.3 min of continuous news-style speech, 9 voices (should not wake) | 0 wake-ups | 0 | 0 |
- **Answer: it is not voice-specific.** Other voices wake it (87 % at 0.5). The misses were nearly all fast speech (230 words per minute) or one Hindi voice, not a sign of voice checking.
- **Normal talk does not wake it:** 0 wake-ups in 8.3 minutes of continuous speech, highest score 0.24. A TV news voice talking is fine; **a TV saying "Hey Jarvis" would wake the robot**.
- **Look-alikes do wake it** (voices out of 9 scoring at least 0.5): "Hello Jarvis" 8, "Hey Jar" 7, "Hey Travis" 4, "Jarvis" 3, "Hey Harvest" 3. Not woken: "Hey Davis", "Hey service", "Hey there", "Okay Google", "Hey Mycroft".
- **Raising the threshold does not solve it:** at 0.9 "Hello Jarvis" still wakes 6 of 9 voices while real "Hey Jarvis" drops to 23/30. The real fixes are a custom, more distinctive wake phrase ("Hey G1", already planned) and optionally checking whose voice it is (not built), or push-to-talk in noisy places.

## Hinglish, fair scoring (19 Dec)
The old Hinglish WER (above 100 %) compared Devanagari output with Roman references. `benchmarks/hinglish_score.py` turns both sides into a rough sound key (Devanagari to Roman to consonant skeleton; "Jeevan" counts as "G1") and scores that. Same 20 real recordings (`audio_real_17dec_preroll450`), no new audio run.

| Model (`-l hi`) | Plain WER | Sound-key WER |
|---|---|---|
| large-v3-turbo | 157.6 % | **18.4 %** |
| small | 166.9 % | 49.8 % |
| base | 81.9 % | 70.6 % |

`-l en` stays at 92-95 % for every model (it translates instead of writing Hindi words). **Reading it:** large-v3-turbo with `-l hi` hears Hinglish well. The score is lenient (forgives spelling and vowels), so treat 18 % as a best case, not a meaning check. Next: check speed on a Pi 5; the small model is the fallback.

## "Hey G1" phrase check, real voice (19 Dec, Karan, MacBook mic)
`benchmarks/wake_phrase_real.py`, recordings in `out/wake_phrase/`, raw data `benchmarks/results/wake_phrase_real.json`. Same path the robot uses (small.en with a "Hey G1" prompt, then `is_wake_phrase`).
- **Hits: 25/25.** Normal 8/8, fast 4/4, quiet 4/4, 1.5 m away 4/4, name only 2/2, Indian accent 3/3.
- **False wakes: 2/13, but only one is real.** "Hey Jeevan" was heard as "Hey G1" and woke it (a real weak spot: same sound). The other, "Hello G1 robot is nice", contains the name, so it was a bad test sentence, not a failure.
- Hey Jarvis, Hey Siri, Hey Google, normal sentences, "Give me one minute", "G12" did not wake it.
- Limits: one speaker, quiet room, 13 negatives only. Other voices and TV audio are still untested with this phrase check.

## Reply speed, live (19 Dec, Karan, MacBook mic/speakers, 50 cm, `05_offline_assistant.py --lang en-fast`)
Time from the end of your sentence to the first sound of the answer (speech-to-text already finished while you spoke, so it waited 0.00 s every turn).
| Question | AI first sentence | First sound |
|---|---|---|
| What is your name? | 0.25 s | 0.57 s |
| Tell me a short joke. | 0.28 s | 0.75 s |
| What is 2 + 2? | 0.24 s | 0.54 s |
| Turn on the light. | 0.36 s | 0.92 s |
| How are you today? | 0.31 s | 0.65 s |
| Move forward two steps. | 1.02 s | 1.36 s |
| "Okay, done off" (meant "turn off") | 0.62 s | 1.10 s |
Median **0.75 s**, 5 of 7 under 1 s. Voice start adds about 0.3-0.5 s after the AI's first sentence. The slow turns are the ones where the AI starts with a long sentence.
Notes: voice level was -40 to -43 dBFS (quiet; the tool wants about -25), "turn off" was heard as "done off" so it did not switch off (one miss), and the AI answers commands such as "turn on the light" / "move forward" as chat ("I'm not a physical device"); that needs Tarun's tool-calling with the command whitelist. Only English fast mode (small.en) was tested.

## Reply speed and answer quality, default English and Hindi (19 Dec, live, Karan, MacBook, ~30 cm)
**English default (`--lang en`, large-v3-turbo):** first sound 0.64, 1.12, 0.62, 0.54, 0.95, 1.70 s. Median **0.80 s**, 4 of 6 under 1 s. "Turn on the light" was cut to "Turn on the" (recording ended early). "Turn off" worked.
**Hindi (`--lang hi`, large-v3-turbo):** 12 turns, first sound 0.87, 1.00, 1.01, 0.85, 0.82, 1.60, 1.43, 1.45, 1.24, 1.10, 1.28, 1.21 s. Median **1.16 s**, 3 of 12 under 1 s. The AI's first sentence took 0.45-1.29 s; the voice adds 0.3-0.5 s. Longer or maths questions were slowest.
**Hindi speech-to-text was mostly right** (one small slip: "छोट अस" for "छोटा सा"; "रुको" was heard as "रुको बनाट", which is not the sleep phrase, so it did not sleep).
**The answers were wrong, and that is the AI, not the voice:** "2+2" gave "तीन" (3) once, "5+6" gave 7, "6 जोड़ो" gave "6 ही", "5+6" again gave "5+5=10". The jokes made no sense. "Move forward two steps" and "How are you" got robot-disclaimer chat. The weather question was correctly refused.
Cause: a small local 3B model (Llama 3.2 3B, 4-bit) is weak at Hindi and arithmetic. Options: rules for maths/time/name/commands (exact and faster), or an online brain (needs keys, Tarun's side).

## Live test, rules + language switching (19 Dec, Karan, MacBook, 30 cm, `--lang auto`)
**Worked:** "What is 2+2" (English and Hindi), time, joke, Hindi name, Hindi light off (led_off approved), movement refused in English and Hindi, "turn off" switched off.
**Not good:**
- Speed in `auto` mode: wait after the sentence 1.1 s (one pass) or 2.2 s (second pass), first sound 1.4-3.9 s. English-only mode is 0.8 s median, so `auto` costs about +0.6 to +1.5 s.
- Hindi recognition in `auto` was weaker than forced Hindi: "अभी कितने बजे हैं" -> "अब इक इतने बज़े हैं", "भारत की राजधानी" -> "बारत की राज धानी", a joke request garbled. Voice level was often -40 dBFS (too quiet) at the start.
- The language lock phrases ("speak Hindi", "speak English", "automatic language") were never heard, so they are untested live.
- "Turn on the light" was cut to "Turn on the" (answered wrongly by the AI): fixed afterwards by listening on when a sentence ends in "the/a/to/and/on..." (not re-tested live).
- Tried English-first speech-to-text instead of auto-first: Hindi accuracy dropped from 18/20 to 11/20 Devanagari (forced English translates Hindi confidently), so it was reverted.
**Advice:** for the demo use the fixed modes (`--lang en` 0.8 s, `--lang hi` 1.2 s median) or the spoken lock; use `auto` only where the extra second is fine.
