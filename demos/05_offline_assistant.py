"""Demo 5: fully offline assistant, no internet at all: wake word -> Whisper (local) -> Llama (local) -> Piper (local).
   Turn Wi-Fi off before running to prove it. Say 'Hey Jarvis', then your question. Ctrl+C to stop."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
from openwakeword.model import Model
ensure_whisper("small.en", "en"); ensure_llama()
m = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx"); hist = []
def wait_for_wake():
    with sd.InputStream(samplerate=SR, channels=1, dtype="int16", blocksize=1280) as s:
        while True:
            d, _ = s.read(1280)
            if m.predict(d[:, 0])["hey_jarvis"] > 0.5: m.reset(); return
while True:
    print("\nSleeping. Say 'Hey Jarvis'..."); wait_for_wake()
    a, r = tts("Yes?", "en"); play(a, r)
    audio = record_until_silence(start_timeout_s=6)
    if audio is None: print("(nothing said)"); continue
    t_end = time.time(); text = stt(audio, "en"); print(f"You: {text}")
    reply = ask(hist, text, "local"); print(f"G1:  {reply}")
    snd, r = tts(reply, "en"); print(f"   [stopped talking -> first sound: {time.time()-t_end:.2f}s, all offline]"); play(snd, r)
