"""Phase 0 gate check for the Mac voice setup. Run: .venv/bin/python scripts/phase0_check.py"""
import importlib, os, shutil, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
res = []
def check(name, ok, note=""): res.append((name, ok, note)); print(("PASS " if ok else "FAIL ") + name + (f"  - {note}" if note else ""))
for m in ["sounddevice","soundfile","numpy","requests","openwakeword","webrtcvad","piper","websockets"]:
    try: importlib.import_module(m); check(f"python:{m}", True)
    except Exception as e: check(f"python:{m}", False, str(e))
import sounddevice as sd
d = sd.query_devices(); check("audio input device", any(x["max_input_channels"] for x in d), sd.query_devices(kind="input")["name"])
check("audio output device", any(x["max_output_channels"] for x in d), sd.query_devices(kind="output")["name"])
import g1voice as g
for k, p in g.WHISPER_MODELS.items(): check(f"whisper model {k}", p.exists())
check("whisper-server binary", (g.WHISPER_BIN/"whisper-server").exists())
check("llama model", g.LLAMA_MODEL.exists()); check("llama-server", bool(shutil.which("llama-server")))
for v in ["en_US-lessac-medium","hi_IN-pratham-medium"]: check(f"piper voice {v}", (g.MODELS/f"{v}.onnx").exists())
# mic -> wav -> speaker loopback test (1 s)
import numpy as np
a = g.record(1); rms = float(np.sqrt(np.mean(a.astype("float32")**2))); check("mic captures signal", rms > 5, f"rms={rms:.1f}")
free = shutil.disk_usage("/").free/1e9; check("free disk >= 15 GB", free >= 15, f"{free:.1f} GB")
print(f"\n{sum(ok for _,ok,_ in res)}/{len(res)} passed"); sys.exit(0 if all(ok for _,ok,_ in res) else 1)
