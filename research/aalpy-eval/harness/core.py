"""Generic interaction harness, AALpy bridge, budget accounting and evaluation helpers."""
from __future__ import annotations

import contextlib
import json
import random
import signal
import statistics
import time
import tracemalloc
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable

from aalpy.base import SUL
from aalpy.base.SUL import CacheSUL
from aalpy.automata import MealyMachine, MealyState, Mdp, StochasticMealyMachine
from aalpy.learning_algs import run_Lstar, run_KV, run_stochastic_Lstar, run_RPNI
from aalpy.oracles import (
    BreadthFirstExplorationEqOracle,
    CacheBasedEqOracle,
    KWayTransitionCoverageEqOracle,
    PacOracle,
    RandomWalkEqOracle,
    RandomWMethodEqOracle,
    RandomWordEqOracle,
    RandomWpMethodEqOracle,
    StatePrefixEqOracle,
    TransitionFocusOracle,
    WMethodEqOracle,
    WpMethodEqOracle,
)


class BudgetExceeded(Exception):
    pass


class UnsupportedAction(Exception):
    pass


class ExperimentTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise ExperimentTimeout("wall-clock limit exceeded")


@contextlib.contextmanager
def time_limit(seconds: float):
    if seconds is None or seconds <= 0 or not hasattr(signal, "SIGALRM"):
        yield
        return
    old = signal.signal(signal.SIGALRM, _alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, max(0.01, seconds))
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def canonical(obs: Any) -> str:
    """Hashable canonical representation handed to AALpy as an output symbol."""
    return json.dumps(obs, sort_keys=True, separators=(",", ":"), default=str)


class GenericEnvironment:
    """Minimal reset()/available_actions()/step()/observe() interaction surface.

    Subclasses implement _reset_impl and _step_impl.  Ground-truth state is
    never handed to the harness; experiments may inspect ground_truth_state()
    only for grading and hidden-state diagnostics.
    """

    family = "base"

    def __init__(self, name: str, family: str, seed: int = 0,
                 tags: tuple[str, ...] = (), parameters: dict | None = None):
        self.name = name
        self.family = family
        self.seed = seed
        self.tags = tuple(tags)
        self.parameters = dict(parameters or {})
        self.rng = random.Random(seed)
        self.actions = tuple(self._define_actions())
        self.actions_executed = 0
        self.resets = 0
        self.rejected_count = 0
        self._budget: int | None = None
        self._obs: Any = None
        self._trace: list[tuple[str, str]] = []
        self._trace_limit = 0
        self._drift_after: int | None = None
        self._drift_enabled = False
        self._drift_applied = False
        self.reset()

    def _define_actions(self) -> list[str]:
        raise NotImplementedError

    def _reset_impl(self) -> Any:
        raise NotImplementedError

    def _step_impl(self, action: str) -> Any:
        raise NotImplementedError

    def ground_truth_state(self) -> Any:
        return None

    def define_actions(self) -> tuple[str, ...]:
        return self.actions

    def available_actions(self) -> list[str]:
        return list(self.actions)

    def observe(self) -> Any:
        return self._obs

    def reset(self) -> Any:
        self.resets += 1
        self._obs = self._reset_impl()
        return self._obs

    def step(self, action: str) -> Any:
        if action not in self.actions:
            raise UnsupportedAction(f"{action!r} not in available actions of {self.name}")
        if self._budget is not None and self.actions_executed >= self._budget:
            raise BudgetExceeded(f"action budget {self._budget} exhausted on {self.name}")
        self.actions_executed += 1
        self._maybe_drift()
        obs = self._step_impl(action)
        self._obs = obs
        if isinstance(obs, dict) and obs.get("ok") is False:
            self.rejected_count += 1
        if self._trace_limit and len(self._trace) < self._trace_limit:
            self._trace.append((action, canonical(obs)))
        return obs

    def set_budget(self, max_actions: int | None) -> None:
        self._budget = max_actions

    def reset_counters(self) -> None:
        self.actions_executed = 0
        self.resets = 0
        self.rejected_count = 0
        self._trace.clear()
        self._budget = None

    def enable_trace(self, limit: int = 10000) -> None:
        self._trace_limit = limit

    def dump_trace(self) -> list[dict]:
        return [{"action": a, "output": o} for a, o in self._trace]

    def schedule_drift(self, after_actions: int) -> None:
        """Optional experimental hook for drift worlds (not part of the public interface)."""
        self._drift_after = after_actions
        self._drift_enabled = True
        self._drift_applied = False

    def _maybe_drift(self) -> None:
        if self._drift_enabled and not self._drift_applied and self._drift_after is not None:
            if self.actions_executed >= self._drift_after:
                self._drift_applied = True
                self._apply_drift()

    def _apply_drift(self) -> None:
        pass


