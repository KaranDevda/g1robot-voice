# MQTT topics (draft v0, agree by end of W2)
Audio: 16 kHz, 16-bit, mono PCM. Timestamps: UTC epoch ms.
| Topic | Payload |
|---|---|
| g1/voice/wake | {"ts","word","conf"} |
| g1/voice/transcript | {"ts","text","lang":"hi\|en\|hinglish","conf","stt_ms"} |
| g1/voice/speak | {"text","lang","priority":"normal\|interrupt"} |
| g1/voice/state | {"state":"idle\|listening\|thinking\|speaking"} |
| g1/vision/scene | {"ts","persons":[{"id","bbox","dist_m"}],"objects":[{"label","conf"}]} |
| g1/brain/command | {"cmd","args","approved"} |
| g1/system/health | {"node","rssi","uptime"} |
| g1/system/connectivity | {"internet":bool} |
