import json, unittest
from phase28.bench import worlds
from phase28.discovery import construct_phase28
from phase31.env31 import Phase31Env
from phase30.candidates import FrozenCandidate
from phase31.verifier import verify_sequential
from phase31.experiment import _candidate_alts
from phase31.claims import build_claims, rollout_claims, exact_claims, rollout_exact_claims, claim_run_id
from phase31.sqlite_deferred import run_sqlite_deferred_test
from phase31.fresh_worlds import tick31, phase31_fresh_worlds

class Phase31Tests(unittest.TestCase):
    def test_sqlite_immediate_agrees_later_refutes(self):
        out = run_sqlite_deferred_test()
        self.assertTrue(out["immediate_stage"]["immediate_outputs_agree"])
        self.assertEqual(out["immediate_stage"]["actual_a"], [0]); self.assertEqual(out["immediate_stage"]["actual_b"], [0])
        self.assertTrue(out["later_confirm"]["later_action_exposes_hidden_difference"])
        self.assertEqual(out["later_confirm"]["actual_a"], [1]); self.assertEqual(out["later_confirm"]["actual_b"], [0])

    def test_stack_bda_regression(self):
        w = next(x for x in worlds.suites()["fresh"] if x["family"] == "stack" and x["id"] == "b9f9b6232d8a8658053e")
        env = Phase31Env(w, 100); res = construct_phase28(env, "opaque", mode="replay", strict=False, action_budget=84); env.closed = True
        cand = FrozenCandidate(res.model, env.labels())
        self.assertEqual(cand.trace((), (1, 3, 0)), (2, 2, 3)); self.assertEqual(worlds.trace(w, [1, 3, 0]), [2, 2, 1])
        alts = _candidate_alts(res, env.labels(), env.observe_state(env.initial())[0])
        e2 = env.clone(); e2.closed = False
        out = verify_sequential(e2, cand, alts, 16)
        self.assertEqual(out["verdict"], "REFUTED")
        ce = out["counterexample"]
        self.assertNotEqual(ce["predicted_value"], ce["observed_value"])
        self.assertIn(ce["next_action"], range(4))

    def test_sequential_and_claim_budget(self):
        w = next(x for x in worlds.suites()["fresh"] if x["family"] == "double")
        env = Phase31Env(w, 100); res = construct_phase28(env, "opaque", mode="replay", strict=False, action_budget=84); env.closed = True
        cand = FrozenCandidate(res.model, env.labels())
        e2 = env.clone(); e2.closed = False; out = verify_sequential(e2, cand, [], 16); e2.closed = True
        self.assertLessEqual(e2.actions_used(), 100); self.assertLessEqual(out["actions_verification"], 16)
        if out["verdict"] == "PASSED_TESTS":
            rid = claim_run_id(e2, e2.observe_state(e2.initial())[0])
            cs = build_claims(e2, cand, cand.version, rid, kinds=("state",), min_support=1, learning_edges=84)
            self.assertGreater(len(cs["claims"]), 0)
            pstate = rollout_claims(cand, worlds.W.tapes(w)[0], cs, ("state",))
            pexact = rollout_exact_claims(cand, worlds.W.tapes(w)[0], exact_claims(e2, cand, cand.version, rid, 84))
            self.assertGreaterEqual(len(pstate), len(pexact))
            self.assertLessEqual(pstate, cand.rollout(worlds.W.tapes(w)[0]))

    def test_claim_policy_default(self):
        from phase31.experiment import CLAIM_POLICY_DEFAULT, CLAIM_MIN_SUPPORT_DEFAULT
        self.assertEqual(CLAIM_POLICY_DEFAULT, "state"); self.assertEqual(CLAIM_MIN_SUPPORT_DEFAULT, 1)

    def test_new_family_tick(self):
        from phase28.bench import worlds as W
        fresh, fams = phase31_fresh_worlds("test-phase31-seed", avoid=[])
        self.assertEqual(len(fresh), 420); self.assertEqual(len(fams), 40)
        self.assertEqual(set(w["family"] for w in fams), {"token_ledger", "residue_gate"})
        w = fams[0]; st = tuple(w["init"]); out = tick31(w, st, 0); self.assertEqual(len(out), 3)

if __name__ == "__main__": unittest.main()
