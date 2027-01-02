"""Demo 5: fully offline assistant, no internet at all: wake word -> Whisper (local) -> Llama (local) -> Piper (local).
   Say 'Hey G1' ONCE, then keep talking: it stays awake and listens after every answer.
     - 'stop', 'sleep', 'goodbye', 'that's all'  -> goes back to sleep (waits for 'Hey G1' again)       Hindi: 'रुको', 'सो जाओ', 'अलविदा'
     - 'turn off', 'shut down', 'power off'      -> switches itself off completely: mic closed, program ends   Hindi: 'बंद कर दो', 'शट डाउन'
     - 10 s of silence                           -> goes back to sleep by itself
   Options:  --lang en (default, fast)  |  hi (Hindi)  |  auto (Hindi, English or Hinglish: Whisper picks, slower, Hinglish is the weakest case)
             --barge-in   you can talk over the robot and it stops (echo-gated: stops when your voice is louder than the robot's own echo, checked every 30 ms)
   The microphone (orange icon in the Mac menu bar) is open while it waits for the wake word and while it listens; it is closed while the robot thinks, and open (with --barge-in) while it talks.
   Heard audio is saved in out/live/ so a misheard sentence can be replayed. Turn Wi-Fi off to prove it is offline. Ctrl+C also quits."""
import os, sys
if "--profile" in sys.argv and sys.argv[sys.argv.index("--profile")+1:][:1] == ["pi"]: os.environ["G1_PROFILE"] = "pi"   # must be set before g1voice is imported
import argparse, re, sys, threading; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
from g1voice import _up, _ECHO, wait_for_wake_phrase, calibrate_delay, _REC, warm_up, level_db, ensure_maya, MAYA_PORT
IDLE_S = 30
SIL_MS = 450   # end-of-speech wait: this is part of the delay you FEEL (0.45 s); 800 cut nobody off less but felt slow. A sentence that ends in 'the/and/to...' is joined with the next part
SLEEP = ("stop", "sleep", "go to sleep", "goodbye", "good bye", "bye", "that's all", "thats all", "that is all", "never mind", "nevermind", "be quiet",
         "ruko", "ruk jao", "so jao", "chup raho", "bas karo", "alvida", "good night", "गुड नाइट", "शुभ रात्रि", "बाय", "बाय बाय", "स्लीप", "गो टू स्लीप",   # Hinglish and how Whisper writes English words in Devanagari
         "रुको", "रुक जाओ", "रुक जाइए", "रुकिए", "सो जाओ", "सो जा", "सोजा", "सो जाइए", "सो जाइये", "अलविदा", "बस करो", "बस कीजिए", "बस इतना ही", "बस हो गया", "बस काफी है", "चुप हो जाओ", "चुप रहो", "चुप हो जाइए", "ठीक है बस")
OFF = ("turn off", "switch off", "shut down", "shutdown", "power off", "exit", "बंद कर दो", "बंद हो जाओ", "शट डाउन", "स्विच ऑफ", "टर्न ऑफ", "टर्न आफ", "तरन अफ", "टर्नऑफ", "टर्न अफ", "तर्न ऑफ")
SAY = {"en": {"yes": "Yes?", "sleep": "Okay, going to sleep.", "idle": "Going to sleep.", "off": "Switching off. Goodbye."},
       "hi": {"yes": "जी?", "sleep": "ठीक है, मैं सोने जा रहा हूँ।", "idle": "मैं सोने जा रहा हूँ।", "off": "बंद कर रहा हूँ। अलविदा।"}}
MODES = {"en": ("small.en", "en"), "hi": ("small-multi", "hi"), "auto": ("small-multi", "auto")} if os.environ.get("G1_PROFILE") == "pi" else {"en": ("large-v3-turbo", "en"), "en-fast": ("small.en", "en"), "hi": ("large-v3", "hi"), "auto": ("large-v3", "auto")}
def timed(gen, t0):
    """Prints when the model's first sentence arrived (for finding where the delay is)."""
    first = True
    for s in gen:
        if first: print(f"   [model first sentence at {time.time()-t0:.2f}s after you stopped]"); first = False
        yield s

