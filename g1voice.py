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
STT_PROMPT = "A person talks to a home robot in plain spoken English. Numbers and short words are written as words, for example: I eat one apple, move forward two steps."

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

def record_until_silence(max_s=12, silence_ms=900, start_timeout_s=8, vad="silero", threshold=0.5, warmup_frames=5, aggressiveness=2):
    """Records one spoken phrase: waits for speech, stops after silence_ms of quiet.
    vad="silero" (default, threshold 0.5) or "webrtc". warmup_frames: the first frames of a new stream are ignored, because WebRTC flags the first 3-4 frames of ANY
    input as speech (V08 finding) and would start a recording on silence."""
    is_speech = make_vad(vad, threshold, aggressiveness); frame = SR*30//1000  # 30 ms frames
    out, heard, quiet, t0, n = [], False, 0, time.time(), 0
    from collections import deque; pre = deque(maxlen=15)  # 450 ms pre-roll: Silero fires ~300 ms after the first sound, WebRTC after the first syllable; keep what came before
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
    subprocess.Popen([str(WHISPER_BIN/"whisper-server"), "-m", str(WHISPER_MODELS[model]), "--port", str(PORTS["whisper"]), "-l", lang, "-t", "4", "-nt", "--prompt", STT_PROMPT, "-bs", "5"],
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
    r.raise_for_status(); return r.json().get("text", "").strip()

# ---- AI brain (any OpenAI-style chat API: AskG1, a cloud model, or local llama.cpp) ----
SYSTEM = ("You are G1, a friendly helper robot. You hear people through a microphone and answer through a speaker. "
          "Reply in one or two short spoken sentences. No lists, no markdown, no emoji. Reply in the language the person used "
          "(English, Hindi in Devanagari, or Hinglish).")

def ask(history, text, mode="local"):
    if mode == "askg1":
        base, key, model = os.environ["ASKG1_BASE_URL"].rstrip("/"), os.environ["ASKG1_API_KEY"], os.environ.get("ASKG1_MODEL", "g1-chat")
        url, headers = f"{base}/v1/chat/completions", {"authorization": f"Bearer {key}"}
    else:
        url, headers, model = f"http://127.0.0.1:{PORTS['llama']}/v1/chat/completions", {}, "local"
    msgs = [{"role": "system", "content": SYSTEM}] + history[-8:] + [{"role": "user", "content": text}]
    r = requests.post(url, headers=headers, json={"model": model, "messages": msgs, "max_tokens": 120, "temperature": 0.5}, timeout=60)
    r.raise_for_status(); reply = r.json()["choices"][0]["message"]["content"].strip()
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
