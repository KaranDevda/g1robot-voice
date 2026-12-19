"""Live barge-in test with no human needed (plays sound through the laptop speaker, so run it in a quiet room): trains the echo canceller, lets the robot talk (must NOT interrupt itself),
then plays a recording of Karan's voice over it (must stop). Run: .venv/bin/python tests/test_barge.py"""
import sys, time, threading, glob; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from g1voice import *
import g1voice, soundfile as sf
ensure_maya(); warm_up(); import speaker; speaker.verify(np.zeros(SR, np.int16))
TEXT = ["Mars is the fourth planet from the Sun, and it is often called the Red Planet because of its rusty colour.", "It has two small moons, Phobos and Deimos, and the tallest volcano in the whole solar system, Olympus Mons.", "Scientists have sent many rovers there to look for signs of water and ancient life."]
ok_a = True
for i in range(3):
    t0 = time.time(); r = speak_stream(iter(TEXT), barge_in=True, t_start=t0, stop=threading.Event())
    print(f"A{i+1}) robot alone: interrupted={r[0]} (must be False), underruns={g1voice._ECHO.get('underruns')}, first sound {r[2]:.2f}s, {len(r[3].split())} words spoken, monitor {g1voice._ECHO.get('mon')}"); ok_a &= not r[0]; time.sleep(1.5)
clip, sr = sf.read(sorted(glob.glob(str(ROOT/"benchmarks/datasets/audio_real_17dec_preroll450/en1*.wav")))[0], dtype="float32")
clip = (clip/np.abs(clip).max()*0.5).astype(np.float32)
res = []
for i in range(3):
    ev = threading.Event(); threading.Timer(3.0, lambda: sd.play(clip, sr)).start()
    t0 = time.time(); r = speak_stream(iter(TEXT), barge_in=True, t_start=t0, stop=ev); sd.stop(); res.append((r[0], time.time()-t0, g1voice._ECHO.get("stop_ms"), g1voice._ECHO.get("dbg")))
    print('   monitor err:', g1voice._ECHO.get('mon_err'), 'monitor:', g1voice._ECHO.get('mon'), 'scores:', g1voice._ECHO.get('barge_scores')); g1voice._ECHO.pop('mon',None); g1voice._ECHO.pop('barge_scores',None)
    print(f"B{i+1}) your voice at 3.0 s: interrupted={r[0]}, robot stopped at {time.time()-t0:.1f}s, speech seen -> stop {g1voice._ECHO.get('stop_ms')} ms, {g1voice._ECHO.get('dbg')}"); time.sleep(2.5)
print("RESULT:", "robot alone not interrupted" if ok_a else "FALSE INTERRUPTION", "|", f"{sum(x[0] for x in res)}/3 interruptions caught")
