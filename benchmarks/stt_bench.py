"""V04 STT benchmark. For each model x set: WER (word error rate), latency median/p95 over N runs, real-time factor, RAM of the server.
Usage: .venv/bin/python benchmarks/stt_bench.py --set synth|real [--runs 5] [--models base,small,small.en,large-v3-turbo]
Writes benchmarks/results/stt_<set>.csv and .json. Sets: audio_synth (Piper, clean) or audio_real (your recordings, same ids)."""
import argparse, csv, json, os, statistics as st, subprocess, sys, time, unicodedata, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import psutil, requests, soundfile as sf, numpy as np
from g1voice import WHISPER_BIN, WHISPER_MODELS, MODELS, wav_bytes, SR
D = ROOT/"benchmarks/datasets"; PORT = 8771
MODEL_FILES = {**WHISPER_MODELS, "base": MODELS/"ggml-base-q5_1.bin", "small": MODELS/"ggml-small-q5_1.bin"}
ENGLISH_ONLY = {"small.en"}
def norm(s):
    s = unicodedata.normalize("NFKC", s).lower(); s = re.sub(r"[^\w\s]", " ", s); return s.split()
def wer(ref, hyp):
    r, h = norm(ref), norm(hyp); d = list(range(len(h)+1))
    for i in range(1, len(r)+1):
        prev, d[0] = d[0], i
        for j in range(1, len(h)+1):
            cur = d[j]; d[j] = min(d[j]+1, d[j-1]+1, prev+(r[i-1] != h[j-1])); prev = cur
    return d[len(h)]/max(1, len(r))
def start(model, lang):
    subprocess.run(["pkill", "-f", "whisper-server"]); time.sleep(1)
    p = subprocess.Popen([str(WHISPER_BIN/"whisper-server"), "-m", str(MODEL_FILES[model]), "--port", str(PORT), "-l", lang, "-t", "4", "-nt"],
        env=dict(os.environ, DYLD_LIBRARY_PATH=str(WHISPER_BIN)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            if requests.get(f"http://127.0.0.1:{PORT}/", timeout=1).status_code == 200: return p
        except Exception: time.sleep(0.5)
    raise RuntimeError("server failed")
def stt(a, lang):
    r = requests.post(f"http://127.0.0.1:{PORT}/inference", files={"file": ("a.wav", wav_bytes(a), "audio/wav")},
        data={"response_format": "json", "language": lang, "temperature": "0.0"}, timeout=180); r.raise_for_status(); return r.json().get("text", "").strip()
ap = argparse.ArgumentParser(); ap.add_argument("--set", default="synth"); ap.add_argument("--runs", type=int, default=5)
ap.add_argument("--models", default="base,small,small.en,large-v3-turbo"); ap.add_argument("--langs", default="en,hi,hinglish"); a = ap.parse_args()
folder = D/f"audio_{a.set}"; rows = [r for r in csv.DictReader(open(D/"sentences.csv", encoding="utf-8")) if r["lang"] in a.langs.split(",")]
rows = [r for r in rows if (folder/f"{r['id']}.wav").exists()]
if not rows: sys.exit(f"no audio in {folder}")
out = []
for model in a.models.split(","):
    for lang in sorted({r["lang"] for r in rows}):
        if model in ENGLISH_ONLY and lang != "en": continue
        sub = [r for r in rows if r["lang"] == lang]; wl = "hi" if lang == "hinglish" else lang  # Hinglish: let Whisper treat as Hindi (also try en below)
        for wlang in ([wl, "en"] if lang == "hinglish" and model not in ENGLISH_ONLY else [wl]):
            p = start(model, wlang); proc = psutil.Process(p.pid); ws, lat, rtf, ram = [], [], [], 0
            try:
                stt(sf.read(folder/f"{sub[0]['id']}.wav", dtype="int16")[0], wlang)  # warm-up
                for r in sub:
                    audio, _ = sf.read(folder/f"{r['id']}.wav", dtype="int16"); secs = len(audio)/SR; ts = []
                    for _ in range(a.runs):
                        t0 = time.perf_counter(); hyp = stt(audio, wlang); ts.append(time.perf_counter()-t0)
                    ram = max(ram, proc.memory_info().rss/1e6); ws.append(wer(r["text"], hyp)); lat.append(st.median(ts)); rtf.append(st.median(ts)/secs)
                    out.append({"set": a.set, "model": model, "lang": lang, "whisper_lang": wlang, "id": r["id"], "ref": r["text"], "hyp": hyp, "wer": round(ws[-1], 3), "lat_s": round(lat[-1], 3)})
            finally: p.terminate()
            q = sorted(lat); p95 = q[min(len(q)-1, int(0.95*len(q)))]
            print(f"{model:15} {lang:9} (whisper -l {wlang}) n={len(sub):2}  WER {100*st.mean(ws):5.1f}%  lat median {st.median(lat):.2f}s p95 {p95:.2f}s  RTF {st.median(rtf):.2f}  RAM {ram:.0f} MB", flush=True)
            out.append({"summary": True, "set": a.set, "model": model, "lang": lang, "whisper_lang": wlang, "n": len(sub), "wer_pct": round(100*st.mean(ws), 1),
                        "lat_median_s": round(st.median(lat), 3), "lat_p95_s": round(p95, 3), "rtf_median": round(st.median(rtf), 3), "ram_mb": round(ram)})
res = ROOT/"benchmarks/results"; res.mkdir(exist_ok=True); json.dump(out, open(res/f"stt_{a.set}.json", "w"), ensure_ascii=False, indent=1)
with open(res/f"stt_{a.set}_summary.csv", "w", newline="") as f:
    s = [o for o in out if o.get("summary")]; w = csv.DictWriter(f, fieldnames=list(s[0])); w.writeheader(); w.writerows(s)
subprocess.run(["pkill", "-f", "whisper-server"]); print("saved benchmarks/results/")
