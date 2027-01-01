"""Complete assembled CPU regression. Run from DesktopStudio after prepare.py."""
import os
import json
import unittest
os.environ.setdefault('STUDIO_TEST_BUILD','ServerV20')
from test_server19 import *
from test_server20_fit import RoutingAndAssets, MotionAndSkin


class Studio20(unittest.TestCase):
    def test_release_advertises_face_fit_and_keeps_saved_quality_controls(self):
        options=service.options()
        self.assertEqual(options['version'],'2.0')
        policy=options['face_fit']
        self.assertEqual(policy['landmarks'],40)
        self.assertEqual(policy['vertices'],32)
        self.assertEqual(policy['provider'],'CPUExecutionProvider')
        self.assertEqual(service.Settings.model_validate({'name':'鞋','text':'看这里。'}).lip_quality,'auto')
        for preset in ['auto','natural','light']:
            s=service.Settings.model_validate(dict(name='鞋',text='看看这双鞋。',lip_quality=preset))
            self.assertEqual(s.lip_quality,preset)
        self.assertEqual(service.PRESETS['high'][:2],(1920,50))

    def test_pose_choice_locked_on_cuts_and_new_metrics_count_spoken_frames(self):
        from natural import NaturalMouth
        from engine import Take
        from lips import LipBlend
        pcm=(np.sin(np.arange(5*16000)*.042)*.13).astype('f')
        m=NaturalMouth(pcm,dict(lip_quality='auto',detail=True))
        self.assertIn('meshFrames',m.report)
        for action,lo,hi,reason,n in [(1,0.,2.,'profile',192),(6,2.,3.,'insert',0),(10,3.,5.,'close',256)]:
            if action!=6:
                take=Take(action,False,2.)
                take.start=2.75 if action==1 else 4.2
                m.blender=LipBlend(take)
            for i in range(3):
                time=lo+i/50
                m.mark_shot(lo,hi,action)
                if action!=6:
                    src,geo,p=take.sample(i/50,continuous=True)
                    w=212 if i==0 else 173
                    k=w/geo[2]
                    frame=cv.warpAffine(src,np.float32([[k,0,360.-geo[3]*k],[0,k,340.-geo[4]*k]]),(1080,690))
                    geo[2:]=[w,360.,340.]
                    m.draw(frame,geo,p,time)
                    self.assertEqual(m.size,n)
            self.assertEqual(m.shot['reason'],reason)
            self.assertEqual(m.shot['frames'],3)
            self.assertLessEqual(m.shot['meshFrames'],m.shot['frames'])
        self.assertEqual(m.report['skippedFrames'],3)
        self.assertEqual(m.report['meshFrames'],sum(x['meshFrames'] for x in m.report['shots']))
        self.assertEqual(m.report['trackedFrames'],6)
        self.assertEqual(m.report['meshFrames'],6)
        json.dumps(m.report,allow_nan=False)


if __name__=='__main__':unittest.main(verbosity=2)
