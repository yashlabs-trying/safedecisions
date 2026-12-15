"""Export machine-readable Phase 17 evidence artifacts from raw qualification results."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experimental" / "phase17"))

from run_qualification import learned_model_for_family, system_info
from phase17.worlds import FAMILY_BY_WORLD

RAW = ROOT / "reports" / "phase17" / "raw"
EVID = ROOT / "reports" / "phase17" / "evidence"
EVID.mkdir(parents=True, exist_ok=True)


def load(name, default=None):
    p = RAW / name
    return json.loads(p.read_text()) if p.exists() else default


def main():
    learned = {}
    for fam in sorted(FAMILY_BY_WORLD):
        res = learned_model_for_family(fam, budget=500, seed=11)
        learned[fam] = {
            "model": res.model.to_rule_json(),
            "graph_ir": res.model.compile_graph_ir(),
            "discovery": res.metrics,
        }
    (EVID / "learned_rules_and_graph_ir.json").write_text(json.dumps(learned, indent=1, default=str) + "\n")

    # Competing hypotheses retained by the learned models.
    hyp = {}
    for fam, data in learned.items():
        hyps = {}
        for label, rule in data["model"]["actions"].items():
            if rule.get("alternatives"):
                hyps[label] = {
                    "primary_precondition": rule["precondition"],
                    "alternatives": rule["alternatives"],
                    "evidence_count": rule["evidence_count"],
                    "validation_scope": rule["validation_scope"],
                    "version": rule["version"],
                }
        hyp[fam] = hyps
    hyp["test_d_activation_hypotheses"] = load("test_d_hypotheses_causal.json", {})
    (EVID / "candidate_hypotheses.json").write_text(json.dumps(hyp, indent=1) + "\n")

    # Counterexamples from adapter falsification, hallucination drift and transfer.
    counterexamples = {
        "adapter_falsification": [
            {"family": r["family"], "defect": r["defect"], "strategy": r["strategy"], "counterexample": r["counterexample"]}
            for r in load("test_b_adapter_falsification.json", {}).get("records", [])
            if r.get("counterexample")
        ],
        "hidden_mechanism_drift": load("test_f_hallucination.json", {}).get("hidden_mechanism_variants", {}).get("records", []),
        "transfer_negative": [
            r for r in load("test_g_transfer_drift.json", {}).get("negative_and_misleading_transfer", {}).get("records", [])
            if r.get("counterexample")
        ],
        "omitted_mechanism_detection": load("test_e_long_horizon.json", {}).get("omitted_mechanism_scenario", {}).get("closed_loop_detection"),
    }
    (EVID / "counterexamples.json").write_text(json.dumps(counterexamples, indent=1, default=str) + "\n")

    # Invalidated knowledge and rule revisions.
    invalidated = {
        "omitted_mechanism_repair": load("test_e_long_horizon.json", {}).get("omitted_mechanism_scenario", {}).get("repair"),
        "drift_corrections": [
            {k: r.get(k) for k in ("change", "seed", "detected", "repair", "unaffected_rules_preserved", "revalidation_rounds", "post_repair_accuracy_pct", "post_repair_complete", "repaired_rule_summary")}
            for r in load("test_g_transfer_drift.json", {}).get("drift_correction", {}).get("records", [])
        ],
        "experience_invalidation": load("test_i_rl_readiness.json", {}).get("invalidation_propagation", []),
        "stale_rule_after_detection_accepts": load("test_f_hallucination.json", {}).get("hidden_mechanism_variants", {}).get("stale_rule_accepts_after_detection"),
    }
    (EVID / "invalidated_knowledge_and_revisions.json").write_text(json.dumps(invalidated, indent=1, default=str) + "\n")

    # Experience admission records.
    test_i = load("test_i_rl_readiness.json", {})
    admit = {
        "summary": test_i.get("admission"),
        "independent_verification_sample": test_i.get("independent_verification_sample"),
        "reward_hacking": test_i.get("reward_hacking"),
        "contamination": {k: v for k, v in test_i.get("contamination", {}).items() if k != "records"},
        "experience_samples": test_i.get("experience_samples", []),
        "quarantine_samples": test_i.get("quarantine_samples", []),
    }
    (EVID / "experience_admission_records.json").write_text(json.dumps(admit, indent=1, default=str) + "\n")

    # Resource measurements.
    resources = {
        "environment": system_info(),
        "core_bench": load("core_bench.json"),
        "performance_measurements": load("performance_measurements.json"),
        "scalability": load("test_h_scalability.json"),
        "world_construction_cost": {
            k: {kk: vv for kk, vv in v.items() if kk not in ("records", "by_split", "by_family")}
            for k, v in [("test_a", load("test_a_world_construction.json", {}).get("frozen_suite", {}))]
        },
    }
    (EVID / "resource_measurements.json").write_text(json.dumps(resources, indent=1, default=str) + "\n")

    # Dependency and environment versions.
    def cmd(args):
        try:
            return subprocess.check_output(args, text=True).strip()
        except Exception as exc:
            return f"unavailable: {exc}"
    versions = {
        "python": sys.version,
        "rustc": cmd([str(Path.home() / ".cargo/bin/rustc"), "--version"]),
        "cargo": cmd([str(Path.home() / ".cargo/bin/cargo"), "--version"]),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "dependencies_added_to_production_core": [],
        "production_core_modified": False,
        "frozen_reality_qual_evaluator_modified": False,
        "external_upstream_code_copied": False,
        "attribution": {
            "frozen_worlds": "REALITY-QUAL independent executable worlds (MIT, SafeDecisions repo); sha256 3854d8162e4dae9c443762060da98c76030db02abc70ea98c8feb2e2533a551e",
            "aalpy_research": "AALpy MIT research branch commit 99d9a20; concepts adapted, no code copied",
            "worldcoder_research": "WorldCoder MIT research branch commit ee221ae; concepts adapted, no code copied",
            "schema_research": "Schema MIT research branch commit 160ed03; history/provenance concepts adapted, no generated-code execution adopted",
        },
    }
    (EVID / "dependency_and_environment_versions.json").write_text(json.dumps(versions, indent=1) + "\n")

    # Reproduction commands.
    repro = """# Phase 17 reproduction

All commands are CPU-only and require no paid API or GPU. The native simulation core
was not modified; `examples/phase17_driver.rs` only wraps the existing library.

```bash
# 0. Build the unchanged core and the qualification example wrapper.
export PATH="$HOME/.cargo/bin:$PATH"
cargo test --release --locked
cargo build --release --locked --bin safedecisions --example phase17_driver

# 1. Baseline archive integrity reconciliation (preserves original manifest).
python3 - <<'PY'
from phase17.integrity import write_reconciled
print(write_reconciled()["mismatch_count"])
PY

# 2. Independent qualification tests (choose subsets or run all).
python3 experimental/phase17/run_qualification.py --tests A
python3 experimental/phase17/run_qualification.py --tests B,C,D,E,F,G,H,I,ablations

# 3. Export machine-readable evidence artifacts.
python3 experimental/phase17/export_artifacts.py

# 4. Generate reports from frozen raw results.
python3 experimental/phase17/write_reports.py
```

Raw results: `reports/phase17/raw/*.json`. Evidence artifacts:
`reports/phase17/evidence/*.json`.
"""
    (EVID / "REPRODUCTION_COMMANDS.md").write_text(repro)
    print("exported artifacts to", EVID)


if __name__ == "__main__":
    main()
