import json
import urllib.request
from pathlib import Path

key = None
for line in Path("/mnt/c/Users/yashs/.secrets/opencode.env").read_text().splitlines():
    if line.startswith("OPENCODE_API_KEY="):
        key = line.split("=", 1)[1].strip()
body = {
    "model": "deepseek-v4.1-flash",
    "messages": [
        {"role": "system", "content": "You are a careful engineering agent. Output only JSON."},
        {"role": "user", "content": 'Choose action 3 from [1,2,3,4]. Return {"action": <number>}.'},
    ],
    "response_format": {"type": "json_object"},
    "max_tokens": 4096,
    "stream": False,
}
req = urllib.request.Request(
    "https://opencode.ai/inference/go/openai/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "User-Agent": "simulation-engine-eval/1.0",
        "x-opencode-session": "phase3-jsonmode-001",
    },
    method="POST",
)
with urllib.request.urlopen(req, timeout=180) as r:
    out = json.loads(r.read().decode())
m = out["choices"][0]["message"]
print(json.dumps({
    "model": out.get("model"),
    "content": m.get("content"),
    "reasoning_len": len(m.get("reasoning_content") or ""),
    "reasoning_head": (m.get("reasoning_content") or "")[:200],
    "finish": out["choices"][0].get("finish_reason"),
    "usage": out.get("usage"),
}, indent=2))
