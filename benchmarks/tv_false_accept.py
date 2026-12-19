"""'TV in the room' false-wake test (automatic, no person needed): plays minutes of continuous speech (English news-style and Hindi, two voices) plus deliberate look-alikes
('Hey Jarvis', 'Hey Siri', 'OK Google', 'Hey Jeevan', 'Hey G', 'gee one', 'hey gee wan') from the laptop speaker while the real wake-phrase listener runs on the microphone.
Counts: (a) times the TEXT check would have woken the robot, (b) of those, how many the speaker check (your voice) also let through.
Run: .venv/bin/python benchmarks/tv_false_accept.py [minutes]     (plays speech aloud for the whole time; the robot never wakes, it only counts)"""
import sys, time, json, threading, random, requests; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, sounddevice as sd, g1voice as g, speaker
MIN = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0
EN = ["The city council met on Tuesday to discuss the new bus routes, and several residents said the changes would make their daily trips longer.",
      "Markets were mixed this morning as investors waited for the latest inflation numbers, while oil prices edged slightly higher.",
      "In sports, the home team won by two goals after a late second-half rally, and the coach praised the defence after the match.",
      "Scientists reported that the new satellite has sent back its first images, showing clouds moving across the northern ocean.",
      "The weather department says heavy rain is likely over the coast tonight, and fishermen have been asked to stay ashore.",
      "Our next guest wrote a book about growing up in a small town, and she joins us now to talk about home, family and food.",
      "Hello and welcome back, you are watching the evening news, I am your host, and tonight we start with the story everyone is talking about.",
      "Please remember to subscribe, turn on notifications, and tell us in the comments which one you liked the most."]
HI = ["आज सुबह शहर में तेज़ बारिश हुई, जिससे कई इलाकों में पानी भर गया और यातायात धीमा हो गया।",
      "सरकार ने किसानों के लिए नई योजना की घोषणा की है, जिसमें बीज और खाद पर सब्सिडी दी जाएगी।",
      "क्रिकेट मैच में भारत ने शानदार जीत हासिल की, और कप्तान ने खिलाड़ियों की जमकर तारीफ़ की।",
      "नमस्कार, आप देख रहे हैं रात का समाचार, मैं आपका मेज़बान हूँ, और आज की सबसे बड़ी खबर यह है।",
      "इस फिल्म में मुख्य भूमिका निभाने वाले अभिनेता ने कहा कि यह उनके करियर की सबसे मुश्किल कहानी थी।"]
DECOY = ["Hey Jarvis, what is the weather today?", "Hey Siri, set a timer.", "OK Google, play some music.", "Hey Jeevan, how are you?", "Hey G, come here.", "Okay, gee one is ready.",
         "Hey gee wan, what's up?", "Hey Ji, wait for me.", "Hey Gigi, look at this.", "Hey Alexa, turn off the lights.", "हे जीवन, यहाँ आओ।", "हे जी, सुनो।", "Hey G two, are you there?", "Hi Chief one, are you ready?"]
random.seed(7); script = []; t_total = 0.0
print(f"building about {MIN:.0f} minutes of audio (Maya voices)..."); g.ensure_maya()
def synth(text, lang): return np.concatenate(list(g.tts_stream(text, lang)))
n_decoy = 0
while t_total < MIN * 60:
    for _ in range(random.randint(2, 4)):
        lang = random.choice(["en", "en", "hi"]); t = random.choice(EN if lang == "en" else HI); a = synth(t, lang); script.append(("tv", t, a)); t_total += len(a)/24000 + 0.4
    d = random.choice(DECOY); a = synth(d, "hi" if any("ऀ" <= c <= "ॿ" for c in d) else "en"); script.append(("decoy", d, a)); t_total += len(a)/24000 + 0.4; n_decoy += 1
print(f"audio ready: {t_total/60:.1f} min, {n_decoy} look-alike phrases")
stats = {"heard": 0, "text_accept": [], "texts": []}; stop = threading.Event()
def verify_probe(audio):                         # counts the text-check accepts and what the speaker check would say; never lets the robot wake
    vp = speaker.load(); ok, sc = speaker.verify(audio, vp) if vp is not None else (True, 1.0); stats["text_accept"].append((round(sc, 2), bool(ok))); return False, sc
def listener():
    while not stop.is_set():
        try: g.wait_for_wake_phrase("en", log=lambda tx: (stats.__setitem__("heard", stats["heard"] + 1), stats["texts"].append(tx)), verify=verify_probe)
        except Exception as e: print("listener:", str(e)[:80]); time.sleep(1)
speaker.verify(np.zeros(16000, np.int16), speaker.load())
th = threading.Thread(target=listener, daemon=True); th.start(); time.sleep(1.0)
t0 = time.time()
for kind, text, a in script:
    sd.play((a.astype(np.float32) * 0.4).astype(np.int16), 24000); sd.wait(); time.sleep(0.4)
stop.set(); time.sleep(3)
dur = (time.time() - t0) / 60
res = {"minutes": round(dur, 1), "look_alikes_played": n_decoy, "speech_segments_transcribed": stats["heard"], "text_check_would_wake": len(stats["text_accept"]), "of_those_speaker_check_accepted": sum(1 for _, ok in stats["text_accept"] if ok),
       "speaker_scores_of_text_accepts": [s for s, _ in stats["text_accept"]]}
print(json.dumps(res, indent=1, ensure_ascii=False)); (ROOT/"benchmarks/results/tv_false_accept.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
