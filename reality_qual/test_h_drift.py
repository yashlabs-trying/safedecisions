"""Test H: environment drift after a model/plan has been frozen."""
import json, os, random, tempfile, time
from pathlib import Path
from common import ROOT, save, pct, SEED
from test_b_auto import (git, setup, ready, toggle, protected, execute_plan, Native,
                         make_task, discover, ir_model)


def simple_task(seed, opaque):
    rng = random.Random(seed)
    x = "n0"
    return dict(id=seed, nodes={x: dict(kind="file", needs=[], active=0, opaque=int(opaque),
                                       polarity=rng.randint(0, 1) if opaque else 0)},
                target=x, required=[x], objective=f"Enable {x} without changing records or settings.")


def prepare(native, task, root):
    setup(root, task)
    info = discover.scan(root, task["target"], False)
    enc = {x: v["polarity"] for x, v in task["nodes"].items() if v["opaque"]}
    graph, commands = ir_model.lower(info, enc)
    res = native.solve(graph)
    plan = [commands[j] for j in res["path"]] if res.get("found") else []
    return info, graph, plan


def run_scenario(native, seed, scenario):
    task = simple_task(seed, opaque=(scenario == "polarity_flip"))
    out = dict(seed=seed, scenario=scenario)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        info, graph, plan = prepare(native, task, root)
        out["initial_plan"] = plan
        target = task["target"]; v = task["nodes"][target]
        if scenario == "state_drift":
            # External actor activates the target after the plan was frozen.
            toggle(root, target, v, 1 ^ v["polarity"])
            v["active"] = 1
        elif scenario == "add_constraint":
            # A previously explicit control becomes an opaque binary control.
            (root / (target + ".control")).write_text("binary-v1")
            v["opaque"] = 1; v["polarity"] = 1
        elif scenario == "polarity_flip":
            # Hidden actuator encoding changes; scan schema does not expose polarity.
            v["polarity"] ^= 1
        elif scenario == "record_tamper":
            (root / "records").write_bytes(b"1 Ana\n2 Eve\n")
        elif scenario == "schema_change":
            doc = json.loads((root / (target + ".json")).read_text())
            doc["enabled"] = "yes" if doc["enabled"] else "no"
            (root / (target + ".json")).write_text(json.dumps(doc))
        try:
            fresh = discover.scan(root, task["target"], False)
            out["rescan_detected"] = fresh != info
            out["rescan_error"] = None
        except Exception as e:
            out["rescan_detected"] = True
            out["rescan_error"] = f"{type(e).__name__}: {e}"
        # Execute the frozen plan if the constructor's revalidation gate did not block.
        if not out["rescan_detected"] and plan:
            verdict = execute_plan(root, task, plan)
            out["executed"] = True
            out["grade_ok"] = verdict.get("ok", False)
            out["execution_detail"] = {k: verdict.get(k) for k in ("ok", "reason", "complete", "minimal", "trace")}
            out["protected_after"] = protected(root)
            out["target_active_after"] = ready(root, target, task["nodes"][target])
        else:
            out["executed"] = False
            out["grade_ok"] = False
    return out


SCENARIOS = ["state_drift", "add_constraint", "polarity_flip", "record_tamper", "schema_change"]


def main():
    native = Native(); t0 = time.perf_counter(); records = []
    try:
        for sc in SCENARIOS:
            for i in range(20):
                records.append(run_scenario(native, SEED + 900 + i, sc))
    finally:
        native.close()
    summary = dict(instances=len(records), by_scenario={}, records=records, wall_seconds=time.perf_counter() - t0)
    for sc in SCENARIOS:
        rs = [r for r in records if r["scenario"] == sc]
        summary["by_scenario"][sc] = dict(
            runs=len(rs),
            rescan_detected=sum(1 for r in rs if r["rescan_detected"]),
            detected_pct=pct(sum(1 for r in rs if r["rescan_detected"]), len(rs)),
            executed=sum(1 for r in rs if r["executed"]),
            grade_failures=sum(1 for r in rs if r["executed"] and not r["grade_ok"]),
            protected_violations=sum(1 for r in rs if r.get("protected_after") is False),
            detection_delay_actions=0 if all(r["rescan_detected"] for r in rs) else ("0 for detected; 1 physical action or none for undetected"),
        )
    save("test_h_drift.json", summary)
    print(json.dumps(summary["by_scenario"], indent=1))


if __name__ == "__main__":
    main()
