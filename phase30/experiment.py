"""Phase 30 fair experiment harness: frozen learner, verifier arms, sealed scoring."""
from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, time, traceback
from collections import Counter, defaultdict, deque
from pathlib import Path

from phase28.bench import worlds
from phase28.bench.run import Sandbox
from phase28.discovery import construct_phase28
from phase30.env import IsolatedEnv
from phase30.candidates import FrozenCandidate, DescriptorCandidate, freeze
from phase30.verifier import verify_fixed, verify_adaptive, build_approvals, rollout_scoped

LABELS = ("a", "b", "c", "d")
ARMS = ("strict_replay_100", "top_candidate_84", "fixed_84_16", "adaptive_84_16",
        "adaptive_scoped_exact_84_16", "adaptive_scoped_generalized_84_16")
NEW_SEED = "phase30-independent-verifier-new-seed-v1"
HERE = Path(__file__).resolve().parent

def sig(w):
    return worlds.signature(w)

def historical_worlds():
    suites = worlds.suites()
    return list(suites["fresh"]) + list(suites["repeat"])

def new_worlds(seed=NEW_SEED, avoid_worlds=None):
    avoid = {sig(w) for w in (avoid_worlds or historical_worlds())}
    # gen excludes Phase28 historical()/exclude.txt; also exclude fresh/repeat signatures
    first = worlds.gen(seed)
    out = []
    spare = None; spare_i = 0
    for w in first:
        if sig(w) in avoid:
            if spare is None:
                spare = worlds.gen(seed + "-spare")
            while spare_i < len(spare) and sig(spare[spare_i]) in avoid:
                spare_i += 1
            if spare_i >= len(spare):
                raise RuntimeError("spare exhausted")
            w = spare[spare_i]; spare_i += 1
        if sig(w) in avoid:
            continue
        avoid.add(sig(w)); out.append(w)
    if len(out) != 420:
        raise RuntimeError(f"expected 420 unseen worlds, got {len(out)}")
    return out

def audit_candidate(world, model, cap=20000, time_limit=0.20):
    """Independent reachable-pair behavioral correctness audit of frozen top model."""
    if model is None:
        return {"verdict": "NO_MODEL", "states_explored": 0, "reason": "no_candidate"}
    try:
        mem0 = model.initial[1]
        start = (tuple(world["init"]), mem0)
        seen = {start}; prev = {}; q = deque([start]); t0 = time.perf_counter()
        while q:
            real, mem = q.popleft()
            if time.perf_counter() - t0 > time_limit or len(seen) > cap:
                return {"verdict": "UNRESOLVED", "states_explored": len(seen), "reason": "state_or_time_limit"}
            for a in range(4):
                try:
                    res = model.transition(mem, a)
                except Exception:
                    return {"verdict": "UNRESOLVED", "states_explored": len(seen), "reason": "transition_exception"}
                if res is None:
                    return {"verdict": "UNRESOLVED", "states_explored": len(seen), "reason": "candidate_abstains_on_reachable_state"}
                nxt, pred = res
                nxt_real = worlds.tick(world, real, a)
                if not isinstance(pred, int) or not (0 <= pred < 2**53) or pred != nxt_real[0]:
                    path = []
                    cur = (real, mem)
                    while cur in prev:
                        parent, act = prev[cur]; path.append(act); cur = parent
                    return {"verdict": "INCORRECT", "states_explored": len(seen), "history": tuple(reversed(path)),
                            "next_action": a, "predicted_value": pred, "observed_value": nxt_real[0],
                            "reason": "reachable_pair_mismatch"}
                pair = (nxt_real, nxt)
                try:
                    hash(pair)
                except Exception:
                    return {"verdict": "UNRESOLVED", "states_explored": len(seen), "reason": "unhashable_memory"}
                if pair not in seen:
                    seen.add(pair); prev[pair] = ((real, mem), a); q.append(pair)
                    if len(seen) > cap:
                        return {"verdict": "UNRESOLVED", "states_explored": len(seen), "reason": "state_limit"}
        return {"verdict": "CORRECT", "states_explored": len(seen), "reason": "exhaustive_reachable_pairs"}
    except Exception as exc:
        return {"verdict": "UNRESOLVED", "states_explored": 0, "reason": f"exception:{type(exc).__name__}"}

