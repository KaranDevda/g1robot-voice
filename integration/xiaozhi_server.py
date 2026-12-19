"""G1 voice server that speaks the xiaozhi-esp32 WebSocket protocol (https://github.com/78/xiaozhi-esp32, docs/websocket.md, MIT).
An ESP32-S3 running the xiaozhi firmware (pointed at this server instead of xiaozhi.me) streams Opus microphone audio here; we run OUR pipeline
(speaker check -> Whisper -> rules -> local/cloud brain -> Maya TTS) and stream Opus speech back. Nothing is sent to xiaozhi.me or any other cloud
unless you choose --brain cloud (then the question text goes to Anthropic, like in the demo).

Safety: listens on 127.0.0.1 by default. For a real device on the LAN use --host 0.0.0.0 AND set G1_DEVICE_TOKEN (the device sends it as 'Authorization: Bearer <token>');
the server refuses to start on a non-local address without a token. Device commands (MCP) are only sent for commands in common/commands.yaml AND mapped in common/xiaozhi_tools.json AND advertised by the device.

Run:  .venv/bin/python integration/xiaozhi_server.py --port 8765            (needs: brew install opus / apt install libopus0)
Device firmware: set the WebSocket URL to ws://<this machine>:8765/  (OTA/config page of the firmware).  Test without hardware: tests/test_xiaozhi.py
"""
import argparse, asyncio, json, os, sys, struct, threading, time, uuid
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import websockets
from opus_ctypes import Encoder, Decoder

SR = 16000; OUT_RATE = 24000; OUT_FRAME_MS = 60
EARLY_MS = 200        # speculative speech-to-text: after this much quiet, start transcribing; if you stay quiet until SIL_MS the answer is already there (as in the demo)
SIL_MS = 450          # end-of-speech wait (same as the demo)
MIN_SPEECH_MS = 250; MAX_UTT_S = 12; PREROLL_MS = 600
BARGE_MS = 300        # device in realtime mode (its own echo cancellation): this much of your voice while we talk = stop talking
ROOT = Path(__file__).resolve().parent.parent
log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)

# ---- the pipeline (swappable, so the protocol can be tested without the models) ----------------------------------
class RealPipeline:
    def __init__(self, lang="en-fast", brain="auto", anyone=False):
        import g1voice as g, speaker; self.g, self.speaker = g, speaker
        modes = {"en-fast": ("small.en", "en"), "en": ("large-v3-turbo", "en"), "hi": ("large-v3-turbo", "hi"), "auto": ("large-v3-turbo", "auto")}
        model, self.wlang = modes[lang]
        g.ensure_whisper(model, self.wlang); g.ensure_llama(); g.ensure_maya()
        self.brain = "cloud" if (brain == "auto" and os.environ.get("ANTHROPIC_API_KEY")) or brain == "cloud" else "local"
        self.vp = None if anyone else speaker.load()
        log(f"pipeline: stt={model}/{self.wlang}  brain={self.brain}  speaker check={'ON' if self.vp is not None else 'OFF'}"); g.warm_up()
    def make_vad(self): return self.g.make_vad("silero")
    def verify(self, audio):
        if self.vp is None: return True, 1.0
        return self.speaker.verify(audio, self.vp, 0.55)
    def stt(self, audio): return self.g.stt(audio, self.wlang)
    def answer(self, history, text, should_stop):
        import rules; rules.LAST_COMMAND["cmd"] = None
        yield from self.g.ask_stream(history, text, self.brain, should_stop=should_stop)
    def last_command(self):
        import rules; c = rules.LAST_COMMAND["cmd"]; rules.LAST_COMMAND["cmd"] = None; return c
    def tts(self, sentence): return self.g.tts_stream(sentence, self.g.guess_lang(sentence))

def load_tool_map():
    try: return {k: v for k, v in json.loads((ROOT/"common/xiaozhi_tools.json").read_text()).items() if not k.startswith("_") and v}
    except Exception: return {}
def approved_commands():
    return {l.split(":")[0].strip() for l in (ROOT/"common/commands.yaml").read_text().splitlines() if l.startswith("  ") and ":" in l}

