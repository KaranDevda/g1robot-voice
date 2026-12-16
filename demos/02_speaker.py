"""Demo 2: speaker output. Plays a test tone, then speaks English and Hindi with Piper (offline TTS). Prints the time to make the audio."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
(ROOT/"out").mkdir(exist_ok=True)
t = np.linspace(0, 0.6, int(24000*0.6), endpoint=False); play((0.3*np.sin(2*np.pi*440*t)*32767).astype(np.int16), 24000); print("tone played")
for lang, text in [("en", "Hello, I am G1. I can listen and speak."), ("hi", "नमस्ते, मैं जी वन हूँ। मैं सुन और बोल सकता हूँ।")]:
    t0 = time.time(); a, r = tts(text, lang); dt = time.time()-t0
    save_wav(ROOT/f"out/speak_{lang}.wav", a, r)
    print(f"{lang}: {len(a)/r:.1f} s of audio made in {dt:.2f} s (real-time factor {dt/(len(a)/r):.2f})"); play(a, r)
print("RESULT: PASS (if you heard the tone, the English and the Hindi sentence)")
