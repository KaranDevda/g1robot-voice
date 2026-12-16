"""Self-test of the whole chain with no microphone: synthetic question -> Whisper -> local Llama -> Piper. Prints each stage's time."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
ensure_whisper("small.en", "en"); ensure_llama(); hist = []
for q in ["What is the capital of France?", "Tell me one thing you can do."]:
    a, r = tts(q, "en"); a16 = np.interp(np.linspace(0, len(a), int(len(a)*SR/r), endpoint=False), np.arange(len(a)), a).astype(np.int16)
    t_end = t0 = time.time(); text = stt(a16, "en"); t0 = log("speech-to-text", t0)
    reply = ask(hist, text, "local"); t0 = log("AI answer (whole reply)", t0)
    snd, r2 = tts(reply, "en"); t0 = log("make voice", t0)
    print(f"Q: {text}\nA: {reply}\n   [stopped talking -> first sound, non-streaming: {time.time()-t_end:.2f}s]")
