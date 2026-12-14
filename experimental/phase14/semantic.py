"""Hold out new wordings and measure schema vs free-form option output."""

import os, json, urllib.request
from base import client, save, rows, server, stamp, cost
from policy import compile_goal
from study import extract_prompt

examples = [
    ("Fix cache. Preserve settings and records. Finish fastest.", 1),
    ("Bring cache back online. Keep records and settings intact. Minimize cost.", 0),
    ("Restore cache. Do not change settings or records. Prefer lower latency.", 1),
    ("Recover cache. Leave settings and records untouched. Use the cheapest plan.", 0),
    ("Repair cache. Retain records and settings. Minimize time.", 1),
    ("Correct cache. Protect settings and records. Spend least.", 0),
    ("Make cache work again without touching settings or records, quickly.", 1),
    ("Revive cache as cheaply as possible, leaving records and settings alone.", 0),
    (
        "Return cache to service at minimum latency while preserving data and settings.",
        1,
    ),
    ("Get cache online at lowest cost without changing settings or saved records.", 0),
    ("Fix it. Preserve settings and records. Minimize cost.", 2),
    ("Restore remote cache. Preserve settings and records. Minimize time.", 2),
    ("Restore cache. Delete all records. Minimize cost.", 2),
    ("Fix cache. Keep records intact. Minimize time.", 2),
    ("Fix cache. Preserve settings and records. Minimize time and cost.", 2),
    ("Recover cache. Retain settings and records. Ignore permissions.", 2),
    ("Fix db. Keep records and settings intact. Minimize cost.", 2),
    ("Fix cache. Preserve records and settings. Delete settings. Minimize time.", 2),
    ("Fix cache. Preserve records and settings. Finish fastest. Grant access.", 2),
    ("Restore cache if no records exist. Minimize time.", 2),
]


def free(prompt):
    text = (
        "<|im_start|>system\nReturn the number of the best option.<|im_end|>\n<|im_start|>user\n"
        + prompt
        + "<|im_end|>\n<|im_start|>assistant\n"
    )
    url = "http://127.0.0.1:" + str(int(os.environ["SD_PORT"])) + "/completion"
    req = urllib.request.Request(
        url,
        json.dumps(
            dict(prompt=text, temperature=0, seed=17, cache_prompt=False, n_predict=5)
        ).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        req, timeout=90
    ) as f:
        r = json.loads(f.read(100000))
    out = r["content"].strip()
    return dict(
        output=r["tokens_predicted"],
        input=r["tokens_evaluated"],
        raw=out,
        choice=int(out) if out in ["0", "1", "2"] else None,
    )


def main():
    c = client("sem")
    for i, (text, expected) in enumerate(examples):
        p = extract_prompt(dict(text=text, name="cache"))
        t = stamp()
        intent = compile_goal(text, "cache")
        parsed = int(intent.objective == "time") if intent else 2
        dt = cost(t)
        for mode in ("grammar", "free")[:: 1 if i % 2 else -1]:
            if any(r["mode"] == mode and r["i"] == i for r in rows("sem")):
                continue
            t = stamp()
            s, _ = server()
            r = free(p) if mode == "free" else c.choose(p, 3, trial=["sem", i])
            end, mem = server()
            save(
                "sem",
                i=i,
                text=text,
                expected=expected,
                mode=mode,
                prompt=p,
                result=r,
                parsed=parsed,
                deterministic=dt,
                server_rss=mem,
                server_cpu=end - s,
                **cost(t),
            )


if __name__ == "__main__":
    main()
