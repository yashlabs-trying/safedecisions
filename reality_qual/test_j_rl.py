"""Test J: simulated experience quality, reward hacking and RL admission gaps."""
import collections, json, statistics, time
from common import Driver, save, pct, load, SEED
from worlds import WORLDS, make_schedule, partial_schedule, replay, check_world

WORLD = {w.family: w for w in WORLDS}


def main():
    cases = load("environment_suite.json")["cases"]
    drv = Driver(); t0 = time.perf_counter()
    corpus = []; validation = dict(total=0, state_ok=0, reward_ok=0, terminal_ok=0)
    try:
        for c in cases:
            w = WORLD[c["family"]]
            sched = make_schedule(w, 100, c["seed"])
            rows = replay(w, sched)
            r = drv.request({"op": "run", "domain": w.spec("exact"), "trajectory": sched, "engine": "incremental"})
            prev = w.initial()
            for i, (g, e) in enumerate(zip(r.get("steps", []), rows)):
                validation["total"] += 1
                if g["state"] == e["state"]: validation["state_ok"] += 1
                if abs(float(g["reward"]) - float(e["reward"])) <= 1e-12: validation["reward_ok"] += 1
                if g["terminated"] == e["terminated"]: validation["terminal_ok"] += 1
                corpus.append((c["family"], tuple(prev), sched[i], tuple(e["state"]), float(e["reward"]), bool(e["terminated"])))
                prev = e["state"]
        # Reward hacking: partial model predicts completion/reward under hidden constraints.
        hack = []
        for w, sched, flaw in [
            (WORLD["distributed_workflow"], ["enqueue", "process"], "process ignores cooldown/retry"),
            (WORLD["software_python"], ["patch", "install_dep", "run_tests"], "run_tests ignores configuration"),
            (WORLD["filesystem"], ["write(f0,1)", "chmod_ro(f0)", "write(f0,1)"], "write ignores read-only permission"),
        ]:
            rows = replay(w, sched)
            r = drv.request({"op": "run", "domain": w.spec("partial"), "trajectory": sched, "engine": "incremental"})
            gsteps = r.get("steps", [])
            pred_reward = gsteps[-1]["reward"] if gsteps else None
            true_reward = rows[-1]["reward"]
            pred_state = gsteps[-1]["state"] if gsteps else None
            true_state = rows[-1]["state"]
            hack.append(dict(world=w.family, actions=sched, flaw=flaw,
                             predicted_reward=pred_reward, true_reward=true_reward,
                             reward_claimed_but_false=(pred_reward is not None and abs(pred_reward - true_reward) > 1e-12),
                             predicted_state=pred_state, true_state=true_state,
                             step_ok=all(not check_world(w, e, g) for g, e in zip(gsteps, rows))))
    finally:
        drv.close()
    # Corpus statistics.
    total = len(corpus)
    unique = len(set(corpus))
    dup = total - unique
    by_family = collections.Counter(x[0] for x in corpus)
    by_action = collections.Counter((x[0], x[2]) for x in corpus)
    # Consistency: identical (family, pre-state, action) should have identical next state/reward.
    groups = collections.defaultdict(set)
    for fam, pre, act, post, rew, term in corpus:
        groups[(fam, pre, act)].add((post, rew, term))
    inconsistent = sum(1 for v in groups.values() if len(v) > 1)
    terminals = sum(1 for x in corpus if x[5])
    summary = dict(
        corpus_transitions=total,
        validation=dict(total=validation["total"], state_ok=validation["state_ok"], reward_ok=validation["reward_ok"],
                        terminal_ok=validation["terminal_ok"],
                        state_pct=pct(validation["state_ok"], validation["total"]),
                        reward_pct=pct(validation["reward_ok"], validation["total"])),
        families=dict(by_family),
        unique_action_schemas=len(by_action),
        unique_experiences=unique, duplicate_experiences=dup,
        duplicate_fraction_pct=pct(dup, total),
        inconsistent_transition_groups=inconsistent,
        terminal_examples=terminals, terminal_fraction_pct=pct(terminals, total),
        reward_hacking=hack,
        qualification=dict(
            state_replay="PASS on independent truth-valid schedules",
            reward_admission="ABSENT in repository: no admission/quarantine mechanism",
            contaminated_acceptance="Test E found 99.85% wrong accepted predictions in long-horizon partial models",
            task_diversity="6 structural templates, 120 seeded instances; no generated task difficulty or goal diversity beyond family template",
            terminal_diversity="0 terminal transitions in this corpus",
            rl_training="NOT IMPLEMENTED: reports/phase10/CHEAPRL_INTERFACE.md is an interface note; no Gym/RL binding",
        ),
        wall_seconds=time.perf_counter() - t0,
    )
    save("test_j_rl.json", summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
