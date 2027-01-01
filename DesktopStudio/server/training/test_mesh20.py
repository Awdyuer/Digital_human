"""Verify baked tracks on visible and temporarily unmeasurable samples."""
import unittest
from pathlib import Path
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


class TrackChecks(unittest.TestCase):
    def test_short_occlusion_interpolates_depth_but_long_loss_refuses_pack(self):
        import build_faces
        self.assertTrue(hasattr(build_faces,'repair_mesh'),'no 3D track validation')
        m=np.arange(240*32*3,dtype='f').reshape(240,32,3)
        src=m.copy()
        src[63:65]=np.nan
        out=build_faces.repair_mesh(src)
        np.testing.assert_allclose(out,m)
        src[90:103]=np.nan
        with self.assertRaises(ValueError):build_faces.repair_mesh(src)

    def test_arms_and_legacy_takes_include_depth_and_keep_original_face_identity(self):
        from build_faces import ACTIONS
        root=Path(__file__).resolve().parents[2]
        cache=root/'review20'/'mesh'
        self.assertTrue((cache/'meshes.json').is_file(),'no CPU-ready mesh pack')
        for a in ACTIONS:
            arr=np.load(cache/f'mesh{a}.npy',allow_pickle=False)
            anchors=np.load(root/f'review17/tracks/face{a}.npy')
            self.assertEqual(arr.shape,(240,32,3))
            self.assertTrue(np.isfinite(arr).all(),a)
            width=1.54*np.linalg.norm(anchors[:,1]-anchors[:,0],axis=-1)
            d=np.linalg.norm(arr[:,20,:2]-anchors[:,2],axis=1)/width
            self.assertLess(np.percentile(d,98),.05,a)
            # Corners recede behind the centre of the lips on a real face.
            depth=(arr[:,[0,10],2].mean(1)-arr[:,5,2])/width
            self.assertGreater(np.median(depth),.015,a)


if __name__=='__main__':unittest.main()
