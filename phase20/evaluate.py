"""Independent held-out evaluation for Phase 20 (truth-state and strict open-loop)."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Sequence, Tuple

from .mechanisms import GatePrediction, GatedModel
from .worlds import make_world


def truth_trajectory(env_id: str, actions: Sequence[str]) -> Tuple[Tuple[Any, ...], List[Dict[str, Any]]]:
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


def schedule(env_id: str, length: int, seed: int) -> List[str]:
    world = make_world(env_id)
    rng = random.Random(seed)
    labels = list(world.labels())
    return [rng.choice(labels) for _ in range(length)]


def compare_prediction(pred: GatePrediction, row: Dict[str, Any]) -> List[str]:
    bad: List[str] = []
    if tuple(pred.state) != tuple(row["state"]):
        bad.append("state")
    if bool(pred.accepted) != bool(row["accepted"]):
        bad.append("acceptance")
    if pred.reward != row["reward"]:
        bad.append("reward")
    if bool(pred.terminated) != bool(row["terminated"]):
        bad.append("terminated")
    if [bool(x) for x in pred.invariants] != [bool(x) for x in row["invariants"]]:
        bad.append("invariants")
    return bad


def evaluate_resynchronized(gate: GatedModel, initial_obs: Tuple[Any, ...],
                            rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Truth-state-conditioned one-step evaluation (model state resynchronized)."""
    state = tuple(initial_obs)
    emitted = matched = wrong = 0
    accepted_emitted = accepted_matched = accepted_wrong = 0
    first_error = None
    per_action: Dict[str, Dict[str, int]] = {}
    for i, row in enumerate(rows):
        label = row["action"]
        st = per_action.setdefault(label, {"total": 0, "emitted": 0, "matched": 0, "wrong": 0})
        st["total"] += 1
        pred = gate.predict(state, label)
        if pred.emitted:
            emitted += 1
            st["emitted"] += 1
            bad = compare_prediction(pred, row)
            if not bad:
                matched += 1
                st["matched"] += 1
            else:
                wrong += 1
                st["wrong"] += 1
                if first_error is None:
                    first_error = {"step": i + 1, "action": label, "tags": bad}
            if pred.accepted:
                accepted_emitted += 1
                if not bad:
                    accepted_matched += 1
                else:
                    accepted_wrong += 1
        # Truth resynchronization: the next model query starts from the true observed state.
        state = tuple(row["state"])
    n = len(rows)
    return {
        "rows": n,
        "emitted": emitted,
        "matched": matched,
        "wrong": wrong,
        "accepted_emitted": accepted_emitted,
        "accepted_matched": accepted_matched,
        "accepted_wrong": accepted_wrong,
        "complete": bool(n > 0 and emitted == n and matched == n),
        "prediction_coverage_pct": _pct(emitted, n),
        "precision_pct": _pct(matched, emitted) if emitted else None,
        "hallucination_pct": _pct(wrong, emitted) if emitted else None,
        "accepted_coverage_pct": _pct(accepted_emitted, n),
        "accepted_accuracy_pct": _pct(accepted_matched, accepted_emitted) if accepted_emitted else None,
        "first_error": first_error,
        "per_action": per_action,
    }


def evaluate_open_loop(gate: GatedModel, initial_obs: Tuple[Any, ...],
                       rows: Sequence[Dict[str, Any]],
                       horizons: Sequence[int] = (10, 40, 80)) -> Dict[str, Any]:
    """Strict open-loop: model state is NEVER resynchronized to reality."""
    state = tuple(initial_obs)
    emitted = matched = wrong = 0
    first_error = None
    step_matches: List[bool] = []
    step_emitted: List[bool] = []
    for i, row in enumerate(rows):
        label = row["action"]
        pred = gate.predict(state, label)
        ok = False
        if pred.emitted:
            emitted += 1
            bad = compare_prediction(pred, row)
            if not bad:
                matched += 1
                ok = True
            else:
                wrong += 1
                if first_error is None:
                    first_error = {"step": i + 1, "action": label, "tags": bad}
            # Advance model's own state only from its prediction; never from truth.
            state = tuple(pred.state)
        # If abstained/no prediction, state remains whatever the model last predicted.
        step_matches.append(ok)
        step_emitted.append(bool(pred.emitted))
    n = len(rows)
    hstats: Dict[str, Any] = {}
    for h in horizons:
        if h > n:
            continue
        hh = min(h, len(step_matches))
        matches = sum(1 for x in step_matches[:hh] if x)
        emitted_h = sum(1 for x in step_emitted[:hh] if x)
        hstats[str(h)] = {
            "rows": hh,
            "matched": matches,
            "emitted": emitted_h,
            "transition_accuracy_pct": _pct(matches, hh),
            "coverage_pct": _pct(emitted_h, hh),
            "complete": bool(hh == h and matches == h),
        }
    return {
        "rows": n,
        "emitted": emitted,
        "matched": matched,
        "wrong": wrong,
        "complete": bool(n > 0 and emitted == n and matched == n),
        "transition_accuracy_pct": _pct(matched, n),
        "precision_pct": _pct(matched, emitted) if emitted else None,
        "hallucination_pct": _pct(wrong, emitted) if emitted else None,
        "coverage_pct": _pct(emitted, n),
        "first_error": first_error,
        "horizons": hstats,
    }


def _pct(k: int, n: int):
    return None if not n else 100.0 * k / n
