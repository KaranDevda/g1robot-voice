"""Speaker verification: is this Karan's voice? (resemblyzer d-vector, runs on CPU, ~30 ms per clip.)
Enroll once: .venv/bin/python scripts/enroll_voice.py   -> models/voiceprint.npy (a voice fingerprint, private: not committed, see .gitignore)
verify(int16 16 kHz audio) -> (is_me, score). Score = cosine similarity to the enrolled voiceprint (1.0 = identical)."""
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent; PRINT = ROOT/"models/voiceprint.npy"; THRESHOLD_FILE = ROOT/"models/voiceprint_threshold.txt"
_enc = []
def _encoder():
    if not _enc:
        import torch; torch.backends.mkldnn.enabled = False    # the mkldnn LSTM fails on this Mac ("could not create a primitive")
        from resemblyzer import VoiceEncoder
        _load = torch.load                                              # the weights file shipped inside the resemblyzer package is in the old torch format:
        torch.load = lambda *a, **k: _load(*a, **{**k, "weights_only": False})   # load only that one file the old way, then restore
        try: _enc.append(VoiceEncoder("cpu", verbose=False))
        finally: torch.load = _load
    return _enc[0]
def embed(audio_int16):
    from resemblyzer import preprocess_wav
    wav = preprocess_wav(audio_int16.astype(np.float32)/32768.0, source_sr=16000)      # trims silence, normalises volume
    if len(wav) < 8000: wav = np.pad(audio_int16.astype(np.float32)/32768.0, (0, max(0, 8000-len(audio_int16))))   # clip under 0.5 s: use as is
    return _encoder().embed_utterance(wav)
def load():
    return np.load(PRINT) if PRINT.exists() else None
def threshold(default=0.75):
    try: return float(THRESHOLD_FILE.read_text())
    except Exception: return default
def verify(audio_int16, vp=None, th=None):
    vp = load() if vp is None else vp
    if vp is None: return True, 1.0                    # nobody enrolled: accept everyone (old behaviour)
    e = embed(audio_int16); s = float(np.dot(e, vp)/(np.linalg.norm(e)*np.linalg.norm(vp)))
    return s >= (threshold() if th is None else th), s
