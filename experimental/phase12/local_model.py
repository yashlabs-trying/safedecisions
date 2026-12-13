"""Optional local-only llama.cpp adapter. Responses select prevalidated menu entries."""

import json
import os
import time
import urllib.request
from pathlib import Path

from language import bank, describe, digest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/phase12/raw"
MODEL = os.getenv("SD_MODEL", "Qwen2.5-1.5B-Instruct-Q4_K_M")


class Local:
    def __init__(self, file, limit=120000):
        self.path = OUT / file
        self.done = (
            {r["key"]: r for r in map(json.loads, self.path.read_text().splitlines())}
            if self.path.exists()
            else {}
        )
        self.left = limit - sum(r["input"] + r["output"] for r in self.done.values())
        self.until = time.monotonic() + 3600

    def choose(self, prompt, choices, reason=False, trial=None):
        if not 1 <= choices <= 384:
            raise ValueError("menu")
        prefix = "<|im_start|>system\nReturn the number of the best option.<|im_end|>\n<|im_start|>user\n"
        text = prefix + prompt + "<|im_end|>\n<|im_start|>assistant\n"
        key = digest([MODEL, text, choices, reason] + ([] if trial is None else [trial]))
        if key in self.done:
            return self.done[key]
        grammar = "root ::= " + " | ".join(f'"{i}"' for i in range(choices))
        start = time.monotonic()

        def request(body):
            if self.left < 2200 or time.monotonic() >= self.until:
                raise RuntimeError("inference budget")
            url = "http://127.0.0.1:" + str(int(os.environ["SD_PORT"])) + "/completion"
            req = urllib.request.Request(
                url,
                json.dumps(
                    dict(prompt=text, temperature=0, seed=17, cache_prompt=False, **body)
                ).encode(),
                {"Content-Type": "application/json"},
            )
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                req, timeout=90
            ) as f:
                ans = json.loads(f.read(100000))
            self.left -= ans["tokens_evaluated"] + ans["tokens_predicted"]
            return ans

        if reason:
            text += "Consider the effects and failure conditions. "
            plan = request({"n_predict": 24})
            text += plan["content"] + "\nAnswer number: "
        ans = request({"n_predict": 5, "grammar": grammar})
        answer = ans["content"].strip()
        choice = int(answer) if answer.isdigit() and int(answer) < choices else None
        row = {
            "key": key,
            "model": MODEL,
            "choice": choice,
            "input": ans["tokens_evaluated"] + (plan["tokens_evaluated"] if reason else 0),
            "output": ans["tokens_predicted"] + (plan["tokens_predicted"] if reason else 0),
            "calls": 2 if reason else 1,
            "ms": 1000 * (time.monotonic() - start),
            "usd": 0,
        }
        with self.path.open("a") as f:
            print(json.dumps(row), file=f)
        self.done[key] = row
        return row


def propose(s, client):
    result = {}
    for a, rules in bank(s).items():
        # Prefer short candidates. Output integer is mapped back through this exact menu.
        options = [i for i, r in enumerate(rules) if i == 0 or len(r[0]) <= 1][:45]
        prompt = f"System {s['name']}, state bounds {s['fields']}. {s['documentation']} Choose the likely rule for {a}.\n"
        prompt += "\n".join(f"{j} {describe(s, rules[k])}" for j, k in enumerate(options))
        ans = client.choose(prompt, len(options))
        result[a] = dict(ans, rule=options[ans["choice"]] if ans["choice"] is not None else None)
    return result


if __name__ == "__main__":
    import sys

    client = Local("proposals.jsonl")
    for line in sys.stdin:
        s = json.loads(line)
        print(json.dumps({"schema": digest(s), "rules": propose(s, client)}), flush=True)
