import unittest
from pathlib import Path
import json
import numpy as np
from geometry20 import OUT,BASE,groups


class DecoderMeasurements(unittest.TestCase):
    def test_detector_follows_lateral_translation_on_unseen_clip(self):
        # Direct regressors trained on centred crops can simply predict x=0.
        # A shifted tile must move all three target locations, in face units.
        import onnxruntime as ort
        path=OUT/'lip_points.onnx'
        self.assertTrue(path.is_file(),'No deployable 40 point detector yet')
        sess=ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
        x=np.load(BASE/'roi.npy',mmap_mode='r')
        from geometry20 import groups
        indices=groups(json.loads((BASE/'spans.json').read_bytes()))['val']
        def run(im):
            return sess.run(None,{'patch':im.transpose(2,0,1)[None].astype('f')/255.})[0][0]
        errors=[]
        for index in indices[::12]:
            tile=x[index,24:152,16:240].reshape(64,2,112,2,3).mean((1,3))
            a=run(tile)
            b=run(np.roll(tile,4,axis=1))
            self.assertEqual(a.shape,(40,2))
            errors.append((b-a)[[0,5,10]]*256*152/144)
        m=np.median(errors,axis=0)
        np.testing.assert_allclose(m[:,0],np.full(3,8.),atol=1.45)
        np.testing.assert_allclose(m[:,1],np.zeros(3),atol=.8)

    def test_heldout_corners_and_cupid_bow_at_220px(self):
        record=OUT/'detector.json'
        self.assertTrue(record.is_file(),'Missing held-out detector error report')
        data=json.loads(record.read_bytes())
        self.assertLess(data['onnx_max_abs'],.0001)
        for i in [0,4,5,6,10]:
            self.assertLess(data['test']['mae220'][i][0],1.65)
            self.assertLess(data['test']['mae220'][i][1],2.0)
        self.assertEqual(data['split']['M04'],'test')
        self.assertEqual(data['split']['M17'],'test')


if __name__=='__main__':unittest.main()
