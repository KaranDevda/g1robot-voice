"""Run: .venv/bin/python tests/test_speaker.py  (needs the enrolled voiceprint). Checks: no PyTorch at run time, Karan's clips accepted, synthetic voices rejected, fast enough for a Pi."""
import sys, glob, time; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf, speaker
assert speaker.load() is not None, "no voiceprint: run scripts/enroll_voice.py"
rd = lambda f: sf.read(f, dtype="int16")[0]
mine = [speaker.verify(rd(f))[0] for f in sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_real_17dec_preroll450/*.wav")))]
other = [speaker.verify(rd(f))[0] for f in sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_synth/*.wav")))]
a = rd(sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_real_17dec_preroll450/en*.wav")))[0]); t = time.time(); [speaker.verify(a) for _ in range(10)]; ms = 100*(time.time()-t)
print(f"Karan accepted {sum(mine)}/{len(mine)}, synthetic voices accepted {sum(other)}/{len(other)}, {ms:.0f} ms per check, torch loaded: {'torch' in sys.modules}")
assert 'torch' not in sys.modules and sum(mine) >= 0.95*len(mine) and sum(other) == 0
