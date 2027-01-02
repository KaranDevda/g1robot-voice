"""Shared helpers for the G1 voice demos: record, play, speech-to-text, AI, text-to-speech, timing."""
import collections, io, json, os, subprocess, threading, time, wave, urllib.request
from pathlib import Path
import numpy as np
import requests
import sounddevice as sd

ROOT = Path(__file__).parent
MODELS = ROOT / "models"
VOICE_ROOT = Path(os.environ.get("VOICEAI_REPO", "/Users/karan/Downloads/voiceai"))
WHISPER_BIN = VOICE_ROOT / ".local/whisper.cpp/build/bin"
WHISPER_MODELS = {"small.en": VOICE_ROOT / ".local/models/ggml-small.en-q5_1.bin",
                  "large-v3-turbo": VOICE_ROOT / ".local/models/ggml-large-v3-turbo-q5_0.bin",
                  "large-v3": VOICE_ROOT / ".local/models/ggml-large-v3-q5_0.bin"}   # full large-v3: Hindi 2.7 % word errors with the hint prompt vs 10.9 % for turbo (21 Dec, 40 real clips), but ~1.7x slower
LLAMA_MODEL = VOICE_ROOT / ".local/models/Llama-3.2-3B-Instruct-Q4_K_M.gguf"
SR = 16000  # 16 kHz mono 16-bit: what Whisper, openWakeWord, WebRTC VAD and our voice server all want
PORTS = {"whisper": 8767, "llama": 8090, "whisper_hi": 8768, "whisper_en": 8769}
PROFILE = os.environ.get("G1_PROFILE", "mac")     # "mac": big models (Maya voice, 3B brain, Metal GPU).  "pi": small CPU-only models for a Raspberry Pi 5 (6-8 GB): Piper voice, Llama 3.2 1B, Whisper small
if PROFILE == "pi":
    WHISPER_MODELS = {"small.en": ROOT/"models/pi/ggml-small.en-q5_1.bin", "base.en": ROOT/"models/pi/ggml-base.en-q5_1.bin", "small-multi": ROOT/"models/pi/ggml-small-q5_1.bin"}
    LLAMA_MODEL = ROOT/"models/pi/Llama-3.2-1B-Instruct-Q4_K_M.gguf"
    WHISPER_BIN = Path(os.environ.get("WHISPER_BIN", str(Path.home()/"whisper.cpp/build/bin")))   # where whisper.cpp was built on the Pi

# Hint for Whisper: spoken English to a robot, numbers as words (live test heard "I eat one" as "8 one"). Beam search 5 costs about 0.04 s.
_PROMPT_INTRO = "A person talks to a home robot in plain spoken English."
_PROMPT_EXAMPLE = "I eat one apple, move forward two steps."
STT_PROMPT = f"{_PROMPT_INTRO} Numbers and short words are written as words, for example: {_PROMPT_EXAMPLE}"

def is_prompt_echo(text):
    """True when Whisper only repeated its own hint prompt (it does this on short, unclear audio: 17 Dec live test heard 'I eat one apple, move forward two steps.' twice
    and the robot answered it). Only the prompt's two whole sentences count, so a real 'move forward two steps' still passes."""
    import re
    n = lambda t: " ".join(re.sub(r"[^\w\s]", " ", t.lower()).split())
    rest = n(text)
    for sent in (n(_PROMPT_EXAMPLE), n(_PROMPT_INTRO)): rest = rest.replace(sent, " ")
    return bool(n(text)) and not rest.strip()

def log(stage, t0): print(f"   [{stage}: {time.time()-t0:.2f}s]"); return time.time()

# ---- microphone / speaker -------------------------------------------------
def record(seconds, device=None):
    audio = sd.rec(int(seconds*SR), samplerate=SR, channels=1, dtype="int16", device=device); sd.wait()
    return audio[:, 0]

def make_vad(kind="silero", threshold=0.5, aggressiveness=2):
    """Returns f(30 ms int16 frame) -> bool. Silero (neural, bundled with openWakeWord) is the default: in V08 it kept working in fan/hiss/room noise where WebRTC never stopped.
    WebRTC is kept as an option. Always create a fresh one per recording (state is carried between frames)."""
    if kind == "webrtc":
        import webrtcvad; v = webrtcvad.Vad(aggressiveness); return lambda f: v.is_speech(f.tobytes(), SR)
    from openwakeword.vad import VAD
    v = VAD(); return lambda f: v.predict(f, len(f)) > threshold

_REC = {"max_db": -99.0, "early": None}   # loudest 30 ms block of the last recording attempt (to tell 'nobody spoke' from 'the mic gave nothing')
def _starting(frames):
    """True when the last 90 ms are clearly louder than the quiet before them: somebody starts to speak again, although the voice detector has not said so yet."""
    lv = [float(np.sqrt(np.mean(f.astype(np.float32)**2))) for f in frames[-12:]]
    return len(lv) == 12 and min(lv[-2:]) > max(300.0, 4*float(np.median(lv[:-3])))

