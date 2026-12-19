"""Speaker verification: is this Karan's voice? Small ONNX model (5.7 MB, resemblyzer d-vector network exported by scripts/export_speaker_onnx.py).
Runtime needs only onnxruntime + numpy + webrtcvad: no PyTorch, so it fits a Raspberry Pi 4.
Enroll once: .venv/bin/python scripts/enroll_voice.py   -> models/voiceprint.npy (a voice fingerprint, private: not committed, see .gitignore)
verify(int16 16 kHz audio) -> (is_me, score). Score = cosine similarity to the enrolled voiceprint (1.0 = identical)."""
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent; MODELS = ROOT/"models"
PRINT = MODELS/"voiceprint.npy"; THRESHOLD_FILE = MODELS/"voiceprint_threshold.txt"
SR, N_FFT, HOP, PARTIAL = 16000, 400, 160, 160       # 25 ms window, 10 ms step, 1.6 s per piece (same as the exported network)
_sess = []; _mel = []
def _session():
    if not _sess:
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = 2
        _sess.append(ort.InferenceSession(str(MODELS/"speaker_encoder.onnx"), o, providers=["CPUExecutionProvider"])); _mel.append(np.load(MODELS/"speaker_mel40.npy"))
    return _sess[0]
def _preprocess(x):
    """float wav in [-1, 1]: raise quiet audio to -30 dBFS, then drop long silences (webrtcvad, as resemblyzer does)."""
    rms = np.sqrt(np.mean(x**2)) if len(x) else 0.0
    if rms > 1e-6:
        gain_db = -30 - 20*np.log10(rms)
        if gain_db > 0: x = np.clip(x*10**(gain_db/20), -1, 1)           # only ever louder, like resemblyzer
    import webrtcvad
    vad = webrtcvad.Vad(3); w = 480; n = len(x)//w*w
    if n == 0: return x
    pcm = (x[:n]*32767).astype(np.int16); flags = np.array([vad.is_speech(pcm[i:i+w].tobytes(), SR) for i in range(0, n, w)], dtype=float)
    smooth = np.convolve(np.pad(flags, (4, 3), mode="constant"), np.ones(8)/8, mode="valid")[:len(flags)] > 0.5
    keep = np.convolve(np.pad(smooth.astype(float), 6), np.ones(13), mode="valid") > 0     # widen by 6 windows each side (same length as smooth, also for clips shorter than 13 windows)
    mask = np.repeat(keep, w)
    return np.concatenate([x[:n][mask], x[n:]]) if mask.any() else x
def _mels(x):
    pad = N_FFT//2; xp = np.pad(x, (pad, pad), mode="reflect"); win = np.hanning(N_FFT+1)[:-1].astype(np.float32)   # periodic Hann, like librosa
    nf = 1 + (len(xp)-N_FFT)//HOP; idx = np.arange(N_FFT)[None, :] + HOP*np.arange(nf)[:, None]
    spec = np.abs(np.fft.rfft(xp[idx]*win, axis=1))**2
    return (spec @ _mel[0].T).astype(np.float32)                                     # (frames, 40), power mel (no log), as resemblyzer
def embed(audio_int16):
    sess = _session(); x = audio_int16.astype(np.float32)/32768.0
    if len(x) < 4000: x = np.pad(x, (0, 4000-len(x)))
    voiced = _preprocess(x); x = voiced if len(voiced) >= 8000 else x                # too little left after trimming: use the clip as is
    m = _mels(x)
    if len(m) < PARTIAL: m = np.pad(m, ((0, PARTIAL-len(m)), (0, 0)))
    starts = list(range(0, len(m)-PARTIAL+1, 80)); starts += [len(m)-PARTIAL] if starts[-1] != len(m)-PARTIAL else []
    e = sess.run(None, {"mels": np.stack([m[s:s+PARTIAL] for s in starts])})[0]; e = e.mean(0)
    return e/np.linalg.norm(e)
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