class EnvSUL(SUL):
    """Maps the generic environment interface onto AALpy's SUL contract.

    pre()    -> reset()
    step()   -> available_actions-bound action execution; returns encoded observation
    post()   -> no-op (documented limitation: cleanup not represented)
    """

    def __init__(self, env: GenericEnvironment, log_queries: bool = True,
                 query_log_limit: int = 5000):
        super().__init__()
        self.env = env
        self.log_queries = log_queries
        self.query_log_limit = query_log_limit
        self.query_log: list[dict] = []
        self.pre_calls = 0

    def pre(self) -> None:
        self.pre_calls += 1
        self.env.reset()

    def post(self) -> None:
        pass

    def step(self, letter: Any) -> Any:
        if letter is None:
            return canonical(self.env.observe())
        obs = self.env.step(letter)
        return canonical(obs)

    def query(self, word: tuple) -> list:
        out = super().query(word)
        if self.log_queries and len(self.query_log) < self.query_log_limit:
            self.query_log.append({"word": list(word), "output": out})
        return out


# ---------------------------------------------------------------- model I/O
def model_to_dict(model: Any) -> dict:
    if isinstance(model, MealyMachine):
        model.compute_prefixes()
        states = []
        index = {s: i for i, s in enumerate(model.states)}
        for s in model.states:
            states.append({
                "id": s.state_id,
                "index": index[s],
                "initial": s is model.initial_state,
                "transitions": {
                    str(a): {"output": s.output_fun[a], "target": index[s.transitions[a]]}
                    for a in s.transitions
                },
            })
        return {"type": "mealy", "states": states}
    if isinstance(model, StochasticMealyMachine):
        index = {s: i for i, s in enumerate(model.states)}
        return {
            "type": "smm",
            "states": [
                {
                    "id": s.state_id,
                    "index": index[s],
                    "initial": s is model.initial_state,
                    "transitions": {
                        str(a): [
                            {"target": index[t], "output": o, "prob": p}
                            for t, o, p in trans
                        ]
                        for a, trans in s.transitions.items()
                    },
                }
                for s in model.states
            ],
        }
    if isinstance(model, Mdp):
        index = {s: i for i, s in enumerate(model.states)}
        return {
            "type": "mdp",
            "states": [
                {
                    "id": s.state_id,
                    "index": index[s],
                    "output": s.output,
                    "initial": s is model.initial_state,
                    "transitions": {
                        str(a): [{"target": index[t], "prob": p} for t, p in trans]
                        for a, trans in s.transitions.items()
                    },
                }
                for s in model.states
            ],
        }
    return {"type": type(model).__name__, "states": []}


def model_from_dict(d: dict) -> MealyMachine:
    states = [MealyState(s["id"]) for s in d["states"]]
    for s, spec in zip(states, d["states"]):
        for a, tr in spec["transitions"].items():
            s.transitions[a] = states[tr["target"]]
            s.output_fun[a] = tr["output"]
    initial = next(states[i] for i, s in enumerate(d["states"]) if s["initial"])
    model = MealyMachine(initial, states)
    model.compute_prefixes()
    return model


def model_stats(model: Any) -> dict:
    return {
        "states": len(model.states),
        "transitions": sum(len(s.transitions) for s in model.states),
        "input_complete": bool(model.is_input_complete()),
    }


