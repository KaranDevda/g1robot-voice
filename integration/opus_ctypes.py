"""Minimal Opus encoder/decoder over the system libopus (ctypes). No third-party Python package: only the Opus library itself
(macOS: brew install opus   |   Raspberry Pi / Debian: sudo apt install libopus0). int16 mono PCM in/out."""
import ctypes, ctypes.util, os, numpy as np

def _load():
    for c in (os.environ.get("G1_LIBOPUS"), ctypes.util.find_library("opus"), "/opt/homebrew/lib/libopus.dylib", "/usr/local/lib/libopus.dylib", "libopus.so.0", "/usr/lib/aarch64-linux-gnu/libopus.so.0", "/usr/lib/x86_64-linux-gnu/libopus.so.0"):
        if not c: continue
        try: return ctypes.CDLL(c)
        except OSError: pass
    raise RuntimeError("libopus not found (macOS: brew install opus | Debian/Pi: sudo apt install libopus0)")
_L = _load()
_L.opus_encoder_create.restype = ctypes.c_void_p; _L.opus_decoder_create.restype = ctypes.c_void_p
_L.opus_encoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
_L.opus_decoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
_L.opus_encode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int32]
_L.opus_decode.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
_L.opus_encoder_destroy.argtypes = [ctypes.c_void_p]; _L.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
_APP_VOIP = 2048

class Encoder:
    def __init__(self, rate=24000, channels=1):
        e = ctypes.c_int(0); self.h = _L.opus_encoder_create(rate, channels, _APP_VOIP, ctypes.byref(e))
        if e.value or not self.h: raise RuntimeError(f"opus encoder error {e.value}")
        self.rate = rate
    def encode(self, pcm):
        """pcm: int16 array of exactly one frame (2.5/5/10/20/40/60 ms). Returns the Opus packet (bytes)."""
        pcm = np.ascontiguousarray(pcm, dtype=np.int16); out = ctypes.create_string_buffer(1500)
        n = _L.opus_encode(self.h, pcm.ctypes.data, len(pcm), out, 1500)
        if n < 0: raise RuntimeError(f"opus encode error {n}")
        return out.raw[:n]
    def __del__(self):
        try: _L.opus_encoder_destroy(self.h)
        except Exception: pass

class Decoder:
    def __init__(self, rate=16000, channels=1):
        e = ctypes.c_int(0); self.h = _L.opus_decoder_create(rate, channels, ctypes.byref(e))
        if e.value or not self.h: raise RuntimeError(f"opus decoder error {e.value}")
        self.rate = rate
    def decode(self, packet):
        """One Opus packet -> int16 array (up to 120 ms)."""
        buf = np.zeros(self.rate * 120 // 1000, dtype=np.int16)
        n = _L.opus_decode(self.h, packet, len(packet), buf.ctypes.data, len(buf), 0)
        if n < 0: raise RuntimeError(f"opus decode error {n}")
        return buf[:n].copy()
    def __del__(self):
        try: _L.opus_decoder_destroy(self.h)
        except Exception: pass
