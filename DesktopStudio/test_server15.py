"""Natural speech controls and existing server behavior, without network calls."""
import os
import unittest
os.environ.setdefault('STUDIO_TEST_BUILD','ServerV15')
from test_server14 import (FloorShots,MatteAndStage,SpeechAndCues,BatchManagement,
                            Directing,Replacements,ContactAndExpression,Take,ROOT,config,Scene)
import numpy as np
from phonetics import rest_curve, transcribe, predict, cue_plan
from natural import NaturalMouth,jaw_warp,visual
from lips import LipBlend,occlude
from engine import A,load_image

class NaturalSpeech(unittest.TestCase):
    def test_pause_and_consonants(self):
        level=np.full(123,.08,'f')
        level[2:7]=0
        level[37:60]=0
        level[89:]=0
        track=rest_curve(level)
        self.assertEqual(track[:20].max(),0)
        # A 230 ms break now reserves 150 ms for each ramp, partly
        # overlapping the adjacent speech. Check the full neutral plateau
        # and its monotonic flanks at both possible 50 Hz sample phases.
        np.testing.assert_array_equal(np.flatnonzero(track[:65]==1),np.arange(46,52))
        self.assertTrue(np.all(np.diff(track[24:49])>=0))
        self.assertTrue(np.all(np.diff(track[49:72])<=0))
        for phase in (0,1):
            self.assertLess(np.max(np.abs(np.diff(track[phase::2]))),.15)
        self.assertGreater(track[-1],.99)
    def test_phonetic_lexicon(self):
        self.assertEqual(transcribe('白衬衫配牛仔裤,')[:3],['ㄅ','ㄞ','2'])
        self.assertIn('ㄇ',transcribe('尺码吧'))
        self.assertIn('b',transcribe('Beautiful blue shoes.'))
        for s,id0 in [('尺码吧.',17),('Buy me a blue bag.',0)]:
            phones,times=predict(s,id0,1.2)
            self.assertEqual(len(phones),len(times))
            self.assertGreater(times.min(),0)
    def test_duration_guard(self):
        for segments in ([],[(0,1,'123.50 元')],[(0,.01,'你好')]):
            cue,count=cue_plan(np.full(100,.1,'f'),{'_segments':segments})
            self.assertEqual(count,0)
            self.assertEqual(cue.max(),0)
        power=np.full(97,.1,'f')
        cue,n=cue_plan(power,{'_segments':[(0,.97,'尺码吧。')]})
        self.assertGreaterEqual(n,3)
        self.assertGreater(cue[:,0].max(),.8)
        self.assertGreater(cue[:,2].max(),.8)
    def test_cpu_shapes(self):
        for n in [144,192]:
            session=visual(n)
            self.assertEqual(session.get_providers(),['CPUExecutionProvider'])
            self.assertEqual(session.get_inputs()[0].shape[-2:],[n,n])
            self.assertEqual(session.get_outputs()[0].shape[-2:],[n,n])
    def test_occlusion(self):
        yy,xx=np.indices((90,114),dtype='f')
        dx=(xx[:1]-57)/150
        dy=(yy-45)/150
        b=np.full((90,114,3),[60,65,138],dtype='f')
        b[42:49,43:71]=200
        old=b.copy()
        occlude(b,dx,dy,0.,0.)
        np.testing.assert_array_equal(b,old)
        occlude(b,dx,dy,1.,0.)
        self.assertLess(b[45,57,1],100.)
        np.testing.assert_array_equal(b[:36],old[:36])
    def test_jaw_matte(self):
        raw=np.random.default_rng(1).integers(0,256,(220,260,4),dtype=np.uint8)
        out=raw.copy()
        jaw_warp(out,130,90,170,.06,.02,0.)
        np.testing.assert_array_equal(raw,out)
        jaw_warp(out,130,90,170,.06,.02,.72)
        np.testing.assert_array_equal(raw[:,:,3],out[:,:,3])
        np.testing.assert_array_equal(raw[:78],out[:78])
        np.testing.assert_array_equal(raw[178:],out[178:])
        self.assertTrue(np.any(raw[110:143]!=out[110:143]))
    def test_legacy_and_new_and_end(self):
        pcm=np.zeros(20800,'f')
        pcm[:8000]=np.sin(np.arange(8000)*.041)*.08
        for hd in (True,False):
            m=NaturalMouth(pcm,{'detail':hd})
            for a in [1,7,8,9,10,14]:
                take=Take(a,True,3.)
                take.fps=50 if hd else 25
                m.blender=LipBlend(take)
                for t in [0.,.28,.48,.54,1.28]:
                    b,g,p=take.sample(t)
                    before=b.copy()
                    m.draw(b,g,p,t)
                    self.assertTrue(np.isfinite(b).all())
                    np.testing.assert_array_equal(b[:,:,3],before[:,:,3])
                    if 7<=a<=10 and t>1:np.testing.assert_array_equal(b,before)
                    if t==.28:self.assertFalse(np.array_equal(b,before))
if __name__=='__main__':unittest.main(verbosity=2)