def model_alphabet(model: MealyMachine) -> list[str]:
    return list(model.get_input_alphabet())


def walk_model(model: MealyMachine, word: tuple | list) -> list | None:
    model.reset_to_initial()
    out = []
    try:
        for a in word:
            out.append(model.step(a))
    except KeyError:
        return None
    return out


def observed_transitions(model: MealyMachine, query_log: list[dict]) -> set[tuple[int, str]]:
    """State-input pairs exercised by logged membership queries.

    AALpy itself does not maintain a verified/observed/inferred distinction;
    this reconstruction is an experimental extension for the hallucination audit.
    """
    idx = {s: i for i, s in enumerate(model.states)}
    seen: set[tuple[int, str]] = set()
    for rec in query_log:
        model.reset_to_initial()
        for a in rec["word"]:
            seen.add((idx[model.current_state], str(a)))
            try:
                model.step(a)
            except KeyError:
                break
    return seen


# ----------------------------------------------------------- evaluation
def evaluate_model_on_env(model: MealyMachine, env: GenericEnvironment,
                          episodes: int = 100, steps: int = 50, seed: int = 123,
                          observed_set: set[tuple[int, str]] | None = None,
                          acceptance: str = "complete") -> dict:
    """Compare open-loop predictions with independent environment execution."""
    rng = random.Random(seed)
    env.reset_counters()
    idx = {s: i for i, s in enumerate(model.states)}
    alphabet = list(env.available_actions())
    total = correct = accepted = accepted_correct = rejected = unknown = 0
    episode_all_correct = 0
    first_errors: list[int | None] = []
    true_trace_counts = 0
    for _ in range(episodes):
        env.reset()
        model.reset_to_initial()
        ep_ok = True
        first_error = None
        for step in range(steps):
            a = rng.choice(alphabet)
            true_out = canonical(env.step(a))
            true_trace_counts += 1
            try:
                pred = model.step(a)
            except KeyError:
                unknown += 1
                pred = None
            total += 1
            if acceptance == "empirical" and observed_set is not None:
                is_accepted = (idx[model.current_state], str(a)) in observed_set if pred is not None else False
            else:
                is_accepted = pred is not None
            if not is_accepted:
                rejected += 1
                if ep_ok:
                    first_error = step + 1 if pred is None or pred != true_out else first_error
                if pred is None or pred != true_out:
                    ep_ok = False
                continue
            accepted += 1
            if pred == true_out:
                accepted_correct += 1
                correct += 1
            else:
                ep_ok = False
                if first_error is None:
                    first_error = step + 1
            if pred != true_out:
                if first_error is None:
                    first_error = step + 1
        if ep_ok and unknown == 0:
            episode_all_correct += 1
        first_errors.append(first_error)
    return {
        "predicted": total,
        "correct": correct,
        "accuracy": correct / total if total else None,
        "accepted": accepted,
        "accepted_correct": accepted_correct,
        "acceptance_coverage": accepted / total if total else None,
        "rejected": rejected,
        "unknown_transitions": unknown,
        "raw_hallucination_rate": (total - rejected - accepted_correct) / (total - rejected) if (total - rejected) else None,
        "silent_hallucination_rate": (accepted - accepted_correct) / accepted if accepted else None,
        "detection_recall": (rejected / (rejected + (accepted - accepted_correct))) if (rejected + accepted - accepted_correct) else None,
        "complete_trajectory_accuracy": episode_all_correct / episodes if episodes else None,
        "median_first_error_step": statistics.median([x for x in first_errors if x is not None]) if any(x is not None for x in first_errors) else None,
        "episodes_with_no_error": sum(1 for x in first_errors if x is None),
        "episodes": episodes,
        "steps_per_episode": steps,
    }


