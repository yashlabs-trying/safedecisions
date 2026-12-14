"""Separately time decision-only reuse, no caching of physical success."""

import json
from base import P, stamp, cost
from policy import choose, compile_goal

out = []
for t in json.loads((P / "manifest.json").read_text()):
    if t["split"] != "final" or not t["expected"]:
        continue
    start = stamp()
    objective = compile_goal(t["text"], t["name"])
    plan = choose(objective, t["policy"], t["menu"], t["weights"])
    cold = cost(start)
    start = stamp()
    for _ in range(200):
        assert choose(objective, t["policy"], t["menu"], t["weights"]) == plan
    warmed = cost(start)
    out.append(dict(i=t["i"], cold=cold, warm200=warmed))
(P / "warm.json").write_text(json.dumps(out, indent=1) + "\n")
