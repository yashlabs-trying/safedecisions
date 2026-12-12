"""Small v1 client for the trusted local release examples. No externally supplied paths or plans."""
import json
import signal
import sys

from phase8_cases import case
from phase8_run import run, timeout

# Examples are fixed by the host, outside the request. The only permitted goal
# is to bring one disposable application to its defined compatible release.
EXAMPLES={"dependency":1,"migration":15,"configuration":35,"deployment":23,"recovery":44}


def submit(request):
    unsupported=dict(version=1,status="UNSUPPORTED")
    if type(request)!=dict or type(request.get("version"))!=int or request["version"]!=1:
        return unsupported
    if request=={"version":1,"op":"capabilities"}:
        return dict(version=1,status="OK",operations=["capabilities","qualify"],
                    examples=list(EXAMPLES),scope="generated local fixtures only",
                    objective="minimum action cost subject to compatible release and record preservation")
    if set(request)!={"version","op","example"} or request["op"]!="qualify":
        return unsupported
    name=request["example"]
    if type(name)!=str or name not in EXAMPLES:
        return unsupported
    task=case(EXAMPLES[name],40000+EXAMPLES[name])
    result=run(task)
    planner=result.get("planner",{})
    return dict(version=1,status=result["status"],plan=planner.get("plan",[]),
                cost=result.get("cost"),algorithm=planner.get("algorithm"),
                assumptions=["disposable local fixture","exclusive writer","loopback only"],
                preconditions=["guarded plan","current fingerprint","per-step observation"],
                evidence=result.get("evidence"),stale="stale" in result,
                planning_ms=result.get("planning_ms"),elapsed_ms=result["wall_ms"])


def unique(pairs):
    d=dict(pairs)
    if len(d)!=len(pairs):
        raise ValueError("duplicate field")
    return d


if __name__=="__main__":
    signal.signal(signal.SIGALRM,timeout)
    signal.alarm(45)
    try:
        body=sys.stdin.buffer.read(4097)
        if len(body)>4096:
            raise ValueError("oversize request")
        answer=submit(json.loads(body,object_pairs_hook=unique))
    except (ValueError,RecursionError):
        answer=dict(version=1,status="UNSUPPORTED")
    except TimeoutError:
        answer=dict(version=1,status="TIMEOUT")
    finally:
        signal.alarm(0)
    print(json.dumps(answer,allow_nan=False))