def trajectory_fidelity(model: MealyMachine, env: GenericEnvironment,
                        horizon: int, seed: int = 7) -> dict:
    """One long open-loop trajectory of `horizon` transitions."""
    rng = random.Random(seed)
    env.reset_counters()
    env.reset()
    model.reset_to_initial()
    alphabet = list(env.available_actions())
    total = correct = 0
    first_error = None
    first_actions = []
    divergences = 0
    for i in range(horizon):
        a = rng.choice(alphabet)
        true_out = canonical(env.step(a))
        try:
            pred = model.step(a)
        except KeyError:
            pred = None
        total += 1
        if pred == true_out:
            correct += 1
        else:
            divergences += 1
            if first_error is None:
                first_error = i + 1
                first_actions = [a]
            if len(first_actions) < 6:
                first_actions.append(a)
    return {
        "horizon": horizon,
        "accuracy": correct / total if total else None,
        "correct": correct,
        "divergences": divergences,
        "first_error_step": first_error,
        "first_error_actions": first_actions,
        "complete_trajectory_correct": first_error is None,
    }


def short_distinguishing_length(model: MealyMachine) -> int | None:
    """Shortest input sequence that distinguishes any two hypothesis states."""
    from collections import deque
    alphabet = model_alphabet(model)
    best = None
    states = model.states
    for i in range(len(states)):
        for j in range(i + 1, len(states)):
            # BFS over pairs of current states
            q = deque([(states[i], states[j], 0)])
            seen = {(id(states[i]), id(states[j]))}
            while q:
                s1, s2, d = q.popleft()
                if best is not None and d >= best:
                    break
                for a in alphabet:
                    if a not in s1.transitions or a not in s2.transitions:
                        continue
                    o1, o2 = s1.output_fun[a], s2.output_fun[a]
                    if o1 != o2:
                        if best is None or d + 1 < best:
                            best = d + 1
                        q.clear()
                        break
                    t1, t2 = s1.transitions[a], s2.transitions[a]
                    key = (id(t1), id(t2))
                    if key not in seen:
                        seen.add(key)
                        q.append((t1, t2, d + 1))
    return best


# --------------------------------------------------- trace collection & passive
def random_traces(env: GenericEnvironment, budget_actions: int, seed: int = 1,
                  reset_prob: float = 0.08, max_trace_len: int = 25,
                  preserve_budget: bool = False) -> tuple[list[dict], dict]:
    """Random exploration under the real-action budget; returns prefix-closed-ready traces."""
    rng = random.Random(seed)
    old_budget = env._budget
    if not preserve_budget:
        env._budget = None
    start_actions = env.actions_executed
    alphabet = list(env.available_actions())
    traces: list[dict] = []
    cur_a: list[str] = []
    cur_o: list[str] = []
    env.reset()
    while env.actions_executed - start_actions < budget_actions:
        if not cur_a or len(cur_a) >= max_trace_len or rng.random() < reset_prob:
            if cur_a:
                traces.append({"inputs": list(cur_a), "outputs": list(cur_o)})
            env.reset()
            cur_a, cur_o = [], []
            if env.actions_executed - start_actions >= budget_actions:
                break
        a = rng.choice(alphabet)
        o = canonical(env.step(a))
        cur_a.append(a)
        cur_o.append(o)
    if cur_a:
        traces.append({"inputs": list(cur_a), "outputs": list(cur_o)})
    env._budget = old_budget
    return traces, {"actions": env.actions_executed - start_actions, "traces": len(traces)}


def traces_to_rpni_data(traces: list[dict]) -> list[tuple[tuple, Any]]:
    # AALpy's Mealy RPNI format is (prefix_inputs, last_output); it reconstructs
    # earlier outputs from prefixes present in the dataset.
    data: list[tuple[tuple, Any]] = []
    for tr in traces:
        words = tr["inputs"]
        outs = tr["outputs"]
        for i in range(1, len(words) + 1):
            data.append((tuple(words[:i]), outs[i - 1]))
    seen = set()
    unique = []
    for item in data:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    return unique


def learn_passive_rpni(traces: list[dict]) -> tuple[MealyMachine | None, dict]:
    data = traces_to_rpni_data(traces)
    if not data:
        return None, {"data_items": 0, "error": "empty data"}
    try:
        model = run_RPNI(data, automaton_type="mealy", algorithm="gsm",
                         input_completeness="self_loop", print_info=False)
    except Exception as e:  # report actual implementation failures
        return None, {"data_items": len(data), "error": f"{type(e).__name__}: {e}"}
    if model is None:
        return None, {"data_items": len(data), "error": "non-deterministic data"}
    return model, {"data_items": len(data)}


