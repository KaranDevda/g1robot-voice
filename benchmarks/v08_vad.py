"""V08 automated: voice-activity detection (VAD) in noise, end-of-speech errors, and barge-in (user interrupts the robot) -- simulated on your recorded clips.
Detectors: WebRTC VAD (aggressiveness 0-3, what the recorder uses) and Silero VAD (the model bundled with openWakeWord), 30 ms frames.
Part A  noise only         -> false starts per minute (would the recorder start 'listening' to a fan?)
Part B  speech + noise     -> onset delay / clipped start, missed phrase, end-of-speech delay, never-ends (recorder rule: stop after 900 ms silence)
Part C  robot talking      -> echo of the robot's own voice in the mic: false barge-in rate, and latency when the user really interrupts
All noise is synthetic or the 3 s room recording (out/v01_noise.wav, looped); nothing here uses a real TV/fan recording or a real speaker-to-mic path.
Run: .venv/bin/python benchmarks/v08_vad.py [warmup_frames=5]   -> benchmarks/results/v08_vad.json (warmup 0 -> v08_vad_noguard.json)"""
import json, statistics as st, sys, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf, webrtcvad
from scipy.signal import resample_poly, lfilter
from openwakeword.vad import VAD as Silero
WARM = int(sys.argv[1]) if len(sys.argv) > 1 else 5  # frames (30 ms each) ignored at the start of every stream: WebRTC flags the first 3-4 frames of any input as speech
SR, FR = 16000, 480; FMS = 30; rng = np.random.default_rng(8)
D = ROOT / "benchmarks/datasets/audio_realfirst"; clips = {}
for f in sorted(D.glob("*.wav")): clips[f.stem] = sf.read(f, dtype="int16")[0].astype(np.float64)

def rms_db(x): return 20 * np.log10(max(1e-9, np.sqrt(np.mean(np.square(x)))) / 32768)
def set_rms(x, db): return x * (10 ** (db / 20) * 32768 / max(1e-9, np.sqrt(np.mean(np.square(x)))))
def to_i16(x): return np.clip(x, -32768, 32767).astype(np.int16)
room_src = sf.read(ROOT / "out/v01_noise.wav", dtype="int16")[0].astype(np.float64)

def noise(kind, n, db):
    if kind == "fan": b = lfilter([1], [1, -0.98], rng.standard_normal(n)); x = b / np.std(b) + 0.5 * np.sin(2 * np.pi * 120 * np.arange(n) / SR)  # brown noise + 120 Hz hum
    elif kind == "hiss": x = rng.standard_normal(n)
    elif kind == "room": x = np.roll(np.resize(room_src, n), int(rng.integers(len(room_src))))
    elif kind == "tv":  # three overlapping talkers from the clip set, as speech-like background
        x = np.zeros(n)
        for _ in range(3):
            tk = np.concatenate([clips[k] for k in rng.choice(list(clips), 6, replace=False)]); x += np.roll(np.resize(tk, n), int(rng.integers(n)))
    return set_rms(x, db)

# ---- detectors: audio (int16) -> per-frame bool ----------------------------
def frames(a): n = len(a) // FR; return a[:n * FR].reshape(n, FR)
def flags(a, det):
    fl = _flags(a, det); fl[:WARM] = False; return fl
def _flags(a, det):
    fr = frames(a)
    if det.startswith("webrtc"):
        v = webrtcvad.Vad(int(det[-1])); return np.array([v.is_speech(f.tobytes(), SR) for f in fr])
    thr = float(det.split("_")[1]); s = Silero(); s.reset_states(); return np.array([s.predict(f, FR) > thr for f in fr])
DETS = ["webrtc_0", "webrtc_1", "webrtc_2", "webrtc_3", "silero_0.5", "silero_0.7"]

