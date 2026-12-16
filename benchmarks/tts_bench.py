"""V05 TTS benchmark. Usage: <python> benchmarks/tts_bench.py piper|kokoro
Per engine x language: synth time, audio length, real-time factor (RTF = synth/audio), time-to-first-audio on a one-sentence input, RAM.
Writes benchmarks/results/tts_<engine>.json and sample wavs to benchmarks/results/tts_samples/<engine>_<lang>_<n>.wav. piper: project venv. kokoro: needs kokoro-onnx."""
import csv, json, statistics as st, sys, time
from pathlib import Path
import numpy as np, psutil, soundfile as sf
ROOT = Path(__file__).resolve().parent.parent; OUT = ROOT/"benchmarks/results"; (OUT/"tts_samples").mkdir(parents=True, exist_ok=True)
eng = sys.argv[1]; RUNS = 3
rows = [r for r in csv.DictReader(open(ROOT/"benchmarks/datasets/sentences.csv", encoding="utf-8")) if r["lang"] in ("en", "hi")]
pick = {"en": [r for r in rows if r["lang"] == "en"][:8], "hi": [r for r in rows if r["lang"] == "hi"][:8]}
proc = psutil.Process()
if eng == "piper":
    from piper import PiperVoice
    cfg = {"en": ("en_US-lessac-medium", "lessac"), "hi": ("hi_IN-pratham-medium", "pratham")}
    voices = {l: PiperVoice.load(str(ROOT/"models"/f"{n}.onnx")) for l, (n, _) in cfg.items()}
    def synth(text, lang):
        ch = list(voices[lang].synthesize(text)); a = np.concatenate([np.frombuffer(c.audio_int16_bytes, dtype=np.int16) for c in ch]); return a.astype(np.float32)/32768, ch[0].sample_rate
    def first_audio(text, lang):
        t0 = time.perf_counter(); next(iter(voices[lang].synthesize(text))); return time.perf_counter()-t0
    names = {l: v for l, (_, v) in cfg.items()}
else:
    from kokoro_onnx import Kokoro
    M = "/Users/karan/Downloads/voiceai/.local/models/"; k = Kokoro(M+"kokoro-v1.0.onnx", M+"voices-v1.0.bin")
    cfg = {"en": ("af_heart", "en-us"), "hi": ("hf_alpha", "hi")}
    def synth(text, lang): return k.create(text, voice=cfg[lang][0], speed=1.0, lang=cfg[lang][1])
    def first_audio(text, lang): t0 = time.perf_counter(); synth(text, lang); return time.perf_counter()-t0
    names = {l: v for l, (v, _) in cfg.items()}
res = []
for lang in ("en", "hi"):
    synth("warm up", lang) if lang == "en" else synth("नमस्ते", lang)
    rtf, ttfa, secs = [], [], []
    for i, r in enumerate(pick[lang], 1):
        ts = []
        for _ in range(RUNS):
            t0 = time.perf_counter(); a, sr = synth(r["text"], lang); ts.append(time.perf_counter()-t0)
        dur = len(a)/sr; rtf.append(st.median(ts)/dur); secs.append(dur); ttfa.append(min(first_audio(r["text"], lang) for _ in range(RUNS)))
        sf.write(OUT/"tts_samples"/f"{eng}_{lang}_{i:02d}.wav", a, sr)
    q = sorted(ttfa)
    res.append({"engine": eng, "voice": names[lang], "lang": lang, "n": len(pick[lang]), "rtf_median": round(st.median(rtf), 3), "ttfa_median_s": round(st.median(ttfa), 3),
                "ttfa_p95_s": round(q[min(len(q)-1, int(.95*len(q)))], 3), "mean_audio_s": round(st.mean(secs), 2), "ram_mb": round(proc.memory_info().rss/1e6)})
    print(res[-1], flush=True)
json.dump(res, open(OUT/f"tts_{eng}.json", "w"), indent=1)
