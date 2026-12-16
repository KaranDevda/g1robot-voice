"""Demo 6: latency and language comparison, no microphone needed. Makes test sentences with Piper (English, Hindi), then times
speech-to-text with each Whisper model on this machine and checks the words. Writes out/benchmark.json.
(On a Raspberry Pi 4 run the same file: the numbers will be much slower, that is the point of the comparison.)"""
import sys, json, subprocess, os; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
from g1voice import *
(ROOT/"out").mkdir(exist_ok=True)
tests = [("en", "What is the weather like today?"), ("en", "Please move forward two steps and then stop."),
         ("hi", "आज मौसम कैसा है?"), ("hi", "कृपया दो कदम आगे बढ़ो और फिर रुक जाओ।")]
res = []
for model in ["small.en", "large-v3-turbo"]:
    subprocess.run(["pkill", "-f", "whisper-server"]); time.sleep(1)
    for lang, text in tests:
        if model == "small.en" and lang == "hi": continue          # English-only model
        ensure_whisper(model, lang)
        a, r = tts(text, lang); a16 = np.interp(np.linspace(0, len(a), int(len(a)*SR/r), endpoint=False), np.arange(len(a)), a).astype(np.int16)
        stt(a16, lang)                                              # warm-up
        t0 = time.time(); got = stt(a16, lang); dt = time.time()-t0
        res.append({"model": model, "lang": lang, "audio_s": round(len(a16)/SR, 2), "stt_s": round(dt, 2), "said": text, "heard": got})
        print(f"{model:15} {lang}  {dt:5.2f}s for {len(a16)/SR:4.1f}s audio | said: {text} | heard: {got}")
    subprocess.run(["pkill", "-f", "whisper-server"])
a, r = None, None
t0 = time.time(); a, r = tts("This is a speed test of the robot voice.", "en"); res.append({"tts_en_s": round(time.time()-t0, 2), "audio_s": round(len(a)/r, 2)})
t0 = time.time(); a, r = tts("यह रोबोट की आवाज़ की गति की जाँच है।", "hi"); res.append({"tts_hi_s": round(time.time()-t0, 2), "audio_s": round(len(a)/r, 2)})
json.dump(res, open(ROOT/"out/benchmark.json", "w"), ensure_ascii=False, indent=1); print("saved out/benchmark.json")