def events(fl, min_run=1, gap=30):
    """Recorder starts when min_run consecutive speech frames are seen, stops after `gap` frames (900 ms) of silence, then re-arms. Returns list of (start, stop) frame indexes."""
    out, i, n = [], 0, len(fl)
    while i < n:
        if fl[i:i + min_run].all() and i + min_run <= n:
            s, quiet, j = i, 0, i
            while j < n:
                quiet = 0 if fl[j] else quiet + 1
                if quiet >= gap: break
                j += 1
            out.append((s, j if quiet >= gap else None)); i = j + 1
        else: i += 1
    return out

# ================= Part A: noise only =================
A = {}; SECS = 30
for kind, levels in (("room", (-40, -30)), ("fan", (-45, -35, -25)), ("hiss", (-45, -35, -25)), ("tv", (-35, -25))):
    for db in levels:
        a = to_i16(noise(kind, SECS * SR, db)); row = {}
        for det in DETS:
            fl = flags(a, det); row[det] = {"speech_frames_pct": round(100 * fl.mean(), 1), "starts_per_min_1frame": round(len(events(fl, 1)) * 60 / SECS, 1), "starts_per_min_5frames": round(len(events(fl, 5)) * 60 / SECS, 1)}
        A[f"{kind}@{db}dBFS"] = row; print("A", kind, db, {d: row[d]["starts_per_min_1frame"] for d in DETS}, flush=True)

# ================= Part B: speech + noise =================
def truth(x):
    e = np.array([np.sqrt(np.mean(f ** 2)) for f in frames(x)]); idx = np.where(e > e.max() * 10 ** (-35 / 20))[0]; return idx[0], idx[-1] + 1
