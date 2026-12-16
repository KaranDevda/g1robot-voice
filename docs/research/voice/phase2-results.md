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
