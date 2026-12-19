"""V03 real-voice test of the "Hey G1" phrase check (the same path the robot uses: Silero-style recorder -> small.en with prompt -> is_wake_phrase).
Pop-ups show what to say. Part A: say "Hey G1" (some normal, some quick, some far/quiet). Part B: say things that must NOT wake it.
Recordings are saved to out/wake_phrase/ and the result to benchmarks/results/wake_phrase_real.json.
Usage: .venv/bin/python benchmarks/wake_phrase_real.py"""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from g1voice import *
OUT = ROOT/"out/wake_phrase"; OUT.mkdir(parents=True, exist_ok=True)
POS = [("normal", "Hey G1")]*8 + [("fast", "Hey G1 (say it fast)")]*4 + [("quiet", "Hey G1 (say it quietly)")]*4 + [("far", "Hey G1 (step back, 1.5 m from the laptop)")]*4 + [("no hey", "G1 (just the name)")]*2 + [("hindi accent", "Hey G1 (Indian-accent, like you would say it to a friend)")]*3
NEG = [("lookalike", t) for t in ["Hey Jarvis", "Hey Siri", "Hey Google", "Hello G1 robot is nice (say 'hello', not 'hey')", "Hey Jeevan"]] + \
      [("speech", t) for t in ["The weather is nice today.", "Can you pass me that cup?", "Turn on the light please.", "I am going to the market.", "One, two, three, four."]] + \
      [("g-word", t) for t in ["Gee, that is great.", "Give me one minute.", "G, one, two."]]
def dialog(text, buttons):
    esc = lambda t: t.replace("\\", "\\\\").replace('"', '\\"'); bl = "{" + ", ".join(f'"{esc(b)}"' for b in buttons) + "}"
    r = subprocess.run(["osascript", "-e", f'button returned of (display dialog "{esc(text)}" with title "G1 wake phrase test" buttons {bl} default button "{esc(buttons[-1])}" giving up after 900)'], capture_output=True, text=True)
    return r.stdout.strip() or None
ensure_whisper("small.en", "en")
items = [("pos", k, t) for k, t in POS] + [("neg", k, t) for k, t in NEG]; res = []
for i, (kind, k, t) in enumerate(items, 1):
    note = ""
    while True:
        b = dialog(f"{note}[{i}/{len(items)}] {'SAY' if kind == 'pos' else 'SAY (must NOT wake it)'}:\n\n{t}\n\nClick Record, then speak right away.", ["Stop", "Record"])
        if b != "Record": json.dump(res, open(ROOT/"benchmarks/results/wake_phrase_real.json", "w"), indent=1, ensure_ascii=False); sys.exit(0)
        time.sleep(0.2); audio = record_until_silence(max_s=4, silence_ms=500, start_timeout_s=4)
        if audio is None: note = "(heard nothing, try again)\n\n"; continue
        break
    save_wav(OUT/f"{i:02d}_{kind}_{k.replace(' ', '_')}.wav", audio); t0 = time.time(); text = stt(audio, "en", prompt="Hey G1."); dt = time.time()-t0
    woke = is_wake_phrase(text); res.append({"i": i, "kind": kind, "type": k, "said": t, "heard": text, "woke": woke, "ok": woke == (kind == "pos"), "stt_s": round(dt, 2), "dur_s": round(len(audio)/SR, 2), "db": round(float(level_db(audio)), 1)})
    print(i, kind, k, "|", repr(text), "| woke" if woke else "| no wake", "| OK" if res[-1]["ok"] else "| WRONG", flush=True)
pos = [r for r in res if r["kind"] == "pos"]; neg = [r for r in res if r["kind"] == "neg"]
summ = {"hits": f"{sum(r['woke'] for r in pos)}/{len(pos)}", "false_wakes": f"{sum(r['woke'] for r in neg)}/{len(neg)}",
        "by_type": {k: f"{sum(r['woke'] for r in pos if r['type']==k)}/{len([r for r in pos if r['type']==k])}" for k in dict.fromkeys(r['type'] for r in pos)}}
json.dump({"summary": summ, "rows": res}, open(ROOT/"benchmarks/results/wake_phrase_real.json", "w"), indent=1, ensure_ascii=False)
print("\nRESULT:", summ)
dialog(f"Done. Hits {summ['hits']}, false wakes {summ['false_wakes']}", ["OK"])
