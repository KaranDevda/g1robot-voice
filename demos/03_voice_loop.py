"""Demo 3: speak -> text -> AI answer -> spoken reply, in a loop. Say 'goodbye' or press Ctrl+C to stop.
   python demos/03_voice_loop.py                 local AI (Llama 3.2 3B), fully offline
   python demos/03_voice_loop.py --ai askg1      AskG1 over the network (needs ASKG1_BASE_URL and ASKG1_API_KEY in the environment)
   python demos/03_voice_loop.py --lang hi       Hindi (needs the multilingual Whisper model)"""
import sys, argparse; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
p = argparse.ArgumentParser(); p.add_argument("--ai", default="local"); p.add_argument("--lang", default="en"); a = p.parse_args()
ensure_whisper("small.en" if a.lang == "en" else "large-v3-turbo", a.lang)
if a.ai == "local": ensure_llama()
hist = []
print("Ready. Speak after the beep line. Say 'goodbye' to end.\n")
while True:
    print("Listening..."); audio = record_until_silence()
    if audio is None: print("(heard nothing)"); continue
    t0 = t_end = time.time(); text = stt(audio, a.lang); t0 = log("speech-to-text", t0); print(f"You:  {text}")
    if not text.strip(" .[]()"): continue
    reply = ask(hist, text, a.ai); t0 = log("AI answer", t0); print(f"G1:   {reply}")
    snd, r = tts(reply, guess_lang(reply)); t0 = log("make voice", t0)
    print(f"   [caller stopped talking -> first sound: {time.time()-t_end:.2f}s]"); play(snd, r)
    if "goodbye" in text.lower(): break
