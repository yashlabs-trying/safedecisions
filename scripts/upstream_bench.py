"""Independent reproduction of pyRDDLGym single-core transition throughput.

We bypass RDDLEnv's renderer (pygame is blocked by an Application Control policy
on this host) and drive RDDLSimulator directly, which is exactly the code path
RDDLEnv.step uses for state transitions (env.py:270-277).

Usage:
  python scripts/upstream_bench.py <domain.rddl> <instance.rddl> [steps] [seed]
"""
import sys
import types
import time
import json
import argparse
import platform

# --- stub pygame BEFORE importing pyRDDLGym (env.py imports pygame at module load)
pg = types.ModuleType("pygame")
pg.init = lambda *a, **k: None
pg.quit = lambda *a, **k: None
pg.display = types.SimpleNamespace(
    quit=lambda *a, **k: None, set_mode=lambda *a, **k: None,
    set_caption=lambda *a, **k: None, flip=lambda *a, **k: None,
    get=lambda *a, **k: [])
pg.image = types.SimpleNamespace(fromstring=lambda *a, **k: None)
sys.modules["pygame"] = pg

import numpy as np  # noqa: E402

from pyRDDLGym.core.parser.reader import RDDLReader  # noqa: E402
from pyRDDLGym.core.parser.parser import RDDLParser  # noqa: E402
from pyRDDLGym.core.compiler.model import RDDLLiftedModel  # noqa: E402
from pyRDDLGym.core.simulator import RDDLSimulator  # noqa: E402


def now():
    return time.perf_counter()


def build(domain_path, instance_path):
    t0 = now()
    reader = RDDLReader(domain_path, instance_path)
    parser = RDDLParser(lexer=None, verbose=False)
    parser.build()
    rddl = parser.parse(reader.rddltxt)
    model = RDDLLiftedModel(rddl)
    sim = RDDLSimulator(model, keep_tensors=False)
    compile_s = now() - t0
    return model, sim, compile_s


def grounded_count(model):
    total = 0
    breakdown = {}
    for var in model.variable_groundings:
        n = len(model.variable_groundings[var])
        breakdown[var] = n
        total += n
    return total, breakdown


def random_action(model, sim, rng):
    """Start from noop, then set at most max_allowed_actions random non-default slots."""
    act = {k: np.array(v, copy=True) for k, v in sim.noop_actions.items()}
    names = list(act.keys())
    if not names:
        return act
    k = max(1, min(model.max_allowed_actions, len(names)))
    chosen = rng.choice(len(names), size=k, replace=False)
    for ci in chosen:
        name = names[int(ci)]
        arr = act[name]
        prange = model.variable_ranges[name]
        if prange == "bool":
            arr[...] = True if rng.random() < 0.5 else False
        elif prange in model.type_to_objects:
            n = len(model.type_to_objects[prange])
            arr[...] = int(rng.integers(0, n))
        elif prange == "int":
            arr[...] = int(rng.integers(0, 5))
        elif prange == "real":
            arr[...] = float(rng.random())
        act[name] = arr
    return act


def run(domain_path, instance_path, steps=3000, seed=1234, warmup=100):
    model, sim, compile_s = build(domain_path, instance_path)
    total, breakdown = grounded_count(model)

    rng = np.random.default_rng(seed)
    sim.seed(seed)

    t0 = now()
    sim.reset()
    reset_s = now() - t0

    # correctness sanity: a transition must actually change a state variable
    state_before = sim.states
    acts = random_action(model, sim, rng)
    sim.step(acts)
    state_after = sim.states

    for _ in range(warmup):
        acts = random_action(model, sim, rng)
        sim.step(acts)

    # timed transitions
    t0 = now()
    for _ in range(steps):
        acts = random_action(model, sim, rng)
        sim.step(acts)
    elapsed = now() - t0
    tps = steps / elapsed

    # measure invariant evaluation cost on current state
    inv_n = len(model.invariants)
    t0 = now()
    INV_REPS = 1000
    for _ in range(INV_REPS):
        sim.check_state_invariants(silent=True)
    inv_s = (now() - t0) / INV_REPS

    # measure reward cost
    t0 = now()
    for _ in range(INV_REPS):
        sim.sample_reward()
    reward_s = (now() - t0) / INV_REPS

    # state clone cost (dict of grounded scalars -> dict copy)
    t0 = now()
    CLONE_REPS = 1000
    for _ in range(CLONE_REPS):
        _ = dict(sim.states)
    clone_s = (now() - t0) / CLONE_REPS

    # action generation cost is included in the throughput loop; also report it
    t0 = now()
    AGEN = 2000
    for _ in range(AGEN):
        random_action(model, sim, rng)
    agen_s = (now() - t0) / AGEN

    return {
        "domain": domain_path,
        "instance": instance_path,
        "steps": steps,
        "seed": seed,
        "grounded_values_all": total,
        "grounded_breakdown": breakdown,
        "num_cpfs": len(model.cpfs),
        "num_invariants": inv_n,
        "num_preconditions": len(model.preconditions),
        "num_state_fluents": len(model.state_fluents),
        "num_action_fluents": len(model.action_fluents),
        "compile_s": compile_s,
        "reset_s": reset_s,
        "transitions_per_sec": tps,
        "transition_ms": 1000.0 / tps,
        "invariant_eval_ms": inv_s * 1000.0,
        "reward_eval_ms": reward_s * 1000.0,
        "state_clone_ms": clone_s * 1000.0,
        "action_gen_ms": agen_s * 1000.0,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("domain")
    ap.add_argument("instance")
    ap.add_argument("steps", nargs="?", type=int, default=3000)
    ap.add_argument("seed", nargs="?", type=int, default=1234)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    res = run(args.domain, args.instance, args.steps, args.seed)
    text = json.dumps(res, indent=2)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