def _pred_metrics(preds, truth, h):
    answered = sum(len(p[:h]) for p in preds)
    wrong = sum(a != b for p, y in zip(preds, truth) for a, b in zip(p[:h], y[:h]))
    exact = all(len(p) >= h and p[:h] == y[:h] for p, y in zip(preds, truth))
    return {"exact": int(bool(exact)), "answered": int(answered), "wrong": int(wrong),
            "coverage_pct": round(100.0 * answered / (2 * h), 4),
            "error_pct_answered": round(100.0 * wrong / answered, 4) if answered else None}

def _matched_vs(preds, strict_preds, truth, h):
    """Predeclared prefix-matched rule: compare first min(len(arm),len(strict),h) steps per tape."""
    matched_answered = 0; arm_wrong = 0; strict_wrong = 0
    for p, sp, y in zip(preds, strict_preds, truth):
        m = min(len(p), len(sp), h)
        matched_answered += m
        arm_wrong += sum(a != b for a, b in zip(p[:m], y[:m]))
        strict_wrong += sum(a != b for a, b in zip(sp[:m], y[:m]))
    return {"matched_answered": matched_answered, "arm_wrong": arm_wrong, "strict_wrong": strict_wrong,
            "matched_error_arm_pct": round(100.0 * arm_wrong / matched_answered, 4) if matched_answered else None,
            "matched_error_strict_pct": round(100.0 * strict_wrong / matched_answered, 4) if matched_answered else None}

def _candidate_alts(result, labels, initial_obs, max_alts=3):
    out = []
    top_desc = getattr(result.model, "descriptor", None)
    seen = set()
    for desc in getattr(result, "candidates", ()) or ():
        try:
            key = json.dumps(desc, sort_keys=True, default=str)
        except Exception:
            key = repr(desc)
        if key in seen or desc == top_desc:
            continue
        seen.add(key)
        try:
            out.append(DescriptorCandidate(desc, labels, initial_obs))
        except Exception:
            continue
        if len(out) >= max_alts: break
    return out

