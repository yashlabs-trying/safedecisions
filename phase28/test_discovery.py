"""Public boundary and regression checks for Phase 28."""
import unittest
from unittest.mock import patch

from phase17.interaction import GenericEnvironment
from phase26.dual_common import obs_trace
from phase27.bench.run import BlackBox, HERE, LABELS, worlds
from phase27.discovery import construct_phase27
from phase27.export import to_phase17

from .discovery import construct_phase28


class Periodic(GenericEnvironment):
    def __init__(self):
        self.calls = 0

    def labels(self):
        return ["advance", "reset3", "reset4", "reset5"]

    def initial(self):
        return (5, 0)

    def observe_state(self, state):
        return (state[0],)

    def try_step(self, state, label):
        self.calls += 1
        value, phase = state
        if label == "advance":
            phase = (phase + 1) % 3
            return (2 * value if not phase else value + 1, phase), True
        return (int(label[-1]), phase), True


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixed = worlds.read(HERE / "fixed.json")

    def world(self, family):
        return next(w for w in self.fixed if w["family"] == family)

    def test_inferred_period(self):
        self.assertEqual(construct_phase27(Periodic(), "demo").status, "UNKNOWN")
        for mode in ("replay", "active"):
            env = Periodic()
            result = construct_phase28(env, "demo", mode=mode)
            self.assertEqual(result.status, "PROVISIONAL")
            self.assertEqual(result.model.descriptor[:2], ("period", 3))
            self.assertEqual(list(result.rollout(["advance"] * 9)), [6, 7, 14, 15, 16, 32, 33, 34, 68])
            self.assertEqual(env.calls, 100)
            self.assertEqual(len(result.evidence.records), 100)
            self.assertTrue(all(len(r.before) == len(r.after) == 1 for r in result.evidence.records))
            for record, parent in zip(result.evidence.records, result.metrics["parents"]):
                parents = (result.evidence.records[parent-1].id,) if parent else ()
                self.assertEqual(record.dependencies, parents)

    def test_replay_preserves_prior(self):
        for family in ("modular", "stock", "threshold", "clock"):
            a = BlackBox(self.world(family))
            b = BlackBox(a.world)
            old = construct_phase27(a, "prior", strict=False)
            new = construct_phase28(b, "expanded", strict=False)
            self.assertEqual(a.edges, b.edges)
            self.assertEqual(old.metrics["survivors"], new.metrics["phase27_survivors"])
            if old.model:
                self.assertIn(old.model.descriptor, new.candidates)
            self.assertEqual(new.metrics["actions"], 100)

    def test_queue_and_latch(self):
        for family in ("fifo", "latch"):
            box = BlackBox(self.world(family))
            result = construct_phase28(box, "opaque", mode="active", strict=False)
            box.closed = True
            for seq in worlds.tapes(box.world):
                self.assertEqual(list(result.rollout(LABELS[a] for a in seq)),
                                 worlds.trace(box.world, seq))

    def test_budget_and_snapshot_contract(self):
        for mode in ("replay", "active"):
            for limit in (0, 82, 83, 93, 100):
                env = Periodic()
                result = construct_phase28(env, "demo", mode=mode, action_budget=limit)
                self.assertEqual(env.calls, limit if limit >= 83 else 0)
                self.assertEqual(result.metrics["actions"], env.calls)
        for kwargs in ({"mode": "typo"}, {"strict": 0}, {"action_budget": -1},
                       {"action_budget": 101}, {"action_budget": True}):
            with self.assertRaises(ValueError):
                construct_phase28(Periodic(), "demo", **kwargs)
        env = Periodic()
        env.capabilities = {}
        self.assertEqual(construct_phase28(env, "demo").reason, "snapshots_required")

    def test_unsupported(self):
        for attr, replacement in [
            ("labels", lambda: ["a"] * 4),
            ("observe_state", lambda s: (1, 2)),
            ("reward", lambda s: 1),
            ("terminated", lambda s: True),
            ("invariants", lambda s: (True,)),
            ("try_step", lambda s, a: (s, False)),
        ]:
            with self.subTest(attr=attr):
                env = Periodic()
                setattr(env, attr, replacement)
                result = construct_phase28(env, "bad")
                self.assertEqual(result.status, "UNKNOWN")
                self.assertFalse(result.gate.predict((), "advance").emitted)
                self.assertEqual(list(result.rollout(["advance"])), [])
                with self.assertRaises(ValueError):
                    to_phase17(result)

    def test_strict_gate(self):
        a = (0, lambda s, u: (s+1, int(s >= 1)), "a")
        b = (0, lambda s, u: (s+1, int(s >= 2)), "b")
        with patch("phase28.discovery.search.replay", return_value=(a, b)):
            result = construct_phase28(Periodic(), "opaque")
            self.assertEqual(list(result.rollout(["advance"] * 4)), [0])
            with self.assertRaisesRegex(ValueError, "candidate_disagreement"):
                to_phase17(result)

    def test_incomplete_search(self):
        def limited(tree):
            tree.info["incomplete"] = True
            return ((0, lambda s, u: (s, 1), "partial"),)

        with patch("phase28.discovery.search.replay", side_effect=limited):
            self.assertEqual(construct_phase28(Periodic(), "demo").reason, "search_truncated")
            self.assertEqual(construct_phase28(Periodic(), "demo", strict=False).status, "PROVISIONAL")

    def test_phase17_export_and_phase26_trace(self):
        result = construct_phase28(BlackBox(self.world("modular")), "demo")
        compiled = to_phase17(result)
        self.assertEqual(compiled.status, "PROVISIONAL")
        self.assertEqual(len(compiled.compile_graph_ir()["actions"]), 4)
        self.assertEqual(obs_trace(result.model, LABELS * 100, 1),
                         obs_trace(compiled, LABELS * 100, 1))
        with self.assertRaisesRegex(ValueError, "reachable_state_limit"):
            to_phase17(result, max_states=2)


if __name__ == "__main__":
    unittest.main()
