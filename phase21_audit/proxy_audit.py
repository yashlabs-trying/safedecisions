"""Wrong-proxy audit: shortest distinguishing sequences and first errors."""
from __future__ import annotations
import json, collections
from pathlib import Path
from phase21.worlds import SPECS, make_world, get_spec
from phase21.engine import construct_phase21, _probe_sequences
from phase17.model import LearnedWorldModel, UnknownModel

RAW = Path("reports/phase21-latent-discovery/raw/phase21_results.json")
OUT = Path("reports/phase21-root-cause-audit/raw/proxy_audit.json")

def step_actual(world, full, label):
    ns, ok = world.try_step(full, label)
    if ok:
        full = tuple(ns)
    return full, (bool(ok), tuple(world.observe_state(full)))

def step_model(model, state, label, n_obs):
    out = model.step(tuple(state), label)
    return tuple(out.state), (bool(out.accepted), tuple(out.state[:n_obs]))

def bfs_distinguish(model, world, n_obs, labels, max_depth=8, max_vis=300000):
    start = (tuple(model.initial), tuple(world.initial()))
    q = collections.deque([(start, [])])
    seen = {start}
    while q:
        (ms, ws), path = q.popleft()
        if len(path) >= max_depth:
            continue
        for a in labels:
            nms, mout = step_model(model, ms, a, n_obs)
            nws, aout = step_actual(world, ws, a)
            np = path + [a]
            if mout != aout:
                return np
            key = (nms, nws)
            if key not in seen and len(seen) < max_vis:
                seen.add(key)
                q.append((key, np))
    return None

def main():
    d = json.load(open(RAW)); recs = d["records"]
    idx = {s["id"]: i for i, s in enumerate(SPECS)}
    out = {"proxies": []}
    for cfg in ("D", "E"):
        rs = [r for r in recs if r["config"] == cfg and r["budget"] == 500
              and r["genuine_hidden_discovery"]
              and not r["open_loop_horizons"].get("1000", {}).get("complete")]
        for r in rs:
            eid = r["id"]; spec = get_spec(eid); world = make_world(eid)
            seed = 2026 + idx[eid] * 53
            res = construct_phase21(cfg, eid, world, 500, seed=seed)
            model = res.model
            labels = world.labels()
            seq = None
            if isinstance(model, LearnedWorldModel):
                seq = bfs_distinguish(model, world, spec["observe_n"], labels)
            roles = world._role_by_label
            cache = set(_probe_sequences(labels, 4))
            cache_len = {len(s) for s in cache}
            first_err = r["open_loop"].get("first_emitted_error")
            rec = {
                "config": cfg, "id": eid, "split": r["split"], "category": r["category"],
                "kind": spec["kind"], "params": spec["params"],
                "selected_hypothesis": r["discovered_hypothesis"],
                "latent_vars": r["latent_vars"],
                "first_validated_action": r["first_validated_action"],
                "first_error": first_err,
                "open_loop_h80": r["open_loop_horizons"].get("80"),
                "open_loop_h1000": r["open_loop_horizons"].get("1000"),
                "shortest_distinguishing_len": len(seq) if seq else None,
                "shortest_distinguishing_sequence": seq,
                "shortest_distinguishing_roles": [roles.get(a, a) for a in seq] if seq else None,
                "in_generic_probe_cache_len4": bool(seq and len(seq) <= 4 and tuple(seq) in cache),
                "generic_probe_cache_lengths": sorted(cache_len),
                "learned_actions": r["learned_rule_summary"].get("actions"),
                "learned_variables": r["learned_rule_summary"].get("variables"),
            }
            out["proxies"].append(rec)
            print(cfg, eid, "sel=", r["discovered_hypothesis"], "shortest=", len(seq) if seq else None,
                  [roles.get(a, a) for a in seq] if seq else None, "in_cache4=", rec["in_generic_probe_cache_len4"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=str))

if __name__ == "__main__":
    main()
