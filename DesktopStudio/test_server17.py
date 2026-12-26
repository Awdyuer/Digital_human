"""Build first with python server/prepare.py. All tests run without network access."""
import os
import unittest
import numpy as np
os.environ.setdefault("STUDIO_TEST_BUILD", "ServerV17")
from test_server16 import (StableLips, FloorShots, MatteAndStage, SpeechAndCues,
    BatchManagement, Directing, Replacements, ContactAndExpression, NaturalSpeech,
    Take, ROOT, config, Scene, NaturalMouth, LipBlend, load_image)
from engine import A, cv

class FaceFollow(unittest.TestCase):
    def test_action_read_recovers_mid_payload_without_mixing_frames(self):
        import engine,errno,io
        self.assertTrue(hasattr(engine,'read_frame'))
        class OneFailure(io.BytesIO):
            failed=False
            def read(self,n):
                if not self.failed and self.tell()>=200:
                    self.failed=True
                    super().read(27)
                    raise OSError(errno.ENOMEM,'simulated read on a mounted volume')
                return super().read(min(n,4096))
        raw=bytes(range(256))*430
        src=OneFailure(b'header'+raw+b'next')
        src.seek(6)
        self.assertEqual(engine.read_frame(src,len(raw)),raw)
        self.assertEqual(src.read(4),b'next')
        with self.assertRaises(EOFError):
            engine.read_frame(io.BytesIO(b'abc'),9)
    def test_spoken_frames_use_current_geometry_with_both_output_sizes(self):
        pcm=(np.sin(np.arange(48000)*.066)*.15).astype('f')
        for hd in (True,False):
            m=NaturalMouth(pcm,{'detail':hd})
            take=Take(9,True,4.3)
            take.start=2.25
            take.fps=50 if hd else 25
            m.blender=LipBlend(take)
            for i in range(103,106):
                frame,box,p=take.sample(i/50,continuous=True)
                before=frame.copy()
                m.draw(frame,box,p,i/50.)
                np.testing.assert_array_equal(frame[:,:,3],before[:,:,3])
                self.assertGreater(np.count_nonzero(frame!=before),100)
            self.assertEqual(m.report['trackedFrames'],3)
            self.assertEqual(m.report['fallbackFrames'],0)
    def test_every_action_has_subpixel_eyes_nose_lips_and_chin(self):
        for action in [*range(6), *range(7,19)]:
            path=A/f'face{action}.npy'
            self.assertTrue(path.exists(), path)
            face=np.load(path)
            self.assertEqual(face.shape,(240,7,2))
            self.assertTrue(np.isfinite(face).all())
            self.assertGreater(np.mean(np.abs(face[:,3]-np.rint(face[:,3]))),.15)
            self.assertGreater(np.min(face[:,1,0]-face[:,0,0]),30)
            self.assertTrue((face[:,2,1]<face[:,4,1]).all())
    def test_no_stuck_centre_on_a02_between_source_frames_82_and_84(self):
        t=Take(8,False,5)
        t.start=0.
        LipBlend(t)
        x=[t.sample(k/24,continuous=True)[1][3] for k in (82.,82.5,83.,83.5,84.)]
        self.assertTrue(np.all(np.diff(x)<0),x)
        self.assertGreater(x[0]-x[-1],.1)
    def test_continuous_scale_and_roll_come_from_this_frame(self):
        t=Take(9,False,5)
        t.start=0.
        LipBlend(t)
        _,g,p=t.sample(104/24,continuous=True)
        _,h,q=t.sample(138/24,continuous=True)
        self.assertGreater(len(p),42)
        self.assertGreater(np.degrees(p[42]-q[42]),6.)
        self.assertLess(np.degrees(p[42]-q[42]),10.)
        self.assertGreater(abs(g[2]-round(g[2]))+abs(h[2]-round(h[2])),.01)
        # Contour stays on the same skin after the box centre changes.
        for idx,box,pose in [(104,g,p),(138,h,q)]:
            before=t.get(idx)[1]
            want=before[3:]+before[2]*t.lip[idx,:40].reshape(-1,2)
            actual=box[3:]+box[2]*pose[:40].reshape(-1,2)
            np.testing.assert_allclose(actual,want,atol=.01)
    def test_live_reference_has_majority_when_head_tilts(self):
        t=Take(9,False,6)
        b=LipBlend(t)
        t.start=0.
        _,_,p=t.sample(104/24,continuous=True)
        src=np.full((192,192,3),200,np.uint8)
        b.input=np.zeros_like(src)
        self.assertGreater(b.reference(src,b.input,p,0).mean(),115.)
    def test_mouth_follows_roll_even_with_frontal_yaw(self):
        take=Take(9,False,5);take.start=0.
        b=LipBlend(take)
        yy,xx=np.indices((192,192))
        pred=np.full((192,192,3),125,'f')
        pred[(abs(xx-95.5)<26)&(abs(yy-65)<3)]=25
        angle=[]
        for i in [104,138]:
            _,_,p=take.sample(i/24,continuous=True)
            p[40]=0
            dst=np.full((200,200,3),125,'uint8')
            b.blend(dst,100,70,p,0.,pred,0.)
            y,x=np.where(dst[:,:,0]<65)
            self.assertGreater(len(x),80)
            angle.append(np.degrees(np.arctan(np.polyfit(x,y,1)[0])))
        self.assertGreater(angle[0]-angle[1],6.)
        self.assertLess(angle[0]-angle[1],10.)
    def test_profile_foreshortening_has_a_floor_and_tracks_either_direction(self):
        import lips
        self.assertTrue(hasattr(lips,'side_scales'))
        for yaw in [.2,.5]:
            near,far=lips.side_scales(yaw,.226,.158)
            self.assertGreater(near-far,.022)
            self.assertGreaterEqual(far,.10)
            np.testing.assert_allclose(lips.side_scales(-yaw,.158,.226),(far,near),atol=1e-5)
        np.testing.assert_allclose(lips.side_scales(0.,.10,.12),(.192,.192))
    def test_profile_keeps_perspective_already_present_in_the_image(self):
        import lips,inspect
        self.assertIn('live',inspect.signature(lips.side_scales).parameters)
        near,far=lips.side_scales(.22,.22,.16,live=.9)
        self.assertGreater(far,.17)
        self.assertGreater(near-far,.02)
        self.assertLess(near-far,.046)
    def test_visible_rest_seam_reduces_landmark_tilt_bias(self):
        import face_pose
        self.assertTrue(hasattr(face_pose,'seam_bias'))
        # Angles are radians. Reject an outlier, cap unreliable corrections.
        self.assertLess(face_pose.seam_bias([-.01]*22+[.22]),-.003)
        self.assertEqual(face_pose.seam_bias([-.2,.17]*30),0.)
        self.assertEqual(face_pose.seam_bias([]),0.)
        self.assertLess(abs(face_pose.seam_bias([.2]*20)),.01)
    def test_cheeks_follow_vowels_without_rewarping_teeth_or_cutout(self):
        import natural
        self.assertTrue(hasattr(natural,'cheek_warp'))
        x=np.random.default_rng(917).integers(0,256,(220,260,4),dtype='uint8')
        frame=x.copy()
        natural.cheek_warp(frame,130,90,180,0.,.01,.8,.7)
        np.testing.assert_array_equal(x[:,:,3],frame[:,:,3])
        np.testing.assert_array_equal(x[:,92:169],frame[:,92:169])
        np.testing.assert_array_equal(x[:50],frame[:50])
        for start in [70,178]:
            self.assertGreater(np.mean(np.abs(frame[84:101,start:start+10,:3].astype(float)-x[84:101,start:start+10,:3])),1)
    def test_isolated_bad_point_removed_but_coherent_motion_not_delayed(self):
        self.assertTrue((ROOT/'face_pose.py').exists())
        from face_pose import stabilize
        ramp=np.column_stack([np.arange(45)*1.2,np.arange(45)*.7]).astype('f')
        broken=ramp.copy()
        broken[19]+=15
        fixed=stabilize(broken,1.)
        np.testing.assert_allclose(fixed[5:-5],ramp[5:-5],atol=.12)
        still=np.ones((45,2),'f')*60
        still[::2]+=.34
        self.assertLess(stabilize(still,1.)[6:-6].std(),.06)

if __name__=='__main__':unittest.main(verbosity=2)
