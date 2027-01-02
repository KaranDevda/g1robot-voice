"""Live test with a person, guided by pop-ups. Same sound path as ./run_g1.sh (MacBook mic + macOS echo cancellation + laptop speakers). Nothing is recorded before you click.
  listen  14 Hindi + 6 English sentences in auto mode: heard right? right answer? Each one is also kept from the plain microphone (no echo cancellation), to see which of the two is understood better
  barge   5 interruptions ("Stop", "रुक जाओ", ...) and 4 long answers where you stay silent: caught? stopped by himself?
Results: benchmarks/results/live_<date>.json and .md. Recordings: out/live_<date>/ (kept local). Usage: .venv/bin/python scripts/live_check.py [--part listen|barge|all] [--dry]"""
import argparse, datetime, json, statistics as st, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"scripts"))
import agenda_22dec as A
from agenda_22dec import *
from g1voice import _MIC, _ECHO, _REC, VP
DAY = f"{datetime.date.today():%Y%m%d}"; RES = ROOT/f"benchmarks/results/live_{DAY}.json"; OUT = ROOT/f"out/live_{DAY}"
# (sentence, language, what a right answer needs: a command, a piece of the rule's reply, or None = open question, only the hearing counts)
LISTEN = [("बत्ती जलाओ", "hi", "led_on"), ("बत्ती बंद करो", "hi", "led_off"), ("सिर हिलाओ", "hi", "servo_nod"), ("Turn on the light", "en", "led_on"), ("समय क्या हुआ है", "hi", "बज"), ("तुम्हारा नाम क्या है", "hi", "जी वन"),
          ("सात गुणा आठ कितना होता है", "hi", "छप्पन"), ("What can you do?", "en", None), ("तुम्हारी बैटरी कितनी है", "hi", "बैटरी"), ("भारत के प्रधानमंत्री कौन हैं", "hi", "जाँच नहीं सकता"),
          ("आगे चलो", "hi", "नहीं"), ("गाना बजाओ", "hi", "नहीं"), ("Set a timer for five minutes", "en", "can"), ("पाँच मिनट का टाइमर लगाओ", "hi", "नहीं"), ("Can you see me?", "en", "can"),
          ("थोड़ा धीरे बोलो", "hi", None), ("दुनिया का सबसे ऊँचा पहाड़ कौन सा है", "hi", "एवरेस्ट"), ("How far is the moon from the earth?", "en", None), ("मुझे एक छोटी सी कहानी सुनाओ", "hi", None), ("Why is the sky blue during the day?", "en", None)]
BARGE = [("silent", ""), ("cut", "Say  STOP  after about 3 seconds."), ("cut", "Say  रुक जाओ  after about 4 seconds."), ("silent", ""), ("cut", "Ask over his voice, after about 3 seconds:  समय क्या हुआ है?"),
         ("silent", ""), ("cut", "Say  WAIT  after about 5 seconds."), ("cut", "Say  STOP  in a quiet voice after about 3 seconds."), ("silent", "")]
def save(name, summary, items):
    d = json.loads(RES.read_text()) if RES.exists() else {}
    d[name] = {"run": datetime.datetime.now().isoformat(timespec="seconds"), "dry": A.DRY, "echo_cancel": VP["on"], "summary": summary, "items": items}; RES.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    L = [f"# Live test {datetime.date.today():%d %b %Y}", ""]
    for k, p in d.items():
        ks = [x for x in p["items"][0] if x != "trace"] if p["items"] else []
        L += [f"## {k}" + (" (DRY RUN: computer voice)" if p["dry"] else ""), ""] + [f"- **{a}:** {b}" for a, b in p["summary"].items()] + ["", "| " + " | ".join(ks) + " |", "|" + "---|"*len(ks)] + ["| " + " | ".join(str(i.get(x, "")).replace("|", "/") for x in ks) + " |" for i in p["items"]] + [""]
    RES.with_suffix(".md").write_text("\n".join(L)); print(f"\n== {name}: {json.dumps(summary, ensure_ascii=False)}", flush=True)
def judge(heard, want):
    r = rules.answer(heard) if heard else None
    if want is None: return "", " ".join(r[0]) if r else ""
    return bool(r) and (want in " ".join(r[0]) or (r[1] or {}).get("cmd") == want), " ".join(r[0]) if r else "(to the AI)"