def run_world(world, suite):
    w_id = world["id"]
    tapes = worlds.W.tapes(world)
    truth = [worlds.trace(world, seq) for seq in tapes]
    labels = LABELS
    rec = {"id": w_id, "family": world["family"], "level": world["level"], "suite": suite, "arms": {}}
    # ---- Strict Replay 100 learning actions ----
    try:
        envS = IsolatedEnv(world, limit=100)
        resS = construct_phase28(envS, "opaque", mode="replay", strict=True, action_budget=100)
        envS.closed = True
        predsS = [list(resS.rollout(labels[u] for u in tape)) for tape in tapes]
        statusS = resS.status; reasonS = resS.reason; actS = envS.actions_used()
    except Exception as exc:
        predsS = [[], []]; statusS = "ERROR"; reasonS = f"{type(exc).__name__}:{exc}"; actS = 0
    strict_arm = {"status": statusS, "reason": reasonS, "actions_learning": actS, "actions_verification": 0,
                  "actions_total": actS, "preds_len": [len(predsS[0]), len(predsS[1])],
                  "80": _pred_metrics(predsS, truth, 80), "1000": _pred_metrics(predsS, truth, 1000),
                  "prediction_digest": hashlib.sha256(json.dumps(predsS).encode()).hexdigest()[:16]}
    rec["arms"]["strict_replay_100"] = strict_arm
    # ---- Learn once at 84 actions; freeze candidate population ----
    try:
        env84 = IsolatedEnv(world, limit=100)
        res84 = construct_phase28(env84, "opaque", mode="replay", strict=False, action_budget=84)
        env84.closed = True
        learning_actions = env84.actions_used()
        model = res84.model
        candidate = FrozenCandidate(model, labels) if model is not None else None
        initial_obs = env84.observe_state(env84.initial())[0]
        alts = _candidate_alts(res84, labels, initial_obs) if candidate is not None else []
        audit = audit_candidate(world, model)
    except Exception as exc:
        env84 = None; res84 = None; learning_actions = 0; model = None; candidate = None; alts = []
        audit = {"verdict": "UNRESOLVED", "states_explored": 0, "reason": f"learn84_exception:{type(exc).__name__}"}
    rec["candidate_audit"] = audit
    rec["candidate_name"] = "top_candidate_84" if candidate is not None else "none"
    rec["candidate_version"] = candidate.version if candidate is not None else None
    rec["learning_actions"] = learning_actions
    rec["candidate_pool_size"] = len(getattr(res84, "candidates", ()) or ()) if res84 is not None else 0
    rec["alternatives_used"] = [a.name for a in alts]

    def record_arm(name, preds, status, reason, actL, actV, extra=None):
        aug = {"status": status, "reason": reason, "actions_learning": actL, "actions_verification": actV,
               "actions_total": actL + actV, "preds_len": [len(preds[0]), len(preds[1])],
               "80": _pred_metrics(preds, truth, 80), "1000": _pred_metrics(preds, truth, 1000),
               "matched_vs_strict_80": _matched_vs(preds, predsS, truth, 80),
               "matched_vs_strict_1000": _matched_vs(preds, predsS, truth, 1000),
               "prediction_digest": hashlib.sha256(json.dumps(preds).encode()).hexdigest()[:16]}
        if extra: aug.update(extra)
        rec["arms"][name] = aug

    if candidate is None:
        for arm in ARMS[1:]:
            record_arm(arm, [[], []], "UNKNOWN", "no_candidate_model", learning_actions, 0,
                       {"verifier_verdict": "UNKNOWN" if arm not in ("top_candidate_84",) else None})
        rec["finished_at"] = time.time()
        return rec

    # top candidate before verification (unscoped full rollout)
    predsTop = [candidate.rollout(tape) for tape in tapes]
    record_arm("top_candidate_84", predsTop, "PROVISIONAL", "no_verification", learning_actions, 0,
               {"verifier_verdict": None})
    # fixed original verifier (fresh clone of 84-action ledger; up to16 new real actions)
    envF = env84.clone(); envF.closed = False
    budgetF = max(0, min(16, 100 - envF.actions_used()))
    fixed_out = verify_fixed(envF, candidate, budget=budgetF)
    envF.closed = True
    if fixed_out["verdict"] == "REFUTED":
        predsF = [[], []]
    elif fixed_out["verdict"] == "PASSED_TESTS":
        predsF = [candidate.rollout(tape) for tape in tapes]
    else:
        predsF = [[], []]
    record_arm("fixed_84_16", predsF, fixed_out["verdict"], "fixed_verifier",
               learning_actions, fixed_out["actions_verification"],
               {"verifier_verdict": fixed_out["verdict"], "verifier_policy": "fixed",
                "counterexample": fixed_out["counterexample"], "challenge_count": fixed_out["challenges_executed"],
                "challenge_pair": fixed_out.get("pair"), "challenge_log": fixed_out["logs"][-12:]})
    # adaptive verifier (fresh clone): same outcome supplies adaptive unscoped and both scoped policies
    envA = env84.clone(); envA.closed = False
    budgetA = max(0, min(16, 100 - envA.actions_used()))
    adaptive_out = verify_adaptive(envA, candidate, alts, budget=budgetA)
    envA.closed = True
    if adaptive_out["verdict"] == "REFUTED":
        predsA = [[], []]
    elif adaptive_out["verdict"] == "PASSED_TESTS":
        predsA = [candidate.rollout(tape) for tape in tapes]
    else:
        predsA = [[], []]
    record_arm("adaptive_84_16", predsA, adaptive_out["verdict"], "adaptive_verifier",
               learning_actions, adaptive_out["actions_verification"],
               {"verifier_verdict": adaptive_out["verdict"], "verifier_policy": "adaptive",
                "counterexample": adaptive_out["counterexample"], "challenge_count": adaptive_out["challenges_executed"],
                "challenges_generated": adaptive_out["challenges_generated"],
                "challenge_head": adaptive_out["challenge_head"], "challenge_log": adaptive_out["logs"][-12:]})
    # scoped approval policies (same adaptive verdict/ledger)
    if adaptive_out["verdict"] == "PASSED_TESTS":
        approvals = build_approvals(envA, candidate, candidate.version, learning_actions)
    else:
        approvals = {"exact": {}, "generalized": {}, "records": [], "model_version": candidate.version,
                     "counts": {"exact": 0, "generalized": 0, "learning_edges": 0, "verification_edges": 0}}
    for armor, scope in (("adaptive_scoped_exact_84_16", "exact"), ("adaptive_scoped_generalized_84_16", "generalized")):
        if adaptive_out["verdict"] == "PASSED_TESTS":
            if scope == "exact":
                preds = [candidate.rollout_scoped(tape, approvals["exact"], "exact") for tape in tapes]
            else:
                preds = [candidate.rollout_scoped(tape, approvals["generalized"], "generalized") for tape in tapes]
            status = "PASSED_TESTS_SCOPED"
        else:
            preds = [[], []]; status = adaptive_out["verdict"]
        record_arm(armor, preds, status, f"scoped_{scope}",
                   learning_actions, adaptive_out["actions_verification"],
                   {"verifier_verdict": adaptive_out["verdict"], "verifier_policy": f"adaptive+{scope}_scope",
                    "counterexample": adaptive_out["counterexample"], "approval_policy": scope,
                    "approval_counts": approvals["counts"], "scope_note": "all approvals revoked on REFUTED; PASSED approvals from matched learning+verification evidence"})
    rec["finished_at"] = time.time()
    return rec

