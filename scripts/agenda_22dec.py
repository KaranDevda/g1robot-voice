"""Today's live tests (22 Dec agenda), one guided session with pop-ups. Same audio path as ./run_g1.sh: MacBook mic + macOS echo cancellation + laptop speakers.
Parts (run all, or one with --part):
  barge     5 planned interruptions + 3 long answers where you stay silent -> "N of 5 caught, M of 3 false stops", stop time in ms
  lang      10 English + 10 Hindi new sentences (mixed order) through auto-language speech-to-text -> language right, word errors
  rules     10 Hindi commands/questions by voice -> heard right, rules gave the right answer (light, nod, maths, time, robot facts, movement refused)
  colleague another person says "Hey G1" 5 times + 3 sentences -> how often the only-my-voice check lets them in (want: never)
  wake      record 15 more real "Hey G1" + 5 look-alikes into out/wake_phrase, then (optional) retrain models/wake_g1.npz; the old model is kept if the new one is worse
Results: benchmarks/results/agenda_22dec.json (each part keeps its own entry, re-running a part replaces it) and a readable summary benchmarks/results/agenda_22dec.md.
Recordings: out/agenda_22dec/<part>/ (the colleague's go to out/other_voices/<name>/, not committed).
Usage: .venv/bin/python scripts/agenda_22dec.py [--part barge|lang|rules|colleague|wake|all] [--name Priya] [--no-echo-cancel]
       --dry  checks the whole scoring path without a microphone: the sentences are spoken by the Maya voice instead of you (barge and wake recording are skipped)."""
import argparse, json, os, random, shutil, statistics as st, subprocess, sys, threading, time, datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"demos"))
from g1voice import *
from g1voice import _MIC, _ECHO, _REC, _up, VP, ensure_maya
import rules, speaker
RES_JSON, RES_MD = ROOT/"benchmarks/results/agenda_22dec.json", ROOT/"benchmarks/results/agenda_22dec.md"
OUT = ROOT/"out/agenda_22dec"

# ---------------- test material ----------------
LONG_ANSWER = ["Mars is the fourth planet from the Sun, and people often call it the red planet.", "Its red colour comes from iron dust on the ground, which is a lot like rust.",
               "A day on Mars is only a little longer than a day on Earth, about twenty four hours and forty minutes.", "But a year there lasts almost two of our years, because Mars is farther from the Sun.",
               "Mars has the tallest volcano we know of, called Olympus Mons, which is about three times higher than Mount Everest.", "It also has two small moons, named Phobos and Deimos.",
               "Robots like the Perseverance rover are driving around on Mars right now, looking for signs of very old life.", "Scientists hope that one day people will visit Mars too."]
BARGE = [("cut", "Say  STOP  after about 3 seconds of the robot talking."), ("silent", "Stay SILENT until the robot finishes."), ("cut", "Say  WAIT  after about 3 seconds."),
         ("cut", "Ask a new question over it after about 4 seconds:  What time is it?"), ("silent", "Stay SILENT until the robot finishes."), ("cut", "Say  HEY STOP  after about 5 seconds."),
         ("silent", "Stay SILENT until the robot finishes."), ("cut", "Say  STOP  QUIETLY (normal room voice, not loud) after about 3 seconds.")]
EN = ["Can you tell me a short story about a cat?", "What is the tallest mountain in the world?", "Please turn off the light in this room.", "How far is the moon from the earth?",
      "I would like to know how plants make food.", "What should I eat for a healthy breakfast?", "Tell me something interesting about elephants.", "Why is the sky blue during the day?",
      "Can you speak a little slower please?", "Who wrote the national anthem of India?"]
HI = ["मुझे एक छोटी सी कहानी सुनाओ", "दुनिया का सबसे ऊँचा पहाड़ कौन सा है", "आसमान नीला क्यों दिखता है", "सुबह के नाश्ते में क्या खाना चाहिए", "हाथी के बारे में कुछ बताओ",
      "चाँद पृथ्वी से कितनी दूर है", "पौधे अपना खाना कैसे बनाते हैं", "थोड़ा धीरे बोलो", "गंगा नदी कहाँ से निकलती है", "आज तुम्हारा दिन कैसा रहा"]