# --------------------------------------------------------- learner runner
def run_active_learning(learner: str, env: GenericEnvironment, budget: int,
                        time_budget: float, oracle_kind: str = "state_prefix",
                        seed: int = 1, max_learning_rounds: int | None = 30,
                        samples: list[dict] | None = None,
                        learner_kwargs: dict | None = None,
                        oracle_kwargs: dict | None = None) -> tuple[Any, dict]:
    """Run AALpy active learner under hard real-action and wall-clock budgets.

    Returns (best_model, metrics).  If a budget is exhausted, the last hypothesis
    emitted before the failing round is returned and `aborted` records the reason.
    """
    alphabet = list(env.available_actions())
    env.reset_counters()
    env.set_budget(budget)
    sul = EnvSUL(env, log_queries=True, query_log_limit=20000)
    oracle = make_oracle(oracle_kind, alphabet, sul, seed=seed, **(oracle_kwargs or {}))
    hypotheses: list[Any] = []

    def on_hyp(model, round_no):
        if model is not None:
            hypotheses.append(model)

    rng_state = random.getstate()
    random.seed(seed)
    start = time.perf_counter()
    aborted = None
    model = None
    info = {}
    try:
        with time_limit(time_budget):
            kwargs = dict(print_level=0, return_data=True, on_hypothesis=on_hyp,
                          cache_and_non_det_check=True)
            if learner == "lstar":
                kwargs.update(max_learning_rounds=max_learning_rounds, cex_processing="rs")
                kwargs.update(learner_kwargs or {})
                if samples:
                    kwargs["samples"] = [(tuple(t["inputs"]), tuple(t["outputs"])) for t in samples]
                model, info = run_Lstar(alphabet, sul, oracle, "mealy", **kwargs)
            elif learner == "kv":
                kwargs.update(max_learning_rounds=max_learning_rounds, cex_processing="rs")
                kwargs.update(learner_kwargs or {})
                model, info = run_KV(alphabet, sul, oracle, "mealy", **kwargs)
            elif learner == "lsharp":
                kwargs.update(max_learning_rounds=max_learning_rounds)
                kwargs.update(learner_kwargs or {})
                if samples:
                    kwargs["samples"] = [(tuple(t["inputs"]), tuple(t["outputs"])) for t in samples]
                from aalpy.learning_algs import run_Lsharp
                model, info = run_Lsharp(alphabet, sul, oracle, "mealy", **kwargs)
            elif learner == "adaptive_lsharp":
                from aalpy.learning_algs import run_adaptive_Lsharp
                lk = dict(learner_kwargs or {})
                references = lk.pop("references", [])
                kwargs.update(max_learning_rounds=max_learning_rounds)
                kwargs.update(lk)
                if samples:
                    kwargs["samples"] = [(tuple(t["inputs"]), tuple(t["outputs"])) for t in samples]
                model, info = run_adaptive_Lsharp(alphabet, sul, references, oracle, "mealy", **kwargs)
            else:
                raise ValueError(learner)
    except BudgetExceeded as e:
        aborted = f"budget: {e}"
    except ExperimentTimeout:
        aborted = "time_budget"
    except Exception as e:
        aborted = f"{type(e).__name__}: {e}"
    finally:
        elapsed = time.perf_counter() - start
        random.setstate(rng_state)
    if model is None and hypotheses:
        model = hypotheses[-1]
    if isinstance(info, dict) and "queries_learning" in info:
        queries_learning = info.get("queries_learning")
        steps_learning = info.get("steps_learning")
        cache_saved = info.get("cache_saved")
        rounds = info.get("learning_rounds")
        eq_queries = info.get("queries_eq_oracle")
        eq_steps = info.get("steps_eq_oracle")
    else:
        queries_learning = len(sul.query_log)
        steps_learning = sum(len(q["word"]) for q in sul.query_log)
        cache_saved = sul.num_cached_queries
        rounds = len(hypotheses)
        eq_queries = oracle.num_queries
        eq_steps = oracle.num_steps
    metrics = {
        "learner": learner,
        "oracle": oracle_kind,
        "seed": seed,
        "budget_actions": budget,
        "time_budget": time_budget,
        "aborted": aborted,
        "elapsed_s": elapsed,
        "real_actions": env.actions_executed,
        "real_resets": env.resets,
        "rejected_actions": env.rejected_count,
        "queries_learning": queries_learning,
        "steps_learning": steps_learning,
        "queries_eq_oracle": eq_queries,
        "steps_eq_oracle": eq_steps,
        "cache_saved": cache_saved,
        "learning_rounds": rounds,
        "hypotheses_emitted": len(hypotheses),
        "model": model_stats(model) if model is not None else None,
        "query_log_size": len(sul.query_log),
        "hypothesis_available": model is not None,
    }
    return model, metrics, sul.query_log, hypotheses


