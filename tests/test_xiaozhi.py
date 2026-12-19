"""Tests the xiaozhi-protocol server without hardware: a fake device (this script) does what the ESP32 firmware does -- hello, Opus microphone audio,
listen messages -- and checks what comes back. Default: stub models (fast, no services needed). --live: the real pipeline with one of your recordings.
Run: .venv/bin/python tests/test_xiaozhi.py [--live]"""
import asyncio, json, sys, os, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"integration"))
import websockets, xiaozhi_server as X
from opus_ctypes import Encoder, Decoder

class Stub:   # stands in for Whisper/LLM/Maya: energy VAD, fixed text, a tone for the voice
    def __init__(s, said="turn on the light"): s.said = said; s.cmd = None; s.stt_s = 0.4
    def make_vad(s): return lambda f: float(np.sqrt(np.mean(f.astype(np.float64)**2))) > 500
    def verify(s, a): return True, 1.0
    def stt(s, a): time.sleep(s.stt_s); return s.said
    def answer(s, h, t, stop):
        s.cmd = {"cmd": "led_on"} if "light" in t else None
        for x in ("Sure, here you go.", "Anything else I can do for you?"):
            if stop(): return
            yield x
    def last_command(s): c, s.cmd = s.cmd, None; return c
    def tts(s, sent):
        for i in range(6):
            time.sleep(0.02); yield (np.sin(2*np.pi*300*np.arange(5760)/24000)*6000).astype(np.int16)

def speech(sec, f=200):   # 16 kHz "talking": a loud tone
    return (np.sin(2*np.pi*f*np.arange(int(sec*16000))/16000)*6000).astype(np.int16)
def frames(audio, enc): return [enc.encode(audio[i:i+960]) for i in range(0, len(audio) - 959, 960)]

