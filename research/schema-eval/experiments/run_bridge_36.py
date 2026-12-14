"""Run the experimental Schema-style bridge over frozen environments (budgeted)."""
import argparse, json, os, random, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from environments.worlds36 import make_manifest, make_env, replay
from harness.codex_client import CodexClient
from harness.generic_agent import run_episode, run_model

OUT = ROOT / "results" / "bridge_episodes.jsonl"

def eval_model(env, code, seed, horizon=10000):
    rng = random.Random(seed)
    actions = env.actions()
    seq = [rng.choice(actions) for _ in range(horizon)]
    truth_obs, truth_steps = replay(env, seq)
    r = run_model(code, truth_obs[0], seq, timeout=60)
    preds = r.get("predictions", [])
    matched = 0; first = None
    for i, step in enumerate(truth_steps):
        if i < len(preds) and list(preds[i]) == list(step["obs"]):
            matched += 1
        else:
            first = dict(step=i+1, action=step["action"], predicted=preds[i] if i < len(preds) else None,
                         observed=step["obs"], error=r.get("error"))
            break
    horizons = {}
    for h in (1, 10, 100, 1000, 10000):
        ok = 0; ferr = None
        for i in range(h):
            if i < len(preds) and list(preds[i]) == list(truth_steps[i]["obs"]): ok += 1
            else:
                ferr = i+1; break
        horizons[str(h)] = dict(complete=(ferr is None), matched=ok, accuracy=ok/h, first_error=ferr)
    return dict(ok=r.get("ok"), error=r.get("error"), horizon=len(seq), matched_until_first_error=matched,
                first_error=first, horizons=horizons, emitted=len(preds), requested=len(seq),
                predictions_sample=preds[:5])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--turns", type=int, default=2)
    ap.add_argument("--actions", type=int, default=12)
    ap.add_argument("--model", default="gpt-6.3-astra")
    ap.add_argument("--reasoning", default="low")
    args = ap.parse_args()
    manifest = json.load(open(ROOT/"results/environment_manifest.json"))["instances"]
    cases = [c for c in manifest if (not args.split or c["split"] == args.split)]
    done = set()
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            try: done.add(json.loads(line)["env_id"])
            except Exception: pass
    client = CodexClient(model=args.model, reasoning=args.reasoning)
    t0 = time.time()
    try:
        for c in cases:
            if c["id"] in done: continue
            if args.limit and sum(1 for _ in done) >= args.limit: break
            env = make_env(c)
            rec = run_episode(env, c["id"], client, max_turns=args.turns, max_actions=args.actions)
            rec["family"] = c["family"]; rec["split"] = c["split"]; rec["seed"] = c["seed"]
            rec["model"] = args.model; rec["budget_turns"] = args.turns; rec["budget_actions"] = args.actions
            ev = eval_model(env, rec["code"], c["seed"] + 9999, horizon=10000)
            rec["heldout"] = ev
            with OUT.open("a") as f: f.write(json.dumps(rec) + "\n")
            done.add(c["id"])
            print(c["id"], c["split"], "actions", rec["actions_used"], "turns", len(rec["turns"]),
                  "bt", rec["backtest"].get("correct"), "/", rec["backtest"].get("total"),
                  "heldout100", None if not ev["horizons"].get("100") else round(ev["horizons"]["100"]["accuracy"],2),
                  "firsterr", ev["first_error"] and ev["first_error"]["step"], "wall", round(time.time()-t0,1), flush=True)
    finally:
        client.close()
    print("done", len(done), "wall", round(time.time()-t0,1))
if __name__ == "__main__": main()
