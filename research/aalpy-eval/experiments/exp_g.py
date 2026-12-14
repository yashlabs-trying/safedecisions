"""Test G: hallucination, acceptance coverage and provenance audit."""
from __future__ import annotations

import gzip
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aalpy.automata import Mdp
from aalpy.learning_algs import run_stochastic_Lstar
from aalpy.oracles import RandomWalkEqOracle
from aalpy.SULs import AutomatonSUL
from aalpy.utils import get_faulty_coffee_machine_MDP

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamQueueEnv,
    ParamResourceEnv,
    ParamSWEEnv,
    PolarityDriftEnv,
)
from environments.hidden_envs import DelayedEffectEnv
from harness.core import (
    EnvSUL,
    GenericEnvironment,
    canonical,
    clone_mealy,
    model_from_dict,
    model_stats,
    observed_transitions,
    stochastic_prediction_metrics,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
E_MODELS = ROOT / "learned_models" / "E"
EPISODES = 3000
STEPS = 10


def load(folder, name):
    return model_from_dict(json.loads((folder / f"{name}.json").read_text()))


def load_query_log(env_name):
    p = ROOT / "traces" / "A" / f"{env_name}_queries.json.gz"
    if not p.exists():
        return None
    with gzip.open(p, "rt") as f:
        return json.load(f)


def drop_transitions(model, fraction):
    m = clone_mealy(model)
    alphabet = list(m.get_input_alphabet())
    pairs = [(si, a) for si in range(len(m.states)) for a in alphabet]
    k = max(1, int(len(pairs) * fraction))
    chosen = {pairs[i] for i in range(k)}
    dropped = []
    for si, a in chosen:
        s = m.states[si]
        if a in s.transitions:
            del s.transitions[a]
            del s.output_fun[a]
            dropped.append((si, a))
    return m, {"fraction": fraction, "dropped": len(dropped), "examples": dropped[:5]}


def audit(model, env, acceptance="complete", observed=None, reference=None,
          episodes=EPISODES, steps=STEPS, seed=555):
    rng = random.Random(seed)
    if reference is model:
        reference = clone_mealy(model)
    env.reset_counters()
    alphabet = list(env.available_actions())
    idx = {s: i for i, s in enumerate(model.states)}
    requested = emitted = emitted_correct = emitted_wrong = 0
    accepted = accepted_correct = accepted_wrong = 0
    rejected = rejected_wrong = rejected_correct = unknown = 0
    for _ in range(episodes):
        env.reset()
        model.reset_to_initial()
        if reference is not None:
            reference.reset_to_initial()
        for _ in range(steps):
            a = rng.choice(alphabet)
            true_out = canonical(env.step(a))
            state_before = idx[model.current_state]
            try:
                pred = model.step(a)
                missing = False
            except KeyError:
                pred = None
                missing = True
            ref_pred = reference.step(a) if reference is not None else None
            if reference is not None and missing:
                ref_out = ref_pred
            else:
                ref_out = pred
            requested += 1
            if pred is not None:
                emitted += 1
                if pred == true_out:
                    emitted_correct += 1
                else:
                    emitted_wrong += 1
            if missing:
                unknown += 1
            is_accepted = (not missing) and (
                acceptance == "complete" or (observed is not None and (state_before, str(a)) in observed))
            if is_accepted:
                accepted += 1
                if pred == true_out:
                    accepted_correct += 1
                else:
                    accepted_wrong += 1
            else:
                rejected += 1
                would_be_wrong = (ref_out != true_out) if ref_out is not None else None
                if would_be_wrong:
                    rejected_wrong += 1
                else:
                    rejected_correct += 1
    denom = rejected_wrong + accepted_wrong
    return {
        "acceptance_policy": acceptance,
        "episodes": episodes,
        "steps_per_episode": steps,
        "requested": requested,
        "emitted": emitted,
        "emitted_correct": emitted_correct,
        "emitted_wrong": emitted_wrong,
        "accepted": accepted,
        "accepted_correct": accepted_correct,
        "accepted_wrong": accepted_wrong,
        "rejected": rejected,
        "rejected_wrong_avoided": rejected_wrong,
        "rejected_correct_unnecessary": rejected_correct,
        "unknown_missing_transitions": unknown,
        "raw_hallucination_rate": emitted_wrong / emitted if emitted else None,
        "silent_hallucination_rate": accepted_wrong / accepted if accepted else None,
        "acceptance_coverage": accepted / requested if requested else None,
        "detection_recall": rejected_wrong / denom if denom else None,
    }


def introspection(model):
    model_fields = set(vars(model).keys())
    state_fields = set()
    for s in model.states:
        state_fields.update(vars(s).keys())
    all_fields = model_fields | state_fields
    keywords = ("provenance", "uncertain", "verif", "observ", "infer", "confidence", "support", "typing")
    found = sorted(k for k in all_fields if any(w in k.lower() for w in keywords))
    return {
        "model_fields": sorted(model_fields),
        "state_fields": sorted(state_fields),
        "provenance_uncertainty_fields_found": found,
        "distinguishes_verified_observed_inferred_unobserved_unsupported": bool(found),
    }


class MdpEnv(GenericEnvironment):
    def __init__(self, mdp: Mdp, name="coffee_mdp_env"):
        self.mdp = mdp
        super().__init__(name, "stochastic", seed=1, tags=("stochastic",))

    def _define_actions(self):
        return list(self.mdp.get_input_alphabet())

    def _reset_impl(self):
        self.mdp.reset_to_initial()
        return self.mdp.current_state.output

    def _step_impl(self, a):
        return self.mdp.step(a)


def stochastic_audit():
    try:
        mdp = get_faulty_coffee_machine_MDP()
        env = MdpEnv(mdp)
        alphabet = env.available_actions()
        env.reset_counters()
        sul = EnvSUL(env, log_queries=True)
        oracle = RandomWalkEqOracle(alphabet, sul, num_steps=500, reset_prob=0.2, reset_after_cex=True)
        random.seed(4)
        learned, info = run_stochastic_Lstar(alphabet, sul, oracle, target_unambiguity=0.95,
                                             min_rounds=3, max_rounds=6, automaton_type="smm",
                                             strategy="normal", cex_processing=None,
                                             samples_cex_strategy=None, stopping_range_dict="relaxed",
                                             custom_oracle=False, return_data=True, n_c=5,
                                             n_resample=50, print_level=0)
        metrics = stochastic_prediction_metrics(learned, env, episodes=2000, horizon=6, seed=9)
        return {"learned_type": type(learned).__name__, "learned_states": len(learned.states),
                "learning_info": info, "distributional_metrics": metrics}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def main():
    RESULTS.mkdir(exist_ok=True)
    cases = []
    hidden3_env = HiddenAfterThreeEnv("g_hidden3", seed=31, threshold=3)
    fs_env = ParamFSEnv("g_fs", n_files=1, max_write=2, capacity=3, seed=20261214)
    sw_env = ParamSWEEnv("g_swe", deps_needed=1, require_config=True, seed=20261214)
    res_env = ParamResourceEnv("g_res", cap_per_replica=2, initial_replicas=1, max_replicas=3, seed=20261214)
    fs_model = load(A_MODELS, "fs_v1_cap3")
    hidden3_model = load(A_MODELS, "sm_hidden_after_three")
    sw_model = load(A_MODELS, "sw_v1_require_config")
    res_model = load(A_MODELS, "res_v1_cap2")

    # exact models
    cases.append({"name": "exact_hidden_after_three", "model": hidden3_model, "env": hidden3_env,
                  "reference": hidden3_model, "log_env": "sm_hidden_after_three", "kind": "exact"})
    cases.append({"name": "exact_fs_v1", "model": fs_model, "env": fs_env,
                  "reference": fs_model, "log_env": "fs_v1_cap3", "kind": "exact"})
    cases.append({"name": "exact_sw_v1", "model": sw_model, "env": sw_env,
                  "reference": sw_model, "log_env": "sw_v1_require_config", "kind": "exact"})
    cases.append({"name": "exact_res_v1", "model": res_model, "env": res_env,
                  "reference": res_model, "log_env": "res_v1_cap2", "kind": "exact"})
    # underfitted / incorrect hypotheses
    cases.append({"name": "underfit_hidden_after_seven", "model": load(E_MODELS, "hidden_after_seven"),
                  "env": HiddenAfterThreeEnv("g_hidden7", seed=31, threshold=7),
                  "reference": None, "kind": "underfit_hidden_state"})
    cases.append({"name": "underfit_rare_hidden_ten", "model": load(E_MODELS, "rare_hidden_ten"),
                  "env": HiddenAfterThreeEnv("g_hidden10", seed=31, threshold=10),
                  "reference": None, "kind": "underfit_hidden_state"})
    cases.append({"name": "underfit_delayed_effect", "model": load(E_MODELS, "delayed_effect"),
                  "env": DelayedEffectEnv("g_delay", seed=31, delay=3),
                  "reference": None, "kind": "underfit_delayed_effect"})
    cases.append({"name": "underfit_dist_v3_cooldown", "model": load(A_MODELS, "dist_v3_delay3_hidden"),
                  "env": ParamQueueEnv("g_dist", delay=3, queue_cap=2, done_mod=4, hide_cooldown=True, seed=20261214),
                  "reference": None, "kind": "omitted_mechanism"})
    drift_env = PolarityDriftEnv("g_drift", "state_machines", seed=20261214)
    drift_env._apply_drift(); drift_env.reset()
    cases.append({"name": "stale_polarity_model", "model": load(A_MODELS, "sm_polarity_drift"),
                  "env": drift_env, "reference": None, "kind": "stale_after_drift"})
    # incomplete hypotheses derived from exact FS model
    obs_fs = observed_transitions(fs_model, load_query_log("fs_v1_cap3") or [])
    inc10, d10 = drop_transitions(fs_model, 0.10)
    inc50, d50 = drop_transitions(fs_model, 0.50)
    cases.append({"name": "incomplete_fs_drop_10pct", "model": inc10, "env": fs_env,
                  "reference": fs_model, "observed": obs_fs, "defect": d10, "kind": "incomplete_hypothesis"})
    cases.append({"name": "incomplete_fs_drop_50pct", "model": inc50, "env": fs_env,
                  "reference": fs_model, "observed": obs_fs, "defect": d50, "kind": "incomplete_hypothesis"})

    rows = []
    for case in cases:
        model, env = case["model"], case["env"]
        full = audit(model, env, acceptance="complete", reference=case.get("reference"))
        entry = {
            "name": case["name"], "kind": case["kind"], "model_stats": model_stats(model),
            "acceptance_complete": full,
            "introspection": introspection(model),
        }
        observed = case.get("observed")
        if observed is None and case.get("log_env"):
            log = load_query_log(case["log_env"])
            if log is not None:
                observed = observed_transitions(model, log)
                entry["observed_transition_coverage"] = len(observed)
        if observed is not None:
            entry["acceptance_empirical"] = audit(model, env, acceptance="empirical",
                                                  observed=observed, reference=case.get("reference"))
            entry["observed_transitions"] = len(observed)
        if "defect" in case:
            entry["defect"] = case["defect"]
        rows.append(entry)
        fmt = lambda v: f"{v:.5f}" if isinstance(v, float) else str(v)
        print(f"{case['name']:30s} raw={fmt(full['raw_hallucination_rate'])} silent={fmt(full['silent_hallucination_rate'])} "
              f"cov={fmt(full['acceptance_coverage'])} det_recall={fmt(full['detection_recall'])} "
              f"emp_cov={entry.get('acceptance_empirical', {}).get('acceptance_coverage')} "
              f"emp_silent={entry.get('acceptance_empirical', {}).get('silent_hallucination_rate')}", flush=True)
    stoch = stochastic_audit()
    out = {
        "episodes_per_case": EPISODES, "steps_per_episode": STEPS,
        "definitions": {
            "raw_hallucination_rate": "emitted wrong / emitted predictions",
            "silent_hallucination_rate": "accepted wrong / accepted predictions",
            "acceptance_coverage": "accepted / requested predictions",
            "detection_recall": "rejected-would-be-wrong / (rejected-would-be-wrong + accepted-wrong)",
            "empirical_acceptance": "experimental extension: accept only state-action pairs traversed by logged membership queries; not native AALpy",
        },
        "rows": rows,
        "stochastic_distributional_audit": stoch,
    }
    (RESULTS / "test_g_hallucination_audit.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print("stochastic", {k: v for k, v in stoch.items() if k != "learning_info"})


if __name__ == "__main__":
    main()
