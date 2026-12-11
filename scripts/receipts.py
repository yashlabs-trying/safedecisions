"""Verification receipts and guarded execution (Phase 2).

A receipt records evidence bound to engine/model/state/action/policy/scope.
It is NOT an authorization token and has no cryptographic signature: the trust
boundary is the local user/process. The self-digest detects accidental/tampered
field edits only.
"""
import json
from pathlib import Path

import freshness as fr
import git_world as gw
import sqlite_world as sw

RECEIPT_VERSION = 1
ENGINE_VERSION = "safedecisions-phase2-1"


def _sha(obj):
    return fr.sha(obj)


def make_receipt(engine_digest, spec_path, state_map, labels, scope, horizon,
                 verdict, complete, assumptions, fp, predicted_map=None):
    predicted = _sha(predicted_map) if predicted_map is not None else None
    r = {
        "receipt_version": RECEIPT_VERSION,
        "engine_version": ENGINE_VERSION,
        "engine_digest": engine_digest,
        "model_digest": fr.model_digest(spec_path),
        "state_digest": _sha(state_map),
        "action_digest": _sha(list(labels)),
        "policy_digest": fp.get("policy"),
        "state_fp_digest": _sha(fp),
        "scope": scope,
        "horizon": horizon,
        "verdict": verdict,
        "verification_complete": bool(complete),
        "assumptions": assumptions,
        "predicted_digest": predicted,
        "evidence_digest": _sha({"fp": fp, "predicted": predicted}),
    }
    r["receipt_digest"] = _sha(r)
    return r


def revalidate(receipt, fp, spec_path, state_map, labels, engine_digest, classifier, model_digest=None):
    reasons = []
    if receipt.get("receipt_version") != RECEIPT_VERSION:
        return {"status": "UNKNOWN", "reasons": ["unsupported receipt version"], "drift": "unknown"}
    body = {k: v for k, v in receipt.items() if k not in ("receipt_digest", "_captured_fp")}
    if _sha(body) != receipt.get("receipt_digest"):
        return {"status": "INVALID", "reasons": ["receipt integrity check failed"], "drift": "unknown"}
    if receipt.get("engine_digest") != engine_digest:
        reasons.append("engine changed")
    md = model_digest or fr.model_digest(spec_path)
    if receipt.get("model_digest") != md:
        reasons.append("model changed")
    if receipt.get("state_digest") != _sha(state_map):
        reasons.append("state changed")
    if receipt.get("action_digest") != _sha(list(labels)):
        reasons.append("action/plan changed")
    if receipt.get("policy_digest") != fp.get("policy"):
        reasons.append("policy changed")
    if receipt.get("state_fp_digest") != _sha(fp):
        reasons.append("state fingerprint changed")
    if not receipt.get("verification_complete"):
        reasons.append("verification was incomplete")
    assumptions = receipt.get("assumptions", {})
    if assumptions.get("fk_required") and int(fp.get("fk", 0)) != 1:
        reasons.append("assumption failed: foreign_keys")
    if "triggers_digest" in assumptions and assumptions["triggers_digest"] != fp.get("triggers"):
        reasons.append("assumption failed: triggers")
    drift = None
    # classify against the state fingerprint captured at verification, if available
    old_fp = receipt.get("_captured_fp")
    if old_fp:
        drift = classifier(old_fp, fp)
    if not reasons:
        return {"status": "VALID", "reasons": [], "drift": drift or "NONE"}
    status = "UNKNOWN" if "verification was incomplete" in reasons else "INVALID"
    return {"status": status, "reasons": reasons, "drift": drift or "state"}


def attach_fp(receipt, fp):
    """Local helper: keep the captured fingerprint for drift diagnostics (not executed)."""
    receipt["_captured_fp"] = fp
    return receipt


def sqlite_assumptions(fp):
    return {"fk_required": True, "triggers_digest": fp.get("triggers")}


def guarded_sqlite_execute(conn, spec_path, state_map, label, receipt, engine_digest, model_digest=None):
    """Atomic (for one SQLite connection): revalidate + execute under BEGIN IMMEDIATE."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        fp = fr.sqlite_fp(conn)
        rv = revalidate(receipt, fp, spec_path, state_map, [label], engine_digest,
                        classifier=fr.classify_sqlite, model_digest=model_digest)
        if rv["status"] != "VALID":
            conn.execute("ROLLBACK")
            return {"status": "REFUSED", "revalidation": rv, "executed": False}
        if receipt.get("verdict") != "SAFE":
            conn.execute("ROLLBACK")
            return {"status": "REFUSED", "revalidation": rv,
                    "executed": False, "reason": "receipt verdict is not SAFE"}
        ok, err = sw.native_apply(conn, state_map, label)
        if not ok:
            conn.execute("ROLLBACK")
            return {"status": "NATIVE_FAILED", "revalidation": rv, "executed": False, "error": err}
        conn.execute("COMMIT")
    except Exception as e:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        return {"status": "ERROR", "executed": False, "error": str(e)}
    obs = sw.norm_proj(sw.projection(conn))
    match = _sha(obs) == receipt.get("predicted_digest")
    return {"status": "EXECUTED", "revalidation": rv, "executed": True,
            "observed": obs, "prediction_match": match}


def guarded_git_execute(main, topic, spec_path, state_map, label, receipt, engine_digest, model_digest=None):
    """Non-atomic residual race: revalidate immediately before a Git action."""
    fp = fr.git_fp(main, topic)
    rv = revalidate(receipt, fp, spec_path, state_map, [label], engine_digest,
                    classifier=fr.classify_git, model_digest=model_digest)
    if rv["status"] != "VALID":
        return {"status": "REFUSED", "revalidation": rv, "executed": False}
    if receipt.get("verdict") != "SAFE":
        return {"status": "REFUSED", "revalidation": rv,
                "executed": False, "reason": "receipt verdict is not SAFE"}
    ok, err = gw.native_apply(main, topic, state_map, label)
    if not ok:
        return {"status": "NATIVE_FAILED", "revalidation": rv, "executed": False, "error": err}
    obs = gw.norm(gw.repo_projection(main, topic))
    match = _sha(obs) == receipt.get("predicted_digest")
    return {"status": "EXECUTED", "revalidation": rv, "executed": True,
            "observed": obs, "prediction_match": match,
            "race": "non-atomic; revalidation and Git action are not one transaction"}