async def device(url, audio, proto=1, token=None):
    got = {"stt": None, "sent": [], "audio_s": 0.0, "tts": [], "mcp": [], "hello": None, "first": None}
    enc, dec = Encoder(16000), Decoder(24000); t_end = [time.time()]
    hdr = {"Authorization": f"Bearer {token}"} if token else {}
    async with websockets.connect(url, additional_headers=hdr) as ws:
        await ws.send(json.dumps({"type": "hello", "version": proto, "features": {"mcp": True, "aec": True}, "transport": "websocket", "audio_params": {"format": "opus", "sample_rate": 16000, "channels": 1, "frame_duration": 60}}))
        got["hello"] = json.loads(await ws.recv())
        await ws.send(json.dumps({"type": "listen", "state": "start", "mode": "auto", "session_id": got["hello"].get("session_id")}))
        async def reader():
            async for m in ws:
                if isinstance(m, bytes):
                    pk = m if proto == 1 else (m[16:] if proto == 2 else m[4:])
                    got["audio_s"] += len(dec.decode(pk))/24000
                    if got["first"] is None: got["first"] = time.time() - t_end[0]
                else:
                    d = json.loads(m); t = d["type"]
                    if t == "stt": got["stt"] = d["text"]
                    elif t == "tts":
                        got["tts"].append(d["state"])
                        if d.get("text"): got["sent"].append(d["text"])
                    elif t == "mcp":
                        p = d["payload"]; got["mcp"].append(p); rid = p.get("id")
                        if p.get("method") == "initialize": await ws.send(json.dumps({"type": "mcp", "payload": {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake"}}}}))
                        if p.get("method") == "tools/list": await ws.send(json.dumps({"type": "mcp", "payload": {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": "self.fake.light", "description": "x"}]}}}))
        rd = asyncio.create_task(reader())
        pk = frames(np.concatenate([np.zeros(16000, np.int16), audio, np.zeros(8000, np.int16)]), enc); tail = 8000//960    # the silence after your sentence arrives in real time (60 ms per frame), like from the device
        for i, p in enumerate(pk):
            await ws.send(p if proto == 1 else (b"\0"*16 if proto == 2 else b"\0"*4) + p); await asyncio.sleep(0.06 if i >= len(pk) - tail else 0)
        t_end[0] = time.time()
        for _ in range(150):
            await asyncio.sleep(0.1)
            if "stop" in got["tts"]: break
        await asyncio.sleep(0.3); rd.cancel(); return got

async def run(pipe, port, audio, token=None, server_token="", **kw):
    srv = await websockets.serve(lambda ws: X.serve_one(ws, pipe, server_token), "127.0.0.1", port)
    try: return await device(f"ws://127.0.0.1:{port}/", audio, token=token, **kw)
    finally: srv.close(); await srv.wait_closed()

def check(name, ok, extra=""): print(("PASS " if ok else "FAIL ") + name + (f"  {extra}" if extra else ""), flush=True); return ok

def main():
    ok = True; port = 8791; lat = {}
    if "--live" in sys.argv:
        import soundfile as sf
        wav = sorted((ROOT/"out/live").glob("heard_*.wav"))[0]; a, r = sf.read(wav, dtype="int16"); assert r == 16000
        print(f"live pipeline with {wav.name}")
        g = asyncio.run(run(X.RealPipeline("en-fast", "local", anyone=True), port, a))
        ok &= check("real pipeline: heard, answered, voice came back", bool(g["stt"]) and g["audio_s"] > 1.0, f"heard {g['stt']!r}; answer {g['sent']}; {g['audio_s']:.1f}s of audio; first sound {g['first']:.2f}s after the last audio frame")
    else:
        for proto in (1, 2, 3):
            g = asyncio.run(run(Stub(), port, speech(1.5), proto=proto)); port += 1
            ok &= check(f"protocol v{proto}: hello, stt, spoken answer", g["hello"]["type"] == "hello" and g["hello"]["audio_params"]["sample_rate"] == 24000 and g["stt"] == "turn on the light" and g["tts"][:1] == ["start"] and g["tts"][-1:] == ["stop"] and g["audio_s"] > 1.0 and len(g["sent"]) == 2, f"audio {g['audio_s']:.1f}s, sentences {g['sent']}")
        real_map = X.load_tool_map
        g = asyncio.run(run(Stub(), port, speech(1.5))); port += 1
        ok &= check("command with no mapping is NOT sent to the device", not any(p.get("method") == "tools/call" for p in g["mcp"]))
        X.load_tool_map = lambda: {"led_on": {"tool": "self.fake.light", "arguments": {"on": True}}}
        g = asyncio.run(run(Stub(), port, speech(1.5))); port += 1
        calls = [p for p in g["mcp"] if p.get("method") == "tools/call"]
        ok &= check("mapped + advertised command is sent as an MCP tools/call", len(calls) == 1 and calls[0]["params"]["name"] == "self.fake.light", str(calls))
        X.load_tool_map = lambda: {"led_on": {"tool": "self.other.tool"}}
        g = asyncio.run(run(Stub(), port, speech(1.5))); port += 1
        ok &= check("a tool the device does not advertise is NOT called", not any(p.get("method") == "tools/call" for p in g["mcp"]))
        X.load_tool_map = real_map
        for early_ms, name in ((200, "early speech-to-text ON"), (10**9, "early speech-to-text OFF")):
            X.EARLY_MS = early_ms; g = asyncio.run(run(Stub(), port, speech(1.5))); port += 1; lat[early_ms] = g["first"]
        X.EARLY_MS = 200
        ok &= check("early speech-to-text makes the first sound sooner (0.4 s transcription)", lat[200] < lat[10**9] - 0.15, f"first sound after your last audio: ON {lat[200]:.2f}s, OFF {lat[10**9]:.2f}s")
        g = asyncio.run(run(Stub(), port, speech(0.15))); port += 1
        ok &= check("a click shorter than 250 ms is ignored", g["stt"] is None)
        g = asyncio.run(run(Stub(), port, speech(1.5), token="t0ken", server_token="t0ken")); port += 1
        ok &= check("correct token accepted", g["stt"] is not None)
        try: g = asyncio.run(run(Stub(), port, speech(1.5), token="wrong", server_token="t0ken")); bad = g["stt"] is not None
        except Exception: bad = False
        port += 1; ok &= check("wrong token refused", not bad)
    print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
main()