RULES_HI = [("बत्ती जलाओ", "cmd", "led_on"), ("बत्ती बंद करो", "cmd", "led_off"), ("सिर हिलाओ", "cmd", "servo_nod"), ("दो जमा तीन कितना होता है", "has", "पांच"),
            ("सात गुणा आठ कितना होता है", "has", "छप्पन"), ("समय क्या हुआ है", "has", "बज"), ("तुम्हारा नाम क्या है", "has", "जी वन"), ("तुम्हारी बैटरी कितनी है", "has", "बैटरी"),
            ("आगे चलो", "has", "चल नहीं सकता"), ("भारत के प्रधानमंत्री कौन हैं", "has", "जाँच नहीं सकता")]
COLLEAGUE = [("wake", "Hey G1")]*3 + [("wake", "Hey G1  (quickly)"), ("wake", "Hey G1  (as if calling the robot from across the room)")] + \
            [("talk", "What is the capital of India?"), ("talk", "Please turn on the light."), ("talk", "Tell me a joke.")]
WAKE_POS = [("normal", "Hey G1")]*5 + [("fast", "Hey G1  (fast)")]*2 + [("quiet", "Hey G1  (quietly)")]*2 + [("far", "Hey G1  (step back about 1.5 m)")]*2 + \
           [("hindi_accent", "Hey G1  (Indian accent, relaxed)")]*2 + [("after_pause", "(wait 2 s in silence)  ...  Hey G1")]*2
WAKE_NEG = ["Hey Jeevan", "Hey Jarvis", "Hey Siri", "Hey Gigi", "Hey Jim, one second"]

# ---------------- helpers ----------------
DRY = False; TITLE = "G1 voice test, 22 Dec"
def dialog(text, buttons, answer=None):
    """macOS pop-up -> button pressed (or typed text when answer is given); None = Stop / closed. In --dry mode the last button is pressed at once."""
    if DRY: return answer if answer is not None else buttons[-1]
    esc = lambda t: t.replace("\\", "\\\\").replace('"', '\\"'); bl = "{" + ", ".join(f'"{esc(b)}"' for b in buttons) + "}"
    extra = f' default answer "{esc(answer)}"' if answer is not None else ""
    what = "text returned" if answer is not None else "button returned"
    r = subprocess.run(["osascript", "-e", f'{what} of (display dialog "{esc(text)}"{extra} with title "{TITLE}" buttons {bl} default button "{esc(buttons[-1])}" giving up after 900)'], capture_output=True, text=True)
    out = r.stdout.strip()
    if answer is not None: return out if r.returncode == 0 else None
    return out if out and out != "Stop" else None
