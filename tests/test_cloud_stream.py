"""Checks the cloud-brain stream parser and the fallback with a fake Anthropic-style server (no key, no internet needed). Run: .venv/bin/python tests/test_cloud_stream.py"""
import sys, os, json, threading; from http.server import BaseHTTPRequestHandler, HTTPServer; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
SEEN = {}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"]))); SEEN.update(key=self.headers.get("x-api-key"), body=body)
        self.send_response(200); self.send_header("content-type", "text/event-stream"); self.end_headers()
        for t in ["The capital of ", "France is Paris. ", "It is on the Seine."]:
            self.wfile.write(f"event: content_block_delta\ndata: {json.dumps({'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': t}})}\n\n".encode())
        self.wfile.write(f"data: {json.dumps({'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}})}\n\n".encode()); self.wfile.write(b"data: {\"type\": \"message_stop\"}\n\n")
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(ANTHROPIC_API_KEY="test-key", G1_CLOUD_URL=f"http://127.0.0.1:{srv.server_port}/v1/messages")
import g1voice
h = []; out = list(g1voice.ask_stream(h, "What is the capital of France?", "cloud"))
assert out == ["The capital of France is Paris.", "It is on the Seine."], out
assert SEEN["key"] == "test-key" and SEEN["body"]["stream"] and SEEN["body"]["messages"][-1]["content"] == "What is the capital of France?" and "G1" in SEEN["body"]["system"]
assert h[-1]["role"] == "assistant" and h[-2]["role"] == "user"
os.environ.pop("ANTHROPIC_API_KEY"); assert g1voice._cloud_open([], "hi") is None        # no key -> local fallback
os.environ.update(ANTHROPIC_API_KEY="k", G1_CLOUD_URL="http://127.0.0.1:1/x"); assert g1voice._cloud_open([], "hi") is None   # unreachable -> local fallback
print("cloud stream checks passed")
