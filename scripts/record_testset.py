"""Record the REAL test set. It shows each sentence, you read it aloud after pressing Enter, recording stops on silence.
Files go to benchmarks/datasets/audio_real/<id>.wav (16 kHz mono). Re-run to continue: existing files are skipped; use --redo to overwrite.
Usage: .venv/bin/python scripts/record_testset.py [--langs en,hi,hinglish]. Quiet room, normal distance from the mic."""
import argparse, csv, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from g1voice import *
ap = argparse.ArgumentParser(); ap.add_argument("--langs", default="en,hi,hinglish"); ap.add_argument("--redo", action="store_true"); a = ap.parse_args()
out = ROOT/"benchmarks/datasets/audio_real"; out.mkdir(parents=True, exist_ok=True)
rows = [r for r in csv.DictReader(open(ROOT/"benchmarks/datasets/sentences.csv", encoding="utf-8")) if r["lang"] in a.langs.split(",")]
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