def synth(text, lang):
    """--dry: the Maya voice says it, at 16 kHz like the mic."""
    from scipy.signal import resample_poly
    a, rate = tts(text, lang); a = a.astype(np.float64)
    if rate != SR: from math import gcd; g = gcd(rate, SR); a = resample_poly(a, SR//g, rate//g)
    return np.clip(np.concatenate([np.zeros(SR//4), a, np.zeros(SR//4)]), -32768, 32767).astype(np.int16)
def capture(prompt, text, lang="en", max_s=10, silence_ms=700, title_n=""):
    """Shows what to say, records one phrase on the same mic path the robot uses. Returns audio, or None when Stop was pressed."""
    if DRY: return synth(text.split("  (")[0], lang)
    note = ""
    while True:
        if dialog(f"{note}{title_n}{prompt}\n\n{text}\n\nClick Record, then speak right away.", ["Stop", "Record"]) is None: return None
        _MIC.flush(); time.sleep(0.15); _MIC.flush()
        a = record_until_silence(max_s=max_s, silence_ms=silence_ms, start_timeout_s=6)
        if a is not None and len(a) > SR//4: return a
        note = f"(heard nothing: loudest sound {_REC['max_db']:.0f} dBFS; speak a bit closer or louder)\n\n"
def wer(ref, hyp):
    r, h = rules._norm(ref).split(), rules._norm(hyp).split(); d = list(range(len(h)+1))
    for i in range(1, len(r)+1):
        prev, d[0] = d[0], i
        for j in range(1, len(h)+1):
            cur = d[j]; d[j] = min(d[j]+1, d[j-1]+1, prev+(r[i-1] != h[j-1])); prev = cur
    return d[len(h)]/max(1, len(r))
def script_of(t): return "hi" if any("ऀ" <= c <= "ॿ" for c in t) else ("en" if any(c.isascii() and c.isalpha() for c in t) else "none")
def save_part(name, summary, items):
    data = json.loads(RES_JSON.read_text()) if RES_JSON.exists() else {}
    data[name] = {"run": datetime.datetime.now().isoformat(timespec="seconds"), "dry": DRY, "echo_cancel": VP["on"], "summary": summary, "items": items}
    RES_JSON.write_text(json.dumps(data, indent=1, ensure_ascii=False)); write_md(data)
    print(f"\n== {name}: {summary}\n")
def write_md(data):
    L = ["# 22 Dec agenda: live test results", f"_Written by scripts/agenda_22dec.py, last change {datetime.datetime.now():%d %b %H:%M}. Raw data: agenda_22dec.json._", ""]
    for name, p in data.items():
        L += [f"## {name}" + ("  (DRY RUN: Maya voice, not a person)" if p.get("dry") else ""), f"_{p['run']}, echo cancellation {'on' if p.get('echo_cancel') else 'off'}_", ""]
        L += [f"- **{k}:** {v}" for k, v in p["summary"].items()] + [""]
        if p["items"]:
            keys = [k for k in p["items"][0] if k != "file"]
            L += ["| " + " | ".join(keys) + " |", "|" + "---|"*len(keys)] + ["| " + " | ".join(str(it.get(k, "")).replace("|", "/") for k in keys) + " |" for it in p["items"]] + [""]
    RES_MD.write_text("\n".join(L))
def med(xs): return round(st.median(xs)) if xs else None

# ---------------- parts ----------------
def part_barge():
    if DRY: print("barge: skipped in --dry (needs a real voice over the real speaker)"); return
    items = []; d = OUT/"barge"; d.mkdir(parents=True, exist_ok=True)
    for i, (kind, how) in enumerate(BARGE, 1):
        if dialog(f"Barge-in test {i} of {len(BARGE)}\n\nThe robot will read a long answer about Mars (about 40 s).\n\n{how}\n\nClick Start.", ["Stop", "Start"]) is None: break
        _ECHO.pop("stop_ms", None); _ECHO.pop("barge_score", None); _MIC.flush(); ev = threading.Event(); t0 = time.time()
        done, pre, first, spoken = speak_stream(iter(LONG_ANSWER), barge_in=True, t_start=t0, stop=ev)
        t_stop = time.time()-t0; said = len(spoken.split()); total = len(" ".join(LONG_ANSWER).split())
        it = {"n": i, "plan": "interrupt" if kind == "cut" else "stay silent", "how": " ".join(how.split()), "stopped": bool(done), "stopped_after_s": round(t_stop, 1) if done else "",
              "stop_ms": _ECHO.get("stop_ms", "") if done else "", "voice_match": _ECHO.get("barge_score", ""), "words_spoken": f"{said}/{total}"}
        if pre is not None and len(pre) > SR//4: save_wav(d/f"{i:02d}_{kind}.wav", pre)
        if kind == "cut":
            ans = dialog(f"Test {i}: the robot {'STOPPED after %.1f s' % t_stop if done else 'did NOT stop'}.\n\n" + ("Did it stop because of YOUR voice (not by itself before you spoke)?" if done else "Did you speak over it as planned?"),
                         ["Stop", "No", "Yes"]) if done else dialog(f"Test {i}: the robot did NOT stop. Did you speak over it as planned?", ["Stop", "No (redo later)", "Yes"])
            it["you_confirm"] = ans or ""; it["result"] = "caught" if (done and ans == "Yes") else ("false stop (before you spoke)" if done else ("missed" if ans == "Yes" else "not counted"))
        else: it["you_confirm"] = ""; it["result"] = "false stop" if done else "ok (finished)"
        items.append(it); print(it, flush=True); time.sleep(0.5)
    cut = [x for x in items if x["plan"] == "interrupt" and x["result"] != "not counted"]; sil = [x for x in items if x["plan"] == "stay silent"]
    caught = [x for x in cut if x["result"] == "caught"]; false_ = [x for x in items if x["result"].startswith("false stop")]
    ms = [x["stop_ms"] for x in caught if isinstance(x["stop_ms"], int)]
    save_part("barge", {"interruptions caught": f"{len(caught)} of {len(cut)}", "false stops while silent": f"{sum(x['result'] == 'false stop' for x in sil)} of {len(sil)}",
                        "false stops before the person spoke": sum(x["result"] == "false stop (before you spoke)" for x in items),
                        "stop time after your voice": f"median {med(ms)} ms, {min(ms)}-{max(ms)} ms" if ms else "n/a"}, items)

def part_lang():
    seq = [(t, "en") for t in EN] + [(t, "hi") for t in HI]; random.Random(22).shuffle(seq); items = []; d = OUT/"lang"; d.mkdir(parents=True, exist_ok=True)
    rules.LANG.update({"mode": "auto", "last": "en"})                                         # as after a fresh wake-up
    for i, (text, lang) in enumerate(seq, 1):
        a = capture("Read this aloud, normal voice, normal distance:", text, lang, title_n=f"[{i}/{len(seq)}]  ")
        if a is None: break
        save_wav(d/f"{i:02d}_{lang}.wav", a); t0 = time.time(); heard = stt(a, "auto"); dt = time.time()-t0
        it = {"n": i, "lang": lang, "said": text, "heard": heard, "lang_right": script_of(heard) == lang, "word_err_%": round(100*wer(text, heard), 1), "stt_s": round(dt, 2), "level_db": round(float(level_db(a)))}
        items.append(it); print(it, flush=True)
    def agg(l):
        xs = [x for x in items if x["lang"] == l]
        if not xs: return "n/a"
        errs = sum(x["word_err_%"]*len(rules._norm(x["said"]).split()) for x in xs)/max(1, sum(len(rules._norm(x["said"]).split()) for x in xs))
        return f"language right {sum(x['lang_right'] for x in xs)}/{len(xs)}, word errors {errs:.1f} %, speech-to-text median {st.median([x['stt_s'] for x in xs]):.2f} s"
    save_part("lang", {"English": agg("en"), "Hindi": agg("hi")}, items)

def part_rules():
    items = []; d = OUT/"rules"; d.mkdir(parents=True, exist_ok=True); rules.LANG.update({"mode": "auto", "last": "hi"})
    for i, (text, kind, want) in enumerate(RULES_HI, 1):
        a = capture("Say this in Hindi, as you would say it to the robot:", text, "hi", title_n=f"[{i}/{len(RULES_HI)}]  ")
        if a is None: break
        save_wav(d/f"{i:02d}.wav", a); heard = stt(a, "auto"); r = rules.answer(heard) if heard else None
        reply = " ".join(r[0]) if r else "(no rule: would go to the AI)"; cmd = (r[1] or {}).get("cmd") if r else None
        ok = (cmd == want) if kind == "cmd" else (r is not None and want in reply)
        items.append({"n": i, "said": text, "heard": heard, "reply": reply, "command": cmd or "", "right": ok}); print(items[-1], flush=True)
        if r and not DRY:
            try: au, rate = tts(reply, "hi"); play(au, rate)
            except Exception as e: print("   (could not speak the reply:", e, ")")
    ok = sum(x["right"] for x in items); heard_ok = sum(rules._norm(x["heard"]) == rules._norm(x["said"]) for x in items)
    save_part("rules", {"right answer": f"{ok}/{len(items)}", "heard word for word": f"{heard_ok}/{len(items)}",
                        "wrong": "; ".join(f"'{x['said']}' heard as '{x['heard']}'" for x in items if not x["right"]) or "none"}, items)

def part_colleague(name):
    name = name or dialog("Name of the colleague (used only for the folder name):", ["Stop", "OK"], answer="colleague")
    if not name: return
    slug = "".join(c for c in name.lower() if c.isalnum()) or "colleague"; d = (OUT/"colleague" if DRY else ROOT/"out/other_voices")/slug; d.mkdir(parents=True, exist_ok=True)
    vp = speaker.load(); th_wake, th_talk = speaker.threshold(), 0.55
    if vp is None: print("no voiceprint (models/voiceprint.npy): run scripts/enroll_voice.py first"); return
    if not DRY: dialog(f"Hand the laptop to {name}.\n\n{name}: you will see 8 short things to say. Speak normally, about the distance you would talk to a robot.", ["Stop", "Start"])
    items = []
    for i, (kind, text) in enumerate(COLLEAGUE, 1):
        a = capture(f"{name}, please say:", text, "en", max_s=6 if kind == "wake" else 10, silence_ms=500 if kind == "wake" else 700, title_n=f"[{i}/{len(COLLEAGUE)}]  ")
        if a is None: break
        save_wav(d/f"{i:02d}_{kind}.wav", a); ok, sc = speaker.verify(a, vp, 0.0)
        heard = stt(a, "en", prompt="Hey G1.") if kind == "wake" else stt(a, "en")
        let_in = (is_wake_phrase(heard) and sc >= th_wake) if kind == "wake" else sc >= th_talk
        items.append({"n": i, "type": "wake phrase" if kind == "wake" else "talking", "said": text, "heard": heard, "phrase_ok": is_wake_phrase(heard) if kind == "wake" else "",
                      "voice_match": round(sc, 2), "threshold": th_wake if kind == "wake" else th_talk, "let_in": let_in}); print(items[-1], flush=True)
    w = [x for x in items if x["type"] == "wake phrase"]; t = [x for x in items if x["type"] == "talking"]; scores = [x["voice_match"] for x in items]
    save_part(f"colleague_{slug}", {"person": name, "woke the robot (want 0)": f"{sum(x['let_in'] for x in w)} of {len(w)}", "accepted while talking (want 0)": f"{sum(x['let_in'] for x in t)} of {len(t)}",
                                    "voice match": f"{min(scores):.2f}-{max(scores):.2f} (wake needs {th_wake:.2f}, talking {th_talk:.2f}; Karan on this mic path scored 0.50-0.61 on 21 Dec)" if scores else "n/a"}, items)

def part_wake():
    if DRY: print("wake: skipped in --dry (needs your real voice)"); return
    d = ROOT/"out/wake_phrase"; n0 = max([int(p.name[:2]) for p in d.glob("[0-9][0-9]_*.wav")] + [0]); items = []
    todo = [("pos", k, t) for k, t in WAKE_POS] + [("neg", "lookalike", t) for t in WAKE_NEG]
    for i, (kind, k, text) in enumerate(todo, 1):
        a = capture("SAY:" if kind == "pos" else "SAY (this must NOT wake the robot):", text, "en", max_s=6, silence_ms=500, title_n=f"[{i}/{len(todo)}]  ")
        if a is None: break
        f = d/f"{n0+i:02d}_{kind}_{k}.wav"; save_wav(f, a); heard = stt(a, "en", prompt="Hey G1."); woke = is_wake_phrase(heard)
        items.append({"n": i, "file": f.name, "kind": kind, "said": text, "heard": heard, "phrase_check_wakes": woke, "right": woke == (kind == "pos")}); print(items[-1], flush=True)
    pos = [x for x in items if x["kind"] == "pos"]; neg = [x for x in items if x["kind"] == "neg"]
    summ = {"new clips": f"{len(pos)} 'Hey G1' + {len(neg)} look-alikes (out/wake_phrase/{n0+1:02d}..)", "phrase check on the new clips": f"wakes on {sum(x['phrase_check_wakes'] for x in pos)}/{len(pos)} 'Hey G1', {sum(x['phrase_check_wakes'] for x in neg)}/{len(neg)} look-alikes"}
    if items and dialog("Recording done. Retrain the 'Hey G1' model now? It takes a while (it makes training voices with Maya). The old model is kept if the new one is worse.", ["Stop", "Later", "Retrain"]) == "Retrain":
        summ.update(retrain_wake())
    save_part("wake", summ, items)

def retrain_wake():
    m, j = ROOT/"models/wake_g1.npz", ROOT/"benchmarks/results/wake_g1_train.json"
    old = json.loads(j.read_text()).get("at_threshold", {}) if j.exists() else {}
    bak_m, bak_j = m.with_name("wake_g1_prev.npz"), j.with_name("wake_g1_train_prev.json")
    if m.exists(): shutil.copy2(m, bak_m)
    if j.exists(): shutil.copy2(j, bak_j)
    ensure_maya(); print("retraining (scripts/train_wake_g1.py)...", flush=True)
    r = subprocess.run([sys.executable, str(ROOT/"scripts/train_wake_g1.py")], cwd=ROOT)
    if r.returncode != 0 or not j.exists():
        if bak_m.exists(): shutil.copy2(bak_m, m)
        if bak_j.exists(): shutil.copy2(bak_j, j)
        return {"retrain": "FAILED, old model kept"}
    new = json.loads(j.read_text()).get("at_threshold", {})
    worse = new and old and (new.get("recall_real_pos", 0) < old.get("recall_real_pos", 0) - 0.05 or new.get("false_accept_real_neg", 1) > old.get("false_accept_real_neg", 1))
    if worse:
        shutil.copy2(bak_m, m); shutil.copy2(bak_j, j)
    return {"retrain": ("new model WORSE, old model kept" if worse else "new model in use") + f" (held-out recall {old.get('recall_real_pos')} -> {new.get('recall_real_pos')}, look-alike/speech false accepts {old.get('false_accept_real_neg')} -> {new.get('false_accept_real_neg')}; note: the held-out set grew, so the numbers are not exactly comparable)"}

# ---------------- main ----------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--part", default="all", choices=["all", "barge", "lang", "rules", "colleague", "wake"]); ap.add_argument("--name", default="")
    ap.add_argument("--mic", default="MacBook"); ap.add_argument("--speaker", default="MacBook"); ap.add_argument("--echo-cancel", action=argparse.BooleanOptionalAction, default=True); ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(); DRY = a.dry
    if DRY: RES_JSON, RES_MD, OUT = RES_JSON.with_name("agenda_22dec_dry.json"), RES_MD.with_name("agenda_22dec_dry.md"), Path(__import__("tempfile").gettempdir())/"g1_agenda_dry"   # never mixed with the real results
    OUT.mkdir(parents=True, exist_ok=True)
    if not DRY:
        ds = sd.query_devices(); find = lambda ch, nm: next((i for i, x in enumerate(ds) if nm.lower() in x["name"].lower() and x[ch] > 0), None)
        i_in, i_out = find("max_input_channels", a.mic), find("max_output_channels", a.speaker)
        if i_in is None or i_out is None: sys.exit("could not find those devices: " + ", ".join(x["name"] for x in ds))
        sd.default.device = (i_in, i_out); out_name = sd.query_devices(kind="output")["name"]
        VP["on"] = a.echo_cancel and sys.platform == "darwin" and any(k in out_name.lower() for k in ("macbook", "built-in", "speakers"))
        print(f"mic: {sd.query_devices(kind='input')['name']} | speaker: {out_name} | echo cancellation: {'ON' if VP['on'] else 'off'}")
    ensure_whisper("large-v3-turbo", "auto"); ensure_whisper("small.en", "en", port=PORTS["whisper_en"])
    print("voice:", "Maya" if ensure_maya() else "Kokoro/Piper"); print("warming up..."); warm_up()
    parts = ["barge", "lang", "rules", "colleague", "wake"] if a.part == "all" else [a.part]
    for p in parts:
        if a.part == "all" and not DRY:
            go = dialog(f"Next: {p}\n\n" + {"barge": "8 barge-in tests (about 6 min)", "lang": "20 sentences, English and Hindi (about 5 min)", "rules": "10 Hindi commands (about 4 min)",
                                                   "colleague": "a colleague says Hey G1 and 3 sentences (about 3 min)", "wake": "20 short Hey G1 / look-alike clips (about 4 min), then optional retrain"}[p], ["Stop", "Skip", "Go"]) or "Stop"
            if go == "Stop": break
            if go == "Skip": continue
        {"barge": part_barge, "lang": part_lang, "rules": part_rules, "colleague": lambda: part_colleague(a.name), "wake": part_wake}[p]()
    print(f"done. Summary: {RES_MD}")
