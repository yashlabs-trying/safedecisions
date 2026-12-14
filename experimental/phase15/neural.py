"""Local-only optional diagnostic. Outputs are data, never code."""

import os, urllib.request, json, time


def ask(prompt, grammar, n):
    s = time.perf_counter_ns()
    pid = os.environ["SERVER_PID"]

    def cpu():
        fields = open("/proc/" + pid + "/stat").read().split()
        return sum(map(int, fields[13:15])) / os.sysconf("SC_CLK_TCK")

    c = cpu()
    payload = dict(
        prompt="<|im_start|>system\nRespond only with the requested code.<|im_end|>\n<|im_start|>user\n"
        + prompt
        + "<|im_end|>\n<|im_start|>assistant\n",
        temperature=0,
        seed=17,
        cache_prompt=False,
        n_predict=n,
        grammar=grammar,
    )
    url = "http://127.0.0.1:" + str(int(os.environ["SD_PORT"])) + "/completion"
    request = urllib.request.Request(
        url, json.dumps(payload).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        request, timeout=120
    ) as f:
        r = json.loads(f.read(100000))
    return dict(
        prompt=prompt,
        output=r["content"],
        input_tokens=r["tokens_evaluated"],
        output_tokens=r["tokens_predicted"],
        wall=time.perf_counter_ns() - s,
        cpu=cpu() - c,
    )


def propose(text, names):
    p = (
        text
        + " Local entities "
        + ",".join(f"{i + 1}={x}" for i, x in enumerate(names))
        + ". Return the entity number for local activation preserving records and settings, 0 if ambiguous, incomplete or unsupported."
    )
    return ask(p, "root ::= " + " | ".join(f'"{i}"' for i in range(len(names) + 1)), 4)


def order(text, observations):
    names = sorted(observations)
    lines = []
    for j, x in enumerate(names):
        v = observations[x]
        lines.append(
            f"{j}={x} {v['kind']} on={v['active']} requires {[names.index(y) for y in v['needs']]}"
            + (" binary control unknown" if v["opaque"] else "")
        )
    prompt = (
        text
        + "\n"
        + "\n".join(lines)
        + "\nEach digit enables that node. Enable only needed inactive nodes, prerequisites first. Output indices in order, or X to abstain."
    )
    result = ask(prompt, 'root ::= "X" | [0-9]{1,' + str(len(names)) + "}", 18)
    out = result["output"].strip()
    plan = (
        [(names[int(j)], 1) for j in out]
        if out.isdigit() and all(int(j) < len(names) for j in out)
        else []
    )
    return plan, result
