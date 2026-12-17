"""Demo 5: fully offline assistant, no internet at all: wake word -> Whisper (local) -> Llama (local) -> Piper (local).
   Say 'Hey Jarvis' ONCE, then keep talking: it stays awake and listens after every answer.
     - 'stop', 'sleep', 'goodbye', 'that's all'  -> goes back to sleep (waits for 'Hey Jarvis' again)
     - 'turn off', 'shut down', 'power off'      -> switches itself off completely: the microphone is closed and the program ends
     - 10 s of silence                           -> goes back to sleep by itself
   The microphone (orange icon in the Mac menu bar) is open while it waits for the wake word and while it listens; it is closed while the robot talks and thinks.
   Heard audio is saved in out/live/ so a misheard sentence can be replayed. Turn Wi-Fi off to prove it is offline. Ctrl+C also quits."""
import re, sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
from g1voice import _up
from openwakeword.model import Model
IDLE_S = 10
SLEEP = ("stop", "sleep", "go to sleep", "goodbye", "good bye", "bye", "that's all", "thats all", "that is all", "never mind", "nevermind", "be quiet")
OFF = ("turn off", "switch off", "shut down", "shutdown", "power off", "exit")
def words(t): return re.sub(r"[^\w\s']", " ", t.lower()).split()
def intent(text):
    """'off' / 'sleep' / 'noise' (nothing real was said, e.g. [whoosh]) / 'chat'. Note: later 'stop' must also halt robot motion (the AI brain's job)."""
    if re.fullmatch(r"\s*[\[\(].*[\]\)]\s*", text) or len(words(text)) == 0: return "noise"
    w = " ".join(words(text))
    if len(w.split()) <= 6 and any(p in w for p in OFF): return "off"
    if (len(w.split()) <= 3 and "stop" in w.split()) or (len(w.split()) <= 6 and any(p in w for p in SLEEP if p != "stop")): return "sleep"
    return "chat"
def say(text):
    a, r = tts(text, "en"); play(a, r)
def save_heard(audio, n): 
    d = Path(__file__).parent.parent/"out/live"; d.mkdir(parents=True, exist_ok=True); save_wav(d/f"heard_{n:03d}.wav", audio)

if __name__ == "__main__":
    started = []   # model servers this run started (stopped again on exit; ones that were already running are left alone)
    if not _up(f"http://127.0.0.1:{PORTS['whisper']}/"): started.append(f"whisper-server.*--port {PORTS['whisper']}")
    if not _up(f"http://127.0.0.1:{PORTS['llama']}/health"): started.append(f"llama-server.*--port {PORTS['llama']}")
    ensure_whisper("small.en", "en"); ensure_llama()
    m = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx"); n = 0
    def wait_for_wake():
        with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=1280) as s:   # mic open only inside this block
            while True:
                d, _ = s.read(1280)
                if m.predict(d[:, 0])["hey_jarvis"] > 0.5: m.reset(); return
    try:
        while True:
            print("\nSleeping (mic open for the wake word only). Say 'Hey Jarvis'..."); wait_for_wake()
            hist = []; say("Yes?"); print("Awake. Talk to me. Say 'stop' or 'sleep' to sleep, 'turn off' to quit.")
            while True:
                audio = record_until_silence(max_s=IDLE_S+10, start_timeout_s=IDLE_S)
                if audio is None: print(f"({IDLE_S} s of silence) going to sleep"); say("Going to sleep."); break
                n += 1; save_heard(audio, n); t_end = time.time(); text = stt(audio, "en"); print(f"You: {text}")
                what = intent(text)
                if what == "noise": continue                       # nothing real was said: keep listening, no reply
                if what == "off": say("Switching off. Goodbye."); print("Switched off. Microphone closed."); raise SystemExit
                if what == "sleep": say("Okay, going to sleep."); break
                reply = ask(hist, text, "local"); print(f"G1:  {reply}")
                snd, r = tts(reply, "en"); print(f"   [stopped talking -> first sound: {time.time()-t_end:.2f}s, all offline]"); play(snd, r); time.sleep(0.3)
    except KeyboardInterrupt: print("\nStopped. Microphone closed.")
    finally:
        for pat in started: subprocess.run(["pkill", "-f", pat])
