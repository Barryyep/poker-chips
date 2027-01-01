"""临时脚本：在 Render 上验证 ANTHROPIC_API_KEY 能否使用并测延迟。测完即删。"""
import json, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import anthropic

SYSTEM = "你是我的德州扑克军师，用一句话告诉我怎么做。"
PROMPT = ("【牌桌】第 1 手 · 翻牌圈 · 盲注 5/10\n【公共牌】Q♦ 7♠ 2♣\n【我】测试，位置 BTN，底牌 A♠ Q♠，筹码 960\n"
          "【底池】165，需要跟注 60\n【合法动作】fold；call 60；raise 到 120~960；allin（加到 960）")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["action", "amount", "say"],
          "properties": {"action": {"type": "string", "enum": ["fold", "check", "call", "raise", "allin"]},
                         "amount": {"type": "integer"}, "say": {"type": "string"}}}
RUNS = [("claude-opus-5-5", "low", False), ("claude-opus-5-5", "low", True), ("claude-opus-5-5", "low", False),
        ("claude-opus-5-6", "low", False), ("claude-sonnet-5-6", "low", False), ("claude-haiku-5-5", "low", False)]
OUT = []


def say(line):
    OUT.append(line)
    print("AITEST " + line, flush=True)


def run():
    say(f"sdk {anthropic.__version__}, key set: {bool(os.environ.get('ANTHROPIC_API_KEY'))}")
    client = anthropic.Anthropic(timeout=60.0, max_retries=0)
    for model, effort, fb in RUNS:
        kw = dict(model=model, max_tokens=4000, system=SYSTEM, messages=[{"role": "user", "content": PROMPT}],
                  output_config={"effort": effort, "format": {"type": "json_schema", "schema": SCHEMA}})
        t = time.time()
        try:
            if fb:
                r = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
            else:
                r = client.messages.create(**kw)
            text = next((b.text for b in reversed(r.content) if b.type == "text"), "")
            say(f"OK  {model} effort={effort} fallbacks={fb} {time.time() - t:.1f}s stop={r.stop_reason} "
                f"in={r.usage.input_tokens} out={r.usage.output_tokens} | {' '.join(text.split())[:150]}")
        except anthropic.APIStatusError as e:
            say(f"ERR {model} fallbacks={fb} {time.time() - t:.1f}s HTTP {e.status_code} {type(e).__name__} | {str(e.message)[:200]}")
        except anthropic.APIConnectionError as e:
            say(f"ERR {model} fallbacks={fb} connection {type(e).__name__}")
    say("DONE")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps(OUT, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


threading.Thread(target=run, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8000))), H).serve_forever()
