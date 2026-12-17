"""Shared helpers for the G1 voice demos: record, play, speech-to-text, AI, text-to-speech, timing."""
import io, json, os, subprocess, time, wave, urllib.request
from pathlib import Path
import numpy as np
import requests
import sounddevice as sd

ROOT = Path(__file__).parent
MODELS = ROOT / "models"
VOICE_ROOT = Path(os.environ.get("VOICEAI_REPO", "/Users/karan/Downloads/voiceai"))
WHISPER_BIN = VOICE_ROOT / ".local/whisper.cpp/build/bin"
WHISPER_MODELS = {"small.en": VOICE_ROOT / ".local/models/ggml-small.en-q5_1.bin",
                  "large-v3-turbo": VOICE_ROOT / ".local/models/ggml-large-v3-turbo-q5_0.bin"}
LLAMA_MODEL = VOICE_ROOT / ".local/models/Llama-3.2-3B-Instruct-Q4_K_M.gguf"
SR = 16000  # 16 kHz mono 16-bit: what Whisper, openWakeWord, WebRTC VAD and our voice server all want
PORTS = {"whisper": 8767, "llama": 8090}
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

def record_until_silence(max_s=12, silence_ms=900, start_timeout_s=8, vad="silero", threshold=0.5, warmup_frames=5, aggressiveness=2, prefix=None, preroll_ms=1000):
    """Records one spoken phrase: waits for speech, stops after silence_ms of quiet.
    vad="silero" (default, threshold 0.5) or "webrtc". warmup_frames: the first frames of a new stream are ignored, because WebRTC flags the first 3-4 frames of ANY
    input as speech (V08 finding) and would start a recording on silence.
    prefix: audio already captured (after a barge-in) that the recording continues from."""
    is_speech = make_vad(vad, threshold, aggressiveness); frame = SR*30//1000  # 30 ms frames
    out, heard, quiet, t0, n = ([prefix], True, 0, time.time(), 0) if prefix is not None else ([], False, 0, time.time(), 0)
    from collections import deque; pre = deque(maxlen=preroll_ms//30)  # pre-roll: Silero fires a median 120 ms after speech starts but 12 % of sentences >450 ms late (soft starts), so keep 1 s (a 450 ms pre-roll cut first words in the 17 Dec recording)
    with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=frame) as s:
        while time.time()-t0 < max_s:
            data, _ = s.read(frame); chunk = data[:, 0]; n += 1
            speech = is_speech(chunk) and n > warmup_frames
            if speech:
                if not heard: out.extend(pre)
                heard, quiet = True, 0
            elif heard: quiet += 30
            if heard: out.append(chunk)
            else:
                pre.append(chunk)
                if time.time()-t0 > start_timeout_s: return None
            if heard and quiet >= silence_ms: break
    return np.concatenate(out) if out else None

def play(samples, rate):
    sd.play(samples, rate); sd.wait()

_ECHO = {"delay": None, "k": None}   # learned: how many 30 ms frames the robot's voice takes to reach the mic, and mic level / playback level

def _calibrate_echo(mic, ref, min_frames=30):
    """From a reply played with nobody talking: finds the speaker-to-mic delay (frames) and the echo ratio. Returns (delay, ratio) or None if the echo is not clearly visible."""
    m, r = np.asarray(mic, float), np.asarray(ref[:len(mic)], float)
    if len(m) < min_frames: return None
    best = max(((np.corrcoef(m[d:], r[:len(r)-d])[0, 1], d) for d in range(2, 25)), default=(0, 0))
    if not best[0] > 0.4: return None
    d = best[1]; rat = [m[j]/max(r[max(0, j-d-2):j-d+3]) for j in range(d+2, len(m)) if max(r[max(0, j-d-2):j-d+3]) > 500]
    return (d, float(np.percentile(rat, 90))) if len(rat) >= 10 else None

def play_interruptible(samples, rate, margin=1.5, n_frames=3, floor=400.0, vad="silero", calib_frames=45):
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

