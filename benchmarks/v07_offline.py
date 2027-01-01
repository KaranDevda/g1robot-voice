"""V07 automated: the offline assistant chain (STT -> local LLM -> Piper) on recorded real speech, with CPU / memory sampling
and a check that no process opens a connection to anything except this Mac (127.0.0.1).
Same models as V06 (whisper.cpp small.en / large-v3-turbo, Llama 3.2 3B Q4, Piper). Not covered: wake word and mic (live demo 05).
Run: .venv/bin/python benchmarks/v07_offline.py   -> benchmarks/results/v07_offline.json"""
import json, os, statistics as st, subprocess, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import psutil, requests, soundfile as sf
import g1voice as g
from piper import PiperVoice
PW, PL = 8781, 8782; VAD_TAIL = 0.9; me = psutil.Process()
env = dict(os.environ, DYLD_LIBRARY_PATH=str(g.WHISPER_BIN)); procs = []

def start(cmd, url, e=None):
    p = subprocess.Popen(cmd, env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(600):
        try:
            if requests.get(url, timeout=1).status_code == 200: procs.append(p); return p
        except Exception: pass
        time.sleep(0.5)      # also after a 'still loading' reply (503), or all the tries are used up in 2 s
    p.terminate(); raise RuntimeError("server did not start: " + url)

class Sampler(threading.Thread):
    """Every 0.2 s: total CPU % (100 = one core) and RSS of this script + the model servers; remembers any non-local connection."""
    def __init__(self): super().__init__(daemon=True); self.cpu, self.rss, self.remote, self.stop = [], [], set(), False
    def run(self):
        ps = lambda: [me] + [psutil.Process(p.pid) for p in procs if p.poll() is None]
        for p in ps(): p.cpu_percent(None)
        while not self.stop:
            time.sleep(0.2); c = r = 0
            for p in ps():
                try:
                    c += p.cpu_percent(None); r += p.memory_info().rss
                    for k in p.net_connections(kind="inet"):
                        if k.raddr and k.raddr.ip not in ("127.0.0.1", "::1"): self.remote.add(f"{p.name()} -> {k.raddr.ip}:{k.raddr.port}")
                except (psutil.Error, OSError): pass
            self.cpu.append(c); self.rss.append(r)

voices = {"en": PiperVoice.load(str(g.MODELS / "en_US-lessac-medium.onnx")), "hi": PiperVoice.load(str(g.MODELS / "hi_IN-pratham-medium.onnx"))}
def stt(a, lang):
    r = requests.post(f"http://127.0.0.1:{PW}/inference", files={"file": ("a.wav", g.wav_bytes(a), "audio/wav")}, data={"response_format": "json", "language": lang, "temperature": "0.0"}, timeout=120)
    return r.json().get("text", "").strip()
def llm(text):
    r = requests.post(f"http://127.0.0.1:{PL}/v1/chat/completions", json={"model": "local", "messages": [{"role": "system", "content": g.SYSTEM}, {"role": "user", "content": text}], "max_tokens": 60, "temperature": 0.4}, timeout=60)
    return r.json()["choices"][0]["message"]["content"].strip()
def tts_first(text, lang):
    t0 = time.perf_counter(); it = iter(voices[lang].synthesize(text)); next(it); return time.perf_counter() - t0

sm = Sampler(); rows = []; D = ROOT / "benchmarks/datasets/audio_realfirst"
try:
    start(["llama-server", "-m", str(g.LLAMA_MODEL), "--port", str(PL), "-c", "2048", "-ngl", "99"], f"http://127.0.0.1:{PL}/health")
    sm.start(); idle0 = len(sm.cpu)
    time.sleep(2); idle_n = len(sm.cpu)  # idle sample: llama loaded, nothing happening
    for lang, model in (("en", "small.en"), ("hi", "large-v3-turbo")):
        w = start([str(g.WHISPER_BIN / "whisper-server"), "-m", str(g.WHISPER_MODELS[model]), "--port", str(PW), "-l", lang, "-t", "4", "-nt"], f"http://127.0.0.1:{PW}/", env)
        a0 = sf.read(D / f"{lang}01.wav", dtype="int16")[0]; stt(a0, lang); llm("hello")  # warm-up
        for i in range(1, 11):
            a = sf.read(D / f"{lang}{i:02d}.wav", dtype="int16")[0]
            c0 = len(sm.cpu); t0 = time.perf_counter(); heard = stt(a, lang); t1 = time.perf_counter(); reply = llm(heard); t2 = time.perf_counter()
            rl = "hi" if g.guess_lang(reply) == "hi" else "en"; first = tts_first(reply, rl); c1 = len(sm.cpu)
            cpu = sm.cpu[c0:c1] or [0]
            rows.append({"id": f"{lang}{i:02d}", "lang": lang, "heard": heard, "reply": reply, "stt_s": round(t1 - t0, 2), "llm_s": round(t2 - t1, 2), "tts_first_s": round(first, 3),
                         "end_to_first_sound_s": round(VAD_TAIL + (t1 - t0) + (t2 - t1) + first, 2), "cpu_avg_pct": round(st.mean(cpu)), "cpu_peak_pct": round(max(cpu)), "ok": bool(heard and reply)})
            print(rows[-1]["id"], rows[-1]["end_to_first_sound_s"], "s  cpu avg/peak", rows[-1]["cpu_avg_pct"], rows[-1]["cpu_peak_pct"], flush=True)
        w.terminate(); procs.remove(w); time.sleep(1)
finally:
    sm.stop = True; time.sleep(0.3)
    for p in procs: p.terminate()
summ = {"machine": "Apple M4, 10 cores, 16 GB", "idle_cpu_pct": round(st.mean(sm.cpu[idle0:idle_n]) if idle_n > idle0 else 0), "peak_ram_gb": round(max(sm.rss) / 2**30, 2),
        "non_local_connections": sorted(sm.remote), "cores_note": "CPU % is summed over cores: 100 = one full core"}
for lang in ("en", "hi"):
    r = [x for x in rows if x["lang"] == lang]
    summ[lang] = {k: round(st.median(x[k] for x in r), 2) for k in ("stt_s", "llm_s", "tts_first_s", "end_to_first_sound_s", "cpu_avg_pct", "cpu_peak_pct")} | {"ok": f"{sum(x['ok'] for x in r)}/{len(r)}"}
json.dump({"summary": summ, "rows": rows}, open(ROOT / "benchmarks/results/v07_offline.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(summ, indent=1))
