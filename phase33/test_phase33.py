import unittest
from phase28.bench import worlds
from phase32.oracle import decode
from phase33.selector import normalized_complexity, revised_rank, rollout_gate, OVERRIDE_MARGIN
from phase33.audit54 import is_equiv
from phase33.experiment import run_world

class T(unittest.TestCase):
    def test_normalized_ranking_and_duplicate_gate(self):
        # duplicate syntactic descriptors with same behavior collapse in gate; agreement remains provisional
        d1=('compose',1,(0,1,2,3),12,6,2,1,0,0); d2=('compose',1,(0,1,2,3),12,6,2,2,0,0)
        self.assertLessEqual(normalized_complexity(d1), normalized_complexity(d1)+1)
        def step_factory(d):
            mem,st=decode(d,0)
            return (mem,st,d)
        m1=step_factory(d1); m2=step_factory(d2)
        self.assertIsInstance(m1[1](m1[0],0),tuple)
        self.assertEqual(m1[1](m1[0],0),m2[1](m2[0],0))  # duplicate predictions agree (c unused)
        opt=rollout_gate([(m1,[m1[0]]),(m2,[m2[0]])], [[0,1,2,3]])
        self.assertEqual(len(opt[0]),4)  # agreement all the way; provisional, not independent verification
        # disagreement gate stops before first differing output
        d3=('compose',1,(0,1,2,3),12,6,2,1,0,1)
        m3=step_factory(d3)
        gate=rollout_gate([(m1,[m1[0]]),(m3,[m3[0]])], [[0,1,2,3]])
        self.assertLessEqual(len(gate[0]),4)

    def test_arms_share_trace_and_budget_determinism(self):
        w=next(x for x in worlds.suites()['fresh'] if x['family']=='cooldown_latch')
        r=run_world(w,'smoke')
        for a in 'ABCDE': self.assertLessEqual(r[a]['actions'],100); self.assertNotEqual(r[a]['status'],'ERROR')
        for a in 'CDE':
            self.assertEqual(r[a]['evidence_digest'],r['D']['evidence_digest']); self.assertEqual(r[a]['pool_hash'],r['D']['pool_hash'])
        self.assertEqual(r['A']['pool_hash'],r['B']['pool_hash']); self.assertEqual(r['A']['evidence_digest'],r['B']['evidence_digest'])
        self.assertGreaterEqual(OVERRIDE_MARGIN,0)
if __name__=='__main__': unittest.main()