def ensure_whisper(model="small.en", lang="en"):
    url = f"http://127.0.0.1:{PORTS['whisper']}/"
    if _up(url): return
    env = dict(os.environ, DYLD_LIBRARY_PATH=str(WHISPER_BIN))
    extra = ["--prompt", STT_PROMPT, "-bs", "5"] if model.endswith(".en") or lang == "en" else []   # the English hint would bias Hindi/auto towards English
    subprocess.Popen([str(WHISPER_BIN/"whisper-server"), "-m", str(WHISPER_MODELS[model]), "--port", str(PORTS["whisper"]), "-l", lang, "-t", "4", "-nt"] + extra,
                     env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if _up(url): return
        time.sleep(0.5)
    raise RuntimeError("whisper server did not start")

def ensure_llama():
    url = f"http://127.0.0.1:{PORTS['llama']}/health"
    if _up(url): return
    subprocess.Popen(["llama-server", "-m", str(LLAMA_MODEL), "--port", str(PORTS["llama"]), "-c", "2048", "-ngl", "99"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        if _up(url): return
        time.sleep(0.5)
    raise RuntimeError("llama server did not start")

# ---- speech to text ---------------------------------------------------------
def stt(samples, lang="en"):
    r = requests.post(f"http://127.0.0.1:{PORTS['whisper']}/inference", files={"file": ("a.wav", wav_bytes(samples), "audio/wav")},
                      data={"response_format": "json", "language": lang, "temperature": "0.0"}, timeout=120)
    r.raise_for_status(); text = r.json().get("text", "").strip()
    return "" if (lang == "en" and is_prompt_echo(text)) else text

# ---- AI brain (any OpenAI-style chat API: AskG1, a cloud model, or local llama.cpp) ----
SYSTEM = ("You are G1, a friendly helper robot. You hear people through a microphone and answer through a speaker. "
          "Reply in one or two short spoken sentences. No lists, no markdown, no emoji. Reply in the language the person used "
          "(English, Hindi in Devanagari, or Hinglish).")

def trim_to_sentence(text):
    """Cuts text that was stopped by the token limit back to its last complete sentence (. ! ? or the Hindi danda). Unchanged if it has no full sentence."""
    import re
    m = list(re.finditer(r"[.!?।](?=\s|$)", text))
    return text[:m[-1].end()].strip() if m else text

def ask(history, text, mode="local"):
    if mode == "askg1":
        base, key, model = os.environ["ASKG1_BASE_URL"].rstrip("/"), os.environ["ASKG1_API_KEY"], os.environ.get("ASKG1_MODEL", "g1-chat")
        url, headers = f"{base}/v1/chat/completions", {"authorization": f"Bearer {key}"}
    else:
        url, headers, model = f"http://127.0.0.1:{PORTS['llama']}/v1/chat/completions", {}, "local"
    msgs = [{"role": "system", "content": SYSTEM}] + history[-8:] + [{"role": "user", "content": text}]
    r = requests.post(url, headers=headers, json={"model": model, "messages": msgs, "max_tokens": 120, "temperature": 0.5}, timeout=60)
    r.raise_for_status(); ch = r.json()["choices"][0]; reply = ch["message"]["content"].strip()
    if ch.get("finish_reason") == "length": reply = trim_to_sentence(reply)   # hit the 120-token limit: do not speak a sentence cut in half
    history += [{"role": "user", "content": text}, {"role": "assistant", "content": reply}]
    return reply

# ---- text to speech (Piper, offline) -----------------------------------------
_voices = {}
def tts(text, lang="en"):
    from piper import PiperVoice
    name = "en_US-lessac-medium" if lang == "en" else "hi_IN-pratham-medium"
    if name not in _voices: _voices[name] = PiperVoice.load(str(MODELS/f"{name}.onnx"))
    v = _voices[name]; chunks = list(v.synthesize(text))
    return np.concatenate([np.frombuffer(c.audio_int16_bytes, dtype=np.int16) for c in chunks]), chunks[0].sample_rate

def guess_lang(text):
    return "hi" if any("ऀ" <= ch <= "ॿ" for ch in text) else "en"
