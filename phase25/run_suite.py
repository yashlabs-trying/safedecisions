"""Run Phase25 configs on historical Phase24 suite or fresh sealed Phase25 suite."""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
from phase24.memory import PersistentMechanismMemory
from phase24 import sealed_worlds24 as Q
from phase25 import sealed_worlds25 as S
from phase25.run_phase25 import run_one, summarize

def get_suite(name):
    if name == "phase24":
        return Q.SPECS, Q.make_world, Q.manifest()
    if name == "sealed25":
        return S.SPECS, S.make_world, S.manifest()
    raise ValueError(name)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--configs", default="A,B,C,D,E,F,G,H,I")
    ap.add_argument("--budgets", default="100")
    ap.add_argument("--timeout", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("--categories", default="")
    ap.add_argument("--memory_path", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    specs, make_world, man = get_suite(args.suite)
    if args.ids:
        allowed = set(args.ids.split(",")); specs = [s for s in specs if s["id"] in allowed]
    if args.categories:
        allowed = set(args.categories.split(",")); specs = [s for s in specs if s.get("category") in allowed]
    if args.limit:
        specs = specs[:args.limit]
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    budgets = [int(x) for x in args.budgets.split(",")]
    records = []; t0 = time.perf_counter()
    shared_mem = PersistentMechanismMemory(args.memory_path, run_id=args.suite) if args.memory_path else None
    for idx, spec in enumerate(specs):
        for b in budgets:
            for cfg in configs:
                if cfg in ("H", "I"):
                    mem = shared_mem if shared_mem is not None else PersistentMechanismMemory(
                        f"/tmp/p25_ephemeral_{cfg}_{idx}_{b}_{args.seed}.json", run_id=args.suite, write_through=False)
                else:
                    mem = None
                r = run_one(spec, cfg, b, args.seed, idx, timeout=args.timeout, memory=mem, world_factory=make_world)
                records.append(r)
                print(f"{args.suite} {spec['id']} {cfg} B={b} gen={int(r['genuine_hidden_discovery'])} "
                      f"s1000={int(r['strict1000_genuine'])} comp={int(r['construction_success'])} "
                      f"acc={r['open_loop']['transition_accuracy_pct']} cov={r['open_loop']['coverage_pct']} "
                      f"hall={r['open_loop']['silent_hallucination_pct']} sp={int(r['spatial_model_used'])} "
                      f"dual={r['dual_comparisons']}/{r['dual_disagreements']} res={int(r['residual_structured'])} "
                      f"err={r['error']} wall={r['wall_seconds_total']:.2f}", flush=True)
    payload = {"schema": "phase25_suite_v1", "suite": args.suite, "manifest": man,
               "elapsed_seconds": round(time.perf_counter() - t0, 2), "records": records,
               "summaries": summarize(records)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(payload, indent=1, default=str))
    print("WROTE", args.out, len(records), "elapsed", payload["elapsed_seconds"])

if __name__ == "__main__":
    main()
