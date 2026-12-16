"""Intelligent experiment selection for Phase 24.

Compares deterministic/random/proactive/disagreement/information-gain policies.
All scoring uses real-action cost and candidate model predictions only.
"""
from __future__ import annotations
import math, random
from typing import Any, Dict, List, Optional, Sequence, Tuple
from phase21.engine import _model_signature_sequence


def _dynamic_sequences(constructor, max_len: int = 16, limit: int = 220):
    labels = list(constructor.labels)
    out = []; seen = set()
    def add(seq):
        seq = tuple(seq)
        if not seq or seq in seen or len(seq) > max_len:
            return
        seen.add(seq); out.append(seq)
    for s in getattr(constructor, "sequence_cache", []) or []:
        add(s)
        if len(out) >= limit: return out
    # repeated-action boundary probes (threshold/timer/counter boundary search)
    for lab in labels:
        for k in (2, 3, 4, 5, 6, 8, 10, 12, 16):
            if k <= max_len:
                add(tuple([lab] * k))
                if len(out) >= limit: return out
    # alternating and patterned pairs
    for a in labels:
        for b in labels:
            if a == b: continue
            for pat in ((a, b), (a, a, b), (a, b, b), (a, a, b, b), (a, b, a, b)):
                add(pat)
                if len(out) >= limit: return out
    return out


def _sigs(constructor, models, seqs):
    sigs = []
    for model in models:
        row = []
        for s in seqs:
            try:
                row.append(_model_signature_sequence(model, tuple(model.initial), s, constructor.n_obs))
            except Exception:
                row.append(None)
        sigs.append(row)
    return sigs


def select_sequence24(constructor, candidates: List[Any], mode: str = "info_gain",
                      min_len: int = 2, max_len: int = 16) -> Optional[Tuple[str, ...]]:
    """Return a real action sequence maximizing expected discrimination per cost."""
    if not candidates:
        return None
    remaining = constructor.remaining()
    if remaining <= 0:
        return None
    models = [c.model for c in candidates]
    # Include the visible/no-latent model as an alternative explanation when available, so
    # an experiment also tests whether hidden representation is actually needed.
    vis = None
    try:
        if hasattr(constructor, "_assemble_visible_model"):
            vis = constructor._assemble_visible_model()
    except Exception:
        vis = None
    models_eval = models + ([vis] if vis is not None else [])
    n = len(candidates)
    seqs = _dynamic_sequences(constructor, max_len=min(max_len, remaining))
    seqs = [s for s in seqs if min_len <= len(s) <= remaining
            and tuple(s) not in getattr(constructor, "observed_histories", set())
            and tuple(s) not in getattr(constructor, "executed_sequences", set())]
    if not seqs:
        return None
    if mode == "random":
        rng = random.Random(100003 + getattr(constructor, "actions_used", lambda: 0)())
        return rng.choice(seqs)
    sigs_all = _sigs(constructor, models_eval, seqs)
    cand_sigs = sigs_all[:n]
    vis_sigs = sigs_all[n] if len(models_eval) > n else [None] * len(seqs)
    best = None; best_score = -1.0; best_info = None
    for si, seq in enumerate(seqs):
        row = [cand_sigs[i][si] for i in range(n)]
        # distinguish candidates from each other and from visible-only proxy
        pair_total = n * (n - 1) / 2 if n > 1 else 1
        different_pairs = 0; same_pairs = 0
        for i in range(n):
            for j in range(i + 1, n):
                if row[i] != row[j]: different_pairs += 1
                else: same_pairs += 1
        vis_diff = 1 if (vis is not None and any(row[i] != vis_sigs[si] for i in range(n))) else 0
        if n == 1 and not vis_diff:
            continue
        if n > 1 and different_pairs == 0 and not vis_diff:
            continue
        groups = {}
        for k, sg in enumerate(row):
            groups.setdefault(sg, []).append(k)
        h0 = math.log2(n) if n > 1 else 0.0
        hcond = sum((len(g) / n) * (math.log2(len(g)) if len(g) > 1 else 0.0) for g in groups.values())
        info_gain = (h0 - hcond) if n > 1 else 0.0
        expected_elim = (n - max(len(g) for g in groups.values())) / max(1, n)
        cost = max(1, len(seq))
        if mode in ("info_gain", "adaptive_info"):
            # Expected hypothesis elimination / information gain per real action.
            score = (info_gain + 0.25 * expected_elim + 0.15 * vis_diff) / cost
            # small bonus for probing longer horizons near boundaries if informative
            if mode == "adaptive_info" and n > 1:
                score += 0.01 * (expected_elim * (len(seq) / max(1, max_len)) if different_pairs else 0)
        elif mode == "disagreement":
            score = (different_pairs / max(1.0, pair_total) + 0.2 * vis_diff) / cost
        elif mode == "exhaustive":
            score = 1.0 - 1e-6 * len(seq) - 1e-9 * si
        elif mode == "proactive":
            # Prefer contrast boundary patterns (mixed repeats) early
            diversity = len(set(seq)) / max(1.0, len(seq))
            score = (different_pairs / max(1.0, pair_total) + 0.3 * diversity) / cost
        else:
            score = (different_pairs / max(1.0, pair_total) + vis_diff) / cost
        if score > best_score + 1e-12:
            best = seq; best_score = score
            best_info = {"mode": mode, "info_gain": round(info_gain, 4),
                         "expected_elimination": round(expected_elim, 4),
                         "distinguished_pairs": different_pairs, "visible_distinguished": bool(vis_diff),
                         "cost": len(seq), "score": round(score, 6)}
    if best is not None:
        log = getattr(constructor, "phase24_experiment_log", None)
        if log is not None:
            log.append({"action_index": constructor.actions_used(), "sequence": list(best), **(best_info or {})})
    return best


def score_policy_summary(log: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not log:
        return {"calls": 0}
    return {"calls": len(log),
            "mean_sequence_length": round(sum(len(x.get("sequence", [])) for x in log) / len(log), 3),
            "mean_info_gain": round(sum(x.get("info_gain", 0.0) for x in log) / len(log), 4),
            "mean_expected_elimination": round(sum(x.get("expected_elimination", 0.0) for x in log) / len(log), 4),
            "visible_distinguished_calls": sum(1 for x in log if x.get("visible_distinguished")),
            "total_experiment_actions": sum(len(x.get("sequence", [])) for x in log),
            "modes": sorted(set(x.get("mode") for x in log))}
