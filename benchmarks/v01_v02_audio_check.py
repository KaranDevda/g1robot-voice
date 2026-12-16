"""V01 + V02 measured: mic noise floor (3 s of silence), then speaker output captured back through the mic (tone + Piper speech).
Keep the room quiet during the first 3 s. Writes benchmarks/results/v01_v02.json."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from g1voice import *
res = {}
print("V01: stay quiet for 3 s..."); a = record(3); res["v01"] = {"device": sd.query_devices(kind="input")["name"], "noise_floor_dbfs": round(float(level_db(a)), 1),
    "peak_dbfs": round(float(20*np.log10(max(1, abs(a).max())/32768)), 1), "clipping": bool(abs(a).max() >= 32767)}
save_wav(ROOT/"out/v01_noise.wav", a); print(res["v01"])
def loop(sig, rate, secs):
    rec = sd.playrec(sig, samplerate=rate, channels=1, dtype="int16"); sd.wait(); return rec[:, 0]
t = np.arange(int(SR*1.0))/SR; tone = (0.4*32767*np.sin(2*np.pi*1000*t)).astype(np.int16)
sd.default.samplerate = SR; sd.default.channels = 1
pad = np.concatenate([np.zeros(SR//2, np.int16), tone, np.zeros(SR//2, np.int16)]); rec = loop(pad, SR, 2)
seg = rec[SR//2:SR//2+SR]; fl = res["v01"]["noise_floor_dbfs"]
spec = np.abs(np.fft.rfft(seg.astype(float))); peak_hz = float(np.argmax(spec)*SR/len(seg))
res["v02_tone"] = {"heard_level_dbfs": round(float(level_db(seg)), 1), "snr_db": round(float(level_db(seg)) - fl, 1),
    "peak_hz": round(peak_hz)}
print(res["v02_tone"])
sp, r = tts("Hello, I am G1. Speaker test.", "en"); sp16 = np.interp(np.linspace(0, len(sp), int(len(sp)*SR/r), endpoint=False), np.arange(len(sp)), sp).astype(np.int16)
rec2 = loop(sp16, SR, len(sp16)/SR); save_wav(ROOT/"out/v02_speech_loopback.wav", rec2)
res["v02_speech"] = {"heard_level_dbfs": round(float(level_db(rec2)), 1), "snr_db": round(float(level_db(rec2)) - fl, 1), "clipping": bool(abs(rec2).max() >= 32767)}
print(res["v02_speech"]); json.dump(res, open(ROOT/"benchmarks/results/v01_v02.json", "w"), indent=1)
