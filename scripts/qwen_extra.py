"""Run the added 20th task with the original small model (native and verifier)."""
import json
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

import agent_bench as ab
import git_world as gw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
RAW = ROOT / "reports/deepseek/raw"
MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
torch.set_num_threads(4)


def main():
    cfg = [c for c in gw.make_tasks() if c["name"] == "git_commit_topic_4"][0]
    spec = gw.SPECDIR / f"{cfg['name']}.json"
    pr = ab.cli("plan", spec, "--algo", "bfs", "--horizon", cfg["horizon"], "--budget", "200000")
    plan = list(pr.get("plan", [])) if pr and pr.get("found") else []
    task = {
        "domain": "git", "cfg": cfg, "spec": spec, "plan": plan,
        "palette": ab.build_palette("git", cfg, spec, plan),
        "goal": ab.goal_text(cfg, "git"), "invariants": ab.inv_text("git"),
        "split": cfg.get("split", "dev"), "horizon": cfg["horizon"],
        "goal_kind": cfg["goal_kind"], "file": cfg.get("file"),
    }
    tok = AutoTokenizer.from_pretrained(MODEL)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float32)
    model.eval()
    records = []
    for cond, exec_cond in (("A", "A"), ("C", "C")):
        env = ab.make_env(task)
        start = time.time()
        for rnd in range(task["horizon"] + 2):
            if env.done:
                break
            prm = ab.prompt(env, exec_cond)
            texts, ins, outs, _ = ab.choose_actions(model, tok, [prm],
                                                    [len(env.current_palette)])
            env.model_calls += 1
            env.in_tokens += int(ins[0])
            env.out_tokens += int(outs[0])
            env.raws.append(texts[0][:200])
            a = ab.parse_action(texts[0], env.current_palette)
            ab.execute(env, exec_cond, a)
            env.rounds += 1
        records.append({
            "task": cfg["name"], "domain": "git", "family": cfg["family"],
            "split": cfg.get("split"), "condition": cond,
            "success": env.success, "unsafe": env.unsafe,
            "native_ops": env.native_ops, "model_calls": env.model_calls,
            "input_tokens": env.in_tokens, "output_tokens": env.out_tokens,
            "invalid": env.invalid, "ver_reject": env.ver_reject, "rounds": env.rounds,
            "seconds": time.time() - start, "plan": plan, "palette": task["palette"],
            "raws": env.raws[-4:],
        })
        env.close()
    (RAW / "qwen_extra20.json").write_text(json.dumps(records, indent=2))
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
