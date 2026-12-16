"""Demo 1: microphone recording. Records 5 seconds, shows a live level meter, saves out/record.wav and checks it is not silent."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
(ROOT/"out").mkdir(exist_ok=True)
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 5
print(f"Recording {secs:.0f} s from the default microphone. Say something...")
frames = []
with sd.InputStream(samplerate=SR, channels=1, dtype="int16") as s:
    for _ in range(int(secs*10)):
        d, _ = s.read(SR//10); frames.append(d[:, 0]); db = level_db(d[:, 0])
        print(f"\r  level {db:6.1f} dB |{'#'*max(0, int((db+60)/2))}".ljust(60), end="", flush=True)
audio = np.concatenate(frames); save_wav(ROOT/"out/record.wav", audio)
print(f"\nSaved out/record.wav ({len(audio)/SR:.1f} s). Average {level_db(audio):.1f} dB, peak {20*np.log10(max(1,abs(audio).max())/32768):.1f} dB")
print("RESULT:", "PASS (sound captured)" if level_db(audio) > -60 else "FAIL (silent: check microphone permission/device)")
