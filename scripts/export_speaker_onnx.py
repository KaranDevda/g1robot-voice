"""One-time export (needs torch + resemblyzer, on the Mac only): the speaker-embedding network -> models/speaker_encoder.onnx (about 5 MB) and its mel filterbank -> models/speaker_mel40.npy.
After this, speaker.py needs only onnxruntime + numpy (+ webrtcvad), so it runs on a Raspberry Pi 4 without PyTorch.
Usage: .venv/bin/python scripts/export_speaker_onnx.py"""
import sys; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, torch
torch.backends.mkldnn.enabled = False
_load = torch.load; torch.load = lambda *a, **k: _load(*a, **{**k, "weights_only": False})
from resemblyzer import VoiceEncoder
enc = VoiceEncoder("cpu", verbose=False).eval(); torch.load = _load
dummy = torch.randn(2, 160, 40)
torch.onnx.export(enc, dummy, str(ROOT/"models/speaker_encoder.onnx"), input_names=["mels"], output_names=["embed"], dynamic_axes={"mels": {0: "batch"}, "embed": {0: "batch"}}, opset_version=17, dynamo=False)
import librosa; np.save(ROOT/"models/speaker_mel40.npy", librosa.filters.mel(sr=16000, n_fft=400, n_mels=40).astype(np.float32))
import onnxruntime as ort
sess = ort.InferenceSession(str(ROOT/"models/speaker_encoder.onnx")); x = np.random.randn(3, 160, 40).astype(np.float32)
a = sess.run(None, {"mels": x})[0]; b = enc(torch.from_numpy(x)).detach().numpy()
print("ONNX vs torch max difference:", float(np.abs(a-b).max()), "| size MB:", round((ROOT/"models/speaker_encoder.onnx").stat().st_size/1e6, 1))
