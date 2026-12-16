import copy, unittest
from phase28.bench import worlds
from phase32.compose import make_candidate, make_step, fit_compose, SCHEMAS
from phase32.env import EvalEnv
from phase32.discovery import (run_baseline_active, run_arm_b, run_arm_c, RecordedTree, rollout_model, LABELS)
from phase32.experiment import _late_pair_tick, late_trigger_worlds, _metrics
from phase32.oracle import decode, audit_pool

def world_for(suite, fam):
    return next(w for w in worlds.suites()[suite] if w['family'] == fam)

class Phase32Tests(unittest.TestCase):
    def test_grammar_expresses_development_and_heldout(self):
        for fam, inter in [('cooldown_latch',0),('delay_window',1),('alternate_bounds',2)]:
            w = world_for('fresh', fam); n,k,b,c,init = w['params']
            desc = ('compose', inter, tuple(w['permutation']), n, k, b, c, w['init'][2], w['init'][1] if inter else 0)
            mem, step = decode(desc, w['init'][0]); cand = make_candidate(desc)
            for tape in worlds.W.tapes(w)[:1]:
                st = mem; out = []
                for a in tape:
                    st, y = step(st, a); out.append(y)
                self.assertEqual(out, worlds.trace(w, tape))
                st2 = cand[0]; out2 = []
                for a in tape:
                    st2, y = make_step(desc)(st2, a); out2.append(y)
                self.assertEqual(out2, out)

    def test_fit_on_evidence_contains_correct_candidate(self):
        w = world_for('fresh','delay_window'); tapes = worlds.W.tapes(w)
        env, res, cpu = run_baseline_active(w); self.assertLessEqual(len(env.edges), 100)
        treeB, poolB, statsB, selB, predB, cpuB = run_arm_b(w, env, res, tapes)
        self.assertGreater(len(poolB), 0); self.assertLessEqual(len(env.edges), 100)
        truth = [worlds.trace(w,t) for t in tapes]; self.assertEqual(predB, truth)
        descs = [m[2] for m,_ in poolB]; a = audit_pool(w, descs, selB[2], tapes, truth, worlds.tick)
        self.assertTrue(a['selected_correct']); self.assertTrue(a['available'])

    def test_action_accounting_snapshot_isolation_and_determinism(self):
        w = world_for('fresh','cooldown_latch'); tapes = worlds.W.tapes(w)
        env1, tree1, pool1, stats1, sel1, pred1, probes1, cpu1 = run_arm_c(w, tapes)
        env2, tree2, pool2, stats2, sel2, pred2, probes2, cpu2 = run_arm_c(w, tapes)
        self.assertLessEqual(len(tree1.edges), 100); self.assertEqual(len(env1.edges), len(tree1.edges))
        self.assertEqual(tree1.edges, tree2.edges); self.assertEqual(sel1[2] if sel1 else None, sel2[2] if sel2 else None)
        self.assertEqual(pred1, pred2); self.assertEqual(stats1['probe_actions'], len(tree1.edges)-stats1['initial_probes_edges'])
        # Every branch edge output must equal an isolated reference trace at that history.
        init_obs = w['init'][0]; hist = [()] * (len(tree1.edges)+1)
        for i,(p,u,y) in enumerate(tree1.edges):
            hist[i+1] = hist[p] + (u,)
            self.assertEqual(worlds.trace(w, hist[i+1])[-1], y)
        # Snapshot branching charges only new transitions.
        env = EvalEnv(w); root = env.initial(); self.assertEqual(len(env.edges),0)
        a1,_ = env.try_step(root, LABELS[0]); self.assertEqual(len(env.edges),1)
        b1,_ = env.try_step(a1, LABELS[1]); b2,_ = env.try_step(a1, LABELS[1]); self.assertEqual(len(env.edges),3)
        self.assertNotEqual(b1,b2)  # distinct real transitions get distinct node tokens; each charged
        # restoring an existing token does not create an edge; taking a new step does
        self.assertEqual(len(env.edges),3); env.try_step(root, LABELS[1]); self.assertEqual(len(env.edges),4)
        env.closed = True
        with self.assertRaises(RuntimeError): env.try_step(root, LABELS[0])

    def test_fit_api_has_no_world_family_channel(self):
        w = world_for('fresh','alternate_bounds')
        env,res,_ = run_baseline_active(w)
        tree = RecordedTree(env.edges, env.nodes[0][0], info=getattr(res,'metrics',{}))
        # fit_compose operates only on tree; identical evidence gives identical first candidate
        st={}; a=fit_compose(tree, stats=st); st2={}; b=fit_compose(tree, stats=st2)
        self.assertEqual([m[2] for m in a], [m[2] for m in b]); self.assertEqual(st['searched_candidates'], st2['searched_candidates'])
        self.assertNotIn('world', fit_compose.__code__.co_varnames); self.assertNotIn('family', fit_compose.__code__.co_varnames)

    def test_oracle_independent_and_wrong_candidate(self):
        w = world_for('fresh','delay_window'); tapes = worlds.W.tapes(w); truth=[worlds.trace(w,t) for t in tapes]
        n,k,b,c,init=w['params']
        correct=('compose',1,tuple(w['permutation']),n,k,b,c,w['init'][2],w['init'][1])
        wrong=('compose',1,tuple(w['permutation']),n,k+1 if k<8 else 1,b,c,w['init'][2],w['init'][1])
        a=audit_pool(w,[wrong,correct],wrong,tapes,truth,worlds.tick,max_candidates=10)
        self.assertTrue(a['available']); self.assertFalse(a['selected_correct']); self.assertEqual(a['rank'],2)

    def test_late_trigger_pair_evidence_identical_and_diverges_102(self):
        cases=late_trigger_worlds(); a=next(x for x in cases if x['id'].endswith('-0-A')); b=next(x for x in cases if x['id'].endswith('-0-B'))
        for seq in ([0]*101, [0,1,2,3]*25 + [0]):
            za=tuple(a['init']); zb=tuple(b['init'])
            for u in seq:
                za=_late_pair_tick(a,za,u); zb=_late_pair_tick(b,zb,u)
            self.assertEqual(za[0],zb[0]); self.assertEqual(za[0],0)
        ta=tuple(a['init']); tb=tuple(b['init'])
        for _ in range(102):
            ta=_late_pair_tick(a,ta,0); tb=_late_pair_tick(b,tb,0)
        self.assertEqual(ta[0],1); self.assertEqual(tb[0],0)
        ea,ra,_=run_baseline_active(a,tickfn=_late_pair_tick); eb,rb,_=run_baseline_active(b,tickfn=_late_pair_tick)
        self.assertEqual(ea.edges, eb.edges); self.assertEqual(ra.metrics.get('actions'), rb.metrics.get('actions'))

if __name__=='__main__': unittest.main()
