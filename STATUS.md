# G1 Voice – Status board (Karan)
| ID | Task | Status |
|---|---|---|
| P0 | Repo, env, contracts, Mac baseline | Done on Mac (Pi/ESP32 steps wait for hardware) |
| P1 | Voice research, shortlist, architecture | Done, awaiting team review (docs/research/voice/phase1-gate.md) |
| V01 | Mic recording (Mac) | Works; noise floor -38 dBFS (room noisy), redo in quiet room |
| V02 | Speaker output (Mac) | Works (1000 Hz tone heard by mic); redo with fixed volume |
| V03 | Wake word | Automated part done (cost, synthetic); live voice test pending (benchmarks/wake_live.py) |
| V04 | STT comparison | Synthetic-voice results done (docs/research/voice/phase2-results.md); real voice + Hinglish need your recordings |
| V05 | TTS comparison | Speed done; quality rating (blind clips on Desktop) pending |
| V06 | Speak→STT→AI→TTS | Script exists (03), not measured |
| V07 | Offline assistant | Script exists (05), not measured |
| V08 | VAD/noise/interruption | Not started |
| V09 | ESP32 front end | Needs hardware |
Pi / ESP32 steps wait for hardware.