def record_until_silence(max_s=12, silence_ms=900, start_timeout_s=8, vad="silero", threshold=0.5, warmup_frames=5, aggressiveness=2, prefix=None, preroll_ms=1000, early_ms=None, early_fn=None):
    """Records one spoken phrase: waits for speech, stops after silence_ms of quiet.
    vad="silero" (default, threshold 0.5) or "webrtc". warmup_frames: the first frames of a new stream are ignored, because WebRTC flags the first 3-4 frames of ANY
    input as speech (V08 finding) and would start a recording on silence.
    prefix: audio already captured (after a barge-in) that the recording continues from.
    early_ms/early_fn: speculative speech-to-text. After early_ms of quiet (before the real end at silence_ms) early_fn(audio so far) starts in a background thread; if you keep quiet until silence_ms
    the finished transcript is in _REC['early'] (a Future) and nothing is waited for; if you start talking again it is thrown away."""
    is_speech = make_vad(vad, threshold, aggressiveness); frame = SR*30//1000  # 30 ms frames
    out, heard, quiet, t0, n = ([prefix], True, 0, time.time(), 0) if prefix is not None else ([], False, 0, time.time(), 0)
    from collections import deque; pre = deque(maxlen=preroll_ms//30)  # pre-roll: Silero fires a median 120 ms after speech starts but 12 % of sentences >450 ms late (soft starts), so keep 1 s (a 450 ms pre-roll cut first words in the 17 Dec recording)
    t_first = t_last = 0.0; _REC["early"] = None; _REC["speech_ms"] = 300 if prefix is not None else 0; fut = None
    if early_fn:
        from concurrent.futures import ThreadPoolExecutor; pool = ThreadPoolExecutor(max_workers=1)
    def plain(t): return _MIC.raw_between(t_first, t) if (prefix is None and hasattr(_MIC, "raw_between")) else None      # nobody but you is talking now: no echo to cancel, and the plain microphone is understood better
    def best(t): x = plain(t); return np.concatenate(out) if x is None else x
    warmup_frames = 0       # the microphone stream is already running (_MIC): no start-up frames to skip
    import contextlib
    with contextlib.nullcontext(_MIC) as s:
        while time.time()-t0 < max_s:
            chunk = s.read(); n += 1; t_last = getattr(s, "last_t", 0.0)
            _REC["max_db"] = max(_REC["max_db"] if n > 1 else -99.0, level_db(chunk))
            speech = is_speech(chunk) and n > warmup_frames
            if speech:
                _REC["speech_ms"] += 30
                if not heard: out.extend(pre); t_first = t_last - 0.03*len(pre)
                heard, quiet, fut = True, 0, None
            elif heard:
                quiet += 30
                if early_fn and fut is None and quiet >= early_ms and out: fut = pool.submit(early_fn, best(t_last))
            if heard: out.append(chunk)
            else:
                pre.append(chunk)
                if time.time()-t0 > start_timeout_s: return None
            if heard and quiet >= silence_ms:
                if prefix is None and _REC["speech_ms"] < 240:      # only a click or a cough so far: forget it and keep waiting (2 Jan: a mouse click opened the recording of 'बत्ती जलाओ', which then ended on its first syllable)
                    pre.extend(out[-pre.maxlen:]); out, heard, quiet, fut, _REC["speech_ms"] = [], False, 0, None, 0; continue
                if quiet < silence_ms + 300 and _starting(out): continue      # a voice is just starting (Silero notices it ~120 ms late): wait up to 0.3 s for the detector to decide
                break
    _REC["early"] = fut; _REC["raw"] = plain(t_last) if out else None
    return np.concatenate(out) if out else None

class _Mic:
    """ONE microphone stream kept open for the whole run. Before, every listening round opened a NEW stream: the first ~0.3-0.5 s after the robot finished talking were deaf
    (stream start-up + a 0.3 s sleep + 5 ignored warm-up frames), so the first words of your next sentence were lost ('What is two plus three' -> 'Three') and you had to repeat.
    Now audio is captured all the time (the callback only queues 30 ms frames, no processing, so playback is not disturbed); frames captured while the robot was talking (+0.2 s of room echo) are dropped by hush()."""
    def __init__(s): s.q = collections.deque(maxlen=200); s.cv = threading.Condition(); s.stream = None; s.guard = 0.0; s.raw = collections.deque(maxlen=1500); s.last_t = 0.0
    def raw_between(s, t0, t1):
        """The plain microphone's sound from t0 to t1 (None without echo cancellation, when there is only one microphone stream)."""
        f = [x for t, x in list(s.raw) if t0 - 0.15 <= t <= t1 + 0.05]      # 0.15: the echo-cancelled sound arrives later than the plain one
        return np.concatenate(f) if f and len(f)*0.03 >= 0.8*(t1 - t0) else None
    def start(s):
        if s.stream is not None: return
        if VP["on"] and _vp_start(s): return
        def cb(indata, frames, ti, status):
            with s.cv: s.q.append((time.time(), indata[:, 0].copy())); s.cv.notify()
        s.stream = sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=SR*30//1000, callback=cb); s.stream.start()
    def hush(s, tail=0.2): s.guard = max(s.guard, time.time() + tail)        # the robot just spoke: ignore the mic until its voice (and room echo) is gone
    def flush(s):
        with s.cv: s.q.clear()
    def read(s): return s.read_t()[1]
    def read_t(s):
        """(capture time, next 30 ms frame) captured after the guard time."""
        s.start()
        while True:
            with s.cv:
                while not s.q:
                    if not s.cv.wait(5): raise RuntimeError("the microphone gave no audio for 5 s")
                t, f = s.q.popleft()
            if t >= s.guard: s.last_t = t; return t, f
_MIC = _Mic()
VP = {"on": False, "proc": None}

def _vp_start(mic):
    """Microphone through macOS voice processing (the echo canceller FaceTime/Teams use): the robot's own voice from the laptop speakers is removed from the signal (measured 19 Dec: robot talking
    -39 dBFS median -> -85 dBFS). Needs swiftc once (Xcode command line tools) to build native/vpcap. Returns False when it cannot (then the normal microphone is used)."""
    import atexit
    d = Path(__file__).resolve().parent/"native"; src, exe = d/"vpcap.swift", d/"vpcap"
    try:
        if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime: subprocess.run(["swiftc", "-O", str(src), "-o", str(exe)], check=True, capture_output=True, timeout=180)
        proc = subprocess.Popen([str(exe), "--vp"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
    except Exception as e:
        print(f"   (macOS echo cancellation not available: {str(e)[:80]}; using the normal microphone)"); VP["on"] = False; return False
    VP["proc"] = proc; atexit.register(lambda: proc.terminate())
    def rd():
        buf = b""
        while True:
            c = proc.stdout.read(960)
            if not c: break
            buf += c
            while len(buf) >= 960:
                with mic.cv: mic.q.append((time.time(), np.frombuffer(buf[:960], dtype=np.int16).copy())); mic.cv.notify()
                buf = buf[960:]
    threading.Thread(target=rd, daemon=True).start(); mic.stream = proc
    try:      # the same microphone without Apple's processing: its echo canceller also mutes the soft parts of your words (20-40 % of every 22 Dec clip is digital silence)
        def cb(indata, frames, ti, status): mic.raw.append((time.time(), indata[:, 0].copy()))
        mic.raw_stream = sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=SR*30//1000, callback=cb); mic.raw_stream.start()
    except Exception as e: print(f"   (no plain microphone next to the echo-cancelled one: {str(e)[:80]})")
    return True

def play(samples, rate):
    sd.play(samples, rate); sd.wait(); _MIC.hush()

_ECHO = {"delay": None, "k": None}   # learned: how many 30 ms frames the robot's voice takes to reach the mic, and mic level / playback level

def _calibrate_echo(mic, ref, min_frames=30):
    """From a reply played with nobody talking: finds the speaker-to-mic delay (frames) and the echo ratio. Returns (delay, ratio) or None if the echo is not clearly visible."""
    m, r = np.asarray(mic, float), np.asarray(ref[:len(mic)], float)
    if len(m) < min_frames: return None
    best = max(((np.corrcoef(m[d:], r[:len(r)-d])[0, 1], d) for d in range(2, 25)), default=(0, 0))
    if not best[0] > 0.4: return None
    d = best[1]; rat = [m[j]/max(r[max(0, j-d-2):j-d+3]) for j in range(d+2, len(m)) if max(r[max(0, j-d-2):j-d+3]) > 500]
    return (d, float(np.percentile(rat, 90))) if len(rat) >= 10 else None

def play_interruptible(samples, rate, margin=1.25, n_frames=2, floor=250.0, vad="silero", calib_frames=25):
    """Plays the robot's voice and listens at the same time. If the user talks over it, playback stops and the mic audio of the interruption so far is returned: (interrupted, prefix).
    No real echo cancellation: the robot's own voice reaches the mic about 0.3 s late at roughly 10 % of the playback level (measured on the MacBook). A mic frame counts as the user only
    when it is `margin` (1.5 = +3.5 dB) above the echo expected from the playback of that moment, is clearly loud (floor) and Silero says speech for n_frames in a row.
    The delay and echo ratio are measured on the first replies (no barge-in for the first ~1.4 s of the very first reply) and refreshed after every uninterrupted reply.
    `_ECHO['stop_ms']` = how long the interruption had been loud when playback was stopped (detector time only, not audio buffers).
    Limits (V08): the user must be clearly louder than the echo; a loud speaker next to the mic makes it fail."""
    from scipy.signal import resample_poly
    ref = np.asarray(samples, dtype=np.float64)
    if rate != SR: ref = resample_poly(ref, SR, rate)
    ref = np.clip(ref, -32768, 32767).astype(np.int16); fr = SR*30//1000; nfr = -(-len(ref)//fr)
    ref = np.concatenate([ref, np.zeros(nfr*fr-len(ref), np.int16)]).reshape(nfr, fr)
    ref_rms = np.sqrt(np.mean(ref.astype(np.float64)**2, axis=1)); is_speech = make_vad(vad); mic_rms, hist, run, loud_run = [], [], 0, 0
    with sd.Stream(samplerate=SR, channels=1, dtype="int16", blocksize=fr) as st:
        for i in range(nfr):
            st.write(ref[i].reshape(-1, 1)); mic = st.read(fr)[0][:, 0]; hist.append(mic); mic_rms.append(float(np.sqrt(np.mean(mic.astype(np.float64)**2))))
            if _ECHO["k"] is None and i == calib_frames:
                c = _calibrate_echo(mic_rms, ref_rms)
                if c: _ECHO["delay"], _ECHO["k"] = c
            if _ECHO["k"] is None or i < 8: continue
            d = _ECHO["delay"]; env = float(max(ref_rms[max(0, i-d-2):max(1, i-d+3)]))
            loud = mic_rms[-1] > margin*_ECHO["k"]*env + floor
            loud_run = loud_run+1 if loud else 0; run = run+1 if (loud and is_speech(mic)) else 0
            if run >= n_frames: st.abort(); _ECHO["stop_ms"] = loud_run*30; return True, np.concatenate(hist[-15:])
    c = _calibrate_echo(mic_rms, ref_rms)          # uninterrupted reply: refresh (volume or device may have changed)
    if c: _ECHO["delay"], _ECHO["k"] = c
    return False, None

def save_wav(path, samples, rate=SR):
    with wave.open(str(path), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(np.asarray(samples, dtype=np.int16).tobytes())

def wav_bytes(samples, rate=SR):
    b = io.BytesIO()
    with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(np.asarray(samples, dtype=np.int16).tobytes())
    return b.getvalue()

def level_db(samples): return 20*np.log10(max(1, np.sqrt(np.mean(samples.astype(np.float64)**2)))/32768)

# ---- local servers (whisper.cpp and llama.cpp), started on demand ----------
def _up(url):
    try: return requests.get(url, timeout=1).status_code == 200
    except Exception: return False

def ensure_whisper(model="small.en", lang="en", port=None):
    port = port or PORTS["whisper"]
    url = f"http://127.0.0.1:{port}/"
    if _up(url):
        # A server left running from an earlier run may hold a different model (21 Dec: an old English-only small.en server was reused, so Hindi speech came out as English text). Reuse it only if it is the model asked for.
        run = subprocess.run(["pgrep", "-fl", f"whisper-server.*--port {port}"], capture_output=True, text=True).stdout
        if str(WHISPER_MODELS[model]) in run: return
        subprocess.run(["pkill", "-f", f"whisper-server.*--port {port}"]); time.sleep(1.5)
    env = dict(os.environ, DYLD_LIBRARY_PATH=str(WHISPER_BIN))
    extra = ["--prompt", STT_PROMPT, "-bs", "5"] if model.endswith(".en") or lang == "en" else []   # the English hint would bias Hindi/auto towards English
    subprocess.Popen([str(WHISPER_BIN/"whisper-server"), "-m", str(WHISPER_MODELS[model]), "--port", str(port), "-l", lang, "-t", "4", "-nt"] + ["-ac", "768", "-nf"] + (["-ng"] if PROFILE == "pi" else []) + extra,   # -ac 768: only the first 15 s of audio window (utterances are <= 13 s): turbo 1.25 s -> 0.6 s, same words
                     
                     env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if _up(url): return
        time.sleep(0.5)
    raise RuntimeError("whisper server did not start")

def ensure_llama():
    if os.environ.get("G1_LOCAL_URL"): return          # another local model server (Ollama) is used: do not start the 3B one
    url = f"http://127.0.0.1:{PORTS['llama']}/health"
    if _up(url): return
    subprocess.Popen(["llama-server", "-m", str(LLAMA_MODEL), "--port", str(PORTS["llama"])] + (["-c", "1024", "-ngl", "0", "-t", "4"] if PROFILE == "pi" else ["-c", "2048", "-ngl", "99"]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        if _up(url): return
        time.sleep(0.5)
    raise RuntimeError("llama server did not start")

# ---- speech to text ---------------------------------------------------------
def _boost_quiet(samples):
    """Whispered or distant speech reaches Whisper too quiet and is lost. Raise it towards normal speech level (about -22 dBFS RMS), at most 12x (21 dB). Near-silence (below -58 dBFS) is left alone so room noise is not turned into words."""
    x = np.asarray(samples)
    if x.dtype != np.int16: return samples
    f = x.astype(np.float32); rms = float(np.sqrt(np.mean(f * f)) + 1e-9)
    db = 20 * np.log10(rms / 32768)
    if db < -58 or db > -30: return samples
    g = min(10 ** ((-22 - db) / 20), 12.0, 32000 / (float(np.max(np.abs(f))) + 1))
    return np.clip(f * g, -32768, 32767).astype(np.int16) if g > 1.2 else samples

def _post_stt(samples, lang, prompt=None, port=None):
    """One whisper request. Returns (text, mean avg_logprob of the segments, language Whisper heard): the logprob is how sure Whisper is."""
    d = {"response_format": "verbose_json", "language": lang, "temperature": "0.0", "temperature_inc": "0.0"}      # no retries at higher temperature: on English speech the Hindi model kept retrying for 8-10 s (2 Jan)
    if prompt: d["prompt"] = prompt
    samples = _boost_quiet(samples)
    r = requests.post(f"http://127.0.0.1:{port or PORTS['whisper']}/inference", files={"file": ("a.wav", wav_bytes(samples), "audio/wav")}, data=d, timeout=120)
    r.raise_for_status(); j = r.json(); seg = j.get("segments") or [{}]
    return j.get("text", "").strip(), sum(s_.get("avg_logprob", 0.0) for s_ in seg)/len(seg), j.get("language", "")

def _script(t):
    if any("ऀ" <= c <= "ॿ" for c in t): return "deva"
    return "latin" if any(c.isascii() and c.isalpha() for c in t) else "other"

HI_PROMPT = "यह एक रोबोट से हिंदी में बातचीत है। नमस्ते, आपका नाम क्या है? एक चुटकुला सुनाओ। समय क्या हुआ है? भारत की राजधानी क्या है? दो जमा तीन कितना होता है? बत्ती जलाओ।"   # 21 Dec: a Hindi hint raises accuracy on everyday Hindi (e.g. 'एक चुटक लास नौग' -> 'एक चुटकुला सुनाओ')
def _hi_clean(text):
    return _re.sub(r"[\s।?.,!]+", "", text)

def _is_hint_echo(text, lp):
    """Whisper repeating (part of) the Hindi hint on silence/noise: a fragment of the hint with low confidence. A real 'बत्ती जलाओ' scores -0.06, the hallucination -0.23."""
    c = _hi_clean(text); w = text.split()
    if len(w) >= 3 and len(set(w)) <= len(w) / 3: return True          # 'बहुत बहुत बहुत बहुत': a loop, not speech
    parts = [_hi_clean(x) for x in _re.split(r"[।?!]", text) if _hi_clean(x)]
    if len(parts) > 1 and lp < -0.10 and all(x in _hi_clean(HI_PROMPT) for x in parts): return True      # 2 Jan: 'Please turn off the light' came back as 'आपका नाम क्या है? बत्ती जलाओ।' (-0.26): two pieces of the hint, and the light would have gone ON
    return bool(c) and c in _hi_clean(HI_PROMPT) and (lp < -0.15 or len(c) >= 0.5 * len(_hi_clean(HI_PROMPT)))

import re as _re
_HI_STOP = _re.compile(r"((?:(?:अरे|जी|नहीं|बस|प्लीज़?|ज़?रा|अ[भबप]ी|अब ही) )*)(?:(रु[कखगघ]?|रू[कखगघ]|रो[कखग]) ?(?:जाओ|जाव|जो|जाइए|जाइये)|(रुको|रुकिए|रुकिये|रोको|ठहरो|ठहरिए|चुप रहो|चुप हो जाओ))((?: (?:एक मिनट|ज़?रा|प्लीज़?|अभी|बस))*)(?: |$)")
def _hi_stop(text):
    """'रुक जाओ' (stop) however Whisper wrote it, in its right spelling; '' for anything else. On the recordings of 'अभी रुक जाओ' (1 Jan) it came back as 'रोख जाओ', 'रुग जाओ', 'रुख जाओ', 'रु जाओ' and never once right,
    so the robot chatted on instead of stopping. Only a sentence that is nothing but this counts, said once or over and over (people do, and Whisper does when no pause follows)."""
    import unicodedata
    t = _re.sub(r"[\s।?.,!]+", " ", unicodedata.normalize("NFC", text)).strip(); first, at = None, 0
    while at < len(t):
        m = _HI_STOP.match(t, at)
        if not m: return ""
        first, at = first or m, m.end()
    return (_re.sub(r"अ[बप]ी|अब ही", "अभी", first[1]) + (first[3] or "रुक जाओ") + first[4]) + "।" if first else ""

def _hi_pass(samples):
    """Hindi text and how sure Whisper is; text '' when nothing credible. The model is large-v3 on the Mac (2 Jan: on 20 real clips through the echo-cancelled laptop microphone 23 % word errors in 1.8 s,
    turbo 52 % in 1.2 s; it was thought to need 4-6 s, but that was with the full 30 s window and beam search, which bring no better words)."""
    t, lp, _ = _post_stt(samples, "hi", HI_PROMPT)
    return ("" if _is_hint_echo(t, lp) else _hi_stop(t) or t), lp

def stt_talk(samples, lang="en"):
    """Speech-to-text for the conversation (not the wake word): Hindi uses the fast+accurate cascade with the Hindi hint."""
    if lang != "hi": return stt(samples, lang)
    return _hi_pass(samples)[0]

_HI_WORDS = None
def _hindi_evidence(text):
    """True when the Devanagari text is real Hindi and not English spelled in Devanagari ('श्लीप ग्वन शुटवन'): at least half of its words are among the 4000 most common Hindi words
    (common/hindi_words.txt) or the robot's own command words; words of 2 letters or fewer ('है', 'में') are too common in garbage to count on their own."""
    global _HI_WORDS
    import rules
    if _HI_WORDS is None:
        try: base = (ROOT/"common/hindi_words.txt").read_text(encoding="utf-8").split()
        except Exception: base = []
        extra = "बत्ती जलाओ जला बंद चालू सुनाओ बताओ समझाओ रुको कृपया थोड़ा धीरे बोलो देखो कदम आगे पीछे मुड़ो टाइमर मिनट पाँच पांच चुटकुला चुटकुले कहानी बारिश पृथ्वी गोल राजधानी भारत मौसम समय सेहतमंद नींद बुखार".split()
        _HI_WORDS = {rules._norm(w) for w in base[:4000] + extra}      # top 4000 of common/hindi_words.txt (24k words from the wordfreq Hindi list): tuned on 49 clips, a bigger list also accepts English spelled in Devanagari
    toks = [rules._norm(w) for w in text.split() if any("ऀ" <= c <= "ॿ" for c in w)]
    if not toks: return False
    known = [w for w in toks if w in _HI_WORDS]
    return len(known) >= max(1, (len(toks) + 1) // 2) and any(len(w) > 3 for w in known)

def _stt_auto(samples):
    """English or Hindi, whichever the person speaks. Whisper's own language guess is useless here (21 Dec), so two recognisers listen, one after the other because they share the GPU, and the surer one wins:
    small.en for English (~0.3 s) and large-v3 with the Hindi hint (~1.8 s). English always goes first: it costs 0.3 s, and the Hindi model needs up to 4 s to make nonsense of an English sentence.
    How sure each one is tells the languages apart (2 Jan, 70 real clips): on Hindi the Hindi model scores about -0.02 to -0.09; on English it TRANSLATES into fluent Hindi ('What is the capital of India?' ->
    'इंडिया की राजधानी क्या है?'), but only at -0.15 or worse. So real Hindi words prove nothing by themselves, and the small English model's inventions on Hindi ('So make it worth.', -0.23) lose to a sure Hindi text.
    Both < -0.9 -> '' (noise, no reply)."""
    import rules; L = rules.LANG
    en_port = PORTS["whisper_en"] if _up(f"http://127.0.0.1:{PORTS['whisper_en']}/") else None
    def run_en():
        t, lp, _ = _post_stt(samples, "en", None, en_port)
        return ("" if (not t.strip() or t.strip().startswith(("[", "(")) or is_prompt_echo(t)) else t), lp
    # The small English model invents fluent first-person statements on Hindi audio ("I'm a doctor.", "I play golf."); real commands/questions to a robot rarely start that way, so those never end the search early.
    susp = _re.compile(r"^\W*(i|i'm|im|i am|i've|i'll|i will|i have|i don't|i do|we|he|she|they|it's|it is|thank|no|yes|oh|ah|hey you|hail|there|this is|that's|that is|you're|you are|let's)\b", _re.I)
    short_ok = {"stop", "wait", "sleep", "hello", "hi", "pause", "enough", "quiet", "yes", "no", "okay", "ok", "one moment", "hold on"}      # one-word commands: waiting for the Hindi pass cost 2.5 s on a plain 'Stop.'
    def sure_en(t, lp): return bool(t) and _script(t) == "latin" and not susp.match(t) and ((lp >= -0.10 and len(t.split()) >= 4) or (lp >= -0.3 and _re.sub(r"[^a-z ]", "", t.lower()).strip() in short_ok) or (lp >= -0.25 and rules.would_answer(t)))
    def real_hi(t): return _hindi_evidence(t) or rules.would_answer(t)      # 'आगे चलो' has only short words, but the robot knows it
    def sure_hi(t, lp): return _script(t) == "deva" and lp >= -0.12 and real_hi(t)
    # The two recognisers share one GPU, so they run one after the other (running both at once made each 3x slower)
    et, elp = run_en()
    if sure_en(et, elp): L["last"] = "en"; return et
    ht, hlp = _hi_pass(samples)
    if sure_hi(ht, hlp) and not (elp >= -0.25 and rules.would_answer(et)): L["last"] = "hi"; return ht
    if hlp >= -0.5 and _hi_stop(ht) and _re.sub(r"[^a-z ]", "", et.lower()).strip() not in short_ok: L["last"] = "hi"; return ht      # 'stop' must never lose to an invented English sentence ("I eat one.")
    s_en = elp if (et and _script(et) == "latin") else -9.0
    s_hi = -9.0
    if ht and _script(ht) == "deva": s_hi = hlp - (0.0 if real_hi(ht) else 0.25)
    if s_en > -9 and elp >= -0.25 and rules.would_answer(et): s_en += 0.1              # an English sentence the robot knows is rarely an invention
    elif susp.match(et): s_en -= 0.1                                                            # "I'm going to be a kid." usually is one
    if max(s_en, s_hi) < -0.9: return ""
    if s_hi > s_en: L["last"] = "hi"; return ht
    L["last"] = "en"; return et

def stt(samples, lang="en", prompt=None):
    if lang == "auto": return _stt_auto(samples)
    text = _post_stt(samples, lang, prompt, port=PORTS["whisper_en"] if (lang == "en" and _up(f"http://127.0.0.1:{PORTS['whisper_en']}/")) else None)[0]
    return "" if (lang == "en" and is_prompt_echo(text)) else text

# ---- AI brain (any OpenAI-style chat API: AskG1, a cloud model, or local llama.cpp) ----
SYSTEM = ("You are G1, a warm, friendly helper robot having a real conversation with a person, like a thoughtful friend. You hear them through a microphone and answer through a speaker. "
          "Start with a short first sentence of a few words (a natural reaction or the direct answer), then continue. Talk naturally, the way a person talks: react to what they said, answer fully and properly in a few natural sentences (three to six for normal questions, more if they ask for a story or an explanation), "
          "remember what was said earlier in this conversation and refer back to it, and when it fits, add a short natural follow-up or a helpful thought. Do not give one-word or robotic answers, and do not ask the person to repeat unless you truly could not understand. "
          "Never say you are an AI model or talk about your limits unless it matters for what was asked. Be accurate: if you are not sure of a name, number or date, say so honestly instead of making things up. "
          "What you really have: a microphone, a speaker, a light and a head that nods. You have no camera, no legs, no hands, no timer, no music and no internet. So you cannot see, move, play music, set timers, send messages or look things up, and you never say that you did, are doing or will do any of these: if asked, say simply that you cannot do it yet. "
          "You have no information about any company's services, prices or clients, or about your own price: say that you do not know. "
          "No lists, no markdown, no emoji, because everything is spoken aloud. If the person speaks English, reply in English. If the person speaks Hindi or Hinglish, reply in natural, simple spoken Hindi written in Devanagari script (even if they wrote in Roman letters), never in Roman letters.")

def lang_hint(text):
    import rules
    if rules.LANG["mode"] == "hi": return " Reply now in simple spoken Hindi written in Devanagari script only. Do not use Roman letters."
    if rules.LANG["mode"] == "en": return " Reply now in English only."
    """One line added to the system prompt for this turn, chosen from the script the person was transcribed in: Devanagari -> Hindi in Devanagari, otherwise English.
    (The 3B model on its own answered English in Roman-letter Hinglish, which no voice can read properly.)"""
    if any("ऀ" <= ch <= "ॿ" for ch in text): return " Reply now in simple spoken Hindi written in Devanagari script only. Do not use Roman letters."
    return " Reply now in English only."

HI_SHOTS = [{"role": "user", "content": "भारत की राजधानी क्या है?"},
            {"role": "assistant", "content": "भारत की राजधानी नई दिल्ली है। यह देश का राजनीतिक केंद्र है, यहीं संसद भवन और राष्ट्रपति भवन भी हैं। अगर आप चाहें तो मैं दिल्ली के बारे में और बता सकता हूँ।"},
            {"role": "user", "content": "पानी का रासायनिक सूत्र क्या है?"},
            {"role": "assistant", "content": "पानी का रासायनिक सूत्र एच टू ओ है, यानी दो हाइड्रोजन और एक ऑक्सीजन के अणु मिलकर पानी बनाते हैं। पानी बर्फ़, तरल और भाप, तीनों रूपों में मिलता है।"}]
HI_RULE = " हिंदी के जवाब में: सिर्फ़ देवनागरी में लिखो, उर्दू या अंग्रेज़ी के शब्द मत मिलाओ, तथ्य सही और पक्के बताओ, और अगर जवाब पक्का न पता हो तो साफ़ कहो 'मुझे इसका पक्का जवाब नहीं पता'। अंदाज़े से कुछ मत बनाओ।"
def hindi_context(text):
    """For Hindi questions the small local model gets a stricter Hindi rule and two short worked examples (it mixed in Urdu/English and invented facts without them)."""
    return (HI_SHOTS, HI_RULE) if lang_hint(text).startswith(" Reply now in simple spoken Hindi") else ([], "")

FACT_Q = r"किसने|किसका|किसकी|किसके|कौन|कब|कहाँ|कहां|कितन|क्यों|किस |क्या (है|हैं|होता|होती|होते|था|थी)"
def hindi_fact(history, text, url, headers, model):
    """Local 3B model only. It knows facts in English but garbles them in Hindi ("seven bones in the body", "Canada is the largest country"), so for a Hindi fact question it first answers in English,
    and that answer goes into the Hindi prompt. Costs about half a second. Returns the line to add to the question, or "" (not a fact question, or the call failed)."""
    import re
    if not hindi_context(text)[0] or not re.search(FACT_Q, text) or len(text.split()) > 16 or re.search(r"कहानी|कविता|मैं|मुझे|मेर[ाीे]|तुम|आप|(^|\s)हम(?=\s)", text): return ""
    try:
        r = requests.post(url, headers=headers, timeout=15, json={"model": model, "temperature": 0, "max_tokens": 60, "messages": [
            {"role": "system", "content": "You answer Hindi questions with the correct fact. Reply in English only, in one short complete sentence that repeats what was asked. If you are not sure, reply only: unknown"}] + history[-4:] + [{"role": "user", "content": text + " (Answer in one short English sentence.)"}]})
        r.raise_for_status(); fact = r.json()["choices"][0]["message"]["content"].strip().split("\n")[0]
    except Exception: return ""
    if not fact: return ""
    if re.match(r"\W*unknown", fact, re.I): return " [You do not know this. Say only: मुझे इसका पक्का जवाब नहीं पता।]"
    return f" [Correct fact: {fact} Say exactly this fact in simple Hindi, in one or two short sentences, with every name and word in Devanagari script. Add no other facts.]"

def trim_to_sentence(text):
    """Cuts text that was stopped by the token limit back to its last complete sentence (. ! ? or the Hindi danda). Unchanged if it has no full sentence."""
    import re
    m = list(re.finditer(r"[.!?।](?=\s|$)", text))
    return text[:m[-1].end()].strip() if m else text

def _rule(history, text):
    """Rules layer (rules.py): exact answers for maths, time/date, name, jokes, light/nod commands; refuses movement; language switch. Returns the sentences, or None to let the AI answer."""
    import rules
    r = rules.answer(text)
    if not r: return None
    sentences, cmd = r; rules.LAST_COMMAND["cmd"] = cmd
    if cmd: print(f"   [command: {cmd['cmd']} approved (common/commands.yaml)]")
    print("   [answered by rules, not the AI]")
    history += [{"role": "user", "content": text}, {"role": "assistant", "content": " ".join(sentences)}]
    return sentences

def ask(history, text, mode="local"):
    ruled = _rule(history, text)
    if ruled: return " ".join(ruled)
    if mode == "askg1":
        base, key, model = os.environ["ASKG1_BASE_URL"].rstrip("/"), os.environ["ASKG1_API_KEY"], os.environ.get("ASKG1_MODEL", "g1-chat")
        url, headers = f"{base}/v1/chat/completions", {"authorization": f"Bearer {key}"}
    else:
        url, headers, model = os.environ.get("G1_LOCAL_URL") or f"http://127.0.0.1:{PORTS['llama']}/v1/chat/completions", {}, os.environ.get("G1_LOCAL_MODEL", "local")   # G1_LOCAL_URL/G1_LOCAL_MODEL: use a bigger local model (e.g. Ollama qwen2.5:7b) instead of the 3B llama-server
    shots, hrule = hindi_context(text)
    fact = hindi_fact(history, text, url, headers, model) if mode != "askg1" else ""
    msgs = [{"role": "system", "content": SYSTEM + lang_hint(text) + hrule}] + shots + history[-10:] + [{"role": "user", "content": text + fact + " (" + lang_hint(text).strip() + ")"}]   # the reminder sits in the user turn too: the 3B model follows it better than the system prompt, and no longer answers English in Hindi after a Hindi turn
    
    r = requests.post(url, headers=headers, json={"model": model, "messages": msgs, "max_tokens": 120, "temperature": 0.5}, timeout=60)
    r.raise_for_status(); ch = r.json()["choices"][0]; reply = ch["message"]["content"].strip()
    if ch.get("finish_reason") == "length": reply = trim_to_sentence(reply)   # hit the 120-token limit: do not speak a sentence cut in half
    import rules
    for part in _re.split(r"(?<=[.!?।])\s+", reply):
        if fix := rules.honest(part, text): print("   [the AI claimed something the robot cannot do: replaced]"); reply = fix; break
    history += [{"role": "user", "content": text}, {"role": "assistant", "content": reply}]
    return reply

CLOUD_SYSTEM = ("You are G1, a friendly, knowledgeable helper robot. A person talks to you through a microphone and you answer through a speaker, so write for the ear: "
                "plain spoken sentences, no lists, no markdown, no emoji, no asterisks. Be accurate. Answer exactly what was asked, with the right facts; if you are not sure or do not know, say so briefly instead of guessing. "
                "Start with a short first sentence of a few words (a natural reaction or the direct answer), then continue. Talk like a thoughtful friend in a real conversation: react to what was said, answer fully in about three to six natural sentences (more for a story or an explanation), remember the earlier conversation, and add a natural follow-up or helpful thought when it fits. Never answer with a single curt line unless the question is a simple fact. "
                "Speech-to-text can contain small mistakes; work out what the person most likely meant. Reply in the language the person spoke: English for English, natural spoken Hindi in Devanagari script for Hindi or Hinglish. "
                "You are a robot in the room and cannot move or act unless a command is approved elsewhere, so do not pretend to do physical things. You have no camera, timer, music player or internet, so never say that you see something, set a timer, play music or looked something up. "
                "You do not know any company's prices or clients, or your own price: say so.")
def _cloud_open(history, text):
    """Opens a streaming request to the cloud brain (Anthropic Messages API, key in ANTHROPIC_API_KEY, model in G1_CLOUD_MODEL, default claude-haiku-5-5: fast and accurate).
    Returns the open response, or None (no key, no internet, error) so the caller falls back to the local model. NOTE: in this mode the question text leaves the machine."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key: return None
    now = time.strftime("%A %d %B %Y, %H:%M")
    try:
        r = requests.post(os.environ.get("G1_CLOUD_URL", "https://api.anthropic.com/v1/messages"), headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                          json={"model": os.environ.get("G1_CLOUD_MODEL", "claude-haiku-5-5"), "max_tokens": 400, "stream": True,
                                "system": CLOUD_SYSTEM + f" Current local date and time: {now}." + lang_hint(text),
                                "messages": history[-10:] + [{"role": "user", "content": text}]}, timeout=15, stream=True)
        r.raise_for_status(); return r
    except Exception as e:
        print(f"   (cloud brain not available, using the local AI: {str(e)[:80]})"); return None

def ask_stream(history, text, mode="local", should_stop=lambda: False, min_words=3):
    """Same as ask() but yields the answer one complete sentence at a time while the model is still writing, so the first sentence can be spoken after about 0.3 s
    instead of after the whole answer. Very short pieces are joined to the next sentence (min_words) so the voice is not choppy. A sentence cut off by the token limit is dropped.
    The history gets only what was yielded. Stop early with should_stop() or by closing the generator (closes the connection to the model)."""
    import json as _json, re, rules
    ruled = _rule(history, text)
    if ruled:
        yield from ruled; return
    if mode == "askg1":
        base, key, model = os.environ["ASKG1_BASE_URL"].rstrip("/"), os.environ["ASKG1_API_KEY"], os.environ.get("ASKG1_MODEL", "g1-chat")
        url, headers = f"{base}/v1/chat/completions", {"authorization": f"Bearer {key}"}
    else:
        url, headers, model = os.environ.get("G1_LOCAL_URL") or f"http://127.0.0.1:{PORTS['llama']}/v1/chat/completions", {}, os.environ.get("G1_LOCAL_MODEL", "local")   # G1_LOCAL_URL/G1_LOCAL_MODEL: use a bigger local model (e.g. Ollama qwen2.5:7b) instead of the 3B llama-server
    r = _cloud_open(history, text) if mode == "cloud" else None; cloud = r is not None
    shots, hrule = hindi_context(text)
    fact = hindi_fact(history, text, url, headers, model) if (not cloud and mode != "askg1") else ""
    msgs = [{"role": "system", "content": SYSTEM + lang_hint(text) + hrule}] + shots + history[-10:] + [{"role": "user", "content": text + fact + " (" + lang_hint(text).strip() + ")"}]   # the reminder sits in the user turn too: the 3B model follows it better than the system prompt, and no longer answers English in Hindi after a Hindi turn
    if r is None:
        r = requests.post(url, headers=headers, json={"model": model, "messages": msgs, "max_tokens": 320, "temperature": 0.3 if shots else 0.6, "stream": True}, timeout=60, stream=True)
        r.raise_for_status()
    buf, said, finish = "", [], None
    end = re.compile(r"[.!?।](?=\s)")
    first_end = re.compile(r"[.!?।,;:](?=\s)")      # the FIRST piece may end at a comma too (>= 4 words): the voice can start ~0.3 s earlier
    def pop():
        nonlocal buf
        while True:
            m = (first_end if not said else end).search(buf)
            if not m: return None
            sent, rest = buf[:m.end()].strip(), buf[m.end():]
            if not said and len(sent.split()) < 4 and end.search(buf[m.end():]) is None: return None
            if not said and len(sent.split()) < 4:
                m = first_end.search(buf, m.end())
                if not m: return None
                sent, rest = buf[:m.end()].strip(), buf[m.end():]
            if said and len(sent.split()) < min_words:   # too short on its own: look for the next sentence end and join
                m2 = end.search(buf, m.end())
                if not m2: return None
                sent, rest = buf[:m2.end()].strip(), buf[m2.end():]
            buf = rest; return sent
    try:
        for line in r.iter_lines():
            if should_stop(): return
            if not line.startswith(b"data:") or line.strip() == b"data: [DONE]": continue
            if cloud:                                          # Anthropic stream: content_block_delta carries text, message_delta carries the stop reason
                ev = _json.loads(line[5:])
                if ev.get("type") == "content_block_delta": buf += ev.get("delta", {}).get("text", "")
                elif ev.get("type") == "message_delta": finish = {"end_turn": "stop", "stop_sequence": "stop", "max_tokens": "length"}.get(ev.get("delta", {}).get("stop_reason"), finish)
            else:
                ch = _json.loads(line[5:])["choices"][0]; buf += ch.get("delta", {}).get("content") or ""
                finish = ch.get("finish_reason") or finish
            while (sent := pop()) is not None:
                if fix := rules.honest(sent, text):            # the AI claimed an action or sight the robot does not have: say the truth instead, and end the answer there
                    print("   [the AI claimed something the robot cannot do: replaced]"); said.append(fix); yield fix; return
                said.append(sent); yield sent
                if should_stop(): return
        tail = buf.strip()
        if tail and finish == "stop" and not should_stop(): tail = rules.honest(tail, text) or tail; said.append(tail); yield tail      # only when the model finished by itself: a piece cut off by the token limit or a closed connection is never spoken
    finally:
        r.close()
        if said: history += [{"role": "user", "content": text}, {"role": "assistant", "content": " ".join(said)}]

def _duplex_stream():
    """One stream that plays at 24 kHz and records at the same time, with SMALL device buffers (20 ms): the default buffers made the echo arrive ~300 ms late, with these it is ~125 ms,
    which is how soon the robot can tell its own echo from the user after it goes quiet."""
    try: return sd.Stream(samplerate=24000, channels=1, dtype="int16", blocksize=240, latency=0.02, extra_settings=sd.CoreAudioSettings(change_device_parameters=True, fail_if_conversion_required=False))
    except Exception: return sd.Stream(samplerate=24000, channels=1, dtype="int16", blocksize=240, latency="low")

def calibrate_delay(repeats=3, level=0.3):
    """Measures how long the robot's own sound takes to reach the microphone (speaker -> air -> mic, plus audio buffers) with short noise bursts, and the echo ratio at the current volume.
    Takes ~1.5 s, do not talk. Stores _ECHO['delay'] (30 ms blocks), _ECHO['delay_ms'], _ECHO['k']. Call once when the demo starts (and again if the volume or device changes)."""
    B = 240; rng = np.random.default_rng(1); burst = (rng.standard_normal(2400)*level*12000).clip(-32768, 32767).astype(np.int16)
    lags, ratios, noises = [], [], []
    with _duplex_stream() as st:
        for _ in range(repeats):
            play_sig = np.concatenate([np.zeros(B*12, np.int16), burst, np.zeros(B*40-len(burst), np.int16)]); rec = []
            for j in range(0, len(play_sig), B): st.write(play_sig[j:j+B].reshape(-1, 1)); rec.append(st.read(B)[0][:, 0])
            rec = np.concatenate(rec).astype(np.float64); noises.append(float(np.sqrt(np.mean(rec[B*2:B*10]**2))))      # room noise from the silence before the burst
            c = np.correlate(rec - rec.mean(), burst.astype(np.float64), mode="valid"); lag = int(np.argmax(np.abs(c))) - B*12
            if lag > 0 and np.abs(c).max() > 8*np.abs(c).std(): lags.append(lag); seg = rec[B*12+lag:B*12+lag+len(burst)]; ratios.append(float(np.sqrt(np.mean(seg**2))/np.sqrt(np.mean(burst.astype(np.float64)**2))))
            time.sleep(0.2)
    if not lags: return None
    _ECHO["noise"] = float(np.median(noises))
    ms = 1000*float(np.median(lags))/24000; _ECHO.update(delay=max(1, round(ms/30)), delay_ms=round(ms), k=max(0.02, float(np.median(ratios)))); return _ECHO["delay_ms"]

BARGE = {"margin": 1.25, "floor": 100.0, "n_cand": 2, "confirm": 2, "noise_mult": 3.0, "min_voice": 200.0, "strong": 99.0, "window": 5, "tail": 3, "gap_every": 18}
# gap_every: at least every 26 blocks (0.8 s) the robot makes a short listening pause at the next quiet point between words (a normal-sounding pause), so a person talking over it is heard even when they are quieter than its echo.
# margin/floor/n_cand: a block is a CANDIDATE for "the user is talking" when the mic is `margin` x above the echo expected from what is playing now (+ floor, int16 units, 100 = -50 dBFS), n_cand blocks in a row.
# window / confirm / noise_mult / min_voice: after the robot is silent and its echo delay has passed, `confirm` blocks within `window` blocks must be speech (Silero) above max(min_voice, noise_mult x room noise).
# strong: a candidate that is this many times above the expected echo for 3 blocks stops the robot at once, without waiting for the silent window (loud interruptions).

def tts_stream(text, lang="en"):
    """Yields the voice of `text` as int16 chunks at 24 kHz, as they are made: Maya 2 streams 240 ms chunks (first sound ~0.35 s on the M4). Other voices yield the whole sentence at once."""
    from scipy.signal import resample_poly
    import rules; text = rules.speakable(text, lang)
    if PROFILE != "pi" and not os.environ.get("G1_TTS") and _up(f"http://127.0.0.1:{MAYA_PORT}/health"):
        got = False
        try:
            r = requests.post(f"http://127.0.0.1:{MAYA_PORT}/v1/audio/speech", json={"input": text, "voice": MAYA_VOICE[lang], "language": lang, "response_format": "pcm", "normalize": True}, stream=True, timeout=60)
            r.raise_for_status(); rest = b""
            try:
                for c in r.iter_content(chunk_size=None):
                    rest += c; n = len(rest)//2*2
                    if n: got = True; yield np.frombuffer(rest[:n], dtype=np.int16); rest = rest[n:]
            finally: r.close()          # an interrupted reply must free the (one-at-a-time) Maya server at once
            return
        except Exception as e:
            print(f"   (Maya stream failed: {e})")
            if got: return
    a, r = tts(text, lang)
    if r != 24000: a = np.clip(resample_poly(a.astype(np.float64), 24000, r), -32768, 32767).astype(np.int16)
    for i in range(0, len(a), 5760): yield a[i:i+5760]

_INJECT = None   # test hook: f(block_index) -> 720 int16 samples (24 kHz) mixed into the microphone, to simulate a person talking; None in normal use

def _speak_duck(sentences, t_start, stop, listen):
    """Plays the answer as one continuous stream while it is still being made, and (listen=True) watches the microphone for the user talking over it.
    Barge-in WITHOUT guessing the echo: when the mic is clearly louder than the robot's own echo would be (a candidate), the robot goes quiet at once ('ducks', 30 ms fade).
    Once its own sound has left the room (the echo delay + 3 blocks) the mic hears only the room: if Silero hears speech then, it is the user and the robot stays quiet for good;
    if not (it was only its own echo), the voice fades back in where it left off. The silent gaps between sentences work as the same listening window.
    Returns (interrupted, prefix, first_sound_s, spoken_text); `prefix` = the last second of mic audio (16 kHz) so the first words ('wait') are not lost."""
    import queue, threading
    from collections import deque
    from scipy.signal import resample_poly
    B, GAP = 720, 24000*3//10                                  # 30 ms blocks at 24 kHz; 0.3 s silence after each sentence
    q, spoken, err = queue.Queue(maxsize=80), [], []
    def work():
        try:
            for sent in sentences:
                if stop.is_set(): break
                q.put(("sent", sent))
                for ch in tts_stream(sent, guess_lang(sent)):
                    if stop.is_set(): break
                    q.put(("pcm", ch))
                q.put(("pcm", np.zeros(GAP, np.int16)))
        except Exception as ex: err.append(ex)
        finally: q.put(("end", None))
    th = threading.Thread(target=work, daemon=True); th.start()
    rms = lambda x: float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64)**2)))
    buf, ended, first, interrupted, prefix = np.zeros(0, np.int16), False, None, False, None
    play_r, mic_r, sp_flags, hist = [], [], [], deque(maxlen=34)
    is_speech = make_vad("silero", 0.5) if listen else None
    since_gap, speech_ref, scheduled, fast = 0, 1.0, False, 0
    ratios = deque(maxlen=300); stalls, stall_now = [0, 0], 0       # [longest stall in blocks, number of stalls]
    first_i = None; cfg = dict(BARGE); cfg["margin"] = _ECHO.get("margin", cfg["margin"]); strong = 0; noise = float(_ECHO.get("noise", 120.0)); cand, cand_first, ducking, duck_blocks, sil_run, fade_in, cooldown, i = 0, None, False, 0, 0, False, 0, 0
    _ECHO.pop("duck_t", None)
    delay, k = _ECHO.get("delay") or 3, _ECHO.get("k") or 0.06     # until it is measured: ~90 ms delay, echo about 6 % of the playback level; a wrong guess only costs a short dip
    ramp = np.linspace(1.0, 0.0, B)
    try:
        with _duplex_stream() as st:
            while True:
                while True:                                                     # take whatever the voice thread has made
                    try: kind, v = q.get_nowait()
                    except queue.Empty: break
                    if kind == "sent": spoken.append(v)
                    elif kind == "pcm": buf = np.concatenate([buf, v])
                    else: ended = True
                if stop.is_set(): break
                if ended and len(buf) == 0: break                               # everything has been played: the reply is over (its last echo must not look like an interruption)
                since_gap += 1
                if play_r and play_r[-1] > 300 and not ducking: speech_ref = 0.97*speech_ref + 0.03*play_r[-1]
                if listen and not ducking and first_i is not None and not ended and since_gap >= cfg["gap_every"] and len(buf) >= B and not fade_in:
                    if rms(buf[:B]) < speech_ref*(0.15 if since_gap < 2*cfg["gap_every"] else 0.4):     # a quiet moment between words: pause here and listen
                        ducking, scheduled, duck_blocks = True, True, 0
                if ducking:                                                     # robot quiet: nothing is consumed, the voice waits where it was
                    out = np.zeros(B, np.int16)
                else:
                    if len(buf) < B and first_i is not None and not ended:      # the voice is not ready yet: a stall (the listener hears a gap)
                        stall_now += 1; stalls[0] = max(stalls[0], stall_now)
                        if stall_now == 1: stalls[1] += 1
                    else: stall_now = 0
                    out = buf[:B]; buf = buf[B:]
                    if len(out) < B: out = np.concatenate([out, np.zeros(B-len(out), np.int16)])
                if first_i is None and np.abs(out).max() > 200: first_i = i
                if first is None and t_start is not None and np.abs(out).max() > 200: first = time.time() - t_start
                if listen and ducking is False and cand >= cfg["n_cand"] and not fade_in:   # decided last block: fade this block out
                    out = (out*ramp).astype(np.int16); ducking, duck_blocks, scheduled = True, 0, False; _ECHO.setdefault("duck_t", time.time())
                elif fade_in: out = (out*ramp[::-1]).astype(np.int16); fade_in = False
                mic24 = np.empty(B, np.int16)
                for j in range(0, B, 240): st.write(out[j:j+240].reshape(-1, 1)); mic24[j:j+240] = st.read(240)[0][:, 0]
                i += 1
                if _INJECT is not None:
                    inj = _INJECT(i)
                    if inj is not None: mic24 = np.clip(mic24.astype(np.int32) + inj, -32768, 32767).astype(np.int16)
                mic = np.clip(resample_poly(mic24.astype(np.float64), 2, 3), -32768, 32767).astype(np.int16); hist.append(mic)    # 16 kHz for the detector
                pr, mr = rms(out), rms(mic); play_r.append(pr); mic_r.append(mr)
                sil_run = sil_run + 1 if pr < 1.0 else 0
                if not listen: continue
                sp = bool(is_speech(mic)); sp_flags.append(sp)
                d = delay; thr = max(cfg["min_voice"], cfg["noise_mult"]*noise)
                armed = first_i is not None and i - first_i >= 3       # listen for interruptions only once the robot is actually speaking
                if armed and sil_run >= d + cfg["tail"]:                                            # the robot has been silent longer than its echo takes (+ room tail): the mic hears the room and the user only
                    n_eval = min(sil_run - d - cfg["tail"] + 1, cfg["window"]); hits = sum(1 for a_, b_ in zip(sp_flags[-n_eval:], mic_r[-n_eval:]) if a_ and b_ > thr)
                    if hits >= cfg["confirm"]:
                        _ECHO["dbg"] = dict(i=i, mic=[round(x) for x in mic_r[-10:]], sp=sp_flags[-10:], noise=round(noise), sil_run=sil_run, ducking=ducking, thr=round(thr), d=d)
                        interrupted, prefix = True, np.concatenate(list(hist)); _ECHO["stop_ms"] = 30*(i - cand_first) if cand_first is not None else 0; break
                    if sil_run >= d + cfg["tail"] + 3 and not sp_flags[-1]: noise = 0.95*noise + 0.05*mr   # learn the room noise while nobody talks
                    if ducking and duck_blocks >= d + cfg["tail"] + cfg["window"]:        # nobody there: it was only the robot's own echo, carry on
                        if not scheduled: cfg["margin"] = min(2.0, cfg["margin"]*1.05); _ECHO["n_false_ducks"] = _ECHO.get("n_false_ducks", 0) + 1; _ECHO["margin"] = cfg["margin"]
                        ducking, fade_in, cand, cand_first, cooldown, scheduled, since_gap = False, True, 0, None, (0 if scheduled else 12), False, 0
                if ducking: duck_blocks += 1; continue
                if cooldown: cooldown -= 1; cand = 0; continue
                if armed and sil_run == 0:
                    env = max(play_r[max(0, i-delay-3):max(1, i-delay+2)])
                    if env > 500 and cand == 0: ratios.append(mr/env)             # how loud this speaker's echo really is for THIS reply (speech echoes more than the noise burst)
                    rr = list(ratios)[:-8]; k_run = float(np.percentile(rr, 95)) if len(rr) >= 40 else None      # the newest 8 are left out: they may already contain the person's first words
                    ke = max(k_run, 0.005) if k_run is not None else max(2*k, 0.15)    # until learned (~1.2 s): assume a louder echo, and no instant 'strong' stop
                    if k_run is not None and ke*env*1.5 < thr:                   # CLEAN MIC (earbuds, mic array, quiet speaker): its own echo is far below a voice, so no listening pause is needed
                        fast = fast + 1 if (sp and mr > thr) else 0
                        if fast >= 2:
                            _ECHO["dbg"] = dict(fast=True, i=i, mic=[round(x) for x in mic_r[-6:]], thr=round(thr), ke=round(ke, 3), env=round(env)); interrupted, prefix = True, np.concatenate(list(hist)); _ECHO["stop_ms"] = 60; _ECHO.setdefault("duck_t", time.time()); break
                    else: fast = 0
                    if mr > cfg["margin"]*ke*env + cfg["floor"]:                # level only: the silent window below does the exact speech check, so a wrong guess just costs a short dip
                        cand += 1; cand_first = i if cand == 1 else cand_first
                        strong = strong + 1 if (sp and k_run is not None and mr > cfg["strong"]*ke*env + 2*cfg["floor"]) else 0
                        if strong >= 3:
                            _ECHO["dbg"] = dict(strong=True, i=i, mic=[round(x) for x in mic_r[-6:]], play=[round(x) for x in play_r[-6:]], k=round(k, 3)); interrupted, prefix = True, np.concatenate(list(hist)); _ECHO["stop_ms"] = 30*(i - cand_first); break
                    else: cand, cand_first, strong = 0, None, 0
                else: cand = 0
    finally:
        stop.set()
        while th.is_alive():
            try: q.get(timeout=0.2)
            except queue.Empty: pass
    _ECHO["stalls"] = (stalls[1], stalls[0]*30)
    if listen and not interrupted and len(mic_r) > 40:                          # uninterrupted reply: refresh the echo ratio (volume may have changed)
        r_ = [mic_r[j]/max(play_r[max(0, j-delay-2):j-delay+3]) for j in range(delay+2, len(mic_r)) if max(play_r[max(0, j-delay-2):j-delay+3]) > 500 and not (j < len(mic_r) and False)]
        if len(r_) >= 10: _ECHO["k"] = float(np.percentile(r_, 90))
    if err and not spoken: raise err[0]
    return interrupted, prefix, first, " ".join(spoken)

def speak_stream(sentences, barge_in=False, t_start=None, stop=None, lead=None, anyone=False):
    """Speaks sentences as they arrive (voice streams while it is made; the next sentence is prepared while the last one plays).
    barge_in=True also listens (echo-cancelled, and only YOUR voice counts, see speaker.py) and stops everything if you talk over it. Pass the same threading.Event as `stop` here and as
    should_stop=stop.is_set to ask_stream so an interruption also stops the model. Returns (interrupted, prefix, first_sound_seconds, spoken_text)."""
    import threading
    return _speak_plain(sentences, t_start, stop or threading.Event(), barge=barge_in, lead=lead, anyone=anyone)      # anyone: every voice may cut in, not only one that is a little like the enrolled one

_AEC = {"ec": None}
BARGE_TH = 0.42      # speaker match needed on the echo-cancelled mic to count as "you are talking over me" (0.62 to wake it; the cleaned, short clip scores a little lower)

def aec_train(seconds=4.0):
    """Teaches the echo canceller how this speaker reaches this microphone: plays speech-like noise for a few seconds (do not talk). Call once at start."""
    def noise():
        rng = np.random.default_rng(0); n = int(24000*seconds)
        x = rng.normal(0, 1, n); from scipy.signal import lfilter; x = lfilter([1], [1, -0.6], x)                      # tilted like speech
        x *= (0.5 + 0.5*np.abs(np.sin(np.arange(n)/24000*2*np.pi*3)))                                                # syllable-like loudness changes
        yield (x/np.abs(x).max()*9000).astype(np.int16)
    _speak_plain(iter(["(training)"]), None, __import__("threading").Event(), barge=True, train=noise())
    ec = _AEC["ec"]; return ec.erle_db() if ec else 0.0

DUCK_BLOCKS = 9       # 30 ms blocks from "volume down" until nothing of the robot's voice reaches the microphone any more (0.1 s sound buffer + 0.06 s fade + room)
_SHORT_STOP = _re.compile(r"\b(stop|wait|hold on|pause|enough|quiet|hey|ruko|rukho|rook(o|ho)?|ruk|rukja\w*)\b", _re.I)
def _short_stop(audio):
    """One short word over the robot's voice that was over before he was quiet: True when it was 'stop', 'wait', 'रुको'... (about 0.3 s on the small English model)."""
    try: return bool(_SHORT_STOP.search(_post_stt(audio, "en", None, PORTS["whisper_en"] if _up(f"http://127.0.0.1:{PORTS['whisper_en']}/") else None)[0]))
    except Exception: return False

def _speak_plain(sentences, t_start, stop, barge=False, train=None, prebuffer_s=0.12, lead=None, anyone=False):
    """Clean playback on its own audio callback (100 ms device buffer), so the voice does not crackle or stutter.
    With barge=True a second thread listens to the microphone: the robot's own voice is subtracted (aec.py), and when what is left is speech AND matches YOUR voiceprint
    (speaker.py) the robot stops. The robot's echo can no longer cut it off (its voice does not match yours). The volume dips as soon as speech is seen, and comes back if it was not you.
    Returns (interrupted, prefix_audio_16k, first_sound_s, spoken_text)."""
    import queue, threading, speaker as spk
    from collections import deque
    from scipy.signal import resample_poly
    q, spoken, err = queue.Queue(maxsize=200), [], []
    def work():
        try:
            if train is not None:
                for ch in train: q.put(("pcm", ch))
            else:
                if lead is not None: q.put(("pcm", lead)); q.put(("pcm", np.zeros(24000*8//100, np.int16)))       # spoken lead-in ('Hmm,') plays while the real answer is still being prepared
                for sent in sentences:
                    if stop.is_set(): break
                    q.put(("sent", sent))
                    for ch in tts_stream(sent, guess_lang(sent)):
                        if stop.is_set(): break
                        if "content_ready" not in st_: st_["content_ready"] = time.time()                       # first audio of the real answer exists
                        q.put(("pcm", ch))
                    q.put(("pcm", np.zeros(24000*25//100, np.int16)))     # 0.25 s pause after each sentence
        except Exception as ex: err.append(ex)
        finally: q.put(("end", None))
    ring, lock = [np.zeros(0, np.int16)], threading.Lock()
    st_ = {"started": False, "first": None, "ended": False, "done": False, "gain": 1.0, "target": 1.0, "under": 0, "interrupted": False, "prefix": None, "t_int": None}
    refq = {"t": deque(maxlen=600), "e": deque(maxlen=600)}
    threading.Thread(target=work, daemon=True).start()      # only now: it uses ring and st_, and a voice that is ready at once got there before they existed
    def cb(out, frames, tinfo, status):
        if status: st_["under"] += 1
        with lock:
            b = ring[0]; n = min(frames, len(b)); blk = np.zeros(frames, np.float32); blk[:n] = b[:n]; ring[0] = b[n:]
            g0 = st_["gain"]; g1 = g0 + (st_["target"]-g0)*0.35; st_["gain"] = g1                     # smooth volume changes (no clicks)
            blk *= np.linspace(g0, g1, frames, dtype=np.float32); out[:, 0] = blk.astype(np.int16)
            if barge: refq["t"].append(time.time()); refq["e"].append(float(np.sqrt(np.mean(blk*blk))))      # what we play, 20 ms at a time (level only)
            if st_["first"] is None and n and np.abs(b[:n]).max() > 200: st_["first"] = time.time()
            if st_["ended"] and len(ring[0]) == 0 and n < frames: st_["done"] = True
    stream = sd.OutputStream(samplerate=24000, channels=1, dtype="int16", blocksize=480, latency=0.1, callback=cb)
    def mon():
        """microphone watcher while the robot talks (the mic signal has no robot echo: macOS voice processing or a headset)"""
        B = 480; _MIC.start(); _MIC.flush(); is_speech = make_vad("silero", 0.3); vp = None if anyone else spk.load(); noise, act, quiet, last_try, base = 80.0, 0.0, 0, 0.0, 150.0
        hist = deque(maxlen=54); t_speech = None; t_mon0 = time.time()
        ducked, cand, after, peak = 0, False, 0, 0.0      # blocks since the volume went down; enough voice heard to be a person; voice blocks heard AFTER the robot's own sound must be gone; loudest block
        def cut():
            st_["interrupted"] = True; st_["target"] = 0.0; st_["t_int"] = time.time() - (t_speech or time.time())
            st_["prefix"] = np.concatenate(list(hist)[-50:]); stop.set()
        try:
            if True:
                while not st_["done"] and not st_["interrupted"] and not stop.is_set():
                    x = _MIC.read().astype(np.float32)
                    e = x                                                       # already echo-cancelled by macOS (native/vpcap) or a headset: no echo to remove
                    if train is not None: continue
                    ei = np.clip(e, -32768, 32767).astype(np.int16); hist.append(ei)
                    lvl = float(np.sqrt(np.mean(e**2)))
                    sp = bool(is_speech(ei)) and lvl > max(550.0, 1.8*base) and lvl > 3*noise      # speech-like AND clearly louder than whatever is left of the robot's own voice
                    if not sp:
                        base = 0.97*base + 0.03*max(lvl, 60.0)                       # typical leftover echo while the robot talks
                        if lvl < base*0.7: noise = 0.98*noise + 0.02*min(lvl, 400.0)
                    if _ECHO.get('trace_on'): _ECHO.setdefault('trace', []).append((round(time.time()-t_mon0, 2), round(lvl), int(sp), round(st_['gain'], 2)))
                    prev = act; act = act + 1 if sp else max(0.0, act - 0.5)          # gaps INSIDE a short word ('S-t-o-p') only cost half a point, so one word is enough
                    quiet = 0 if sp else quiet + 1
                    _ECHO["mon"] = {"blocks": _ECHO.get("mon", {}).get("blocks", 0)+1, "sp": _ECHO.get("mon", {}).get("sp", 0)+int(sp), "maxcnt": max(_ECHO.get("mon", {}).get("maxcnt", 0), act), "lvl_max": round(max(_ECHO.get("mon", {}).get("lvl_max", 0), lvl)), "base": round(base), "noise": round(noise)}
                    if prev == 0 and act > 0: t_speech = time.time()
                    if act >= 2 or ducked: ducked += 1
                    if act >= 2: st_["target"] = 0.1                                  # your voice started: the robot gets quiet at once (60 ms)
                    if ducked and sp: peak = max(peak, lvl); after += ducked > DUCK_BLOCKS
                    if cand and after >= 2: cut(); return                             # he has been quiet for 0.27 s and the voice is still there: it is a person, not his own echo
                    if cand and quiet == 4:                                           # the sound ended together with his own voice: his echo, or one short word. Still quiet, he checks which
                        if _short_stop(np.concatenate(list(hist)[-40:])): cut(); return
                        _ECHO["leaks"] = _ECHO.get("leaks", 0) + 1; base = max(base, 0.6*peak); cand = False      # his own echo: the next one has to be louder than this to turn him down
                    if act == 0 and quiet >= 8 and st_["target"] < 1.0: st_["target"] = 1.0      # it was not you (a click, a cough): volume back after 0.25 s
                    if act >= 4.5 and (act - last_try >= 2 or last_try == 0) and act < 14:          # about 150 ms of voice: is it YOU? (robot leftovers and noise bursts score low)
                        last_try = act; w = np.concatenate(list(hist)[-min(int(act)+3, 27):])
                        sc = spk.verify(w, vp, 0.0)[1] if vp is not None else 1.0; _ECHO["barge_score"] = round(sc, 2); _ECHO.setdefault("barge_scores", []).append((round(sc, 2), round(lvl), round(act, 1)))
                        if _ECHO.get("probe"): continue                                            # test hook: only measure
                        if sc >= BARGE_TH: cand = True
                    if act == 0: last_try = 0
                    if act == 0 and quiet >= 8: ducked, cand, after, peak = 0, False, 0, 0.0
        except Exception as ex: err.append(ex)
    try:
        t_wait = time.time(); mon_th = None
        while True:
            try: kind, v = q.get(timeout=0.02)
            except queue.Empty: kind = None
            if kind == "sent": spoken.append(v)
            elif kind == "pcm":
                with lock: ring[0] = np.concatenate([ring[0], v])
            elif kind == "end":
                with lock: st_["ended"] = True
            if not st_["started"]:
                with lock: have = len(ring[0])
                if have >= 24000*prebuffer_s or st_["ended"]:
                    stream.start(); st_["started"] = True
                    if barge: mon_th = threading.Thread(target=mon, daemon=True); mon_th.start()
            if st_["interrupted"] or (stop.is_set() and st_["started"]): break
            if st_["done"] or (st_["ended"] and not st_["started"] and not len(ring[0])): break
            if time.time() - t_wait > 90: break
        if st_["interrupted"]: time.sleep(0.06)                                  # let the fade-out finish
        elif not stop.is_set() and st_["started"]: time.sleep(0.15)             # let the last buffer play out
    finally:
        st_["done"] = True
        if st_["interrupted"]: _MIC.guard = 0.0                              # you are talking: keep every frame after the stop, they are the start of your next sentence
        else: _MIC.hush()
        try: stream.stop(); stream.close()
        except Exception: pass
        if mon_th is not None: mon_th.join(timeout=1.0)
        if err and not stop.is_set(): stop.set()
    first = (st_["first"] - t_start) if (st_["first"] and t_start is not None) else None
    _ECHO["underruns"] = st_["under"]; _ECHO["content_ready"] = st_.get("content_ready"); _ECHO["mon_err"] = repr(err[:2]) if err else None
    if st_["interrupted"]: _ECHO["stop_ms"] = int(1000*(st_["t_int"] or 0)); _ECHO["dbg"] = f"AEC {(_AEC['ec'].erle_db() if _AEC['ec'] else 0):.0f} dB, voice match {_ECHO.get('barge_score')}"
    return st_["interrupted"], st_["prefix"], first, " ".join(spoken)

# ---- wake phrase "Hey G1" (listens for speech, transcribes the short phrase, accepts only "Hey G1") -------
import re as _re
_WAKE_LATIN = _re.compile(r"\b(g|gee|ji|jee|j|gi|ge)[\s,.\-]*(1|one|won|wan|van|wun)\b")   # "hey" is optional: the name alone is rare enough in speech ("hey G1", "G1", "gee one", "Jiwon" as Whisper hears it)
_WAKE_DEVA = _re.compile(r"(हे|है|हाय|हेय)[\s,.\-]*(जी|जि|ज़ी|गी)[\s,.\-]*(वन|1|एक|वान)|हे[\s,.\-]*जीवन")
def is_wake_phrase(text):
    """True only for 'Hey G1' and its common mis-hearings ('hey gee one', 'hey g one', 'हे जी वन'). 'Hey Jarvis' and other words do not wake it."""
    t = text.lower().strip()
    t = _re.sub(r"[^\w\sऀ-ॿ]", " ", t)
    return bool(_WAKE_LATIN.search(t) or _WAKE_DEVA.search(t) or _re.search(r"\bg1\b|\bg 1\b|\bji ?won\b|\bjee ?van\b|\bjeewan\b", t))

def _wake_gate(audio, log=None):
    """True = drop this segment (the trained wake-word model, models/wake_g1.npz, scores it below its threshold). No model file or G1_WAKE_MODEL=off: never drops."""
    if os.environ.get("G1_WAKE_MODEL") == "off": return False
    try:
        import wake_g1
        if not wake_g1.available(): return False
        sc = wake_g1.score(audio); drop = sc < wake_g1.threshold()
        if drop and log: log(f"(wake model: {sc:.2f} < {wake_g1.threshold():.2f}, ignored)")
        return drop
    except Exception as e:
        if log: log(f"(wake model not used: {str(e)[:60]})")
        return False

def wait_for_wake_phrase(lang="en", max_phrase_s=2.5, log=None, verify=None):
    """Blocks until someone says 'Hey G1'. The microphone is open only inside this function. Speech segments (Silero) shorter than max_phrase_s are transcribed by the local
    whisper server and checked with is_wake_phrase(); everything else is ignored. Returns the transcript that woke it."""
    is_speech = make_vad("silero", 0.5); frame = SR*30//1000; seg, quiet, n = [], 0, 0
    from collections import deque; pre = deque(maxlen=10)
    import contextlib
    with contextlib.nullcontext(_MIC) as s:
        while True:
            x = s.read(); n += 1; sp = is_speech(x)
            if sp:
                if not seg: seg = list(pre)
                seg.append(x); quiet = 0
            elif seg:
                seg.append(x); quiet += 1
                if quiet >= 12:                                   # 360 ms of quiet: the phrase is over
                    audio = np.concatenate(seg); seg, quiet = [], 0
                    if 0.25 < len(audio)/SR < max_phrase_s:
                        if _wake_gate(audio, log): continue                            # the trained 'Hey G1' model says no: Whisper is not even run
                        text = stt(audio, "en", prompt="Hey G1.")      # always English for the wake phrase: language auto-detect heard 'Hey G1' as Spanish
                        if log: log(text)
                        if is_wake_phrase(text):
                            if verify is None: return text
                            ok, sc = verify(audio)                       # only the enrolled voice may wake it
                            if log: log(f"{'accepted' if ok else 'NOT your voice, ignored'} (voice match {sc:.2f})")
                            if ok: return text
            else: pre.append(x)
            if seg and len(seg)*0.03 > max_phrase_s + 1: seg, quiet = [], 0   # a long talk is not a wake phrase

# ---- text to speech (Kokoro, offline; Piper kept as fallback) -------------------
KOKORO_DIR = Path.home()/"Downloads"/"voiceai"/".local"/"models"
VOICE = {"en": "af_heart", "hi": "hf_alpha"}   # Kokoro voices. Other Hindi: hf_beta, hm_omega, hm_psi (male). Other English: af_bella, af_nicole, am_adam, bf_emma
USE_KOKORO = PROFILE != "pi"      # on the Pi the voice is Piper (small, fast on CPU)
_voices, _kokoro = {}, []
MAYA_PORT = 8780
MAYA_BIN = Path(__file__).resolve().parent/".maya-venv"/"bin"/"maya-server"
MAYA_VOICE = {"hi": os.environ.get("MAYA_VOICE_HI", "Ahana"), "en": os.environ.get("MAYA_VOICE_EN", "Vaidehi")}   # `maya --list-voices` shows all 21
def ensure_maya():
    """Starts the local Maya 2 voice server (open source, Apache 2.0, Hindi + English, runs on this Mac) if it is installed and not running yet. Returns True when it is ready."""
    url = f"http://127.0.0.1:{MAYA_PORT}/health"
    if PROFILE == "pi": return False
    if _up(url): return True
    if not MAYA_BIN.exists(): return False
    subprocess.Popen([str(MAYA_BIN), "--port", str(MAYA_PORT), "--bits", "8"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(240):
        if _up(url): return True
        time.sleep(0.5)
    return False

def _tts_maya(text, lang):
    """Maya 2 on this Mac (MLX, 8-bit): first audio ~0.15 s, faster than real time. Returns (int16, rate) or None if the server is not available."""
    if PROFILE == "pi" or not _up(f"http://127.0.0.1:{MAYA_PORT}/health"): return None
    try:
        r = requests.post(f"http://127.0.0.1:{MAYA_PORT}/v1/audio/speech", json={"input": text, "voice": MAYA_VOICE[lang], "language": lang, "response_format": "wav", "normalize": True}, timeout=30)
        r.raise_for_status()
        with wave.open(io.BytesIO(r.content)) as f: return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16), f.getframerate()
    except Exception as e: print(f"   (Maya voice failed, using Kokoro: {e})"); return None

def _tts_cloud(text, lang):
    """Optional human-grade cloud voices, chosen by the environment: G1_TTS=elevenlabs (needs ELEVENLABS_API_KEY, optional ELEVENLABS_VOICE_ID) or G1_TTS=sarvam
    (needs SARVAM_API_KEY, optional SARVAM_SPEAKER). Needs internet. Returns (int16, rate) or None if not configured / the call fails (then the offline Kokoro voice is used)."""
    kind = os.environ.get("G1_TTS", "").lower()
    try:
        if kind == "elevenlabs" and os.environ.get("ELEVENLABS_API_KEY"):
            vid = os.environ.get("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")      # any multilingual voice from the ElevenLabs library speaks Hindi too
            r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=pcm_16000", headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                              json={"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2"), "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3}}, timeout=20)
            r.raise_for_status(); return np.frombuffer(r.content, dtype=np.int16), 16000
        if kind == "sarvam" and os.environ.get("SARVAM_API_KEY"):
            import base64
            r = requests.post("https://api.sarvam.ai/text-to-speech", headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                              json={"text": text, "target_language_code": "hi-IN" if lang == "hi" else "en-IN", "speaker": os.environ.get("SARVAM_SPEAKER", "anushka"),
                                    "model": os.environ.get("SARVAM_MODEL", "bulbul:v2"), "speech_sample_rate": 16000}, timeout=20)
            r.raise_for_status(); w = base64.b64decode(r.json()["audios"][0])
            with wave.open(io.BytesIO(w)) as f: return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16), f.getframerate()
    except Exception as e: print(f"   (cloud voice failed, using the offline voice: {e})")
    return None

def tts(text, lang="en"):
    """Returns (int16 samples, sample rate). Kokoro-82M (24 kHz) is far more natural than Piper; Hindi must be written in Devanagari for it."""
    import rules; text = rules.speakable(text, lang)
    c = _tts_maya(text, lang) or _tts_cloud(text, lang)
    if c is not None: return c
    if USE_KOKORO and (KOKORO_DIR/"kokoro-v1.0.onnx").exists():
        try:
            if not _kokoro:
                from kokoro_onnx import Kokoro; _kokoro.append(Kokoro(str(KOKORO_DIR/"kokoro-v1.0.onnx"), str(KOKORO_DIR/"voices-v1.0.bin")))
            a, r = _kokoro[0].create(text, voice=VOICE[lang], speed=1.0, lang="hi" if lang == "hi" else "en-us")
            return np.clip(a*32767, -32768, 32767).astype(np.int16), r
        except ImportError: pass
    from piper import PiperVoice
    name = "en_US-lessac-medium" if lang == "en" else "hi_IN-pratham-medium"
    if name not in _voices: _voices[name] = PiperVoice.load(str(MODELS/f"{name}.onnx"))
    v = _voices[name]; chunks = list(v.synthesize(text))
    return np.concatenate([np.frombuffer(c.audio_int16_bytes, dtype=np.int16) for c in chunks]), chunks[0].sample_rate

FILLERS = {"en": ["Hmm.", "Okay.", "Sure.", "Well."], "hi": ["हम्म।", "अच्छा।", "ठीक है।"]}   # short spoken lead-ins, made once at start-up (Maya) and played from memory in ~0.05 s
_FILL = {"pcm": {}, "last": None}
def make_fillers():
    for lang, words_ in FILLERS.items():
        for w in words_:
            try:
                a = np.concatenate(list(tts_stream(w, lang))); idx = np.where(np.abs(a) > 400)[0]
                if len(idx): a = a[max(0, idx[0]-480):idx[-1]+960]           # cut the silence the voice adds before and after the word
                if len(a): _FILL["pcm"][(lang, w)] = a
            except Exception: pass
def pick_filler(text):
    """A lead-in in the language of the question, never the same twice in a row; None if none could be made."""
    import random
    lang = guess_lang(text); c = [k for k in _FILL["pcm"] if k[0] == lang and k != _FILL["last"]]
    if not c: return None
    k = random.choice(c); _FILL["last"] = k; return _FILL["pcm"][k]

def warm_up():
    """Runs one tiny request through every model so the first real answer is not slow (models are loaded lazily and parts can be swapped out)."""
    try: stt(np.zeros(SR, np.int16), "en")
    except Exception: pass
    try: list(ask_stream([], "Hi", "local"))
    except Exception: pass
    for t_, l_ in (("Hello.", "en"), ("नमस्ते।", "hi")):
        try: list(tts_stream(t_, l_))
        except Exception: pass
    make_fillers()

def guess_lang(text):
    return "hi" if any("ऀ" <= ch <= "ॿ" for ch in text) else "en"
