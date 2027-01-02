"""Talking over G1, without a microphone, a loudspeaker or any sound: both are simulated in real time, everything else is the real code (voice detector, speaker check, fade-out).
Karan's recorded clips and, on a Mac, computer voices (English and Hindi) cut in one second after he starts to speak. Checked: that Karan can always stop him and, with --anyone, everybody can (Ralph's voice never could: it matched the voiceprint at 0.40, and 0.42 was asked of everyone),
how fast, and that his own leftover echo, a click or a fan does not stop him. Run: .venv/bin/python tests/test_barge_sim.py   (about a minute; SHARD=0/3 runs every third case)"""
import glob, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf
import g1voice, speaker
from scipy.signal import resample_poly
SR, B = 16000, 480
REAL = ROOT/"benchmarks/datasets/audio_real_17dec_preroll450"

class Out:
    """The loudspeaker: asks for 20 ms of sound every 20 ms and throws it away."""
    def __init__(s, callback=None, blocksize=480, **k): s.cb, s.n, s.on = callback, blocksize, False
    def start(s): s.on = True; threading.Thread(target=s.run, daemon=True).start()
    def run(s):
        t = time.perf_counter()
        while s.on:
            o = np.zeros((s.n, 1), np.int16); s.cb(o, s.n, None, None); PLAYED.append((t, resample_poly(o[:, 0].astype(float), 2, 3))); t += 0.02; time.sleep(max(0, t-time.perf_counter()))
    def stop(s): s.on = False
    close = stop
PLAYED = []      # (time, what he really played, volume changes included, at 16 kHz)
def leak(t0, t1, gain, late=0.15):
    """His own voice as the microphone hears it between t0 and t1: `late` seconds after it was played."""
    x = np.zeros(int(round((t1-t0)*SR)))
    for t, b in PLAYED[-40:]:
        i = int(round((t + late - t0)*SR)); a, e = max(0, i), min(len(x), i+len(b))
        if a < e: x[a:e] += b[a-i:e-i]
    return x*gain
class Mic:
    """The microphone: a quiet room plus `sound` from AT seconds after he started to speak, 30 ms at a time."""
    guard = 0.0
    def __init__(s, sound, leaks=()): s.x, s.i, s.t, s.leaks = sound, 0, None, leaks
    def start(s): s.t = s.t or time.perf_counter()
    def flush(s): pass
    def hush(s, tail=0.2): pass
    def read(s):
        s.i += 1; time.sleep(max(0, s.t + s.i*B/SR - time.perf_counter())); f = s.x[(s.i-1)*B:s.i*B]
        f = np.pad(f, (0, B-len(f))).astype(float); now = s.i*B/SR
        for a, e, gain in s.leaks:
            if a <= now < e: f += leak(s.t + now - B/SR, s.t + now, gain)
        return np.clip(f, -32768, 32767).astype(np.int16)
AT = 1.0
room = lambda sec: np.random.default_rng(1).normal(0, 40, int(SR*sec))
def load(p):
    x, r = sf.read(p, dtype="float64"); x = x if x.ndim == 1 else x[:, 0]
    return resample_poly(x, SR, r) if r != SR else x
def trim(x, pk=0.25):      # from the first sound on, so AT is the moment the voice starts
    x = x/np.abs(x).max(); return x[np.argmax(np.abs(x) > 0.05):][:int(1.8*SR)]*pk*32767
def trial(sound, anyone):
    leaks = ()
    if isinstance(sound, tuple): sound, leaks = np.zeros(10), sound
    PLAYED.clear(); bg = room(3.2); n = int(AT*SR); s = sound[:len(bg)-n]; bg[n:n+len(s)] += s
    g1voice._MIC = Mic(bg, leaks); g1voice._ECHO.pop("barge_scores", None)
    done, pre, _, _ = g1voice._speak_plain(iter(["x"]), None, threading.Event(), barge=True, anyone=anyone)
    return done, (g1voice._MIC.i*B/SR - AT)*1000, (g1voice._ECHO.get("barge_scores") or [(None,)])[-1][0]
HIS = resample_poly(load(ROOT/"out/speak_en.wav"), 3, 2); HIS = (HIS/np.abs(HIS).max()*9000).astype(np.int16)
g1voice.sd.OutputStream = Out; g1voice.tts_stream = lambda text, lang="en": iter([np.tile(HIS, 3)[:24000*3]])

def cases():
    """(who, what, sound, with --anyone?, must he stop?)"""
    for k in ("en01", "en05", "en09", "en13", "hi01", "hi05", "hi08", "hi12"):
        p = REAL/f"{k}.wav"
        if p.exists() and speaker.load() is not None:
            yield "Karan", k, trim(load(p)), False, True
            yield "Karan", k, trim(load(p)), True, True
    if sys.platform == "darwin":
        for v, words in (("Rishi", "Stop, wait a second."), ("Samantha", "Can you tell me something else?"), ("Daniel", "Stop."), ("Ralph", "Stop."), ("Ralph", "Hang on, I have a question."), ("Lekha", "रुको, एक मिनट।"), ("Lekha", "अभी रुक जाओ।")):
            with tempfile.NamedTemporaryFile(suffix=".aiff") as f: subprocess.run(["say", "-v", v, "-o", f.name, words], check=True); x = trim(load(f.name))
            yield v, words, x, True, True
    t = np.arange(int(1.8*SR)); rng = np.random.default_rng(2); click = np.zeros(SR); click[:240] = rng.normal(0, 9000, 240)
    his = resample_poly(load(ROOT/"out/speak_en.wav"), SR, SR); his = his/np.abs(his).max()
    for name, x in (("his own echo, -40 dB", his*330), ("a click", click), ("a fan", np.cumsum(rng.normal(0, 60, len(t)))*0 + rng.normal(0, 700, len(t)))): yield "nobody", name, x[:int(1.8*SR)], True, False
    # 22 Dec: he stopped by himself in 2 of 3 silent trials; the echo canceller let bursts of his own voice through, one of them as loud as a person
    for name, lk in (("his voice leaks through, loud, 1 s", ((1.0, 2.0, 0.8),)), ("his voice leaks through, quieter, all the time", ((0.3, 3.2, 0.3),)), ("his voice leaks through, three bursts", ((0.6, 0.9, 0.8), (1.5, 1.9, 0.6), (2.3, 2.8, 0.8)))): yield "nobody", name, lk, True, False

if __name__ == "__main__":
    url = f"http://127.0.0.1:{g1voice.PORTS['whisper_en']}/"; mine = not g1voice._up(url)
    if mine:      # a single short word ("Stop.") is checked by the English recogniser
        import atexit; g1voice.ensure_whisper("small.en", "en", port=g1voice.PORTS["whisper_en"]); atexit.register(lambda: subprocess.run(["pkill", "-f", f"whisper-server.*--port {g1voice.PORTS['whisper_en']}"]))
    i, n = map(int, os.environ.get("SHARD", "0/1").split("/")); bad = 0; stops = []
    for who, what, x, anyone, want in list(cases())[i::n]:
        done, ms, sc = trial(x, anyone); ok = done == want; bad += not ok
        if done and want: stops.append(ms)
        print("PASS" if ok else "FAIL", f"{who}: {what}", "| anyone" if anyone else "| only Karan", "|", f"stopped after {ms:.0f} ms" if done else "kept talking", "| match", sc, flush=True)
    if stops: print(f"stopped after: median {np.median(stops):.0f} ms, slowest {max(stops):.0f} ms, {len(stops)} times")
    print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(1 if bad else 0)
