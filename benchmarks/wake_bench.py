"""V03 automated part: openWakeWord (onnx) compute cost, synthetic-positive detection, and false accepts on non-wake speech.
Run: .venv/bin/python benchmarks/wake_bench.py   -> benchmarks/results/wake_auto.json
- CPU / latency: per 80 ms frame processing time over 60 s of audio (your real recordings looped)
- Synthetic positives: Piper says each wake phrase (clean voice: upper bound, NOT a real-voice rate)
- False accepts: the 60 real sentence recordings (no wake words in them) -> activations at threshold 0.5, scaled to per hour"""
import glob, json, statistics as st, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf, psutil
from openwakeword.model import Model
from g1voice import tts, SR
NAMES = ["alexa", "hey_jarvis", "hey_mycroft"]; PHRASE = {"alexa": "Alexa", "hey_jarvis": "Hey Jarvis", "hey_mycroft": "Hey Mycroft"}; TH = 0.5; FR = 1280
def run(m, audio, ts=None):
    """returns per-frame max score per model and per-frame times"""
    sc = {n: [] for n in NAMES}; tf = []
    for i in range(0, len(audio)-FR+1, FR):
        t0 = time.perf_counter(); out = m.predict(audio[i:i+FR]); tf.append(time.perf_counter()-t0)
        for n in NAMES: sc[n].append(out.get(n, 0.0))
    return sc, tf
res = {"threshold": TH}
real = [sf.read(f, dtype="int16")[0] for f in sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_realfirst/*.wav")))]
neg = np.concatenate([np.concatenate([a, np.zeros(SR//2, np.int16)]) for a in real]); neg_h = len(neg)/SR/3600
# cost
m = Model(wakeword_models=list(NAMES), inference_framework="onnx"); proc = psutil.Process(); c0 = time.process_time(); w0 = time.time()
loop = np.tile(neg, int(np.ceil(60*SR/len(neg))))[:60*SR]; sc, tf = run(m, loop)
res["cost"] = {"models": 3, "frame_ms_median": round(1000*st.median(tf), 2), "frame_ms_p95": round(1000*sorted(tf)[int(.95*len(tf))], 2),
               "cpu_pct_of_one_core_realtime": round(100*(time.process_time()-c0)/60*0+100*sum(tf)/60, 2), "ram_mb": round(proc.memory_info().rss/1e6)}
# false accepts on real non-wake speech (fresh model state)
m = Model(wakeword_models=list(NAMES), inference_framework="onnx"); sc, _ = run(m, neg)
fa = {}
for n in NAMES:
    s = np.array(sc[n]); ev = int(np.sum((s[1:] >= TH) & (s[:-1] < TH))) + int(s[0] >= TH); fa[n] = {"activations": ev, "per_hour": round(ev/neg_h, 1), "max_score": round(float(s.max()), 3)}
res["false_accepts"] = {"audio_minutes": round(len(neg)/SR/60, 1), "note": "tiny sample; a real test needs hours", **fa}
# synthetic positives
pos = {}
for n in NAMES:
    hits, delays, best = 0, [], []
    for rep in range(3):
        a, r = tts(PHRASE[n], "en"); a16 = np.interp(np.linspace(0, len(a), int(len(a)*SR/r), endpoint=False), np.arange(len(a)), a).astype(np.int16)
        pad = np.concatenate([np.zeros(SR, np.int16), a16, np.zeros(SR, np.int16)]); m = Model(wakeword_models=list(NAMES), inference_framework="onnx"); sc, _ = run(m, pad)
        s = np.array(sc[n]); best.append(float(s.max()))
        if s.max() >= TH: hits += 1; delays.append(1000*(int(np.argmax(s >= TH))*FR/SR - (SR+len(a16))/SR))
    pos[n] = {"detected": f"{hits}/3", "best_score": round(max(best), 3), "detect_vs_phrase_end_ms": round(st.median(delays)) if delays else None}
res["synthetic_positives"] = pos
json.dump(res, open(ROOT/"benchmarks/results/wake_auto.json", "w"), indent=1); print(json.dumps(res, indent=1))
