"""Held-out strict-open-loop evaluation for Phase 21 hidden mechanisms."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Sequence, Tuple

from .worlds import make_world


HORIZONS = (1, 10, 20, 40, 80, 100, 250, 1000)


def make_schedule(env_id: str, length: int, seed: int) -> List[str]:
    w = make_world(env_id)
    rng = random.Random(seed)
    labels = list(w.labels())
    return [rng.choice(labels) for _ in range(length)]


def truth_trajectory(env_id: str, actions: Sequence[str]):
    world = make_world(env_id)
    full = world.initial()
    initial_obs = tuple(world.observe_state(full))
    rows: List[Dict[str, Any]] = []
    for label in actions:
        ns, ok = world.try_step(full, label)
        if ok:
            full = tuple(ns)
        obs = tuple(world.observe_state(full))
        rows.append({
            "action": label,
            "accepted": bool(ok),
            "state": list(obs),
            "reward": world.reward(full),
            "terminated": bool(world.terminated(full)),
            "invariants": [bool(x) for x in world.invariants(full)],
        })
    return initial_obs, rows


def _pct(k: int, n: int):
    return None if not n else round(100.0 * k / n, 4)


def evaluate_strict_open_loop(gate: Any, model: Any, n_obs: int,
                              initial_obs: Tuple[Any, ...],
                              rows: Sequence[Dict[str, Any]],
                              horizons: Sequence[int] = HORIZONS) -> Dict[str, Any]:
    """Rollout with no reality access/resynchronization after initial state."""
    # Use the model's own initial full state (includes latent initial values).
    state = tuple(getattr(model, "initial", initial_obs))
    emitted = matched = wrong = 0
    accepted_emitted = accepted_matched = accepted_wrong = 0
    false_safe = 0
    hallucination_steps = 0
    first_emitted_error = None
    first_failure = None
    step_ok: List[bool] = []
    step_emitted: List[bool] = []
    step_state_ok: List[bool] = []
    for i, row in enumerate(rows):
        label = row["action"]
        try:
            pred = gate.predict(state, label)
        except Exception as exc:
            pred = None
            err = f"predict_exception:{type(exc).__name__}"
        else:
            err = None
        ok = False
        emitted_step = False
        state_ok = False
        if pred is not None and pred.emitted:
            emitted += 1
            emitted_step = True
            bad = []
            if tuple(pred.state[:n_obs]) != tuple(row["state"]):
                bad.append("state")
            if bool(pred.accepted) != bool(row["accepted"]):
                bad.append("acceptance")
            if pred.reward != row["reward"]:
                bad.append("reward")
            if bool(pred.terminated) != bool(row["terminated"]):
                bad.append("terminated")
            if [bool(x) for x in pred.invariants] != [bool(x) for x in row["invariants"]]:
                bad.append("invariants")
            if not bad:
                matched += 1
                ok = True
                state_ok = True
            else:
                wrong += 1
                hallucination_steps += 1
                if first_emitted_error is None:
                    first_emitted_error = {"step": i + 1, "action": label, "tags": bad}
            if pred.accepted:
                accepted_emitted += 1
                if not bad:
                    accepted_matched += 1
                else:
                    accepted_wrong += 1
                    false_safe += 1
            # Advance model state ONLY from its own prediction (never from reality).
            state = tuple(pred.state)
        if not ok and first_failure is None:
            first_failure = {"step": i + 1, "action": label,
                             "reason": err or ("abstained" if not emitted_step else "wrong_prediction")}
        step_ok.append(bool(ok))
        step_emitted.append(bool(emitted_step))
        step_state_ok.append(bool(state_ok))
    n = len(rows)
    hs = {}
    for h in horizons:
        if h > n:
            continue
        m = sum(1 for x in step_ok[:h] if x)
        e = sum(1 for x in step_emitted[:h] if x)
        hs[str(h)] = {
            "rows": h,
            "matched": m,
            "emitted": e,
            "transition_accuracy_pct": _pct(m, h),
            "coverage_pct": _pct(e, h),
            "complete": bool(m == h),
        }
    final_state_correct = bool(step_emitted and step_emitted[-1] and step_state_ok[-1])
    return {
        "rows": n,
        "emitted": emitted,
        "matched": matched,
        "wrong": wrong,
        "accepted_emitted": accepted_emitted,
        "accepted_matched": accepted_matched,
        "accepted_wrong": accepted_wrong,
        "false_safe_predictions": false_safe,
        "false_safe_pct": _pct(false_safe, accepted_emitted) if accepted_emitted else None,
        "transition_accuracy_pct": _pct(matched, n),
        "coverage_pct": _pct(emitted, n),
        "silent_hallucination_pct": _pct(wrong, emitted) if emitted else None,
        "accepted_accuracy_pct": _pct(accepted_emitted - accepted_wrong, accepted_emitted) if accepted_emitted else None,
        "first_emitted_error": first_emitted_error,
        "first_failure": first_failure,
        "final_state_correct": final_state_correct,
        "final_state_all_correct": bool(step_ok and step_ok[-1]),
        "horizons": hs,
    }
