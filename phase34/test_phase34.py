import unittest
from phase34.elimination import equivalent, collapse_classes
from phase32.compose import make_candidate
class T(unittest.TestCase):
    def test_duplicate_and_equivalent_collapse(self):
        d1=('compose',1,(0,1,2,3),12,6,2,1,0,0); d2=('compose',1,(0,1,2,3),12,6,2,2,0,0)  # c unused -> equivalent
        m1=make_candidate(d1); m2=make_candidate(d2)
        self.assertTrue(equivalent(m1,m2))
        c=[]; log={}; classes=collapse_classes([(m1,[m1[0]]),(m2,[m2[0]])],log)
        self.assertEqual(len(classes),1); self.assertEqual(log['equivalence_mode'],'proved_pair_bfs')
    def test_different_not_equivalent(self):
        m1=make_candidate(('compose',1,(0,1,2,3),12,6,2,1,0,0)); m2=make_candidate(('compose',1,(0,1,2,3),12,6,2,1,0,1))
        self.assertFalse(equivalent(m1,m2))
if __name__=='__main__': unittest.main()
