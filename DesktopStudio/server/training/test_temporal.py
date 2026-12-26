"""Exercise actual sequence selection and dynamics without training a network."""
import unittest
import numpy as np

class SequenceTests(unittest.TestCase):
    def test_only_strictly_consecutive_source_frames(self):
        from temporal import windows
        span=dict(start=0,lo=200,hi=260,lag=0)
        indices=windows(span)
        # Rounding 24/25 maps both 12 and 13 to original frame 12.
        self.assertNotIn(210,indices)
        self.assertIn(213,indices)
        self.assertIn(246,indices)
        self.assertTrue(all(210<=i<=246 for i in indices))
        self.assertEqual(len(windows(dict(span,hi=222))),0)
        for i in indices:
            native=np.rint((np.arange(i,i+5)-200)*24/25)
            self.assertEqual(native[-1]-native[0],4)
    def test_nonoverlap_and_lag(self):
        from temporal import windows
        span=dict(start=300,lo=0,hi=75,lag=1)
        ids=windows(span,disjoint=True)
        self.assertGreater(len(ids),3)
        self.assertTrue(np.all(np.diff(ids)>=5))
        for i in ids:
            native=np.rint((np.arange(i,i+5)+299)*24/25)
            self.assertEqual(len(set(native)),5)
    def test_temporal_residual_never_crosses_a_clip(self):
        import torch
        from temporal import motion_error
        seq=torch.tensor([[1.,2.,3.,4.,5.],[10.,9.,8.,7.,6.]]).reshape(2,5,1,1,1)
        target=seq.clone()
        target[1]+=20
        self.assertEqual([float(x) for x in motion_error(seq,target)],[0.,0.])
        seq[0,2]+=1.
        v,a=motion_error(seq,target)
        self.assertAlmostEqual(float(v),.25,places=6)
        self.assertAlmostEqual(float(a),4./6,places=6)

if __name__=='__main__':unittest.main(verbosity=2)
