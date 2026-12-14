"""Local OpenAI-compatible shim -> Ollama with request cap, token cap, logging ($0).

This is an experimental provider bridge, not part of upstream WorldCoder. It strips
unsupported `logit_bias` (Ollama ignores/rejects it), optionally caps completion length
to keep qualification bounded, and records every call for audit.
"""
import json
import os
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("WC_SHIM_PORT", "8099"))
UPSTREAM_URL = os.environ.get("WC_OLLAMA_URL", "http://localhost:11434/v1/chat/completions")
LOG_PATH = os.environ.get("WC_SHIM_LOG", "/tmp/wc_llm_calls.jsonl")
MAX_TOKENS = int(os.environ.get("WC_MAX_TOKENS", "700"))
GLOBAL_MAX = int(os.environ.get("WC_GLOBAL_MAX_REQUESTS", "400"))
LOCK = threading.Lock()
STATE = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


def _log(rec):
    with LOCK:
        with open(LOG_PATH, "a") as f:
            f.write(json.dumps(rec) + "\n")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/stats"):
            self._send(200, STATE)
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.endswith("/chat/completions"):
            self._send(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            body = json.loads(raw)
        except Exception as e:
            self._send(400, {"error": str(e)})
            return
        with LOCK:
            if STATE["calls"] >= GLOBAL_MAX:
                self._send(429, {"error": "global request cap reached"})
                return
            STATE["calls"] += 1
            call_no = STATE["calls"]
        openai_requested = body.get("logit_bias")
        body.pop("logit_bias", None)
        body.setdefault("max_tokens", MAX_TOKENS)
        body["stream"] = False
        if body.get("temperature") is None:
            body["temperature"] = 0.0
        prompt_chars = sum(len(str(m.get("content", ""))) for m in body.get("messages", []))
        t0 = time.time()
        rec = {"call": call_no, "time": time.time(), "model": body.get("model"),
               "temperature": body.get("temperature"), "max_tokens": body.get("max_tokens"),
               "logit_bias_present": bool(openai_requested), "prompt_chars": prompt_chars}
        try:
            req = urllib.request.Request(UPSTREAM_URL, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=240) as resp:
                out = json.loads(resp.read())
            usage = out.get("usage") or {}
            rec.update({"ok": True, "elapsed_sec": time.time() - t0,
                        "prompt_tokens": usage.get("prompt_tokens"),
                        "completion_tokens": usage.get("completion_tokens"),
                        "total_tokens": usage.get("total_tokens"),
                        "content_chars": len((out.get("choices", [{}])[0].get("message", {}) or {}).get("content", "") or "")})
            with LOCK:
                STATE["prompt_tokens"] += usage.get("prompt_tokens") or 0
                STATE["completion_tokens"] += usage.get("completion_tokens") or 0
            _log(rec)
            self._send(200, out)
        except Exception as e:
            rec.update({"ok": False, "error": str(e), "elapsed_sec": time.time() - t0})
            _log(rec)
            self._send(500, {"error": {"message": str(e), "type": "shim_error"}})


if __name__ == "__main__":
    print(f"shim listening on {PORT}, forwarding to {UPSTREAM_URL}, max_tokens={MAX_TOKENS}, global_max={GLOBAL_MAX}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
