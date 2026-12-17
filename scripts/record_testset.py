"""Record the REAL test set. It shows each sentence, you read it aloud after pressing Enter, recording stops on silence.
Files go to benchmarks/datasets/audio_real/<id>.wav (16 kHz mono). Re-run to continue: existing files are skipped; use --redo to overwrite.
Usage: .venv/bin/python scripts/record_testset.py [--langs en,hi,hinglish]. Quiet room, normal distance from the mic."""
import argparse, csv, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from g1voice import *
ap = argparse.ArgumentParser(); ap.add_argument("--langs", default="en,hi,hinglish"); ap.add_argument("--redo", action="store_true"); ap.add_argument("--gui", action="store_true", help="show each sentence in a pop-up (Record / Redo previous / Stop) instead of waiting for Enter in the terminal"); a = ap.parse_args()
out = ROOT/"benchmarks/datasets/audio_real"; out.mkdir(parents=True, exist_ok=True)
rows = [r for r in csv.DictReader(open(ROOT/"benchmarks/datasets/sentences.csv", encoding="utf-8")) if r["lang"] in a.langs.split(",")]
def dialog(text, buttons):
    """macOS pop-up. Returns the button clicked, or None for Stop / closed / timeout."""
    esc = lambda t: t.replace("\\", "\\\\").replace('"', '\\"')
    bl = "{" + ", ".join(f'"{esc(b)}"' for b in buttons) + "}"
    r = subprocess.run(["osascript", "-e", f'button returned of (display dialog "{esc(text)}" with title "G1 voice recording" buttons {bl} default button "{esc(buttons[-1])}" giving up after 900)'], capture_output=True, text=True)
    out = r.stdout.strip(); return out or None
if a.gui:   # pop-up mode: Record / Redo previous / Stop
    todo = [r for r in rows if a.redo or not (out/f"{r['id']}.wav").exists()]; i, note = 0, ""
    while i < len(todo):
        r = todo[i]
        btn = dialog(f"{note}[{r['id']}]  ({i+1} of {len(todo)})  Read this aloud after clicking Record:\n\n{r['text']}", ["Stop", "Redo previous", "Record"] if i else ["Stop", "Record"])
        if btn is None or btn == "Stop": print("stopped by user"); sys.exit(0)
        if btn == "Redo previous": i -= 1; note = ""; continue
        time.sleep(0.1); audio = record_until_silence(max_s=10, silence_ms=900, start_timeout_s=6)
        if audio is None: note = "(heard nothing, try again)\n\n"; continue
        save_wav(out/f"{r['id']}.wav", audio); note = f"Last: {r['id']} recorded {len(audio)/SR:.1f} s, level {level_db(audio):.0f} dB\n\n"; i += 1
    print("done"); sys.exit(0)
for r in rows:
    f = out/f"{r['id']}.wav"
    if f.exists() and not a.redo: continue
    while True:
        input(f"\n[{r['id']}] Press Enter, then read:\n   {r['text']}\n")
        audio = record_until_silence(max_s=10, silence_ms=900, start_timeout_s=6)
        if audio is None: print("  heard nothing, try again"); continue
        print(f"  recorded {len(audio)/SR:.1f} s, level {level_db(audio):.0f} dB")
        if input("  keep? [Enter=yes, r=redo] ").strip().lower() != "r": save_wav(f, audio); break
print("done")
