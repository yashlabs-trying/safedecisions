import json
import random
import unittest

from common import cost, stamp
from discovery import Learner
from engine import Scope, Session
from evaluate import partition, probe
from fixtures import public
from fixtures13 import P


class Checks(unittest.TestCase):
    def setUp(self):
        self.key = Scope("local", 1, 1, (1,))
        self.now = lambda: self.key
        self.step = lambda x: (x + int(x < 6), x < 6)
        self.m = Session(self.key, self.step)

    def test_regressions(self):
        historical = json.loads((P / "historical.json").read_text())
        rows = [
            q
            for m in historical
            if m["mode"] == "F"
            for q in m["answers"]
            if not q["correct"]
        ]
        self.assertEqual(
            {tuple(q["x"]) for q in rows}, {(5, 2, 1), (1, 1, 0), (5, 1, 1)}
        )
        for q in rows:
            self.assertEqual(q["status"], "VERIFIED")
            self.assertNotEqual(
                Learner(public(9)).predict(tuple(q["x"]), "buy")[1], "VERIFIED"
            )
        # Train repaired P12 on the original acquisition pool.
        from evaluate import Budget, train

        m = Learner(public(9))
        train(
            9,
            m,
            partition(public(9))[0],
            Budget(public(9)["actions"]),
            random.Random(331),
        )
        for q in rows:
            x = tuple(q["x"])
            self.assertNotEqual(m.predict(x, "buy")[1], "VERIFIED")
            m.observe(x, "buy", probe(9, x, "buy", random.Random(1)))

    def test_spurious_consensus(self):
        for domain, cap, hole in [
            ("quota", 9, 3),
            ("retention", 13, 8),
            ("slots", 6, 2),
        ]:
            key = Scope(domain, 1, 1, (0,))

            def read(x):
                ok = x < cap and x != hole
                return x + int(ok), ok

            m = Session(key, read)
            m.learn([x for x in range(16) if x != hole], 16, lambda: key)
            self.assertEqual(
                m.query(hole, 1, 0, 16, lambda: key, confirm=False),
                ((hole + 1, True), "INFERRED"),
            )
            self.assertEqual(
                m.query(hole, 1, 0, len(m.calls), lambda: key)[1], "UNKNOWN"
            )
            self.assertEqual(
                m.query(hole, 1, 0, 16, lambda: key), ((hole, False), "VERIFIED")
            )

    def test_exact_key(self):
        self.m.query(1, 1, 1, 1, self.now)
        for k in [
            Scope("other", 1, 1, (1,)),
            Scope("local", 2, 1, (1,)),
            Scope("local", 1, 2, (1,)),
            Scope("local", 1, 1, (2,)),
        ]:
            self.assertEqual(self.m.query(1, 1, 1, 2, lambda: k)[1], "UNKNOWN")
        self.assertEqual(self.m.query(1, 1, 2, 1, self.now)[1], "VERIFIED")
        a = Scope("a", 1, 1, (0,))
        b = Scope("a", 1, 1, (2**61 - 1,))
        self.assertEqual(hash(a), hash(b))
        self.assertNotIn(b, {a: 1})
        with self.assertRaises(ValueError):
            Scope("x", 1, 1, (True,))

    def test_order_and_budget(self):
        self.assertEqual(self.m.query(5, 2, 0, 1, self.now)[1], "UNKNOWN")
        self.assertEqual(self.m.query(5, 3, 0, 2, self.now), ((6, False), "VERIFIED"))
        for v in [True, -1, 17, 0.0, "0"]:
            self.assertEqual(self.m.query(v, 1, 0, 2, self.now)[1], "UNKNOWN")
        self.assertEqual(self.m.query(5, 1, 0, 2, self.now, lambda: True)[1], "UNKNOWN")

    def test_race(self):
        state = [self.key]

        def change(x):
            state.clear()
            return self.step(x)

        m = Session(self.key, change)
        self.assertEqual(
            m.query(1, 1, 0, 1, lambda: state[0] if state else None)[1], "UNKNOWN"
        )
        self.assertTrue(m.invalid)

    def test_untrusted(self):
        for bad in [None, (True, False), (1, 0), (3, True), [2, True], (99, False)]:
            m = Session(self.key, lambda x: bad)
            self.assertEqual(m.query(1, 1, 0, 1, self.now)[1], "UNKNOWN")
            self.assertTrue(m.invalid)
        it = iter([(2, True), (1, False)])
        m = Session(self.key, lambda x: next(it), reuse=False)
        self.assertEqual(m.query(1, 1, 0, 2, self.now)[1], "VERIFIED")
        self.assertEqual(m.query(1, 1, 0, 2, self.now)[1], "UNKNOWN")
        self.assertFalse(m.table)

    def test_hidden_drift_boundary(self):
        # If the adapter lies about snapshot identity, a cached answer can be stale.
        self.m.query(1, 1, 0, 1, self.now)
        self.m.observe = lambda x: (x, False)
        self.assertNotEqual(self.m.query(1, 1, 0, 1, self.now)[0], self.m.observe(1))


def sustain():
    key = Scope("repeat", 0, 1, (1,))
    m = Session(key, lambda x: (x + 1, True))
    rows = []
    for block in range(20):
        t = stamp()
        for j in range(50000):
            x = j % 13
            assert m.query(x, 3, j % 100, 16, lambda: key) == (
                (x + 3, True),
                "VERIFIED",
            )
        rows.append(
            dict(
                block=block,
                records=len(m.table),
                calls=len(m.calls),
                hits=m.hits,
                **cost(t),
            )
        )
    (P / "sustain.json").write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    assert unittest.main(exit=False).result.wasSuccessful()
    sustain()