def listen():
    items, d = [], OUT/"listen"; d.mkdir(parents=True, exist_ok=True); last = {"mic": "en", "plain": "en"}
    for i, (text, lang, want) in enumerate(LISTEN, 1):
        a = capture("Say this, normal voice, normal distance:", text, lang, title_n=f"[{i}/{len(LISTEN)}]  ", silence_ms=450)
        if a is None: break
        it = {"n": i, "lang": lang, "said": text}; plain = None if A.DRY else _REC.get("raw")
        for name, x in (("mic", a), ("plain", plain)):
            if x is None: continue
            save_wav(d/f"{i:02d}_{lang}_{name}.wav", x); rules.LANG.update({"mode": "auto", "last": last[name]}); t0 = time.time(); h = stt(x, "auto"); dt = time.time()-t0; last[name] = rules.LANG["last"]
            ok, rep = judge(h, want); it.update({f"{name}_heard": h, f"{name}_err_%": round(100*wer(text, h)), f"{name}_answer_ok": ok, f"{name}_reply": rep, f"{name}_s": round(dt, 2)})
        items.append(it); print(it, flush=True)
    summ = {}
    for name in ("mic", "plain"):
        for l in ("hi", "en"):
            xs = [x for x in items if x["lang"] == l and f"{name}_heard" in x]; W = [len(rules._norm(x["said"]).split()) for x in xs]; r = [x[f"{name}_answer_ok"] for x in xs if x[f"{name}_answer_ok"] != ""]
            if xs: summ[f"{'echo-cancelled' if name == 'mic' else 'plain'} mic, {'Hindi' if l == 'hi' else 'English'}"] = f"language right {sum(A.script_of(x[f'{name}_heard']) == l for x in xs)}/{len(xs)}, word errors {sum(x[f'{name}_err_%']*w for x, w in zip(xs, W))/sum(W):.0f} %, right answers {sum(r)}/{len(r)}, median {st.median(x[f'{name}_s'] for x in xs):.1f} s"
    save("listen", summ, items)
def barge():
    if A.DRY: return
    items, d = [], OUT/"barge"; d.mkdir(parents=True, exist_ok=True)
    for i, (kind, how) in enumerate(BARGE, 1):
        if dialog(f"Interrupting G1, {i} of {len(BARGE)}\n\nHe reads a long text about Mars (about 40 s).\n\n{how or 'Stay SILENT until he finishes.'}\n\nClick Start.", ["Stop", "Start"]) is None: break
        for k in ("stop_ms", "leaks", "trace", "barge_scores"): _ECHO.pop(k, None)
        _ECHO["trace_on"] = True; _MIC.flush(); t0 = time.time(); done, pre, _, said = speak_stream(iter(LONG_ANSWER), barge_in=True, t_start=t0, stop=threading.Event(), anyone=True); t = time.time()-t0
        it = {"n": i, "plan": "interrupt" if kind == "cut" else "silent", "how": " ".join(how.split()), "stopped": bool(done), "after_s": round(t, 1), "stop_ms": _ECHO.get("stop_ms", "") if done else "", "own_echo_ignored": _ECHO.get("leaks", 0)}
        if pre is not None: save_wav(d/f"{i:02d}_{kind}.wav", pre)
        if kind == "cut":
            ans = dialog(f"He {'STOPPED after %.1f s' % t if done else 'did NOT stop'}.\n\n" + ("Was it because of YOUR voice?" if done else "Did you speak over him?"), ["Stop", "No", "Yes"]) or ""
            it["result"] = ("caught" if ans == "Yes" else "stopped by himself") if done else ("missed" if ans == "Yes" else "not counted")
        else: it["result"] = "stopped by himself" if done else "ok"
        it["trace"] = _ECHO.get("trace", []); items.append(it); print({k: v for k, v in it.items() if k != "trace"}, flush=True)
    n = lambda *r: sum(x["result"] in r for x in items); ms = [x["stop_ms"] for x in items if x["result"] == "caught"]
    save("barge", {"interruptions caught": f"{n('caught')} of {n('caught', 'missed')}", "stopped by himself": f"{n('stopped by himself')} of {len(items)}", "own echo noticed and ignored": sum(x["own_echo_ignored"] for x in items), "full stop after your voice": f"median {st.median(ms):.0f} ms, {min(ms)}-{max(ms)} ms" if ms else "n/a"}, items)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--part", default="all", choices=["all", "listen", "barge"]); ap.add_argument("--dry", action="store_true"); a = ap.parse_args()
    A.DRY = a.dry; A.TITLE = "G1 live test"
    if a.dry: RES = RES.with_name("live_dry.json"); OUT = Path(__import__("tempfile").gettempdir())/"g1_live_dry"
    else:
        ds = sd.query_devices(); f = lambda ch: next((i for i, x in enumerate(ds) if "macbook" in x["name"].lower() and x[ch] > 0), None); sd.default.device = (f("max_input_channels"), f("max_output_channels"))
        if None in tuple(sd.default.device): sys.exit("no MacBook microphone or speakers found")
        VP["on"] = True
    ensure_whisper("large-v3", "auto"); ensure_whisper("small.en", "en", port=PORTS["whisper_en"]); ensure_maya(); warm_up()
    if a.part in ("all", "listen"): listen()
    if a.part in ("all", "barge"): barge()
    print("done:", RES.with_suffix(".md"))