INTERRUPT_WORDS = {"hey", "ok", "okay", "no", "please", "g1", "ji", "stop", "wait", "hold", "on", "it", "one", "second", "just", "a", "pause", "enough", "quiet", "ruko", "plz", "oh", "uh", "um", "sorry",
                   "जी", "हाँ", "हां", "अरे", "रुको", "रुकिए", "ठहरो", "ठहरिए", "बस", "चुप", "एक", "मिनट", "सेकंड", "प्लीज़", "प्लीज", "सुनो", "ओके", "ज़रा", "जरा", "ज़रा-सा", "रुकना", "थोड़ा", "ठहर", "रुक", "जाओ", "जाइए", "जाइये", "अभी", "रहो", "हो"}
def interrupt_only(text):
    """True when the sentence is only 'stop / wait / hold on' style words (said while cutting in): it is the interruption itself, not a new question."""
    w = re.sub(r"[^\w\s\u0900-\u0963\u0966-\u097f]", " ", text.lower()).split()
    return 0 < len(w) <= 8 and all(x in INTERRUPT_WORDS for x in w) and any(x in w for x in ("stop", "wait", "hold", "pause", "enough", "quiet", "ruko", "second", "रुको", "रुकिए", "रुक", "ठहर", "ठहरो", "ठहरिए", "बस", "चुप", "मिनट", "सेकंड"))

def words(t): return re.sub(r"[^\w\s'\u0900-\u0963\u0966-\u097f]", " ", t.lower()).split()   # keeps Devanagari vowel marks, drops the danda
def intent(text):
    """'off' / 'sleep' / 'noise' (nothing real was said, e.g. [whoosh]) / 'chat'. Note: later 'stop' must also halt robot motion (the AI brain's job)."""
    if re.fullmatch(r"\s*[\[\(].*[\]\)]\s*", text) or len(words(text)) == 0: return "noise"
    w = " ".join(words(text)); k = len(w.split())
    if k <= 6 and any(p in w for p in OFF) and not re.search(r"\b(light|lights|led|lamp|bulb)\b|लाइट|लाईट|बत्ती|बल्ब|लैंप", w): return "off"   # "turn off the light" is a light command, not a shutdown
    if (k <= 3 and "stop" in w.split()) or (k <= 6 and any(p in w for p in SLEEP if p != "stop")): return "sleep"
    return "chat"
def save_heard(audio, n):
    d = Path(os.environ.get("G1_LIVE_DIR") or Path(__file__).parent.parent/"out/live"); d.mkdir(parents=True, exist_ok=True); save_wav(d/f"heard_{n:03d}.wav", audio)


_PHANTOM = {"thank you", "thanks", "thank you so much", "bye", "bye bye", "goodbye", "you", "okay", "ok", "yeah", "yes", "no", "hmm", "uh", "um", "oh", "so", "the", "i", "what", "thanks for watching",
            "धन्यवाद", "शुक्रिया", "बाय", "ठीक है", "हाँ", "हां", "नहीं", "हम्म", "अच्छा", "ओके"}
def _is_phantom(text, level, speech_ms):
    """Whisper invents short polite phrases on faint noise ('Thank you.', 'Bye.', 'धन्यवाद'). A real 'thank you' is spoken at normal level for at least 0.6 s."""
    import re as _r
    raw = text.strip()
    if not raw or raw.startswith("[") or raw.startswith("("): return True
    t = _r.sub(r"[.,!?;:\"'()\[\]\-।]", " ", raw.lower()).strip(); t = _r.sub(r"\s+", " ", t)      # ASCII punctuation and the danda only: \w would strip Devanagari vowel signs
    if not t: return True
    return t in _PHANTOM and (level < -38 or speech_ms < 600)

