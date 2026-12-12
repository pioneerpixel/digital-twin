"""Stand-in OpenAI-compatible chat completions server (stdlib, 127.0.0.1 only).
Replies follow a script keyed by the latest user message; every request is kept."""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class FakeModel:
    def __init__(self, script):
        self.script, self.requests = script, []
        outer = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self._send({"object": "list", "data": [{"id": "it-model", "object": "model"}]})
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(body)
                full = outer.reply(body)
                if body.get("stream"):
                    self._stream(full)
                else:
                    self._send(full)
            def _stream(self, full):
                ch = full["choices"][0]; msg = dict(ch["message"])
                if "tool_calls" in msg:
                    msg["tool_calls"] = [dict(tc, index=i) for i, tc in enumerate(msg["tool_calls"])]
                base = {k: full[k] for k in ("id", "created", "model")}
                base["object"] = "chat.completion.chunk"
                chunks = [dict(base, choices=[{"index": 0, "delta": msg, "finish_reason": None}]),
                          dict(base, choices=[{"index": 0, "delta": {}, "finish_reason": ch["finish_reason"]}],
                               usage=full["usage"])]
                data = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
                data = data.encode()
                self.send_response(200); self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data))); self.end_headers()
                self.wfile.write(data)
            def _send(self, obj):
                data = json.dumps(obj).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data))); self.end_headers()
                self.wfile.write(data)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def reply(self, body):
        msgs = body.get("messages", [])
        last_user = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=-1)
        text = msgs[last_user].get("content") if last_user >= 0 else ""
        if isinstance(text, list):
            text = " ".join(p.get("text", "") for p in text if isinstance(p, dict))
        steps = next((v for k, v in self.script.items() if k in (text or "")), [{"content": "ok"}])
        n = sum(1 for m in msgs[last_user + 1:] if m.get("role") == "assistant")
        step = steps[min(n, len(steps) - 1)]
        msg = {"role": "assistant", "content": step.get("content")}
        if step.get("tool_calls"):
            msg["tool_calls"] = [{"id": c["id"], "type": "function",
                                  "function": {"name": c["name"], "arguments": json.dumps(c["args"])}}
                                 for c in step["tool_calls"]]
        return {"id": "chatcmpl-it", "object": "chat.completion", "created": 0,
                "model": body.get("model", "it-model"),
                "choices": [{"index": 0, "message": msg,
                             "finish_reason": "tool_calls" if step.get("tool_calls") else "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
