"""V06 automated: the voice loop speech -> STT -> AI -> TTS on recorded real speech (first-burst clips), stage-by-stage timing.
Models (all local, offline): whisper.cpp small.en (EN) / large-v3-turbo (HI), Llama 3.2 3B Q4 via llama-server, Piper (en lessac, hi pratham).
Time from end of speech to first sound = VAD tail (fixed 0.9 s in the recorder) + STT + LLM + TTS time-to-first-chunk.
Run: .venv/bin/python benchmarks/v06_loop.py   -> benchmarks/results/v06_loop.json"""
import json, os, statistics as st, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, requests, soundfile as sf
import g1voice as g
from piper import PiperVoice
PW, PL = 8781, 8782
def start(cmd, url, env=None):
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(600):
        try:
            if requests.get(url, timeout=1).status_code == 200: return p
        except Exception: time.sleep(0.5)
    p.terminate(); raise RuntimeError("server did not start: "+url)
env = dict(os.environ, DYLD_LIBRARY_PATH=str(g.WHISPER_BIN)); procs = []
def whisper(model, lang):
    p = start([str(g.WHISPER_BIN/"whisper-server"), "-m", str(g.WHISPER_MODELS[model]), "--port", str(PW), "-l", lang, "-t", "4", "-nt"], f"http://127.0.0.1:{PW}/", env); procs.append(p); return p
def stt(a, lang):
    r = requests.post(f"http://127.0.0.1:{PW}/inference", files={"file": ("a.wav", g.wav_bytes(a), "audio/wav")}, data={"response_format": "json", "language": lang, "temperature": "0.0"}, timeout=120); return r.json().get("text", "").strip()
SYS = g.SYSTEM
def llm(text):
    r = requests.post(f"http://127.0.0.1:{PL}/v1/chat/completions", json={"model": "local", "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": text}], "max_tokens": 60, "temperature": 0.4}, timeout=60)
    return r.json()["choices"][0]["message"]["content"].strip()
voices = {"en": PiperVoice.load(str(g.MODELS/"en_US-lessac-medium.onnx")), "hi": PiperVoice.load(str(g.MODELS/"hi_IN-pratham-medium.onnx"))}
def tts_first(text, lang):
    t0 = time.perf_counter(); it = iter(voices[lang].synthesize(text)); next(it); first = time.perf_counter()-t0
    n = 1 + sum(1 for _ in it); return first, time.perf_counter()-t0
llama = start(["llama-server", "-m", str(g.LLAMA_MODEL), "--port", str(PL), "-c", "2048", "-ngl", "99"], f"http://127.0.0.1:{PL}/health"); procs.append(llama)
rows = []; D = ROOT/"benchmarks/datasets/audio_realfirst"; VAD_TAIL = 0.9
try:
    for lang, model, ids in (("en", "small.en", [f"en{i:02d}" for i in range(1, 11)]), ("hi", "large-v3-turbo", [f"hi{i:02d}" for i in range(1, 11)])):
        w = whisper(model, lang); stt(sf.read(D/f"{ids[0]}.wav", dtype="int16")[0], lang); llm("hello")
        for i in ids:
            a = sf.read(D/f"{i}.wav", dtype="int16")[0]
            t0 = time.perf_counter(); heard = stt(a, lang); t1 = time.perf_counter(); reply = llm(heard); t2 = time.perf_counter()
            rl = "hi" if g.guess_lang(reply) == "hi" else "en"; first, total = tts_first(reply, rl); t3 = time.perf_counter()
            rows.append({"id": i, "lang": lang, "heard": heard, "reply": reply, "reply_lang": rl, "stt_s": round(t1-t0, 2), "llm_s": round(t2-t1, 2), "tts_first_s": round(first, 3), "tts_total_s": round(total, 2),
                         "end_to_first_sound_s": round(VAD_TAIL+(t1-t0)+(t2-t1)+first, 2), "ok": bool(heard and reply)})
            print(i, rows[-1]["stt_s"], rows[-1]["llm_s"], rows[-1]["tts_first_s"], "->", rows[-1]["end_to_first_sound_s"], "|", heard, "=>", reply[:70], flush=True)
        w.terminate(); procs.remove(w); time.sleep(1)
finally:
    for p in procs: p.terminate()
summ = {}
for lang in ("en", "hi"):
    r = [x for x in rows if x["lang"] == lang]
    if r: summ[lang] = {k: round(st.median(x[k] for x in r), 2) for k in ("stt_s", "llm_s", "tts_first_s", "end_to_first_sound_s")} | {"ok": f"{sum(x['ok'] for x in r)}/{len(r)}", "p95_end_to_first_sound_s": round(sorted(x["end_to_first_sound_s"] for x in r)[int(.95*len(r))-1], 2)}
json.dump({"vad_tail_s": VAD_TAIL, "summary": summ, "rows": rows}, open(ROOT/"benchmarks/results/v06_loop.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(summ, indent=1))
