"""Demo 5: fully offline assistant, no internet at all: wake word -> Whisper (local) -> Llama (local) -> Piper (local).
   Say 'Hey Jarvis' ONCE, then keep talking: it stays awake and listens after every answer.
     - 'stop', 'sleep', 'goodbye', 'that's all'  -> goes back to sleep (waits for 'Hey Jarvis' again)       Hindi: 'रुको', 'सो जाओ', 'अलविदा'
     - 'turn off', 'shut down', 'power off'      -> switches itself off completely: mic closed, program ends   Hindi: 'बंद कर दो', 'शट डाउन'
     - 10 s of silence                           -> goes back to sleep by itself
   Options:  --lang en (default, fast)  |  hi (Hindi)  |  auto (Hindi, English or Hinglish: Whisper picks, slower, Hinglish is the weakest case)
             --barge-in   you can talk over the robot and it stops (echo-gated, no real echo cancellation: speak clearly louder than the robot; see V08 notes)
   The microphone (orange icon in the Mac menu bar) is open while it waits for the wake word and while it listens; it is closed while the robot thinks, and open (with --barge-in) while it talks.
   Heard audio is saved in out/live/ so a misheard sentence can be replayed. Turn Wi-Fi off to prove it is offline. Ctrl+C also quits."""
import argparse, re, sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
from g1voice import _up, _ECHO
IDLE_S = 10
SLEEP = ("stop", "sleep", "go to sleep", "goodbye", "good bye", "bye", "that's all", "thats all", "that is all", "never mind", "nevermind", "be quiet",
         "रुको", "रुक जाओ", "सो जाओ", "अलविदा", "बस करो", "बस इतना ही", "चुप हो जाओ")
OFF = ("turn off", "switch off", "shut down", "shutdown", "power off", "exit", "बंद कर दो", "बंद हो जाओ", "शट डाउन", "स्विच ऑफ")
SAY = {"en": {"yes": "Yes?", "sleep": "Okay, going to sleep.", "idle": "Going to sleep.", "off": "Switching off. Goodbye."},
       "hi": {"yes": "जी?", "sleep": "ठीक है, मैं सोने जा रहा हूँ।", "idle": "मैं सोने जा रहा हूँ।", "off": "बंद कर रहा हूँ। अलविदा।"}}
MODES = {"en": ("small.en", "en"), "hi": ("large-v3-turbo", "hi"), "auto": ("large-v3-turbo", "auto")}
def words(t): return re.sub(r"[^\w\s'\u0900-\u0963\u0966-\u097f]", " ", t.lower()).split()   # keeps Devanagari vowel marks, drops the danda
def intent(text):
    """'off' / 'sleep' / 'noise' (nothing real was said, e.g. [whoosh]) / 'chat'. Note: later 'stop' must also halt robot motion (the AI brain's job)."""
    if re.fullmatch(r"\s*[\[\(].*[\]\)]\s*", text) or len(words(text)) == 0: return "noise"
    w = " ".join(words(text)); k = len(w.split())
    if k <= 6 and any(p in w for p in OFF): return "off"
    if (k <= 3 and "stop" in w.split()) or (k <= 6 and any(p in w for p in SLEEP if p != "stop")): return "sleep"
    return "chat"
def save_heard(audio, n):
    d = Path(__file__).parent.parent/"out/live"; d.mkdir(parents=True, exist_ok=True); save_wav(d/f"heard_{n:03d}.wav", audio)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--lang", choices=list(MODES), default="en"); ap.add_argument("--barge-in", action="store_true")
    ap.add_argument("--device", default="", help="part of the name of the mic AND speaker to use, e.g. --device MacBook (default: the Mac's current default devices, which may be Bluetooth earbuds)"); args = ap.parse_args()
    if args.device:   # pick mic and speaker by name, without changing the Mac's own settings
        ds = sd.query_devices(); find = lambda ch: next((i for i, d in enumerate(ds) if args.device.lower() in d["name"].lower() and d[ch] > 0), None)
        i_in, i_out = find("max_input_channels"), find("max_output_channels")
        if i_in is None or i_out is None: sys.exit(f"no input and output device with '{args.device}' in its name: " + ", ".join(d["name"] for d in ds))
        sd.default.device = (i_in, i_out)
    print(f"mic: {sd.query_devices(kind='input')['name']}  |  speaker: {sd.query_devices(kind='output')['name']}")
    model, wlang = MODES[args.lang]; ui = "hi" if args.lang == "hi" else "en"
    def say(key): a, r = tts(SAY[ui][key], ui); play(a, r)
    started = []   # model servers this run started (stopped again on exit; ones that were already running are left alone)
    if not _up(f"http://127.0.0.1:{PORTS['whisper']}/"): started.append(f"whisper-server.*--port {PORTS['whisper']}")
    if not _up(f"http://127.0.0.1:{PORTS['llama']}/health"): started.append(f"llama-server.*--port {PORTS['llama']}")
    ensure_whisper(model, wlang); ensure_llama()
    from openwakeword.model import Model
    m = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx"); n = 0
    def wait_for_wake():
        with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=1280) as s:   # mic open only inside this block
            while True:
                d, _ = s.read(1280)
                if m.predict(d[:, 0])["hey_jarvis"] > 0.5: m.reset(); return
    try:
        while True:
            print(f"\nSleeping [{args.lang}] (mic open for the wake word only). Say 'Hey Jarvis'..."); wait_for_wake()
            hist, prefix = [], None; say("yes"); print("Awake. Talk to me. Say 'stop' or 'sleep' to sleep, 'turn off' to quit.")
            while True:
                audio = record_until_silence(max_s=IDLE_S+15, start_timeout_s=IDLE_S, prefix=prefix); prefix = None
                if audio is None: print(f"({IDLE_S} s of silence) going to sleep"); say("idle"); break
                n += 1; save_heard(audio, n); t_end = time.time(); text = stt(audio, wlang); print(f"You: {text}")
                what = intent(text)
                if what == "noise": continue                       # nothing real was said: keep listening, no reply
                if what == "off": say("off"); print("Switched off. Microphone closed."); raise SystemExit
                if what == "sleep": say("sleep"); break
                reply = ask(hist, text, "local"); print(f"G1:  {reply}")
                snd, r = tts(reply, guess_lang(reply)); print(f"   [stopped talking -> first sound: {time.time()-t_end:.2f}s, all offline]")
                if args.barge_in:
                    done, prefix = play_interruptible(snd, r)
                    if done: print(f"   (interrupted: listening; stopped after {_ECHO.get('stop_ms', 0)} ms of your voice)")
                else: play(snd, r)
                time.sleep(0.3)
    except KeyboardInterrupt: print("\nStopped. Microphone closed.")
    finally:
        for pat in started: subprocess.run(["pkill", "-f", pat])
