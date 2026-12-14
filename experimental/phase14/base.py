from pathlib import Path
import sys, json, time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase13"))
import agent13
from common import stamp as stamp, cost as cost
from agent13 import local_model, server as server

P = Path("reports/phase14/raw")
P.mkdir(exist_ok=True, parents=True)
old = agent13.P
local_model.OUT = P


def client(name):
    c = local_model.Local(name + "_calls.jsonl")
    c.until = time.monotonic() + 17500
    return c


def rows(name):
    path = P / (name + ".jsonl")
    return list(map(json.loads, path.read_text().splitlines())) if path.exists() else []


def save(name, **kw):
    with (P / (name + ".jsonl")).open("a") as f:
        print(json.dumps(kw), file=f)