# ------------------------------------------------------------ oracle factory
def make_oracle(kind: str, alphabet: list, sul: SUL, seed: int = 1, **kwargs):
    random.seed(seed)
    if kind == "random_walk":
        return RandomWalkEqOracle(alphabet, sul, num_steps=kwargs.get("num_steps", 200),
                                  reset_after_cex=kwargs.get("reset_after_cex", True),
                                  reset_prob=kwargs.get("reset_prob", 0.09))
    if kind == "random_word":
        return RandomWordEqOracle(alphabet, sul, num_walks=kwargs.get("num_walks", 20),
                                  min_walk_len=kwargs.get("min_walk_len", 4),
                                  max_walk_len=kwargs.get("max_walk_len", 16))
    if kind == "w_method":
        return WMethodEqOracle(alphabet, sul, max_number_of_states=kwargs.get("max_states", 6))
    if kind == "wp_method":
        return WpMethodEqOracle(alphabet, sul, max_number_of_states=kwargs.get("max_states", 6))
    if kind == "random_w_method":
        return RandomWMethodEqOracle(alphabet, sul, walks_per_state=kwargs.get("walks_per_state", 5),
                                     walk_len=kwargs.get("walk_len", 8))
    if kind == "random_wp_method":
        return RandomWpMethodEqOracle(alphabet, sul, num_tests=kwargs.get("num_tests", 100),
                                      min_length=kwargs.get("min_length", 2),
                                      expected_length=kwargs.get("expected_length", 6))
    if kind == "state_prefix":
        return StatePrefixEqOracle(alphabet, sul, walks_per_state=kwargs.get("walks_per_state", 3),
                                   walk_len=kwargs.get("walk_len", 8))
    if kind == "transition_focus":
        return TransitionFocusOracle(alphabet, sul, num_random_walks=kwargs.get("num_walks", 30),
                                     walk_len=kwargs.get("walk_len", 12))
    if kind == "breadth_first":
        return BreadthFirstExplorationEqOracle(alphabet, sul, depth=kwargs.get("depth", 3))
    if kind == "pac":
        return PacOracle(alphabet, sul, epsilon=kwargs.get("epsilon", 0.1),
                         delta=kwargs.get("delta", 0.1), min_walk_len=kwargs.get("min_walk_len", 2),
                         max_walk_len=kwargs.get("max_walk_len", 8))
    if kind == "cache_based":
        return CacheBasedEqOracle(alphabet, sul, num_walks=kwargs.get("num_walks", 100),
                                  depth_increase=kwargs.get("depth_increase", 5))
    if kind == "kway":
        return KWayTransitionCoverageEqOracle(alphabet, sul, k=kwargs.get("k", 2),
                                              num_generate_paths=kwargs.get("num_paths", 100),
                                              max_path_len=kwargs.get("max_path_len", 16),
                                              max_number_of_steps=kwargs.get("max_steps", 0),
                                              num_test_upper_bound=kwargs.get("num_upper", 50))
    raise ValueError(f"unknown oracle {kind}")