# ---- one connected device ----------------------------------------------------------------------------------------
class Session:
    def __init__(self, ws, pipe, tools_map, loop):
        self.ws, self.pipe, self.loop, self.tools_map = ws, pipe, loop, tools_map
        self.sid = str(uuid.uuid4()); self.ver = 1; self.dec = Decoder(SR); self.enc = Encoder(OUT_RATE)
        self.vad = pipe.make_vad(); self.vbuf = np.zeros(0, np.int16)
        self.listening = False; self.mode = "auto"; self.utt = []; self.pre = []; self.speech_ms = 0; self.sil_ms = 0; self.in_speech = False
        self.history = []; self.cancel = threading.Event(); self.speaking = False; self.barge_ms = 0
        self.early = None; self.turn_task = None; self.dev_tools = {}; self.mcp_id = 100; self.busy_audio = np.zeros(0, np.int16)

    # --- wire format (v1 raw opus | v2 16-byte header | v3 4-byte header) ---
    def pack(self, opus):
        if self.ver == 2: return struct.pack(">HHIII", 2, 0, 0, int(time.time()*1000) & 0xFFFFFFFF, len(opus)) + opus
        if self.ver == 3: return struct.pack(">BBH", 0, 0, len(opus)) + opus
        return opus
    def unpack(self, b):
        if self.ver == 2 and len(b) >= 16: return b[16:]
        if self.ver == 3 and len(b) >= 4: return b[4:]
        return b
    async def send_json(self, d): await self.ws.send(json.dumps({"session_id": self.sid, **d}, ensure_ascii=False))

    # --- microphone side ---
    def reset_utt(self): self.utt, self.speech_ms, self.sil_ms, self.in_speech, self.barge_ms, self.early = [], 0, 0, False, 0, None
    def early_job(self, a): return self.pipe.verify(a), self.pipe.stt(a)
    async def on_audio(self, pcm):
        self.vbuf = np.concatenate([self.vbuf, pcm])
        while len(self.vbuf) >= 480:                       # 30 ms frames for the VAD
            f, self.vbuf = self.vbuf[:480], self.vbuf[480:]; sp = bool(self.vad(f))
            if self.speaking:                              # talking over the robot (the device's own echo cancellation keeps its voice out of this audio)
                self.pre = (self.pre + [f])[-(PREROLL_MS//30):]; self.barge_ms = self.barge_ms + 30 if sp else 0
                if self.barge_ms >= BARGE_MS and self.mode == "realtime":
                    pre = list(self.pre); await self.interrupt("voice"); self.listening = True
                    self.in_speech = True; self.utt = pre; self.speech_ms = BARGE_MS; self.sil_ms = 0; continue     # your first words are kept
                continue
            if not self.listening: continue
            if not self.in_speech:
                self.pre = (self.pre + [f])[-(PREROLL_MS//30):]
                if sp:
                    self.in_speech = True; self.utt = list(self.pre); self.speech_ms = 30; self.sil_ms = 0
                continue
            self.utt.append(f)
            if sp: self.speech_ms += 30; self.sil_ms = 0; self.early = None      # still talking: a transcript started earlier is thrown away
            else:
                self.sil_ms += 30
                if self.sil_ms >= EARLY_MS and self.early is None and self.speech_ms >= MIN_SPEECH_MS: self.early = self.loop.run_in_executor(None, self.early_job, np.concatenate(self.utt))
            if (self.sil_ms >= SIL_MS and self.speech_ms >= MIN_SPEECH_MS) or len(self.utt)*30 >= MAX_UTT_S*1000: await self.finish_utt()
            elif self.sil_ms >= 1500 and self.speech_ms < MIN_SPEECH_MS: self.reset_utt(); self.pre = []   # a click or cough, not speech
    async def finish_utt(self):
        audio = np.concatenate(self.utt) if self.utt else np.zeros(0, np.int16); early = self.early; self.reset_utt(); self.pre = []
        if len(audio) < SR * MIN_SPEECH_MS // 1000: return
        self.listening = False
        if self.turn_task and not self.turn_task.done(): await self.interrupt("new turn")
        self.cancel = threading.Event()
        self.turn_task = asyncio.create_task(self.safe_turn(audio, self.cancel, early))

    # --- one question and its answer ---
    async def safe_turn(self, audio, cancel, early=None):
        try: await self.turn(audio, cancel, early)
        except websockets.ConnectionClosed: cancel.set()      # the device went away mid-answer: just stop
    async def turn(self, audio, cancel, early=None):
        t0 = time.time(); run = lambda f, *a: self.loop.run_in_executor(None, f, *a)
        if early is not None: (ok, score), text = await early; waited = time.time() - t0; text = text.strip()     # already done while you were still finishing the sentence
        else:
            ok, score = await run(self.pipe.verify, audio)
            if not ok: log(f"not your voice, ignored (match {score:.2f})"); self.listening = True; return
            text = (await run(self.pipe.stt, audio)).strip()
        if not ok: log(f"not your voice, ignored (match {score:.2f})"); self.listening = True; return
        if not text or cancel.is_set(): self.listening = True; return
        log(f"you: {text}   (speech-to-text {'was already done' if early is not None else 'took'} {time.time()-t0:.2f}s after the end of your sentence)"); await self.send_json({"type": "stt", "text": text})
        q = asyncio.Queue(maxsize=8); first = [None]
        def producer():   # blocking pipeline in a thread: sentences -> tts chunks -> opus packets -> queue
            try:
                buf = np.zeros(0, np.int16); fr = OUT_RATE*OUT_FRAME_MS//1000
                for sent in self.pipe.answer(self.history, text, cancel.is_set):
                    if cancel.is_set(): return
                    asyncio.run_coroutine_threadsafe(q.put(("sent", sent)), self.loop).result()
                    for ch in self.pipe.tts(sent):
                        if cancel.is_set(): return
                        buf = np.concatenate([buf, ch])
                        while len(buf) >= fr:
                            asyncio.run_coroutine_threadsafe(q.put(("opus", self.enc.encode(buf[:fr]))), self.loop).result(); buf = buf[fr:]
                    if len(buf):   # pad the end of the sentence with silence to a whole frame
                        asyncio.run_coroutine_threadsafe(q.put(("opus", self.enc.encode(np.concatenate([buf, np.zeros(fr-len(buf), np.int16)])))), self.loop).result(); buf = buf[:0]
            except Exception as e: log(f"pipeline error: {e}")
            finally: asyncio.run_coroutine_threadsafe(q.put(("end", None)), self.loop)
        threading.Thread(target=producer, daemon=True).start()
        self.speaking = True; self.barge_ms = 0; started = False; sent_s = 0.0; t_play = None
        try:
            while True:
                kind, v = await q.get()
                if cancel.is_set() and kind != "end": continue
                if kind == "end": break
                if not started:
                    await self.send_json({"type": "tts", "state": "start"}); started = True; t_play = time.time(); log(f"first sound sent {time.time()-t0:.2f}s after you stopped talking (incl. {SIL_MS/1000:.2f}s end-of-speech wait)")
                if kind == "sent": await self.send_json({"type": "tts", "state": "sentence_start", "text": v}); log(f"G1: {v}")
                else:
                    await self.ws.send(self.pack(v)); sent_s += OUT_FRAME_MS/1000
                    ahead = sent_s - (time.time() - t_play)
                    if ahead > 0.5: await asyncio.sleep(ahead - 0.5)   # the device buffers little: stay ~0.5 s ahead of real time, so a stop is felt within ~0.5 s
        finally:
            self.speaking = False
            if started: await self.send_json({"type": "tts", "state": "stop"})
        cmd = self.pipe.last_command()
        if cmd and not cancel.is_set(): await self.run_command(cmd)
        self.listening = True

    async def interrupt(self, why):
        if self.speaking or (self.turn_task and not self.turn_task.done()):
            log(f"stopped talking ({why})"); self.cancel.set()
            if self.turn_task:
                try: await asyncio.wait_for(self.turn_task, 2)
                except Exception: pass
        self.speaking = False

    # --- device control through MCP (only whitelisted + mapped + advertised) ---
    async def mcp(self, method, params=None, notify=False):
        m = {"jsonrpc": "2.0", "method": method}
        if params is not None: m["params"] = params
        if not notify: self.mcp_id += 1; m["id"] = self.mcp_id
        await self.send_json({"type": "mcp", "payload": m})
    async def run_command(self, cmd):
        name = cmd.get("cmd"); m = self.tools_map.get(name)
        if name not in approved_commands(): log(f"command {name!r} refused (not in common/commands.yaml)"); return
        if not m: log(f"command {name} approved, but no device tool is mapped in common/xiaozhi_tools.json: not sent"); return
        if m["tool"] not in self.dev_tools: log(f"command {name}: the device does not advertise tool {m['tool']!r}: not sent"); return
        log(f"command {name} -> device tool {m['tool']}"); await self.mcp("tools/call", {"name": m["tool"], "arguments": m.get("arguments", {})})
    def on_mcp(self, p):
        res = p.get("result") or {}
        if "tools" in res:
            self.dev_tools = {t["name"]: t for t in res["tools"]}; log("device tools: " + (", ".join(self.dev_tools) or "(none)"))

    # --- messages from the device ---
    async def on_json(self, d):
        t = d.get("type")
        if t == "hello":
            self.ver = int(d.get("version", 1) or 1); ap = (d.get("audio_params") or {}); r = int(ap.get("sample_rate", SR) or SR)
            if r != SR: self.dec = Decoder(r); self.dec_rate = r
            await self.send_json({"type": "hello", "transport": "websocket", "audio_params": {"format": "opus", "sample_rate": OUT_RATE, "channels": 1, "frame_duration": OUT_FRAME_MS}})
            log(f"device connected: version {self.ver}, aec={bool((d.get('features') or {}).get('aec'))}, mcp={bool((d.get('features') or {}).get('mcp'))}")
            if (d.get("features") or {}).get("mcp"):
                await self.mcp("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "g1-voice", "version": "0.1"}})
                await self.mcp("notifications/initialized", notify=True); await self.mcp("tools/list", {})
        elif t == "listen":
            st = d.get("state")
            if st == "start":
                if self.speaking: await self.interrupt("you started talking")
                self.mode = d.get("mode", "auto"); self.listening = True; self.reset_utt(); self.pre = []
            elif st == "detect":
                if self.speaking: await self.interrupt("wake word")
                self.listening = True; self.reset_utt(); log(f"wake word on the device: {d.get('text')!r}")
            elif st == "stop":
                if self.in_speech and self.speech_ms >= MIN_SPEECH_MS: await self.finish_utt()
                else: self.listening = False; self.reset_utt()
        elif t == "abort": await self.interrupt("device abort")
        elif t == "mcp":
            p = d.get("payload") or {}
            if p.get("id") is not None and ("result" in p or "error" in p): self.on_mcp(p)

async def serve_one(ws, pipe, token):
    if token:
        if ws.request.headers.get("Authorization", "") != f"Bearer {token}": log("refused a connection (wrong or missing token)"); await ws.close(1008, "unauthorized"); return
    s = Session(ws, pipe, load_tool_map(), asyncio.get_running_loop())
    try:
        async for msg in ws:
            if isinstance(msg, bytes):
                try: await s.on_audio(s.dec.decode(s.unpack(msg)))
                except RuntimeError as e: log(f"bad audio frame: {e}")
            else:
                try: await s.on_json(json.loads(msg))
                except json.JSONDecodeError: pass
    except websockets.ConnectionClosed: pass
    finally:
        s.cancel.set(); log("device disconnected")

async def main_async(args, pipe):
    token = os.environ.get("G1_DEVICE_TOKEN", "")
    async with websockets.serve(lambda ws: serve_one(ws, pipe, token), args.host, args.port, max_size=1<<20):
        log(f"G1 xiaozhi-protocol server on ws://{args.host}:{args.port}/  (token {'required' if token else 'not set'})"); await asyncio.Future()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--lang", choices=["en-fast", "en", "hi", "auto"], default="en-fast"); ap.add_argument("--brain", choices=["auto", "local", "cloud"], default="auto")
    ap.add_argument("--anyone", action="store_true", help="skip the speaker check (default: only the enrolled voice)")
    a = ap.parse_args()
    if a.host not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("G1_DEVICE_TOKEN"): sys.exit("refusing to listen on the network without G1_DEVICE_TOKEN (export G1_DEVICE_TOKEN=<a long random string> and put the same token in the device)")
    try: asyncio.run(main_async(a, RealPipeline(a.lang, a.brain, a.anyone)))
    except KeyboardInterrupt: pass
