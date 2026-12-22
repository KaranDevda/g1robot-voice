# Messages to send today (Tue 22 Dec). Copy into Teams.
Remove any line that was already answered since 19 Dec.

## To Tarun
Hi Tarun, quick update from voice: on the Mac the robot now answers English and Hindi by itself, you can talk over it on the laptop speakers, and it has fixed answers for common robot questions. The demo is Sat 26 Dec, and three things from your side are now blocking it:
1. **Brain endpoint or stub** (`{"text","lang"}` in, `{"text","lang"}` out, formats in `common/topics.md`). Even an echo stub lets me test the hand-over. Can you share it by tomorrow (Wed 23 Dec)?
2. **MQTT broker on the Pi**, so voice can send approved commands (light, nod) to the Pico/Arduino side.
3. **An API key (Anthropic, or whatever the team uses)**. The cloud brain is built, but it has never run against a real API. The local 3B model still gets simple Hindi facts wrong about 2 times in 12.

Which day can we do the first voice + brain test together?

## To Naveen
Hi Naveen, voice is ready to start the demo from a vision event. I need the `g1/vision/scene` messages and a "person approached" event by Thu 24 Dec. We share one Pi 4, so can we plan one combined CPU/RAM test as soon as your model runs on it?

## To the team (hardware)
Voice is still waiting on hardware. Can someone confirm dates for:
- **Raspberry Pi 4 (8 GB)** with power and SD card. Every Pi number we have is still an estimate (offline about 4-6 s per reply on a Pi 4).
- **ESP32-S3** with mic and speaker. The server for it is ready and tested with a fake device, but has never run on the real board.
- **Pico 2 W / Arduino**, for the light and nod commands.

If the Pi is not here by Wed 23 Dec, the Pi run will slip past Sat 26 Dec and the demo will be on the Mac.
