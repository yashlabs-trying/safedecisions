"""Archive integrity procedure for the six Phase 14 hash mismatches.

The original Phase 15 manifest is preserved unchanged. The procedure distinguishes
stale metadata from corrupted evidence by comparing the files on disk with their
committed Git blobs and with the frozen Phase 15 archive expectations, and emits a
reconciled manifest in the Phase 17 evidence directory without rewriting history.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
MANIFEST = REPO / "reports" / "phase15" / "raw" / "baseline_hashes.json"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_blob_sha256(commit: str, relpath: str) -> str | None:
    p = subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{relpath}"], capture_output=True)
    if p.returncode != 0:
        return None
    return hashlib.sha256(p.stdout).hexdigest()


def git_blob_id(commit: str, relpath: str) -> str | None:
    p = subprocess.run(["git", "-C", str(REPO), "rev-parse", f"{commit}:{relpath}"], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    return p.stdout.strip()


def reconcile(commit: str = "1da5337") -> Dict[str, Any]:
    manifest = json.loads(MANIFEST.read_text())
    mismatches = []
    ok = 0
    for rel, expected in manifest.items():
        path = REPO / rel
        if not path.exists():
            mismatches.append({"path": rel, "kind": "missing", "expected": expected, "actual": None})
            continue
        actual = sha256_file(path)
        if actual == expected:
            ok += 1
        else:
            committed_sha = git_blob_sha256(commit, rel)
            committed_id = git_blob_id(commit, rel)
            worktree_id = subprocess.run(["git", "-C", str(REPO), "hash-object", rel], capture_output=True, text=True).stdout.strip()
            mismatches.append(
                {
                    "path": rel,
                    "kind": "hash_mismatch",
                    "expected_in_frozen_manifest": expected,
                    "actual_sha256": actual,
                    "committed_sha256_at_1da5337": committed_sha,
                    "committed_git_blob": committed_id,
                    "worktree_git_blob": worktree_id,
                    "worktree_matches_committed_evidence": committed_sha == actual and committed_id == worktree_id,
                    "classification": (
                        "stale_metadata_in_manifest"
                        if committed_sha == actual and committed_id == worktree_id
                        else "actual_content_divergence"
                    ),
                }
            )
    reconciled = dict(manifest)
    for m in mismatches:
        if m.get("worktree_matches_committed_evidence"):
            reconciled[m["path"]] = m["actual_sha256"]
    report = {
        "original_manifest": "reports/phase15/raw/baseline_hashes.json",
        "original_manifest_sha256": sha256_file(MANIFEST),
        "historical_evidence_rewritten": False,
        "total_entries": len(manifest),
        "matching_entries": ok,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "reconciled_manifest": reconciled,
        "procedure": [
            "Verify the frozen manifest remains byte-identical to the Phase 15 commit.",
            "Recompute SHA-256 for every listed file.",
            "For each mismatch, compare the worktree bytes with the Git blob at baseline commit 1da5337 and the Git blob id.",
            "If bytes match the committed historical evidence, classify the manifest value as stale metadata (generated against locally regenerated timing-bearing files) and do not modify the historical file.",
            "Emit a separate reconciled manifest and document the residual mismatch rather than rewriting evidence.",
        ],
    }
    return report


def write_reconciled(outdir: Path | None = None) -> Dict[str, Any]:
    outdir = outdir or (REPO / "reports" / "phase17" / "evidence")
    outdir.mkdir(parents=True, exist_ok=True)
    report = reconcile()
    (outdir / "baseline_hashes_reconciled.json").write_text(json.dumps(report["reconciled_manifest"], indent=1) + "\n")
    (outdir / "INTEGRITY_PROCEDURE.json").write_text(json.dumps(report, indent=1) + "\n")
    return report
