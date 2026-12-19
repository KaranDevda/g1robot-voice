"""'Hey G1' wake-word detector (trained by scripts/train_wake_g1.py): openWakeWord's pre-trained audio embedding + our small classifier (numpy only at run time).
score(audio) looks at the LAST 2 s of an utterance that just ended and returns 0..1. Used as a gate in g1voice.wait_for_wake_phrase: a segment that does not score above the threshold is
dropped without running Whisper (less CPU, fewer false wake-ups); the text check and the speaker check still follow."""
from pathlib import Path
import numpy as np
_P = Path(__file__).resolve().parent/"models"/"wake_g1.npz"; _M = {}
def available(): return _P.exists()
def _load():
    if not _M:
        from openwakeword.utils import AudioFeatures
        d = np.load(_P); _M.update({k: d[k] for k in d.files}); _M["af"] = AudioFeatures()
    return _M
def threshold(): return float(_load()["th"])
def score(audio):
    m = _load(); w = np.zeros(32000, np.int16); a = np.asarray(audio, dtype=np.int16)[-32000:]; w[32000-len(a):] = a
    f = m["af"].embed_clips(w[None, :], batch_size=1).reshape(1, -1); z = (f - m["mean"]) / m["std"]
    h = np.maximum(0, z @ m["W1"] + m["b1"]); o = h @ m["W2"] + m["b2"]
    return float(1 / (1 + np.exp(-o[0, 0])))