B = {d: {} for d in DETS}; LEAD, TAIL = 33, 133  # 1 s of noise before, 4 s after
SNRS = (20, 10, 5, 0); KINDS = ("room", "fan", "hiss", "tv"); trials = list(clips)
for kind in KINDS:
    for snr in SNRS:
        res = {d: [] for d in DETS}
        for cid in trials:
            sp = set_rms(clips[cid], -26); ts, te = truth(sp); n = (LEAD + len(sp) // FR + TAIL) * FR
            nz = noise(kind, n, -26 - snr); mix = nz.copy(); mix[LEAD * FR: LEAD * FR + len(sp)] += sp; a = to_i16(mix)
            for det in DETS:
                fl = flags(a, det); ev = events(fl, 1); T0, T1 = LEAD + ts, LEAD + te
                if not ev: res[det].append(("missed", None)); continue
                s, e = ev[0]
                if e is not None and e < T0: res[det].append(("missed", None)); continue  # false start in the lead noise, recorder stopped before the phrase
                if s < T0: delay_ms = 0                                                    # started early: nothing clipped
                else: delay_ms = (s - T0) * FMS
                if s >= T0 and delay_ms > 450: res[det].append(("clipped", delay_ms)); continue  # beyond the 450 ms pre-roll
                if e is None: res[det].append(("noend", delay_ms)); continue
                res[det].append(("ok", delay_ms, (e - T1) * FMS - 900))  # extra wait beyond the ideal 900 ms
        for det in DETS:
            r = res[det]; ok = [x for x in r if x[0] == "ok"]
            B[det][f"{kind}@{snr}dB"] = {"ok_pct": round(100 * len(ok) / len(r)), **{k: round(100 * sum(x[0] == k for x in r) / len(r)) for k in ("clipped", "missed", "noend")},
                                          "onset_delay_ms_median": int(st.median(x[1] for x in ok)) if ok else None, "end_extra_ms_median": int(st.median(x[2] for x in ok)) if ok else None}
        print("B", kind, snr, {d: B[d][f"{kind}@{snr}dB"]["ok_pct"] for d in DETS}, flush=True)

# ================= Part C: barge-in while the robot talks =================
def load_reply(path):
    x, sr = sf.read(path, dtype="float64"); return resample_poly(x, SR, sr) * 32768 if sr != SR else x * 32768
import g1voice as g
replies = [load_reply(ROOT / "out/speak_en.wav"), load_reply(ROOT / "out/speak_hi.wav")]
for t, l in (("The light is on in the living room. Can I help you with anything else?", "en"), ("I can hear you clearly. Please tell me what you would like me to do next.", "en"),
             ("मैं आपकी मदद के लिए यहाँ हूँ। आप मुझसे कुछ भी पूछ सकते हैं।", "hi"), ("कमरे की बत्ती अब बंद है। क्या मैं और कुछ कर सकता हूँ?", "hi")):
    s, r = g.tts(t, l); replies.append(resample_poly(s.astype(np.float64), SR, r))
ONSET = 33  # user starts talking 1 s into the reply
C = {}; en_users = [k for k in clips if k.startswith("en")][:12]
for echo_db in (-40, -30, -20):
    gain = None
    for det in ("webrtc_2", "webrtc_3", "silero_0.5", "silero_0.7"):
        for mode in ("plain", "ref_gated"):
            false_cnt = {1: 0, 3: 0, 5: 0}; ok_cnt = {1: 0, 3: 0, 5: 0}; lat = {1: [], 3: [], 5: []}; nF = nT = 0
            for ri, rep in enumerate(replies):
                echo = set_rms(rep, echo_db); gain = np.sqrt(np.mean(echo ** 2)) / np.sqrt(np.mean(rep ** 2)); ref_fr = frames(to_i16(rep)).astype(np.float64)
                ref_rms = np.sqrt(np.mean(ref_fr ** 2, axis=1)) * gain
                def trig(a):
                    fl = flags(a, det); mr = np.sqrt(np.mean(frames(a).astype(np.float64) ** 2, axis=1))
                    if mode == "ref_gated": m = min(len(fl), len(ref_rms)); fl = fl.copy(); fl[:m] &= mr[:m] > 2.0 * ref_rms[:m] + 30  # mic must exceed expected echo by 6 dB
                    return fl
                a = to_i16(echo + rng.standard_normal(len(echo)) * 20); fl = trig(a); nF += 1
                for N in (1, 3, 5): false_cnt[N] += any(fl[i:i + N].all() for i in range(len(fl) - N + 1))
                for cid in en_users[ri * 2: ri * 2 + 2] if ri < 6 else en_users[:2]:
                    sp = set_rms(clips[cid], -26); ts, _ = truth(sp); mix = echo.copy(); st0 = ONSET * FR; m = min(len(sp), len(mix) - st0)
                    if m <= 0: continue
                    mix[st0: st0 + m] += sp[:m]; fl = trig(to_i16(mix + rng.standard_normal(len(mix)) * 20)); nT += 1; speech_at = ONSET + ts
                    for N in (1, 3, 5):
                        pre = any(fl[i:i + N].all() for i in range(max(0, speech_at - N + 1)))                      # trigger before the user spoke = false barge-in
                        hit = next((i for i in range(speech_at, len(fl) - N + 1) if fl[i:i + N].all()), None)
                        if not pre and hit is not None: ok_cnt[N] += 1; lat[N].append((hit + N - 1 - speech_at + 1) * FMS)
            C[f"echo{echo_db}dBFS|{det}|{mode}"] = {f"N{N}": {"false_barge_in_pct": round(100 * false_cnt[N] / nF), "barge_in_success_pct": round(100 * ok_cnt[N] / nT), "latency_ms_median": int(st.median(lat[N])) if lat[N] else None} for N in (1, 3, 5)}
        print("C", echo_db, det, {m: C[f"echo{echo_db}dBFS|{det}|{m}"]["N3"]["false_barge_in_pct"] for m in ("plain", "ref_gated")}, flush=True)
json.dump({"A_noise_only": A, "B_speech_in_noise": B, "C_barge_in": C, "warmup_frames_ignored": WARM, "notes": "user speech set to -26 dBFS RMS; echo level is RMS of the robot's own voice as heard by the mic"}, open(ROOT / ("benchmarks/results/v08_vad.json" if WARM else "benchmarks/results/v08_vad_noguard.json"), "w"), indent=1)
