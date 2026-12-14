"""Restricted subprocess worker for generated Python world models.

Contract: step(obs, action) -> next_obs  OR
          predict(state, obs, action) -> (next_obs, info, next_state)
Generated code runs in a fresh process with restricted builtins and no network/file API.
"""
import builtins, json, sys, signal

ALLOWED = {"math", "collections", "itertools", "functools", "heapq"}
SAFE = {name: getattr(builtins, name) for name in (
    "range","len","min","max","abs","enumerate","zip","list","dict","set","tuple","int","float",
    "bool","str","sum","sorted","any","all","map","filter","reversed","round","divmod","pow",
    "isinstance","getattr","setattr","hasattr","Exception","ValueError","IndexError","KeyError",
    "TypeError","ZeroDivisionError","slice","frozenset","bytes","print","repr","ord","chr","hex",
    "bin","format","iter","next","id","hash","object","property","staticmethod","classmethod","super")}

def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name.split(".")[0] not in ALLOWED:
        raise ImportError(f"import '{name}' is not allowed")
    return __import__(name, globals, locals, fromlist, level)

SAFE["__import__"] = safe_import

class Timeout(Exception): pass

def _alarm(signum, frame): raise Timeout()

def unpack(out, prev_state):
    info = {}; nxt = prev_state
    if isinstance(out, tuple):
        grid = out[0]
        if len(out) > 1 and isinstance(out[1], dict): info = out[1]
        if len(out) > 2: nxt = out[2]
    else:
        grid = out
    if not isinstance(grid, (list, tuple)):
        grid = list(grid)
    return list(grid), info, nxt

def run(req):
    code = req.get("code", "")
    if len(code) > 200000:
        return {"ok": False, "error": "code too large"}
    actions = req.get("actions", [])
    obs = list(req.get("obs0", []))
    ns = {"__builtins__": dict(SAFE)}
    try:
        exec(compile(code, "<world_model>", "exec"), ns)
    except Exception as e:
        return {"ok": False, "error": f"load: {type(e).__name__}: {e}", "predictions": []}
    predict = ns.get("predict") if callable(ns.get("predict")) else None
    step = ns.get("step") if callable(ns.get("step")) else None
    if predict is None and step is None:
        return {"ok": False, "error": "model defines neither predict nor step", "predictions": []}
    signal.signal(signal.SIGALRM, _alarm)
    signal.setitimer(signal.ITIMER_REAL, 10.0)
    try:
        state = None
        if predict is not None:
            init = ns.get("init_state") if callable(ns.get("init_state")) else None
            try:
                state = init(obs) if init else {}
            except Exception:
                state = {}
        preds = []; infos = []
        for a in actions:
            if predict is not None:
                out = predict(state, list(obs), a)
                p, info, state = unpack(out, state)
            else:
                out = step(list(obs), a)
                p, info, _ = unpack(out, None)
            if len(p) != len(obs):
                return {"ok": False, "error": f"observation length {len(p)} != {len(obs)}", "predictions": preds, "failed_at": len(preds)}
            if any(isinstance(x, bool) for x in p):
                p = [int(x) if isinstance(x, bool) else x for x in p]
            preds.append(p); infos.append({k: bool(v) for k, v in (info or {}).items() if k in ("done", "win", "level_up", "dead")})
            obs = p
        return {"ok": True, "predictions": preds, "infos": infos}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "predictions": preds if 'preds' in locals() else []}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

if __name__ == "__main__":
    try:
        req = json.loads(sys.stdin.read())
        print(json.dumps(run(req)))
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"worker: {type(e).__name__}: {e}", "predictions": []}))
