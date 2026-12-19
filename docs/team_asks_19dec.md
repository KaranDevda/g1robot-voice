# Messages to send today (Sat 19 Dec). Copy into Teams.

## To Tarun (Engineering - Pod or direct)
Hi Tarun, voice side is ready on the Mac (wake word, speech-to-text, text-to-speech). Target for the integrated demo is Sat 26 Dec. I need three things from you:
1. By Mon 21 Dec: a brain endpoint, or a stub, that takes `{"text","lang"}` and returns `{"text","lang"}`. A stub that echoes is fine for now. Formats are in `common/topics.md` in the voice repo.
2. By Wed 23 Dec: the real brain, plus the MQTT broker running on the Pi.
3. API keys (Sarvam, Groq, cloud TTS) if you have them. They are optional; they let me compare with offline.
Right now my reply comes from a small local AI that makes things up, so precise answers depend on your side. Which day can we do the first voice + brain test?

## To Naveen
Hi Naveen, for the 10-step demo I need two things from vision by Thu 24 Dec: scene JSON published at a steady rate (`g1/vision/scene`) and a "person approached" event to start the demo. Voice does not call vision directly; it all goes through Tarun's brain. We will share one Pi, so can we do a combined CPU/RAM test once your model runs on it?

## To the team (hardware)
Can we confirm by Mon 21 Dec: Pi 5/4 with power and SD card, ESP32-S3 with mic and speaker, and a USB headset? Without the Pi on Monday, the Pi runs and the full demo slip past 26 Dec. The Mac demo still works. Phase 1 research also still needs a team review: `docs/research/voice/phase1-gate.md`.
