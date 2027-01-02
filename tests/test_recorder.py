"""The recorder, without a microphone: recorded clips are fed to it as if they came from the microphone. Run: .venv/bin/python tests/test_recorder.py   (a few seconds)
2 Jan: on 22 Dec a mouse click opened the recording of 'बत्ती जलाओ', 0.7 s of quiet closed it again just as the sentence began, and 'But' was heard."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf, g1voice
SR, B = 16000, 480; rng = np.random.default_rng(0)
class Mic:
    def __init__(s, x): s.x, s.i = x, 0
    def read(s):
        f = s.x[s.i*B:(s.i+1)*B]; s.i += 1
        return f if len(f) == B else rng.normal(0, 20, B).astype(np.int16)
def rec(*parts, **k):
    g1voice._MIC = m = Mic(np.concatenate(parts).astype(np.int16)); a = g1voice.record_until_silence(silence_ms=450, **k); return a, m.i*B/SR
q = lambda sec: rng.normal(0, 20, int(SR*sec))
d = ROOT/"benchmarks/datasets/audio_real_17dec_preroll450"; clip = lambda n: sf.read(d/f"{n}.wav", dtype="int16")[0]
voice = clip("hi05"); lv = np.array([np.abs(voice[i:i+B]).max() for i in range(0, len(voice)-B, B)]); on = np.flatnonzero(lv > 1500); voice = voice[max(0, on[0]-3)*B:(on[-1]+4)*B]      # the sentence without the quiet around it
cough = voice[2*B:7*B]                                                            # 0.15 s of voice-like sound: what a click or a cough looks like to the detector
bad = 0
def check(name, ok, info=""):
    global bad; bad += not ok; print("PASS" if ok else "FAIL", name, info)
has = lambda a: a is not None and len(a) >= len(voice) and np.abs(np.correlate(a.astype(float)[::4], voice.astype(float)[::4], "valid")).max() > 0.9*np.sum(voice.astype(float)[::4]**2)
for gap in (0.3, 0.42, 0.45, 0.5, 0.8):
    a, _ = rec(q(1), cough, q(gap), voice, q(2)); check(f"a click, {gap} s of quiet, then the sentence: all of it is recorded", has(a), f"({0 if a is None else len(a)/SR:.2f} s)")
a, t = rec(q(1), voice, q(3)); check("one sentence: recorded whole, closed 0.45 s after the last word", has(a) and t < 1 + len(voice)/SR + 0.75, f"(closed after {t - 1 - len(voice)/SR:.2f} s)")
for gap in (0.36, 0.42, 0.45):
    a, _ = rec(q(1), voice, q(gap), voice, q(2)); check(f"the second half starts {gap} s after the first: kept", a is not None and len(a) > 1.9*len(voice), f"({0 if a is None else len(a)/SR:.2f} s)")
print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(1 if bad else 0)
