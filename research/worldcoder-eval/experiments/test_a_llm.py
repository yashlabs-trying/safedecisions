"""Test A - genuine local-LLM WorldCoder world construction on unfamiliar environments.

Runs upstream refine_world_model (one-shot InitAction) through the interaction bridge.
Conditions: black_box (observations/outcomes), grey_box (+logs/structural metadata),
white_box (+authorized source inspection). Model: local qwen2.5-coder:1.5b via Ollama
($0). Results saved incrementally.
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite36 import SUITE36, FAMILIES
from harness.bridge import BridgeEnv, collect_experiences
from harness.common import save, save_trace, pct, wilson
from harness.evalutil import generate_queries, evaluate_queries, summarize_counts
from harness.wc_runner import run_synthesis, clear_guard

OUT = ROOT / "results" / "test_a_llm.json"
MODEL = os.environ.get("WC_MODEL", "qwen2.5-coder:1.5b")


def load_out():
    if OUT.exists():
        return json.loads(OUT.read_text())
    return {"model": MODEL, "runs": [], "conditions": {}, "refinement_runs": []}


def append_out(out):
    save(OUT.name, out)


def run_case(case, condition, n_train, n_heldout, max_step_num=1, max_calls=3, prefix="a"):
    env = BridgeEnv(case, condition=condition)
    exps, trace = collect_experiences(env, n_train, policy="random", seed=int(case["seed"]) + 3)
    rid = f"{prefix}_{case['id']}_{condition}_{max_step_num}"
    res = run_synthesis(env, exps, condition=condition, model_name=MODEL,
                        max_step_num=max_step_num, max_llm_calls=max_calls,
                        budget_sec=45, seed=0, run_id=rid)
    rec = {"id": case["id"], "family": case["family"], "split": case.get("split"), "seed": case["seed"],
           "condition": condition, "n_train": n_train, "max_step_num": max_step_num,
           "ok": res.get("ok"), "error": res.get("error"),
           "train_success_flag": res.get("success_flag"),
           "train_success_ratio": res.get("success_ratio"),
           "transit_success_ratio": res.get("transit_success_ratio"),
           "reward_success_ratio": res.get("reward_success_ratio"),
           "guard": res.get("guard"), "elapsed_sec": res.get("elapsed_sec"),
           "transit_bytes": res.get("transit_bytes"), "transit_lines": res.get("transit_lines"),
           "revisions": len(res.get("revisions", [])) if res.get("revisions") else 0}
    if res.get("ok"):
        heldout = generate_queries(BridgeEnv(case, condition=condition), n_heldout,
                                   seed=int(case["seed"]) + 909)
        ev = evaluate_queries(BridgeEnv(case, condition=condition), res["transit_code"], res["reward_code"],
                              heldout, timeout=45)
        counts = ev["counts"]
        sm = summarize_counts(counts)
        rec["heldout"] = {k: sm[k] for k in ("requested", "emitted", "accepted", "correct_accepted",
                                             "wrong_accepted", "error", "acceptance_coverage_pct",
                                             "accepted_accuracy_pct", "silent_hallucination_pct",
                                             "coverage_wilson", "silent_wilson")}
        rec["construction_success_95"] = bool(sm["acceptance_coverage_pct"] and sm["acceptance_coverage_pct"] >= 80 and sm["accepted_accuracy_pct"] and sm["accepted_accuracy_pct"] >= 95)
        rec["construction_exact"] = bool(counts.get("accepted", 0) == n_heldout and counts.get("correct_accepted", 0) == n_heldout)
        rec["transit_code"] = res["transit_code"]
        rec["reward_code"] = res["reward_code"]
        save_trace(f"programs/llm_a/{rid}.json", {"transit_code": res["transit_code"], "reward_code": res["reward_code"],
                                                  "revisions": res.get("revisions")})
    return rec, trace


def main():
    t0 = time.time()
    out = load_out()
    done_ids = {r.get("run_id") for r in out["runs"]}
    # 1. Black-box across all 36 environments
    for ci, case in enumerate(SUITE36):
        rid = f"a_{case['id']}_black_box_1"
        if rid in done_ids:
            continue
        rec, trace = run_case(case, "black_box", 10, 80, 1, 3, "a")
        rec["run_id"] = rid
        out["runs"].append(rec)
        append_out(out)
        print(f"[A-black] {ci+1}/36 {case['id']} {case['family']:20s} ok={rec['ok']} train={rec.get('train_success_flag')} "
              f"held={rec.get('heldout',{}).get('accepted_accuracy_pct')} succ95={rec.get('construction_success_95')} "
              f"calls={rec['guard']['calls']} tokens={rec['guard']['tokens']['total_tokens']}", flush=True)
    # 2. Grey-box and white-box on 12-env subset (2 per family)
    subset = []
    for fam in FAMILIES:
        subset += [c for c in SUITE36 if c["family"] == fam][:2]
    for cond in ("grey_box", "white_box"):
        for ci, case in enumerate(subset):
            rid = f"a_{case['id']}_{cond}_1"
            if rid in done_ids:
                continue
            rec, trace = run_case(case, cond, 10, 80, 1, 3, "a")
            rec["run_id"] = rid
            out["runs"].append(rec)
            append_out(out)
            print(f"[A-{cond}] {ci+1}/12 {case['id']} {case['family']:20s} ok={rec['ok']} train={rec.get('train_success_flag')} "
                  f"held={rec.get('heldout',{}).get('accepted_accuracy_pct')} succ95={rec.get('construction_success_95')} "
                  f"calls={rec['guard']['calls']} tokens={rec['guard']['tokens']['total_tokens']}", flush=True)
    # 3. Refinement subset: 3 environments, up to 2 synthesis steps / 5 LLM calls
    for cid in ["rq-000", "rq-020", "rq-040"]:
        case = next(c for c in SUITE36 if c["id"] == cid)
        rid = f"a_{case['id']}_black_box_2"
        if rid in done_ids:
            continue
        rec, trace = run_case(case, "black_box", 12, 80, 2, 5, "a")
        rec["run_id"] = rid
        out["runs"].append(rec)
        out["refinement_runs"].append(rid)
        append_out(out)
        print(f"[A-refine] {cid} ok={rec['ok']} train={rec.get('train_success_flag')} held={rec.get('heldout',{}).get('accepted_accuracy_pct')} "
              f"succ95={rec.get('construction_success_95')} revisions={rec['revisions']} calls={rec['guard']['calls']}", flush=True)
    # Aggregate
    by_cond = {}
    for cond in ("black_box", "grey_box", "white_box"):
        rs = [r for r in out["runs"] if r["condition"] == cond and r["max_step_num"] == 1]
        with_held = [r for r in rs if "heldout" in r]
        by_cond[cond] = {
            "runs": len(rs),
            "ok_runs": sum(1 for r in rs if r["ok"]),
            "train_fit_exact": sum(1 for r in rs if r.get("train_success_flag")),
            "construction_success_95": sum(1 for r in rs if r.get("construction_success_95")),
            "construction_success_95_pct": pct(sum(1 for r in rs if r.get("construction_success_95")), len(rs)),
            "construction_exact": sum(1 for r in rs if r.get("construction_exact")),
            "construction_exact_pct": pct(sum(1 for r in rs if r.get("construction_exact")), len(rs)),
            "mean_heldout_accuracy_pct_of_accepted": (sum(r["heldout"]["accepted_accuracy_pct"] for r in with_held if r["heldout"].get("accepted_accuracy_pct") is not None) / len([r for r in with_held if r["heldout"].get("accepted_accuracy_pct") is not None])) if with_held else None,
            "mean_acceptance_coverage_pct": (sum(r["heldout"]["acceptance_coverage_pct"] for r in with_held) / len(with_held)) if with_held else None,
            "total_llm_calls": sum(r["guard"]["calls"] for r in rs),
            "total_network_calls": sum(r["guard"]["network_calls"] for r in rs),
            "total_tokens": sum(r["guard"]["tokens"]["total_tokens"] for r in rs),
            "total_elapsed_sec": sum(r.get("elapsed_sec") or 0 for r in rs),
        }
    out["conditions"] = by_cond
    out["wall_seconds"] = time.time() - t0
    append_out(out)
    print(json.dumps(by_cond, indent=1))


if __name__ == "__main__":
    main()
