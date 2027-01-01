import unittest
import sys
sys.path.insert(0,"server")
import numpy as np
import cv2 as cv
from lip_fit import sharpen_mouth

class LipDetail(unittest.TestCase):
    def test_flat_regions_are_unchanged(self):
        x=np.full((32,32,3),128.,dtype="f")
        y=sharpen_mouth(x,np.ones((32,32),dtype="f"),.2)
        np.testing.assert_allclose(y,x)

    def test_masked_edge_gets_small_local_contrast(self):
        x=np.full((32,32,3),128.,dtype="f")
        x[:,16:]=160
        y=sharpen_mouth(x,np.ones((32,32),dtype="f"),.16)
        self.assertLess(float(y[:,15].mean()),128.)
        self.assertGreater(float(y[:,16].mean()),160.)
        self.assertLess(float(np.abs(y-x).max()),3.)

    def test_zero_mask_does_not_touch_image(self):
        x=np.random.default_rng(3).uniform(0,255,(32,32,3)).astype("f")
        np.testing.assert_array_equal(sharpen_mouth(x,np.zeros((32,32),dtype="f"),.2),x)

if __name__=="__main__": unittest.main()
