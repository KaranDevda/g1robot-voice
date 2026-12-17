# G1 Voice – Status board (Karan)
| ID | Task | Status |
|---|---|---|
| P0 | Repo, env, contracts, Mac baseline | Done on Mac (Pi/ESP32 steps wait for hardware) |
| P1 | Voice research, shortlist, architecture | Done, awaiting team review (docs/research/voice/phase1-gate.md) |
| V01 | Mic recording (Mac) | Works; noise floor -38 dBFS (room noisy), redo in quiet room |
| V02 | Speaker output (Mac) | Works (1000 Hz tone heard by mic); redo with fixed volume |
| V03 | Wake word | Done on Mac: 9/10 hits, 0 false in 90 s, ~2% CPU; custom "Hey G1", noise and Pi pending |
| V04 | STT comparison | Synthetic-voice results done (docs/research/voice/phase2-results.md); real voice + Hinglish need your recordings |
| V05 | TTS comparison | Speed done; quality rating (blind clips on Desktop) pending |
| V06 | Speak→STT→AI→TTS | Automated loop done on Mac (EN 1.6 s, HI 3.0 s, 10/10); live mic run pending |
| V07 | Offline assistant | Automated run done on Mac (EN 1.5 s, HI 2.9 s, 3.3 GB RAM, no outside connections); live run with Wi-Fi off and Pi pending |
| V08 | VAD/noise/interruption | Simulation done; recorder now uses Silero + startup fix (checked with clips, not live mic); barge-in needs echo gate/AEC; live test with real fan/TV/speaker pending |
| V09 | ESP32 front end | Needs hardware |
Pi / ESP32 steps wait for hardware.