def conformance_search(model: MealyMachine, env: GenericEnvironment, oracle_kind: str,
                       budget: int, time_budget: float, seed: int = 1,
                       oracle_kwargs: dict | None = None) -> dict:
    """Run an AALpy equivalence oracle against a candidate hypothesis/adapter."""
    alphabet = list(env.available_actions())
    env.reset_counters()
    env.set_budget(budget)
    sul = EnvSUL(env, log_queries=False)
    if oracle_kind == "cache_based":
        sul = CacheSUL(sul)
        # seed cache with a few real traces under the same action budget
        for _ in range(3):
            sul.cache.reset()
            if env.actions_executed + 6 > budget:
                break
            sul.pre()
            for _ in range(6):
                a = random.choice(alphabet)
                out = sul.step(a)
    kwargs = dict(oracle_kwargs or {})
    if oracle_kind in {"random_walk"}:
        kwargs.setdefault("num_steps", budget)
    if oracle_kind in {"w_method", "wp_method"}:
        kwargs.setdefault("max_states", len(model.states) + kwargs.pop("state_slack", 2))
    oracle = make_oracle(oracle_kind, alphabet, sul, seed=seed, **kwargs)
    rng_state = random.getstate()
    random.seed(seed)
    start = time.perf_counter()
    cex = None
    aborted = None
    try:
        with time_limit(time_budget):
            cex = oracle.find_cex(model)
    except BudgetExceeded:
        aborted = "action_budget"
    except ExperimentTimeout:
        aborted = "time_budget"
    except Exception as e:
        aborted = f"{type(e).__name__}: {e}"
    finally:
        elapsed = time.perf_counter() - start
        random.setstate(rng_state)
    return {
        "oracle": oracle_kind,
        "seed": seed,
        "budget_actions": budget,
        "aborted": aborted,
        "counterexample_found": cex is not None,
        "counterexample": list(cex) if cex is not None else None,
        "counterexample_length": len(cex) if cex is not None else None,
        "real_actions": env.actions_executed,
        "real_resets": env.resets,
        "oracle_steps": oracle.num_steps,
        "oracle_resets": oracle.num_queries,
        "elapsed_s": elapsed,
    }


# ------------------------------------------------------------ adapters
def clone_mealy(model: MealyMachine) -> MealyMachine:
    return model_from_dict(model_to_dict(model))


def mutate_adapter_exact(model: MealyMachine, mode: str, index: int = 0) -> tuple[MealyMachine, dict]:
    """Create a deliberately defective behavioral hypothesis from an exact model.

    Modes: missing_effect, wrong_condition, wrong_output, missing_transition.
    The mutation targets a reachable state/action pair selected deterministically.
    """
    clone = clone_mealy(model)
    alphabet = model_alphabet(clone)
    reachable = []
    for s in clone.states:
        for a in alphabet:
            if a in s.transitions and s.transitions[a] is not s:
                reachable.append((s.state_id, a, s.output_fun[a], s.transitions[a].state_id))
    if not reachable:
        for s in clone.states:
            for a in alphabet:
                reachable.append((s.state_id, a, s.output_fun[a], s.transitions[a].state_id))
    sid, a, old_out, _ = reachable[index % len(reachable)]
    state = next(s for s in clone.states if s.state_id == sid)
    if mode == "wrong_condition":
        new_out = old_out.replace('"ok":false', '"ok":true')
        if new_out == old_out:
            new_out = old_out + "|mutated-condition"
    elif mode == "missing_effect":
        new_out = old_out.replace('"ok":true', '"ok":false')
        if new_out == old_out:
            new_out = old_out + "|missing-effect"
    elif mode == "wrong_output":
        new_out = old_out + "|wrong-output"
    elif mode == "missing_transition":
        # route transition to a different target state if possible
        targets = [t for t in clone.states if t is not state.transitions[a]]
        if targets:
            state.transitions[a] = targets[index % len(targets)]
        new_out = old_out
    else:
        raise ValueError(mode)
    state.output_fun[a] = new_out
    return clone, {"state": sid, "action": a, "old_output": old_out, "new_output": new_out,
                   "mutation": mode}


