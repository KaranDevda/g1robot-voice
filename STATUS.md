# G1 Voice – Status board (Karan)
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
Pi / ESP32 steps wait for hardware.
