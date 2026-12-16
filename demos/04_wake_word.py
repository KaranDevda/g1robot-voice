"""Demo 4: wake word. Listens continuously with openWakeWord (offline, tiny CPU use). Say 'Alexa', 'Hey Jarvis' or 'Hey Mycroft'.
   A custom 'Hey G1' needs a trained model: see README (training section). Runs for 60 s or until a wake word is heard N times."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
from openwakeword.model import Model
names = ["alexa", "hey_jarvis", "hey_mycroft"]
m = Model(wakeword_models=names, inference_framework="onnx")
print("Listening for:", ", ".join(names), "(60 s). Threshold 0.5."); hits = 0; t_start = time.time(); cpu0 = time.process_time()
with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=1280) as s:   # 80 ms frames
    while time.time()-t_start < 60 and hits < 3:
        d, _ = s.read(1280); scores = m.predict(d[:, 0])
        for n, sc in scores.items():
            if sc > 0.5: hits += 1; print(f"  WAKE WORD '{n}' score {sc:.2f} at {time.time()-t_start:.1f}s"); m.reset(); break
print(f"Wake words heard: {hits}. CPU used by this script: {(time.process_time()-cpu0)/(time.time()-t_start)*100:.1f}% of one core")
print("RESULT:", "PASS" if hits else "NO WAKE WORD HEARD (speak closer, louder, or check microphone)")
