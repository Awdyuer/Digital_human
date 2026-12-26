"""Run python server/prepare.py before the complete offline CPU suite."""
import os
import unittest
import numpy as np
os.environ.setdefault('STUDIO_TEST_BUILD','ServerV16')
from test_server15 import (FloorShots,MatteAndStage,SpeechAndCues,BatchManagement,
                           Directing,Replacements,ContactAndExpression,NaturalSpeech,
                           Take,ROOT,config,Scene,NaturalMouth,LipBlend,jaw_warp,load_image)
from direction import camera
from engine import cut

class StableLips(unittest.TestCase):
    def test_follow_real_camera_without_backtracking(self):
        # An A01 segment at 50 Hz has continuous left motion across a rounding boundary.
        class Trace(NaturalMouth):
            def draw(self,layer,geo,p,t):
                centers.append(float(geo[3]))
        pcm=np.zeros(84800,'f')
        settings=config(mix='右站左展',height=1920,fps=50)
        scene=Scene(settings,cut(load_image(ROOT/'examples/shoe.png')),5.3,pcm)
        centers=[]
        mouth=Trace(pcm,settings)
        for i in (78,79,80,81):scene.draw(i/50.,mouth)
        self.assertEqual(len(centers),4)
        self.assertTrue(np.all(np.diff(centers)<0),centers)
        self.assertLess(np.max(abs(np.diff(centers))),1.)
    def test_jaw_moves_chin_not_lip(self):
        raw=np.random.default_rng(812).integers(0,256,(260,280,4),dtype='uint8')
        dst=raw.copy()
        jaw_warp(dst,140,100,180,0.,0.,1.)
        np.testing.assert_array_equal(raw[:122],dst[:122])
        self.assertGreater(abs(dst[139:158].astype('f')-raw[139:158]).mean(),3.)
        np.testing.assert_array_equal(raw[:,:,3],dst[:,:,3])
    def test_closed_prediction_gets_no_second_squeeze(self):
        take=Take(7,True,3.)
        _,_,w,x,y=take.anchor
        # Two pigment peaks eight 144-unit pixels apart, no visible teeth.
        ygrid=np.arange(144,dtype='f')
        img=np.full((144,144,3),[83,90,130],dtype='f')
        img[:,:,2]+=np.broadcast_to(60*np.exp(-((abs(ygrid-49)-4)**2))[:,None],(144,144))
        def render(pressure):
            r=np.full((w,w,3),[84,90,140],dtype='uint8')
            b=LipBlend(take)
            b.cue[0]=pressure
            b.blend(r,w//2,w//3,b.pose,0.,img,0.)
            return r
        np.testing.assert_array_equal(render(1.),render(0.))
    def test_subpixel_draw_integrity(self):
        take=Take(8,True,3.)
        pcm=(np.sin(np.arange(24000)*.057)*.08).astype('f')
        m=NaturalMouth(pcm,{'detail':True})
        m.blender=LipBlend(take)
        frame,g,pts=take.sample(0.)
        before=frame.copy()
        m.draw(frame,g+[0,0,.15,.35,-.26],pts,.18)
        np.testing.assert_array_equal(before[:,:,3],frame[:,:,3])
        changed=np.any(frame!=before,2)
        self.assertTrue(changed.any())
        _,_,w,x,y=g
        changed[y-w//2:y+int(.6*w),x-w//2:x+w//2]=False
        self.assertFalse(changed.any())
if __name__=='__main__':unittest.main(verbosity=2)

