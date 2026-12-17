"""V03 extra: is the wake word voice-specific? Other voices (macOS built-in voices + Piper) say 'Hey Jarvis' (should wake), look-alike phrases and long continuous speech (should NOT wake).
Audio goes straight into openWakeWord ('hey_jarvis', onnx) at several thresholds. Run: .venv/bin/python benchmarks/wake_other_voices.py -> benchmarks/results/wake_other_voices.json
Limits: synthetic voices only (no real TV recording, no room acoustics), about 6 minutes of continuous speech (a real false-accept test needs hours)."""
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf
from openwakeword.model import Model
from g1voice import tts, SR
TH = (0.5, 0.7, 0.9); FR = 1280; TMP = Path(tempfile.mkdtemp())
VOICES = ["Daniel", "Karen", "Samantha", "Rishi", "Lekha", "Fred", "Ralph", "Kathy", "Albert"]; RATES = (120, 175, 230)
NEAR = ["Hey Travis", "Hey Davis", "Hey service", "Hey Harvest", "Jarvis", "Hey Jar", "Okay Google", "Hey Mycroft", "Hello Jarvis", "Hey there"]
NEWS = ("The city council met on Tuesday evening to discuss the new budget for roads and public transport. Several members said the plan would reduce travel times, "
        "while others warned that costs could rise. In sport, the home team won by two goals after a late second half rally, and the coach praised the fans for their support. "
        "Weather forecasters expect clear skies across the region this weekend, with temperatures slightly above average. In business news, shares in technology companies "
        "rose as investors reacted to better than expected earnings. A new report says that more people are working from home than before, and that offices are changing their layout. "
        "Scientists announced that a new telescope has captured sharp images of distant galaxies, and they plan to publish the full results next month. Thank you for watching, and good night.")
def say(voice, rate, text):
    f = TMP/f"{voice}_{rate}_{abs(hash(text))%10**6}.wav"; subprocess.run(["say", "-v", voice, "-r", str(rate), "--file-format=WAVE", "--data-format=LEI16@16000", "-o", str(f), text], check=True)
    return sf.read(f, dtype="int16")[0]
def piper(text, speed):
    a, r = tts(text, "en"); return np.interp(np.linspace(0, len(a), int(len(a)*SR/r*speed), endpoint=False), np.linspace(0, len(a), len(a)), a).astype(np.int16)
def scores(audio):
    m = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx"); return np.array([m.predict(audio[i:i+FR])["hey_jarvis"] for i in range(0, len(audio)-FR+1, FR)])
def edges(s, th): return int(np.sum((s[1:] >= th) & (s[:-1] < th))) + int(s[0] >= th)
pad = lambda a: np.concatenate([np.zeros(SR, np.int16), a, np.zeros(SR, np.int16)])
res = {"thresholds": TH}; pos = {th: [0, 0] for th in TH}; per_voice = {}
clips = [(f"{v} {r} wpm", say(v, r, "Hey Jarvis")) for v in VOICES for r in RATES] + [(f"piper x{sp}", piper("Hey Jarvis", sp)) for sp in (0.8, 1.0, 1.25)]
for name, a in clips:
    mx = float(scores(pad(a)).max()); per_voice[name] = round(mx, 3)
    for th in TH: pos[th][0] += mx >= th; pos[th][1] += 1
res["hey_jarvis_other_voices"] = {str(th): f"{pos[th][0]}/{pos[th][1]}" for th in TH}; res["hey_jarvis_best_score_per_voice"] = per_voice
near = {}
for ph in NEAR:
    mxs = [float(scores(pad(say(v, 175, ph))).max()) for v in VOICES]; near[ph] = {"max_score": round(max(mxs), 3), **{f"voices_ge_{th}": sum(x >= th for x in mxs) for th in TH}}
res["look_alike_phrases_9_voices"] = near
long_audio = {v: say(v, 175, NEWS) for v in VOICES}; secs = sum(len(a) for a in long_audio.values())/SR; fa = {str(th): 0 for th in TH}; mxl = 0.0
for v, a in long_audio.items():
    s = scores(a); mxl = max(mxl, float(s.max()))
    for th in TH: fa[str(th)] += edges(s, th)
res["continuous_speech"] = {"minutes": round(secs/60, 1), "wake_ups_by_threshold": fa, "max_score": round(mxl, 3)}
json.dump(res, open(ROOT/"benchmarks/results/wake_other_voices.json", "w"), indent=1); print(json.dumps(res, indent=1))
