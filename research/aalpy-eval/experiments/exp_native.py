"""Native AALpy reproduction: deterministic DFA/Mealy/Moore, hidden state, stochastic, reactive."""
from __future__ import annotations

import json
import os
import sys
import time
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aalpy.automata import Dfa, MealyMachine, MooreMachine, Mdp, StochasticMealyMachine
from aalpy.learning_algs import run_Lstar, run_KV, run_Lsharp, run_stochastic_Lstar, run_RPNI, run_GSM
from aalpy.oracles import PerfectKnowledgeEqOracle, RandomWalkEqOracle, StatePrefixEqOracle
from aalpy.SULs import AutomatonSUL
from aalpy.utils import (
    bisimilar,
    generate_random_dfa,
    generate_random_mealy_machine,
    get_faulty_coffee_machine_MDP,
    save_automaton_to_file,
)

from environments.suite import HiddenAfterThreeEnv, ComboLockEnv, NondetFlakyEnv
from harness.core import (
    EnvSUL,
    canonical,
    evaluate_model_on_env,
    model_stats,
    model_to_dict,
    random_traces,
    run_active_learning,
    stochastic_prediction_metrics,
)

RESULTS = ROOT / "results"
MODELS = ROOT / "learned_models"


def save(name, obj):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n")


def repro_dfa():
    random.seed(17)
    dfa = generate_random_dfa(num_states=6, alphabet=["a", "b"], num_accepting_states=2)
    alphabet = list(dfa.get_input_alphabet())
    sul = AutomatonSUL(dfa)
    oracle = PerfectKnowledgeEqOracle(alphabet, sul, dfa)
    learned, info = run_Lstar(alphabet, sul, oracle, automaton_type="dfa",
                              print_level=0, return_data=True, cache_and_non_det_check=True)
    cex = bisimilar(learned, dfa, return_cex=True)
    return {
        "ground_truth_states": len(dfa.states),
        "learned_states": len(learned.states),
        "exact_bisimilar": cex is None,
        "residual_cex": cex,
        "info": info,
        "model": model_to_dict_moore_or_dfa(learned),
    }


def model_to_dict_moore_or_dfa(model):
    if isinstance(model, Dfa):
        return {"type": "dfa", "states": [{"id": s.state_id, "accepting": s.is_accepting,
                                            "transitions": {str(a): t.state_id for a, t in s.transitions.items()}}
                                           for s in model.states]}
    return model_to_dict(model)


def repro_mealy_algorithms():
    out = {}
    for algo in ["lstar", "kv", "lsharp"]:
        random.seed(29)
        machine = generate_random_mealy_machine(num_states=8, input_alphabet=["a", "b", "c"], output_alphabet=["x", "y"])
        alphabet = list(machine.get_input_alphabet())
        sul = AutomatonSUL(machine)
        oracle = PerfectKnowledgeEqOracle(alphabet, sul, machine)
        t0 = time.perf_counter()
        if algo == "lstar":
            learned, info = run_Lstar(alphabet, sul, oracle, "mealy", print_level=0, return_data=True)
        elif algo == "kv":
            learned, info = run_KV(alphabet, sul, oracle, "mealy", print_level=0, return_data=True)
        else:
            learned, info = run_Lsharp(alphabet, sul, oracle, "mealy", print_level=0, return_data=True)
        cex = bisimilar(learned, machine, return_cex=True)
        out[algo] = {
            "ground_truth_states": len(machine.states),
            "learned_states": len(learned.states),
            "exact_bisimilar": cex is None,
            "residual_cex": cex,
            "elapsed_s": time.perf_counter() - t0,
            "info": info,
        }
    return out


def repro_moore():
    # A small Moore machine with an output on each state.
    from aalpy.automata import MooreState, MooreMachine
    s0 = MooreState("s0", output="idle")
    s1 = MooreState("s1", output="armed")
    s2 = MooreState("s2", output="done")
    s0.transitions = {"arm": s1, "tick": s0}
    s1.transitions = {"arm": s1, "tick": s2}
    s2.transitions = {"arm": s0, "tick": s2}
    machine = MooreMachine(s0, [s0, s1, s2])
    alphabet = ["arm", "tick"]
    sul = AutomatonSUL(machine)
    oracle = PerfectKnowledgeEqOracle(alphabet, sul, machine)
    learned, info = run_Lstar(alphabet, sul, oracle, "moore", print_level=0, return_data=True)
    cex = bisimilar(learned, machine, return_cex=True)
    return {"ground_truth_states": 3, "learned_states": len(learned.states),
            "exact_bisimilar": cex is None, "residual_cex": cex, "info": info}