def _log_turn(heard, replied, lang, n):
    """Conversation track: what the speech-to-text heard and what the robot answered, one JSON line per turn (out/live/conversation_<date>.jsonl), so wrong answers can be traced to a misheard question or a bad reply."""
    import json, datetime
    d = Path(os.environ.get("G1_LIVE_DIR") or Path(__file__).parent.parent/"out/live"); d.mkdir(parents=True, exist_ok=True)
    with open(d/f"conversation_{datetime.date.today():%Y%m%d}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": datetime.datetime.now().isoformat(timespec="seconds"), "audio": f"heard_{n:03d}.wav", "lang_mode": lang, "heard": heard, "replied": replied}, ensure_ascii=False) + "\n")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--lang", choices=list(MODES), default="en-fast", help="en-fast (default, fastest English) | en | hi | auto (slowest: two listening passes)"); ap.add_argument("--barge-in", action=argparse.BooleanOptionalAction, default=None, help="talk over the robot and it stops. Default: ON with earbuds/headset, OFF on the MacBook's own speakers (on those the robot hears itself and cuts itself off; tested 19 Dec)")
    ap.add_argument("--profile", choices=["mac", "pi"], default="mac", help="pi = small CPU-only models for a Raspberry Pi 5 (6-8 GB)"); ap.add_argument("--mic", default="", help="part of the name of the microphone to use, e.g. --mic MacBook (the BEST setup for barge-in: laptop mic + earbuds as --speaker Boat)")
    ap.add_argument("--echo-cancel", action=argparse.BooleanOptionalAction, default=None, help="laptop speakers: use macOS echo cancellation for the microphone (default ON on a Mac with built-in speakers)"); ap.add_argument("--speaker", default="", help="part of the name of the speaker to use, e.g. --speaker Boat")
    ap.add_argument("--brain", choices=["auto", "local", "cloud"], default="auto", help="cloud = Claude (needs ANTHROPIC_API_KEY and internet; questions leave this machine; falls back to local); local = offline 3B model; auto = cloud if a key is set")
    ap.add_argument("--lead-in", action=argparse.BooleanOptionalAction, default=False, help="open questions: say a short lead-in (Hmm. / Okay. / ठीक है।) at once while the answer is prepared; the printed times say when the real answer starts"); ap.add_argument("--anyone", action="store_true", help="let any voice wake and talk to the robot (default: only the enrolled voice, see scripts/enroll_voice.py)")
    ap.add_argument("--device", default="", help="part of the name of the mic AND speaker to use, e.g. --device MacBook (default: the Mac's current default devices, which may be Bluetooth earbuds)"); args = ap.parse_args()
    if args.device or args.mic or args.speaker:   # pick mic and speaker by name, without changing the Mac's own settings
        ds = sd.query_devices(); find = lambda ch, name: next((i for i, d in enumerate(ds) if name.lower() in d["name"].lower() and d[ch] > 0), None)
        i_in, i_out = find("max_input_channels", args.mic or args.device or "\0"), find("max_output_channels", args.speaker or args.device or "\0")
        cur_in, cur_out = sd.default.device
        i_in = i_in if (args.mic or args.device) else (cur_in if cur_in is not None and cur_in >= 0 else None)
        i_out = i_out if (args.speaker or args.device) else (cur_out if cur_out is not None and cur_out >= 0 else None)
        if i_in is None or i_out is None: sys.exit("could not find those devices: " + ", ".join(d["name"] for d in ds))
        sd.default.device = (i_in, i_out)
    print(f"mic: {sd.query_devices(kind='input')['name']}  |  speaker: {sd.query_devices(kind='output')['name']}")
    built_in = any(k in sd.query_devices(kind="output")["name"].lower() for k in ("macbook", "built-in", "speakers"))
    if built_in and sys.platform == "darwin" and args.echo_cancel is not False:
        import g1voice; g1voice.VP["on"] = True      # laptop speakers: the microphone goes through macOS echo cancellation, so the robot does not hear itself
        print("echo cancellation: ON (macOS voice processing removes the robot's own voice from the microphone)")
    if args.barge_in is None:
        args.barge_in = True
        print("barge-in: ON" + (" (laptop speakers + macOS echo cancellation)" if built_in else " (headset/earbuds: no echo into the mic)"))
    model, wlang = MODES[args.lang]; ui = "hi" if args.lang == "hi" else "en"
    def say(key):
        import rules; L = rules.LANG; u = "hi" if (L["mode"] == "hi" or (L["mode"] == "auto" and L["last"] == "hi") or args.lang == "hi") else "en"   # follows the language you spoke last
        a, r = tts(SAY[u][key], u); play(a, r)
    started = []   # model servers this run started (stopped again on exit; ones that were already running are left alone)
    if not _up(f"http://127.0.0.1:{PORTS['whisper']}/"): started.append(f"whisper-server.*--port {PORTS['whisper']}")
    if not _up(f"http://127.0.0.1:{PORTS['llama']}/health"): started.append(f"llama-server.*--port {PORTS['llama']}")
    two = args.lang in ("auto", "hi") and args.profile != "pi"
    if two and not _up(f"http://127.0.0.1:{PORTS['whisper_en']}/"): started.append(f"whisper-server.*--port {PORTS['whisper_en']}")
    ensure_whisper(model, wlang); ensure_llama()
    if two or args.lang == "auto": ensure_whisper("small.en", "en", port=PORTS["whisper_en"])      # dedicated fast English recogniser next to the Hindi one: the wake phrase, 'stop' over his voice, and every sentence in auto mode
    was_up = _up(f"http://127.0.0.1:{MAYA_PORT}/health")
    if ensure_maya():
        if not was_up: started.append(f"maya-server.*--port {MAYA_PORT}")
        print("voice: Maya 2 (local, human-like Hindi and English)")
    else: print("voice: Kokoro (Maya 2 is not installed)")
    print("Warming up the models..."); warm_up()
    n = 0
    brain = "cloud" if (args.brain == "cloud" or (args.brain == "auto" and os.environ.get("ANTHROPIC_API_KEY"))) else "local"
    print("brain: " + ("CLOUD (Claude " + os.environ.get("G1_CLOUD_MODEL", "claude-haiku-5-5") + "): questions are sent over the internet; falls back to the local AI if offline" if brain == "cloud" else "LOCAL (offline 3B model; set ANTHROPIC_API_KEY and use --brain cloud for accurate answers)"))
    import speaker; vp = None if args.anyone else speaker.load()
    if vp is not None: speaker.verify(np.zeros(SR, np.int16), vp); print(f"speaker check ON: only the enrolled voice can wake and talk to the robot (match threshold {speaker.threshold():.2f}; --anyone turns it off)")
    else: print("speaker check OFF: any voice can talk to the robot" + ("" if args.anyone else " (no voiceprint yet: run scripts/enroll_voice.py)"))
    mine = (lambda a: speaker.verify(a, vp)) if vp is not None else None                 # wake phrase: full threshold (0.62)
    mine_talk = (lambda a: speaker.verify(a, vp, 0.55)) if vp is not None else None       # already awake and talking: a short clip scores a bit lower, so 0.55
    def wait_for_wake(): wait_for_wake_phrase(wlang, log=lambda tx: print(f"   (heard: {tx!r})"), verify=mine)   # only "Hey G1" wakes it; the mic is open only inside this call
    try:
        while True:
            print(f"\nSleeping [{args.lang}] (mic open for the wake word only). Say 'Hey G1'..."); wait_for_wake()
            hist, prefix, just_interrupted = [], None, False
            if args.lang != "hi": rules_mod = __import__("rules"); rules_mod.LANG.update({"mode": "auto", "last": "en"})   # every new wake-up starts in the language you speak, not in a leftover Hindi lock
            say("yes"); print("Awake. Talk to me. Say 'stop' or 'sleep' to sleep, 'turn off' to quit.")
            while True:
                audio = record_until_silence(max_s=IDLE_S+15, start_timeout_s=IDLE_S, prefix=prefix, silence_ms=SIL_MS, early_ms=250, early_fn=lambda a: stt_talk(a, wlang)); prefix = None
                if audio is None: print(f"({IDLE_S} s without speech; loudest sound the mic gave me: {_REC['max_db']:.0f} dBFS, normal quiet room is about -50, your voice about -25) going to sleep"); say("idle"); break
                if mine_talk is not None:
                    ok, sc = mine_talk(audio)
                    if not ok: print(f"   (not your voice, ignored: voice match {sc:.2f})"); continue
                lv = level_db(audio)
                if _REC.get("speech_ms", 0) < 240 or lv < -52: print(f"   (ignored: background noise, {_REC.get('speech_ms', 0)} ms of speech, {lv:.0f} dBFS)"); continue     # nothing was really said: no speech-to-text, no reply
                n += 1; save_heard(audio if _REC.get("raw") is None else _REC["raw"], n); t_end = time.time(); early = _REC["early"]; text = early.result() if early is not None else stt_talk(audio if _REC.get("raw") is None else _REC["raw"], wlang); print(f"You: {text}   [your voice level {level_db(audio):.0f} dBFS{' - TOO QUIET, speak louder or closer' if level_db(audio) < -42 else ''}; speech-to-text: {'was already done' if early is not None else ''} waited {time.time()-t_end:.2f}s]")
                if args.lang in ("en", "en-fast", "auto") and re.search(r"\b(the|a|an|to|and|of|on|in|my|your|turn|then|please)\W*$", text.strip().lower()) and _REC.get("frag", 0) < 2:   # stopped mid-sentence ("Turn on the ..."): keep listening and join the next part
                    _REC["frag"] = _REC.get("frag", 0) + 1; prefix = audio; print("   (sentence not finished, listening on...)"); continue
                _REC["frag"] = 0
                if _is_phantom(text, level_db(audio), _REC.get("speech_ms", 0)): print(f"   (ignored: '{text}' looks like noise, not speech)"); continue      # checked first: a noise 'sentence' must not use up the interruption flag (21 Dec: 'So...' then 'Wait.' was answered as a question)
                if just_interrupted and interrupt_only(text):
                    just_interrupted = False; print("   (you cut in: stopped talking, listening)"); continue          # 'Stop'/'Wait' after an interruption is just the interruption, not a new question and not 'go to sleep'
                just_interrupted = False
                if interrupt_only(text) and not {"stop", "रुक", "रहो", "हो"} & set(words(text)): print(f"   (ignored: '{text}', nothing was being said)"); continue      # 'Wait.' / 'रुको' while the robot is silent: nothing to answer
                what = intent(text)
                if what == "noise": continue                       # nothing real was said: keep listening, no reply
                if what == "off": say("off"); print("Switched off. Microphone closed."); raise SystemExit
                if what == "sleep": say("sleep"); break
                ev = threading.Event()   # speaks sentence by sentence while the AI is still writing; an interruption stops both
                import rules
                lead = pick_filler(text) if (args.lead_in and not rules.would_answer(text)) else None      # open question: a short spoken lead-in covers the AI's thinking time
                done, pre, first, spoken = speak_stream(timed(ask_stream(hist, text, brain, should_stop=ev.is_set), t_end), barge_in=args.barge_in, t_start=t_end, stop=ev, lead=lead, anyone=args.anyone)
                print(f"G1:  {spoken}"); _log_turn(text, spoken, args.lang, n); n_st, ms_st = _ECHO.get("stalls", (0, 0)); print(f"   [voice gaps: {n_st}, longest {ms_st} ms]"); print((f"   [last word -> first sound: {first+SIL_MS/1000:.2f}s  (= {SIL_MS/1000:.2f}s end-of-speech wait + {first:.2f}s thinking and starting to speak)]" + (f"  [lead-in; the real answer starts at about {max(_ECHO['content_ready']-t_end+SIL_MS/1000, first+SIL_MS/1000+(len(lead)/24000+0.08)) :.2f}s]" if lead is not None and _ECHO.get("content_ready") else "")) if first else "   [no reply]")
                just_interrupted = bool(done)
                if done: prefix = pre; print(f"   (interrupted: listening; stopped after {_ECHO.get('stop_ms', 0)} ms of your voice)"); print(f"   debug: {_ECHO.get('dbg')}")
                print("   listening...")
    except KeyboardInterrupt: print("\nStopped. Microphone closed.")
    finally:
        for pat in started: subprocess.run(["pkill", "-f", pat])