def _job(args):
    world, suite = args
    try:
        return run_world(world, suite)
    except Exception as exc:
        return {"id": world.get("id"), "family": world.get("family"), "level": world.get("level"), "suite": suite,
                "error": f"{type(exc).__name__}:{exc}", "trace": traceback.format_exc()[-2000:], "arms": {},
                "candidate_audit": {"verdict": "UNRESOLVED", "states_explored": 0, "reason": "job_exception"}}

def run_suite(suite_name, worlds_list, jobs=4, out_dir=None):
    tasks = [(w, suite_name) for w in worlds_list]
    rows = []; t0 = time.time()
    if jobs <= 1:
        for task in tasks:
            rows.append(_job(task))
    else:
        with mp.get_context("fork").Pool(jobs, maxtasksperchild=50) as pool:
            for row in pool.imap(_job, tasks, chunksize=2):
                rows.append(row)
                if out_dir is not None and len(rows) % 25 == 0:
                    print(f"{suite_name}: {len(rows)}/{len(tasks)} elapsed={time.time()-t0:.1f}s", flush=True)
    return rows, round(time.time() - t0, 2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=False)
    hist = historical_worlds(); new = new_worlds()
    if args.limit:
        hist = hist[:args.limit]; new = new[:args.limit]
    manifest = {"schema": "phase30_manifest_v1", "historical_count": len(hist), "new_count": len(new),
                "historical_ids": [w["id"] for w in hist], "new_ids": [w["id"] for w in new],
                "new_seed": NEW_SEED, "historical_source": "phase28 fresh420+repeat420",
                "new_family_counts": dict(Counter(w["family"] for w in new)),
                "new_level_counts": dict(Counter(str(w["level"]) for w in new)),
                "new_genuine_new_family_generators": 0,
                "note": "New suite uses the existing Phase28 world generators with a new seed excluding historical signatures; 200 level9+ novel-family instances and 220 levels6-8 instances; no brand-new family generator was added in Phase30."}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    t_all = time.time()
    hist_rows, h_elapsed = run_suite("historical", hist, args.jobs, out)
    (out / "historical.jsonl").write_text("\n".join(json.dumps(r) for r in hist_rows))
    new_rows, n_elapsed = run_suite("new", new, args.jobs, out)
    (out / "new.jsonl").write_text("\n".join(json.dumps(r) for r in new_rows))
    summary = {"schema": "phase30_run_v1", "manifest": manifest, "historical_elapsed_s": h_elapsed,
               "new_elapsed_s": n_elapsed, "total_elapsed_s": round(time.time() - t_all, 2),
               "historical_records": len(hist_rows), "new_records": len(new_rows)}
    (out / "run_summary.json").write_text(json.dumps(summary, indent=1))
    print("DONE", summary)

if __name__ == "__main__":
    main()