def repro_hidden_state():
    env = HiddenAfterThreeEnv("native_hidden", seed=5, threshold=3)
    model, metrics, qlog, _ = run_active_learning("lstar", env, budget=4000, time_budget=8.0,
                                                   oracle_kind="state_prefix", seed=5,
                                                   max_learning_rounds=20)
    eval_res = evaluate_model_on_env(model, env, episodes=200, steps=40, seed=99) if model else None
    traces, _ = random_traces(env, 400, seed=3)
    return {
        "learner_metrics": metrics,
        "learned_states": len(model.states) if model else None,
        "model": model_to_dict(model) if model else None,
        "evaluation": eval_res,
        "hidden_threshold": 3,
        "query_log_entries": len(qlog),
        "trace_example": traces[:2],
    }


def repro_stochastic():
    out = {}
    try:
        mdp = get_faulty_coffee_machine_MDP()
        alphabet = mdp.get_input_alphabet()
        sul = AutomatonSUL(mdp)
        oracle = RandomWalkEqOracle(alphabet, sul, num_steps=500, reset_prob=0.2, reset_after_cex=True)
        t0 = time.perf_counter()
        learned, info = run_stochastic_Lstar(alphabet, sul, oracle, target_unambiguity=0.95,
                                             min_rounds=3, max_rounds=6, automaton_type="mdp",
                                             strategy="normal", cex_processing=None,
                                             samples_cex_strategy=None, stopping_range_dict="relaxed",
                                             custom_oracle=False, return_data=True, n_c=5,
                                             n_resample=50, print_level=0)
        out["coffee_mdp"] = {
            "ground_truth_states": len(mdp.states),
            "learned_states": len(learned.states),
            "model_type": type(learned).__name__,
            "elapsed_s": time.perf_counter() - t0,
            "info": info,
            "ground_truth_model": model_to_dict(mdp),
            "learned_model": model_to_dict(learned),
        }
    except Exception as e:
        out["coffee_mdp"] = {"error": f"{type(e).__name__}: {e}"}
    # Native determinism precondition probe: deterministic L* over a stochastic SUL.
    env = NondetFlakyEnv("native_nondet", seed=11)
    try:
        model, metrics, qlog, _ = run_active_learning("lstar", env, budget=2000, time_budget=5.0,
                                                       oracle_kind="state_prefix", seed=11,
                                                       max_learning_rounds=8)
        out["deterministic_lstar_on_stochastic"] = {
            "aborted": metrics["aborted"],
            "model_states": metrics["model"],
            "evaluation": evaluate_model_on_env(model, env, episodes=100, steps=30, seed=4) if model else None,
        }
    except Exception as e:
        out["deterministic_lstar_on_stochastic"] = {"error": f"{type(e).__name__}: {e}"}
    return out


def repro_reactive():
    env = ComboLockEnv("native_combo_lock", "state_machines", seed=4, tags=("finite_small",))
    model, metrics, qlog, _ = run_active_learning("lstar", env, budget=4000, time_budget=8.0,
                                                   oracle_kind="state_prefix", seed=4,
                                                   max_learning_rounds=20)
    eval_res = evaluate_model_on_env(model, env, episodes=200, steps=30, seed=21) if model else None
    return {"learner_metrics": metrics, "evaluation": eval_res,
            "model": model_to_dict(model) if model else None}


def main():
    RESULTS.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    out = {
        "upstream_commit": (ROOT / "upstream_commit.txt").read_text().splitlines(),
        "installed_from": str(ROOT / "upstream"),
        "python": sys.version,
        "platform": sys.platform,
        "dfa": repro_dfa(),
        "mealy_algorithms": repro_mealy_algorithms(),
        "moore": repro_moore(),
        "hidden_state": repro_hidden_state(),
        "stochastic": repro_stochastic(),
        "reactive": repro_reactive(),
    }
    save("native_reproduction.json", out)
    # persist learned models (research artifacts)
    if out["hidden_state"].get("model"):
        (MODELS / "native_hidden_model.json").write_text(json.dumps(out["hidden_state"]["model"], indent=2) + "\n")
    print(json.dumps({k: (v if k in ["python", "platform"] else "ok") for k, v in out.items()}, indent=2))


if __name__ == "__main__":
    main()
