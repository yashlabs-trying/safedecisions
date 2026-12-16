import json, unittest
from phase28.bench import worlds
from phase28.discovery import construct_phase28
from phase30.env import IsolatedEnv
from phase30.candidates import FrozenCandidate
from phase30.verifier import verify_fixed, verify_adaptive, build_approvals
from phase30.experiment import _candidate_alts
from phase30.sqlite_test import run_live_sqlite_test

class Phase30Tests(unittest.TestCase):
    def test_stack_regression_bda(self):
        # Historical stack world where a visible-only candidate predicts 3 but SQLite-free env returns 1 on b,d,a.
        w = next(x for x in worlds.suites()["fresh"] if x["family"] == "stack")
        env = IsolatedEnv(w, 100)
        res = construct_phase28(env, "opaque", mode="replay", strict=False, action_budget=84)
        env.closed = True
        self.assertEqual(len(env.edges), 84)
        cand = FrozenCandidate(res.model, env.labels())
        self.assertEqual(cand.trace((), (1, 3, 0)), (2, 2, 3))
        actual = []
        st = tuple(w["init"])
        for a in (1, 3, 0):
            st = worlds.tick(w, st, a); actual.append(st[0])
        self.assertEqual(actual, [2, 2, 1])
        alts = _candidate_alts(res, env.labels(), env.observe_state(env.initial())[0])
        e2 = env.clone(); e2.closed = False
        out = verify_adaptive(e2, cand, alts, 16)
        self.assertEqual(out["verdict"], "REFUTED")
        ce = out["counterexample"]
        self.assertEqual((ce["predicted_value"], ce["observed_value"]), (3, 1))
        self.assertEqual(ce["next_action"], 0)

    def test_sqlite_live_hidden_token(self):
        out = run_live_sqlite_test()
        self.assertEqual(out["verdict"], "REFUTED")
        self.assertTrue(out["collision"]["same_visible"])
        self.assertEqual(out["outcomes"][0]["actual"], [1])
        self.assertEqual(out["outcomes"][1]["actual"], [0])
        self.assertEqual(out["sqlite_final_states"]["A_after_consume"], {"visible_status": 1, "tokens": 0})
        self.assertEqual(out["sqlite_final_states"]["B_after_consume"], {"visible_status": 0, "tokens": 0})

    def test_scoped_policy_and_budget(self):
        w = next(x for x in worlds.suites()["fresh"] if x["family"] == "double")
        env = IsolatedEnv(w, 100); res = construct_phase28(env, "opaque", mode="replay", strict=False, action_budget=84); env.closed=True
        cand = FrozenCandidate(res.model, env.labels())
        e2 = env.clone(); e2.closed=False
        out = verify_adaptive(e2, cand, [], 16); e2.closed=True
        self.assertLessEqual(e2.actions_used(), 100)
        if out["verdict"] == "PASSED_TESTS":
            ap = build_approvals(e2, cand, cand.version, 84)
            exact = cand.rollout_scoped(worlds.W.tapes(w)[0], ap["exact"], "exact")
            gen = cand.rollout_scoped(worlds.W.tapes(w)[0], ap["generalized"], "generalized")
            self.assertLessEqual(len(exact), len(gen))
        # verifier must never exceed remaining 16 actions after 84-learning ledger
        self.assertLessEqual(out["actions_verification"], 16)

if __name__ == "__main__":
    unittest.main()
