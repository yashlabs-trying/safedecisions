"""Experimental Schema-style induction loop for raw-observation environments.

This is our separate bridge, not upstream Schema code. It implements the same
observable loop: hypothesize executable code, backtest on interaction history,
choose probe actions, execute, expose mismatches, revise.
"""
import json, subprocess, sys, time, os, tempfile
from pathlib import Path
from .codex_client import CodexClient, parse_json_payload

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable
WORKER = Path(__file__).resolve().parent / "world_model_worker.py"

SYSTEM = """You are discovering an unknown deterministic environment by interaction.
The interface is only a raw observation vector and opaque action names. You never see the environment source or hidden rules.
Write a Python world model:
- Preferred stateful contract: def predict(state, obs, action) -> (next_obs, info, next_state); optionally def init_state(obs0) -> state.
- Or stateless: def step(obs, action) -> next_obs.
- Only these imports are allowed: math, collections, itertools, functools, heapq. No file or network access.
- next_obs must be a list of numbers with the same length as obs. info may be a dict (optional keys done/win/level_up/dead).
Use your actions to actively test hypotheses. Backtest your model against ALL history before trusting it.
Reply with a single JSON object only:
{"reasoning":"brief explanation","code":"<complete Python module source>","actions":["a0","a1"]}
Choose 1-8 actions to execute next. Do not include markdown fences or text outside the JSON.
"""

def run_model(code, obs0, actions, timeout=12):
    req = json.dumps({"code": code, "obs0": obs0, "actions": actions})
    try:
        p = subprocess.run([PYTHON, str(WORKER)], input=req, text=True, capture_output=True, timeout=timeout,
                           cwd=str(tempfile.gettempdir()), env={"PATH":"/usr/bin:/bin","PYTHONIOENCODING":"utf-8"})
        if not p.stdout.strip():
            return {"ok": False, "error": f"worker rc={p.returncode}: {p.stderr[-200:]}", "predictions": []}
        return json.loads(p.stdout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "model execution timeout", "predictions": []}

def backtest(code, initial_obs, history):
    """history: list of dicts {obs, action, next_obs}; obs is before the action."""
    if not history:
        return {"ok": True, "correct": 0, "total": 0, "mismatches": [], "predictions": []}
    actions = [h["action"] for h in history]
    r = run_model(code, initial_obs, actions)
    preds = r.get("predictions", [])
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error"), "correct": 0, "total": len(history), "mismatches": [], "predictions": preds, "at": len(preds)}
    mism = []; correct = 0
    for i, h in enumerate(history):
        if i < len(preds) and list(preds[i]) == list(h["next_obs"]):
            correct += 1
        else:
            mism.append({"index": i, "action": h["action"], "before": h["obs"], "predicted": preds[i] if i < len(preds) else None, "actual": h["next_obs"]})
    return {"ok": True, "correct": correct, "total": len(history), "mismatches": mism, "predictions": preds}

def prompt_turn(env_id, initial_obs, current_obs, actions, history, current_code, bt, turn, max_actions):
    lines = [f"Environment {env_id}", f"Initial observation: {json.dumps(initial_obs)}",
             f"Current observation: {json.dumps(current_obs)}", f"Available actions: {json.dumps(actions)}"]
    if history:
        lines.append(f"History ({len(history)} transitions, oldest first):")
        for i, h in enumerate(history):
            lines.append(f"#{i}: obs={json.dumps(h['obs'])} action={h['action']} -> obs={json.dumps(h['next_obs'])}")
    else:
        lines.append("History: empty. The first observation is given above.")
    if current_code:
        lines.append("Current world_model.py:\n" + current_code)
        lines.append(f"Backtest: {bt.get('correct',0)}/{bt.get('total',0)} transitions correct.")
        if bt.get("error"): lines.append(f"Backtest execution error: {bt['error']}")
        for m in (bt.get("mismatches") or [])[-5:]:
            lines.append(f"MISMATCH #{m['index']}: before={json.dumps(m['before'])} action={m['action']} predicted={json.dumps(m['predicted'])} actual={json.dumps(m['actual'])}")
    remaining = max_actions - len(history)
    lines.append(f"You may execute at most {max(1, min(8, remaining))} more actions this turn. Return JSON now.")
    return SYSTEM + "\n\n" + "\n".join(lines)

def run_episode(env, env_id, client, max_turns=3, max_actions=24, initial_code=""):
    actions = env.actions(); initial_obs = env.observe()
    env_state = env._initial(); env.state = env_state
    history = []; current_code = initial_code; bt = (backtest(initial_code, env.observe(), []) if initial_code else None); turns = []
    for turn in range(max_turns):
        # Current observation is last observed state; history stores before/after for backtest.
        current_obs = history[-1]["next_obs"] if history else initial_obs
        prompt = prompt_turn(env_id, initial_obs, current_obs, actions, history, current_code, bt, turn, max_actions)
        res = client.run(prompt, timeout=120)
        rec = dict(turn=turn, ok=res.get("ok"), wall=res.get("wall"), usage=res.get("usage"), timed_out=res.get("timed_out"), parse_error=None)
        if not res.get("ok"):
            rec["error"] = "model call failed"; turns.append(rec); break
        try:
            payload = parse_json_payload(res["final"])
        except Exception as e:
            rec["parse_error"] = str(e); turns.append(rec); break
        code = payload.get("code") if isinstance(payload.get("code"), str) else current_code
        chosen = payload.get("actions") if isinstance(payload.get("actions"), list) else []
        chosen = [a for a in chosen if isinstance(a, str) and a in actions][:max(0, min(8, max_actions-len(history)))]
        current_code = code or current_code
        bt = backtest(current_code, initial_obs, history) if current_code else {"ok": False, "correct": 0, "total": len(history), "mismatches": []}
        rec.update(code_chars=len(current_code), chosen=chosen, backtest_ok=bt.get("ok"), backtest_correct=bt.get("correct",0), backtest_total=bt.get("total",0), reasoning=str(payload.get("reasoning",""))[:500])
        turns.append(rec)
        for a in chosen:
            before = env.observe()
            next_obs, _, _ = env.step(a)
            history.append(dict(obs=list(before), action=a, next_obs=list(next_obs)))
        if not chosen: break
    # Final backtest after all actions
    final_bt = backtest(current_code, initial_obs, history) if current_code else {"ok": False, "correct": 0, "total": len(history), "mismatches": []}
    return dict(env_id=env_id, initial_obs=initial_obs, actions=actions, history=history, code=current_code,
                backtest=final_bt, turns=turns, actions_used=len(history))
