"""The whole robot (demos/05_offline_assistant.py, as ./run_g1.sh starts it) with recordings instead of a microphone and no sound: wake up, answer, switch off. Real models. Run: .venv/bin/python tests/test_demo_run.py   (about a minute)
Recordings stay local, so it is skipped where they are missing."""
import os, runpy, subprocess, sys, tempfile, threading, time, io, contextlib
from pathlib import Path
os.environ["G1_LIVE_DIR"] = tempfile.mkdtemp()      # never over the real recordings in out/live
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT), str(ROOT/"tests"), str(ROOT/"demos")]
import numpy as np, soundfile as sf, g1voice, test_barge_sim as sim
L = ROOT/"out/live_20270102/listen"; need = [ROOT/"out/wake_phrase/39_pos_normal.wav", L/"05_hi_mic.wav", L/"13_en_mic.wav", L/"11_hi_mic.wav"]
if not all(p.exists() for p in need) or sys.platform != "darwin": print("SKIPPED: recordings missing"); sys.exit(0)
with tempfile.NamedTemporaryFile(suffix=".aiff") as f: subprocess.run(["say", "-v", "Samantha", "-o", f.name, "Turn off."], check=True); off = sim.load(f.name); off = (off/np.abs(off).max()*9000).astype(np.int16)
def pair(p):
    """(echo-cancelled, plain) recording of the same sentence; the plain one is about 30 dB quieter"""
    a = sf.read(p, dtype="int16")[0]; q = Path(str(p).replace("_mic", "_plain")); b = sf.read(q, dtype="int16")[0] if q != p else a; n = max(len(a), len(b)); return np.stack([np.pad(a, (0, n-len(a))), np.pad(b, (0, n-len(b)))], 1)
clips = [pair(p) for p in need] + [np.stack([off, off], 1)]; main = threading.main_thread()
class Mic:
    """Says the next recording once the robot has listened for a second; while he talks it is quiet. raw_between: the same sound, as the plain microphone would give it."""
    guard = 0.0; raw_used = 0
    def __init__(s): s.buf, s.calm, s.log, s.last_t = np.zeros((0, 2), np.int16), 0, [], 0.0
    def start(s): pass
    def flush(s): pass
    def hush(s, tail=0.2): pass
    def read(s): return s.read_t()[1]
    def read_t(s):
        time.sleep(0.03); q = np.random.default_rng().normal(0, 15, 480).astype(np.int16)
        if threading.current_thread() is not main: return time.time(), q
        if not len(s.buf):
            s.calm += 1
            if s.calm > 35 and clips: s.buf, s.calm = clips.pop(0), 0
        f, s.buf = s.buf[:480], s.buf[480:]; f = f if len(f) == 480 else np.stack([q, q//15], 1); s.last_t = time.time(); s.log.append((s.last_t, f[:, 1])); return s.last_t, f[:, 0].copy()
    def raw_between(s, t0, t1): s.raw_used += 1; return np.concatenate([x for t, x in s.log if t0-0.15 <= t <= t1+0.05])
g1voice._MIC = mic = Mic(); g1voice.sd.OutputStream = sim.Out; g1voice.play = lambda *a: None
class Tee(io.StringIO):
    def write(s, x): sys.__stdout__.write(x); return super().write(x)
out = Tee(); sys.argv = ["05_offline_assistant.py", "--lang", "auto", "--mic", "MacBook", "--barge-in", "--echo-cancel", "--anyone", "--brain", "local"]
threading.Timer(150, lambda: (print("FAIL: still running after 150 s"), __import__("os")._exit(1))).start()
with contextlib.redirect_stdout(out):
    try: runpy.run_path(str(ROOT/"demos/05_offline_assistant.py"), run_name="__main__")
    except SystemExit: pass
t = out.getvalue(); bad = 0
for name, ok in (("woke up on 'Hey G1'", "Awake." in t), ("Hindi: the time", "बज" in t.split("समय क्या")[-1]), ("English: no timer", "cannot set timers" in t), ("Hindi: does not walk", "चल नहीं सकता" in t), ("switched off", "Switched off" in t), ("plain microphone used", mic.raw_used > 0)): bad += not ok; print("PASS" if ok else "FAIL", name)
print("ALL PASS" if not bad else f"{bad} FAILED"); sys.stdout.flush(); __import__("os")._exit(1 if bad else 0)
