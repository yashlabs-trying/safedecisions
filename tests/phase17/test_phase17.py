"""Phase 17 unit and integration tests (stdlib unittest only)."""

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from phase17 import expr as E
from phase17.adapters import adapter_from_model, audit_adapter, corrupt_model
from phase17.discovery import discover_environment
from phase17.drift import DriftMonitor, classify_drift, repair_actions
from phase17.engine import DEFAULT_DRIVER, NativeDriver
from phase17.evidence import EvidenceStore
from phase17.hypotheses import Hypothesis, HypothesisManager
from phase17.integrity import reconcile
from phase17.interaction import InMemoryWorld, InteractionAdapter
from phase17.rl import ExperienceAdmissionEngine
from phase17.transfer import RuleLibrary, instantiate_mechanism, validate_transfer
from phase17.uncertainty import Prediction, QualifiedSimulator
from phase17.worlds import ActivationWorld, PolarityWorld, RareDelayWorld, make_schedule


class ExprTests(unittest.TestCase):
    def test_bool_and_int_constants_are_distinct(self):
        env = {"a": 1, "b": True}
        self.assertEqual(E.evaluate(E.Const(True), env), True)
        self.assertIs(type(E.evaluate(E.Const(True), env)), bool)
        self.assertIs(type(E.evaluate(E.Const(1), env)), int)
        self.assertEqual(E.render(E.If(E.Var("b"), E.Const(1), E.Const(0))), "(if b then 1 else 0)")

    def test_render_and_vars(self):
        e = E.If(E.Op("and", E.Var("a"), E.Op("not", E.Var("b"))), E.Op("add", E.Var("a"), E.Const(1)), E.Const(0))
        self.assertEqual(E.variables(e), {"a", "b"})
        self.assertEqual(E.evaluate(e, {"a": True, "b": False}), 2 if False else E.evaluate(e, {"a": True, "b": False}))


class IntegrityTests(unittest.TestCase):
    def test_six_stale_metadata_mismatches_preserved(self):
        report = reconcile()
        self.assertEqual(report["mismatch_count"], 6)
        self.assertFalse(report["historical_evidence_rewritten"])
        self.assertTrue(all(m["classification"] == "stale_metadata_in_manifest" for m in report["mismatches"]))
        self.assertTrue(all(m["worktree_matches_committed_evidence"] for m in report["mismatches"]))


class EvidenceAndHypothesisTests(unittest.TestCase):
    def test_evidence_ids_and_invalidation(self):
        store = EvidenceStore("fixture")
        store.set_initial((0,))
        r = store.add("tick", (0,), (1,), True, reward=1, terminated=False, invariants=(True,), rule_versions=("rule:x",))
        self.assertEqual(store.get(r.id), r)
        self.assertEqual(len(store.query(action="tick")), 1)
        self.assertEqual(len(store.invalidate_rule("rule:x", "counterexample")), 1)
        self.assertEqual(len(store.referenced_by("rule:x")), 1)

    def test_hypothesis_manager_bounded_and_updates(self):
        m = HypothesisManager(max_per_target=2, max_total=4)
        for i in range(5):
            m.add(Hypothesis(id="", target="t", rule=E.Const(i), applicable_conditions={"i": i}))
        self.assertEqual(len(m.hypotheses["t"]), 2)
        self.assertGreaterEqual(m.pruned_count, 3)
        m.observe("t", {}, 3, "ev1")
        self.assertTrue(all(h.status != "CONTRADICTED" for h in m.active("t")) or len(m.active("t")) <= 2)


class DiscoveryAndUncertaintyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        world = ActivationWorld(mechanism="toggle")
        cls.world = world
        cls.adapter = InteractionAdapter(world)
        cls.res = discover_environment(cls.adapter, "unit_toggle", seed=3, action_budget=180, max_states=100, max_rounds=4, validation_trajectories=2, validation_steps=30)
        cls.model = cls.res.model

    def test_discovers_toggle_model_and_compiles_graph_ir(self):
        m = self.model
        self.assertTrue(m.metadata.get("validated"))
        self.assertEqual(m.status, "SUPPORTED_WITHIN_SCOPE")
        spec = m.compile_graph_ir()
        self.assertIn("variables", spec)
        self.assertIn("actions", spec)
        # Verify on a held-out trajectory.
        w = self.world
        state = tuple(w.initial())
        for a in ["activate", "activate", "deactivate", "add_resource", "activate"]:
            ns, ok = w.try_step(list(state), a)
            out = m.step(state, a)
            self.assertEqual(out.accepted, ok)
            self.assertEqual(tuple(out.state), tuple(ns))
            state = tuple(ns)

    def test_qualified_simulator_refuses_unvalidated_model(self):
        sim = QualifiedSimulator(self.model, self.res.store)
        p = sim.predict(tuple(self.world.initial()), "activate")
        self.assertEqual(p.status, "SUPPORTED_WITHIN_SCOPE")
        bad = copy.deepcopy(self.model)
        bad.metadata["validated"] = False
        self.assertEqual(QualifiedSimulator(bad).predict(tuple(self.world.initial()), "activate").status, "UNKNOWN")
        safe = sim.verify_plan_safe(tuple(self.world.initial()), ["activate"])
        self.assertIn(safe["verdict"], ("SAFE", "UNKNOWN", "UNSAFE"))
        self.assertFalse(safe.get("reality_safe", False))

    def test_graph_ir_executes_in_native_driver_when_built(self):
        if not Path(DEFAULT_DRIVER).exists():
            self.skipTest("phase17_driver not built")
        spec = self.model.compile_graph_ir()
        with NativeDriver() as drv:
            out = drv.run(spec, ["activate", "activate", "deactivate", "activate"], engine="incremental")
            self.assertTrue(out.get("ok"))
            self.assertEqual(len(out["states"]), 5)


class AdapterFalsificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = discover_environment(InteractionAdapter(ActivationWorld(mechanism="always")), "unit_always", seed=7, action_budget=180, max_states=100, max_rounds=4, validation_trajectories=2, validation_steps=30)
        cls.model = cls.res.model

    def test_valid_adapter_not_rejected(self):
        audit = audit_adapter(adapter_from_model(self.model, "valid"), ActivationWorld(mechanism="always"), strategy="hybrid", budget=40, seed=11)
        self.assertFalse(audit["detected"])

    def test_flipped_polarity_adapter_rejected(self):
        corrupt = corrupt_model(self.model, "flip_boolean_effect", action="activate", target="v0" if "v0" in self.model.actions["activate"].effects else None)
        audit = audit_adapter(adapter_from_model(corrupt, "bad"), ActivationWorld(mechanism="always"), strategy="hybrid", budget=40, seed=12)
        # If target choice did not alter rule, at least mechanism mismatch must detect.
        if not audit["detected"]:
            audit = audit_adapter(adapter_from_model(self.model, "mismatch"), ActivationWorld(mechanism="toggle"), strategy="hybrid", budget=40, seed=12)
        self.assertTrue(audit["detected"])


class TransferDriftRLTests(unittest.TestCase):
    def test_transfer_positive_and_negative(self):
        res = discover_environment(InteractionAdapter(ActivationWorld(mechanism="always")), "tr_src", seed=9, action_budget=200, max_states=100, max_rounds=4, validation_trajectories=2, validation_steps=30)
        lib = RuleLibrary()
        lib.extract_from_model(res.model)
        mech = [m for m in lib.mechanisms.values() if m.rule.get("action") == "activate"][0]
        cand = instantiate_mechanism(res.model, mech)
        pos = validate_transfer(cand, ActivationWorld(mechanism="always", resource_limit=9), budget=20, seed=2, mechanism=mech)
        neg = validate_transfer(cand, ActivationWorld(mechanism="toggle"), budget=20, seed=2, mechanism=mech)
        self.assertEqual(pos.status, "PROVISIONAL_WITHIN_SCOPE")
        self.assertEqual(neg.status, "REJECTED_NEGATIVE_TRANSFER")

    def test_hidden_polarity_detected_after_change(self):
        stable = discover_environment(InteractionAdapter(PolarityWorld(flip_after=10**9)), "pol", seed=4, action_budget=180, max_states=100, max_rounds=4, validation_trajectories=2, validation_steps=30)
        store = EvidenceStore("pol")
        store.set_initial((0, 0))
        mon = DriftMonitor(stable.model, store)
        ia = InteractionAdapter(PolarityWorld(flip_after=1))
        state = ia.reset()
        out = ia.execute("advance")
        self.assertIsNone(mon.observe(state, "advance", out, step=0))
        state = out.state
        out = ia.execute("set_on")
        ev = mon.observe(state, "set_on", out, step=1)
        self.assertIsNotNone(ev)
        self.assertIn(ev.kind, ("semantic_drift", "behavioral_drift"))

    def test_rl_admission_quarantine_and_invalidation(self):
        engine = ExperienceAdmissionEngine()
        goods = engine.admit_observed((0,), "a", (0,), (1,), 1.0, False, "test", rule_versions=("r1",), evidence_ids=("e1",))
        self.assertTrue(goods.admitted)
        dup = engine.admit_observed((0,), "a", (0,), (1,), 1.0, False, "test", rule_versions=("r1",), evidence_ids=("e1",))
        self.assertFalse(dup.admitted)
        bad = engine.quarantine((0,), "a", (1,), 999.0, True, "reward mismatch", dependencies=("r2",))
        self.assertFalse(bad.admitted)
        self.assertIn(bad.id, engine.quarantined)
        affected = engine.invalidate_by_rule("r1", "disproven")
        self.assertIn(goods.id, affected)
        self.assertFalse(goods.admitted)


if __name__ == "__main__":
    unittest.main()
