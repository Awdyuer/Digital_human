"""Run in the developer environment. No video files or network required."""
import unittest
import numpy as np


class NativeWindows(unittest.TestCase):
    def test_positive_lag_advances_acoustic_center_and_preserves_native_frames(self):
        from sequence18 import pairs
        ids,center=pairs(25,100,2,150,305)
        np.testing.assert_array_equal(np.diff(ids),1)
        self.assertEqual(center[0],round(ids[0]*50/24+4))
        self.assertGreaterEqual(center[0]-20,50)
        self.assertLessEqual(center[-1]+20,200)
        self.assertTrue({2,3}==set(np.diff(center)))

    def test_negative_lag_stays_inside_image_and_audio(self):
        from sequence18 import pairs
        ids,center=pairs(0,300,-5,92,157)
        self.assertGreaterEqual(min(ids),0)
        self.assertLess(max(ids),92)
        self.assertLessEqual(max(center)+20,157)
        self.assertGreaterEqual(min(center)-20,0)

    def test_windows_do_not_span_a_cut_or_share_heldout_frames(self):
        from sequence18 import windows, LENGTH
        self.assertTrue(9<=LENGTH<=15)
        self.assertEqual(windows(10,10+LENGTH-1,False),[])
        self.assertEqual(windows(10,10+LENGTH,False),[10])
        starts=windows(14,116,True)
        self.assertTrue(np.min(np.diff(starts))>=LENGTH)
        self.assertLessEqual(starts[-1]+LENGTH,116)
        self.assertGreater(len(windows(14,116,False)),len(starts))

    def test_alignment_rejects_static_and_estimates_lag(self):
        from sequence18 import agreement
        a=np.random.default_rng(26).normal(size=(240,40))
        self.assertEqual(agreement(a,np.roll(a,-5,axis=0))[0],5)
        self.assertLess(agreement(a,np.ones_like(a))[1],.01)


if __name__=='__main__':
    unittest.main()
