"""V03 live test with YOUR voice. Run: .venv/bin/python benchmarks/wake_live.py [--word hey_jarvis] [--trials 10] [--talk 90]
Part 1: 10 trials. Each trial: press Enter, hear the beep, say the wake word ONCE within 4 s. Logs detected yes/no and the delay after the beep.
Part 2: false-accept check: talk normally (or read the sentences in benchmarks/datasets/sentences.csv, no wake word!) for --talk seconds.
Writes benchmarks/results/wake_live_<word>.json."""
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np
from g1voice import *
from openwakeword.model import Model
ap = argparse.ArgumentParser(); ap.add_argument("--word", default="hey_jarvis"); ap.add_argument("--trials", type=int, default=10); ap.add_argument("--talk", type=int, default=90); a = ap.parse_args()
TH = 0.5; FR = 1280; m = Model(wakeword_models=[a.word], inference_framework="onnx")
beep = (0.3*32767*np.sin(2*np.pi*880*np.arange(int(SR*0.15))/SR)).astype(np.int16)
def listen(seconds, stop_on_hit=False):
    """returns list of (t_seconds, score) activations (rising edges over TH)"""
    m.reset(); hits, prev, t0 = [], 0.0, time.time()
    with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=FR) as s:
        while time.time()-t0 < seconds:
            d, _ = s.read(FR); sc = m.predict(d[:, 0])[a.word]
            if sc >= TH and prev < TH: hits.append((round(time.time()-t0, 2), round(float(sc), 2)))
            prev = sc
            if stop_on_hit and hits: break
    return hits
res = {"word": a.word, "threshold": TH, "trials": []}
print(f"Wake word: '{a.word.replace('_', ' ')}'. Quiet room, normal distance. {a.trials} trials.")
for i in range(1, a.trials+1):
    input(f"\nTrial {i}/{a.trials}: press Enter, wait for the beep, then say the wake word once... ")
    time.sleep(0.5); sd.play(beep, SR); sd.wait(); h = listen(4, stop_on_hit=True)
    res["trials"].append({"i": i, "detected": bool(h), "delay_s": h[0][0] if h else None, "score": h[0][1] if h else None}); print("  ->", "DETECTED" if h else "missed", h[:1])
det = [t for t in res["trials"] if t["detected"]]; res["true_accept"] = f"{len(det)}/{a.trials}"; res["delay_median_s"] = round(float(np.median([t["delay_s"] for t in det])), 2) if det else None
input(f"\nPart 2: false accepts. Press Enter, then talk normally for {a.talk} s WITHOUT saying the wake word (read sentences, chat, anything)... "); fa = listen(a.talk)
res["false_accepts"] = {"seconds": a.talk, "activations": len(fa), "events": fa, "per_hour": round(len(fa)*3600/a.talk, 1)}
json.dump(res, open(ROOT/f"benchmarks/results/wake_live_{a.word}.json", "w"), indent=1)
print(f"\nRESULT: true accept {res['true_accept']}, median delay {res['delay_median_s']} s, false accepts {len(fa)} in {a.talk} s")
