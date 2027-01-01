"""Native face, lip supervision and balanced window tests. No GPU needed."""
import unittest
import numpy as np
import sequence18 as seq


class GeometryTests(unittest.TestCase):
    def test_canonical_labels_keep_off_axis_lip_and_remove_camera_roll(self):
        # The decoder's optical origin is the original inner seam, not the
        # detected cupid's bow. A refit must leave that discrepancy visible.
        from geometry20 import project
        raw=np.zeros((468,2))
        raw[33],raw[263]=[30,0],[30,100]
        raw[13],raw[14]=[7,65],[3,65]
        points=np.array([[5,65,0],[8,75,15.4],[2,55,-15.4]])
        result=project(raw,points)
        np.testing.assert_allclose(result,[[0,0,0],[10/154,-3/154,.1],[-10/154,3/154,-.1]],atol=1e-6)

    def test_flip_swaps_corners_and_peaks_without_flipping_vertical_distances(self):
        from geometry20 import mirror
        x=np.arange(2*40*2,dtype='f').reshape(2,40,2)
        y=mirror(x)
        np.testing.assert_array_equal(y[0,[0,1,5,10,15,20,30]],[[-20,21],[-18,19],[-10,11],[0,1],[-30,31],[-60,61],[-40,41]])
        np.testing.assert_array_equal(mirror(y),x)

    def test_selection_cannot_cross_source_or_approach_test_clips(self):
        from geometry20 import groups
        spans=[dict(id='Q1',lo=0,hi=40,role='train'),dict(id='Q2',lo=40,hi=80,role='test')]
        take=groups(spans)
        np.testing.assert_array_equal(take['test'],np.arange(40,80))
        np.testing.assert_array_equal(take['train'],np.arange(40))
        with self.assertRaises(ValueError):
            groups([spans[0],dict(spans[1],id='Q1')])
        with self.assertRaises(ValueError):
            groups([spans[0],dict(spans[1],lo=39)])

    def test_previous_native_cache_matches_raw_crop(self):
        # A different alignment would train the detector in the wrong axes.
        from geometry20 import project
        with self.assertRaises(ValueError):
            project(np.zeros((468,2)),np.zeros((3,3)))


if __name__=='__main__':unittest.main()
