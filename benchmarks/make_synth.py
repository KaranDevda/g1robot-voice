"""Make a SYNTHETIC test set with Piper (en, hi only). Labelled synthetic: clean speech, an upper bound, not a real-voice result.
Run: .venv/bin/python benchmarks/make_synth.py"""
import csv, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from g1voice import *
D = ROOT/"benchmarks/datasets"
for row in csv.DictReader(open(D/"sentences.csv", encoding="utf-8")):
    if row["lang"] not in ("en", "hi"): continue
    a, r = tts(row["text"], row["lang"])
    a16 = np.interp(np.linspace(0, len(a), int(len(a)*SR/r), endpoint=False), np.arange(len(a)), a).astype(np.int16)
    save_wav(D/"audio_synth"/f"{row['id']}.wav", a16)
print("done")