def adapter_from_environment(env: GenericEnvironment, budget: int = 2000,
                            time_budget: float = 3.0, seed: int = 1) -> tuple[MealyMachine | None, dict]:
    """Obtain an exact-enough adapter hypothesis by exhaustive/L* learning in isolation."""
    model, metrics, _, _ = run_active_learning("lstar", env, budget=budget,
                                               time_budget=time_budget,
                                               oracle_kind="state_prefix", seed=seed,
                                               max_learning_rounds=30)
    return model, metrics


# ----------------------------------------------------------- stochastic eval
def stochastic_prediction_metrics(model: Any, env: GenericEnvironment,
                                  episodes: int = 1000, horizon: int = 10,
                                  seed: int = 5) -> dict:
    """Compare empirical output distributions of an SMM/MDP against environment rollouts."""
    rng = random.Random(seed)
    alphabet = list(env.available_actions())
    empirical: dict[str, Counter] = {}
    predicted: dict[str, dict[str, float]] = {}
    for _ in range(episodes):
        env.reset()
        model.reset_to_initial()
        word = []
        hist = []
        for _ in range(horizon):
            a = rng.choice(alphabet)
            o = canonical(env.step(a))
            word.append(a)
            hist.append(o)
            key = "|".join(word)
            empirical.setdefault(key, Counter())[o] += 1
            if key not in predicted:
                probs = stochastic_distribution(model, word)
                if probs is not None:
                    predicted[key] = probs
    # compare distributions on the deepest common keys
    tv = []
    calibration = []
    for key, probs in predicted.items():
        if not empirical.get(key):
            continue
        total = sum(empirical[key].values())
        emp = {k: v / total for k, v in empirical[key].items()}
        keys = set(probs) | set(emp)
        tv.append(0.5 * sum(abs(probs.get(k, 0.0) - emp.get(k, 0.0)) for k in keys))
        for k, p in probs.items():
            calibration.append((p, emp.get(k, 0.0)))
    return {
        "episodes": episodes,
        "horizon": horizon,
        "compared_contexts": len(tv),
        "mean_tv_distance": statistics.mean(tv) if tv else None,
        "median_tv_distance": statistics.median(tv) if tv else None,
        "max_tv_distance": max(tv) if tv else None,
        "mean_abs_calibration_gap": statistics.mean(abs(p - q) for p, q in calibration) if calibration else None,
        "model_type": type(model).__name__,
    }


def stochastic_distribution(model: Any, word: list[str]) -> dict[str, float] | None:
    """Exact output distribution of a word in an SMM (not MDP) by path enumeration."""
    if not isinstance(model, StochasticMealyMachine):
        return None
    dist = {model.initial_state: 1.0}
    out_dist: dict[str, float] = {}
    for a in word:
        nxt: dict[Any, float] = {}
        out_dist = {}
        for state, p_state in dist.items():
            for target, out, p in state.transitions.get(a, []):
                mass = p_state * p
                nxt[target] = nxt.get(target, 0.0) + mass
                out_dist[str(out)] = out_dist.get(str(out), 0.0) + mass
        dist = nxt
        if not dist:
            return {}
    return out_dist


def merge_states(model: MealyMachine, src_index: int, dst_index: int) -> tuple[MealyMachine, dict]:
    """Merge a non-initial hypothesis state into another state (state aliasing)."""
    clone = clone_mealy(model)
    if src_index == dst_index:
        raise ValueError("src and dst must differ")
    if clone.states[src_index] is clone.initial_state:
        raise ValueError("cannot merge away the initial state")
    src = clone.states[src_index]
    dst = clone.states[dst_index]
    incoming = 0
    for st in clone.states:
        for a, target in list(st.transitions.items()):
            if target is src:
                st.transitions[a] = dst
                incoming += 1
    clone.states = [st for st in clone.states if st is not src]
    try:
        clone.compute_prefixes()
    except Exception:
        pass
    return clone, {"merged_state": src.state_id, "into": dst.state_id, "incoming_edges": incoming}
