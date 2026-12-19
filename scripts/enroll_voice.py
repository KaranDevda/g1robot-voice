"""Builds the voiceprint from recordings of Karan's voice (the real test sets + the Hey G1 recordings) and measures how well it separates Karan from other voices.
Usage: .venv/bin/python scripts/enroll_voice.py   -> writes models/voiceprint.npy and models/voiceprint_threshold.txt, prints the evaluation."""
import sys, glob, json; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf, speaker
own = sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_real_17dec_preroll450/*.wav")) + glob.glob(str(ROOT/"out/wake_phrase/*.wav")) + glob.glob(str(ROOT/"benchmarks/datasets/audio_realfirst/*.wav")))
other = sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_synth/*.wav")) + glob.glob(str(ROOT/"benchmarks/results/tts_samples/*.wav")))
def emb(fs):
    out = []
    for f in fs:
        a, sr = sf.read(f, dtype="int16")
        if a.ndim > 1: a = a[:, 0]
        if sr != 16000:
            from scipy.signal import resample_poly; from math import gcd; g = gcd(sr, 16000); a = resample_poly(a, 16000//g, sr//g).astype(np.int16)
        if len(a) < 4000: continue
        out.append(speaker.embed(a))
    return np.array(out)
E = emb(own); O = emb(other); print(f"Karan clips: {len(E)}  other-voice clips (synthetic TTS voices): {len(O)}")
cos = lambda x, v: x @ v / (np.linalg.norm(x, axis=-1)*np.linalg.norm(v))
gen = np.array([cos(E[i], np.delete(E, i, 0).mean(0)) for i in range(len(E))])      # each of Karan's clips vs a voiceprint built WITHOUT that clip
vp = E.mean(0); imp = cos(O, vp) if len(O) else np.array([0.0])
print(f"Karan (leave-one-out): mean {gen.mean():.3f}  min {gen.min():.3f}  5th pct {np.percentile(gen, 5):.3f}")
print(f"Others:                mean {imp.mean():.3f}  max {imp.max():.3f}  95th pct {np.percentile(imp, 95):.3f}")
best = None
for th in np.arange(0.5, 0.95, 0.01):
    frr, far = (gen < th).mean(), (imp >= th).mean(); score = frr + 3*far            # a stranger getting in is worse than Karan being asked to repeat
    if best is None or score < best[0]: best = (score, th, frr, far)
_, th, frr, far = best; th = max(th, 0.62)   # floor 0.62: synthetic voices are easier to tell apart than real people, so stay strict
frr, far = (gen < th).mean(), (imp >= th).mean(); print(f"threshold {th:.2f}: Karan rejected {100*frr:.1f} %, others accepted {100*far:.1f} %")
np.save(ROOT/"models/voiceprint.npy", vp); (ROOT/"models/voiceprint_threshold.txt").write_text(f"{th:.2f}")
json.dump({"karan_clips": len(E), "other_clips": len(O), "threshold": round(float(th), 2), "karan_rejected_pct": round(100*float(frr), 1), "others_accepted_pct": round(100*float(far), 1), "karan_mean": round(float(gen.mean()), 3), "others_mean": round(float(imp.mean()), 3)}, open(ROOT/"benchmarks/results/speaker_verify.json", "w"), indent=1)
