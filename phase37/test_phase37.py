import unittest
from phase37.fixtures import run_all
from phase37.grid import GridObservation, GridAction, MASKED, UNKNOWN, EMPTY
from phase37.learner import GridLearner
class T(unittest.TestCase):
    def test_synthetic_qualification(self):
        out=run_all(); self.assertEqual(out['totals']['passed'],out['totals']['cases'])
        for k in ('board','movement','click','masked','ambiguous','scalar_regression'): self.assertEqual(out[k]['passed'],out[k]['cases'],k)
    def test_masked_unknown_sentinel_distinction(self):
        g=GridObservation.from_rows([[EMPTY,MASKED],[UNKNOWN,EMPTY]])
        self.assertEqual(g.cell(0,0),EMPTY); self.assertEqual(g.cell(0,1),MASKED); self.assertEqual(g.cell(1,0),UNKNOWN)
    def test_click_bounds(self):
        g=GridObservation.from_rows([[EMPTY,EMPTY],[EMPTY,EMPTY]])
        with self.assertRaises(ValueError): GridAction.click(2,0).validate(g)
if __name__=='__main__': unittest.main()
