"""Regression tests for the public integration and its prediction boundary."""
import unittest
from unittest.mock import patch

from phase17.interaction import GenericEnvironment
from phase26.dual_common import obs_trace
from phase27.bench.run import BlackBox, HERE, LABELS, worlds
from phase27.discovery import construct_phase27
from phase27.export import to_phase17


class Cycle(GenericEnvironment):
    def __init__(self):
        self.calls = 0

    def labels(self):
        return ["advance", "skip", "undo", "clear"]

    def initial(self):
        return (0,)

    def try_step(self, state, label):
        self.calls += 1
        x = state[0]
        return ((x + [1, 2, -1, -x][self.labels().index(label)]) % 7,), True


class DiscoveryTests(unittest.TestCase):
    def test_evidence_and_open_loop(self):
        env = Cycle()
        d = construct_phase27(env, "cycle")
        self.assertEqual(d.status, "PROVISIONAL")
        self.assertEqual(len(d.evidence.records), 100)
        for i, (record, parent) in enumerate(zip(d.evidence.records, d.metrics["parents"])):
            self.assertLessEqual(parent, i)
            self.assertEqual(record.dependencies, (d.evidence.records[parent-1].id,) if parent else ())
        labels = env.labels() * 250
        self.assertEqual(list(d.rollout(labels)), [1, 3, 2, 0] * 250)
        self.assertEqual(env.calls, 100)
        self.assertFalse(d.predict(d.model.initial, "unseen").emitted)

    def test_phase26_trace_and_graph_translation(self):
        env = Cycle()
        d = construct_phase27(env, "cycle")
        trace = obs_trace(d.model, env.labels(), 1)
        self.assertEqual([e[1][0] for e in trace], [1, 3, 2, 0])
        with self.assertRaisesRegex(ValueError, "reachable_state_limit"):
            to_phase17(d, max_states=3)
        compiled = to_phase17(d)
        self.assertEqual(compiled.status, "PROVISIONAL")
        self.assertEqual(len(compiled.compile_graph_ir()["actions"]), 4)
        self.assertEqual(obs_trace(compiled, env.labels() * 100, 1),
                         obs_trace(d.model, env.labels() * 100, 1))

    def test_budget(self):
        for budget in (0, 82, 83, 91, 100):
            env = Cycle()
            d = construct_phase27(env, "cycle", action_budget=budget)
            self.assertEqual(env.calls, budget if budget >= 83 else 0)
            self.assertEqual(d.metrics["actions"], env.calls)
        for value in (-1, 101, True):
            with self.assertRaises(ValueError):
                construct_phase27(Cycle(), "cycle", action_budget=value)

    def test_unknown_inputs(self):
        for name, fn in (("labels", lambda: ["x"] * 4),
                         ("observe_state", lambda state: (0, 1)),
                         ("observe_state", lambda state: (0.25,)),
                         ("reward", lambda state: 1),
                         ("terminated", lambda state: True),
                         ("invariants", lambda state: (True,)),
                         ("try_step", lambda state, label: (state, False))):
            with self.subTest(name=name):
                env = Cycle()
                setattr(env, name, fn)
                d = construct_phase27(env, "other")
                self.assertEqual(d.status, "UNKNOWN")
                self.assertFalse(d.gate.predict((), "x").emitted)
                self.assertEqual(list(d.rollout(["x"])), [])
                with self.assertRaises(ValueError):
                    to_phase17(d)
        env = Cycle()
        env.capabilities = {}
        self.assertEqual(construct_phase27(env, "other").reason, "snapshots_required")

    def test_agreement_is_checked_at_each_step(self):
        # Same first prediction, then different memories make the models diverge.
        a = (0, lambda s, u: (s + 1, int(s >= 1)), "a")
        b = (0, lambda s, u: (s + 1, int(s >= 2)), "b")
        with patch("phase27.discovery.search", return_value=(a, b)):
            d = construct_phase27(Cycle(), "cycle")
            self.assertEqual(list(d.rollout(["advance"] * 5)), [0])
            with self.assertRaisesRegex(ValueError, "candidate_disagreement"):
                to_phase17(d)
            d = construct_phase27(Cycle(), "cycle", strict=False)
            self.assertEqual(list(d.rollout(["advance"] * 2)), [0, 1])

    def test_truncation_abstains(self):
        def capped(tree, *_):
            tree.info["truncated"] = 1
            return ((0, lambda s, a: (s, 0), "constant"),)
        with patch("phase27.discovery.search", side_effect=capped):
            d = construct_phase27(Cycle(), "cycle")
            self.assertEqual(d.reason, "search_truncated")

    def test_finite_specialist(self):
        class Toggle(Cycle):
            def try_step(self, state, label):
                return (state[0] ^ int(label == "advance"),), True
        d = construct_phase27(Toggle(), "toggle", family="finite")
        self.assertEqual(list(d.rollout(["advance"] * 80)), [1, 0] * 40)

    def test_hidden_register(self):
        w = next(x for x in worlds.read(HERE / "fixed.json") if x["family"] == "clock")
        box = BlackBox(w)
        d = construct_phase27(box, "clock", family="register", strict=False)
        self.assertGreater(d.metrics["reg_count"], 0)
        self.assertEqual(d.status, "PROVISIONAL")
        self.assertTrue(all(len(r.before) == len(r.after) == 1 for r in d.evidence.records))
        box.closed = True
        for seq in worlds.tapes(w):
            self.assertEqual(list(d.rollout(LABELS[u] for u in seq)), worlds.trace(w, seq))

    def test_unreachable_late_trigger(self):
        # Indistinguishable under any <=100-action query, even with snapshots.
        items = [x for x in worlds.read(HERE / "fixed.json") if x["level"] == 5]
        w = items[0]
        other = next(x for x in items if x["tape"] == w["tape"] and x["id"] != w["id"])
        a, b = BlackBox(w), BlackBox(other)
        for box in (a, b):
            construct_phase27(box, "opaque")
        self.assertEqual(a.edges, b.edges)
        actions = [w["permutation"].index(0)] * 220
        self.assertNotEqual(worlds.trace(w, actions), worlds.trace(other, actions))


if __name__ == "__main__":
    unittest.main()
