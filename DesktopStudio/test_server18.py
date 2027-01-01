"""CPU-only checks for mouth motion, source neutralization and frame boundaries."""
import os
import unittest
import numpy as np
os.environ.setdefault('STUDIO_TEST_BUILD','ServerV18')
from test_server171 import (ThemedShots, FaceFollow, StableLips, FloorShots, MatteAndStage,
    SpeechAndCues, BatchManagement, Directing, Replacements, ContactAndExpression, NaturalSpeech)
from engine import A, Take, cv
from natural import NaturalMouth
from lips import LipBlend


class Export18(unittest.TestCase):
    def test_compatible_model_selection_and_cpu_export(self):
        import service
        from natural import visual,model_size
        release=os.path.basename(os.environ['STUDIO_TEST_BUILD']).removesuffix('-build')
        current=release in ('ServerV19','ServerV20')
        self.assertEqual(service.app.version,{'ServerV20':'2.0','ServerV19':'1.9','ServerV18':'1.8'}[release])
        cfg=service.Settings(name='红鞋',text='试试看',preset='high')
        self.assertEqual(cfg.lip_quality,'auto' if current else 'natural')
        self.assertEqual(model_size(dict(detail=True)),256)
        self.assertEqual(model_size(dict(detail=True,lip_quality='light')),192)
        self.assertEqual(model_size(dict(detail=False,lip_quality='natural')),144)
        with self.assertRaises(ValueError):
            service.Settings(name='红鞋',text='试试看',lip_quality='256.onnx')
        session=visual(256)
        self.assertEqual(session.get_providers(),['CPUExecutionProvider'])
        self.assertEqual(session.get_inputs()[0].shape,[1,6,256,256])
        self.assertEqual(session.get_outputs()[0].shape,[1,3,256,256])

    def test_cuts_get_fresh_state_and_holds_preserve_closed_takes(self):
        pcm=np.zeros(44800,'f')
        pcm[:30560]=np.sin(np.arange(30560)*.059)*.13
        for detail,quality,n in [(True,'natural',256),(True,'light',192),(False,'natural',144)]:
            m=NaturalMouth(pcm,dict(detail=detail,lip_quality=quality))
            self.assertEqual(m.size,n)
            for a in [5,9]:
                take=Take(a,True,2.8)
                take.fps=50
                m.blender=LipBlend(take)
                self.assertIsNone(m.blender.motion.last)
                for t in [.8,.82,.84,2.5]:
                    src,box,p=take.sample(t,continuous=True)
                    frame=src.copy()
                    m.draw(frame,box,p,t)
                    np.testing.assert_array_equal(src[:,:,3],frame[:,:,3])
                    if a==9 and t>2:np.testing.assert_array_equal(src,frame)
                self.assertEqual(m.blender.state.gap,0.)
            self.assertEqual(m.report['linkedFrames'],8)
            self.assertEqual(m.report['neutralizedFrames'],4)
            self.assertEqual(m.report['fallbackFrames'],0)


class LowerFace(unittest.TestCase):
    def test_speech_clock_rejects_alternating_jitter_without_lag_or_wrap(self):
        from articulation import acoustic_curve
        f=np.zeros((72,4),'f')
        f[24,0]=1.
        f[:,1]=np.arange(72)
        f[:,2]=(-1.)**np.arange(72)
        f[-1,3]=1.
        before=f.copy()
        y=acoustic_curve(f)
        np.testing.assert_array_equal(f,before)
        self.assertEqual(y.shape,f.shape)
        self.assertEqual(y.dtype,f.dtype)
        self.assertLess(np.max(abs(y[3:-3,2])),.16)
        np.testing.assert_allclose(y[3:-3,1],f[3:-3,1],atol=1.e-5)
        self.assertEqual(y[:,0].argmax(),24)
        self.assertAlmostEqual(float(y[:,0].sum()),1.,places=6)
        np.testing.assert_allclose(y[22:24,0],y[25:27,0][::-1])
        self.assertTrue(np.all(y[:50,3]==0.))
        self.assertGreater(y[24,0],.38)
        np.testing.assert_allclose(acoustic_curve(f[:1]),f[:1])

    def test_oral_contrast_is_local_bounded_and_skips_seals(self):
        from linkage import enamel,oral_detail
        from face_pose import canonical,track_for,SOURCE_SEAM
        t=Take(2,False,5)
        tr=track_for(2)
        box,p=tr.sample(215,0.,t.anchor)
        xy=box[3:5]+box[2]*p[SOURCE_SEAM]*np.array([-np.sin(p[42]),np.cos(p[42])])
        out=canonical(t.get(215)[0][:,:,:3],*xy,box[2],p[42],256).astype('f')
        before=out.copy()
        self.assertEqual(enamel().get_providers(),['CPUExecutionProvider'])
        self.assertIs(oral_detail(out,.006,0.,0.),out)
        self.assertIs(oral_detail(out,.07,1.,0.),out)
        self.assertIs(oral_detail(out,.07,0.,.7),out)
        small=out[:192,:192]
        self.assertIs(oral_detail(small,.07,0.,0.),small)
        fine=oral_detail(out,.08,0.,0.)
        np.testing.assert_array_equal(out,before)
        diff=fine-before
        self.assertTrue(np.isfinite(diff).all())
        self.assertLessEqual(abs(diff).max(),17.)
        self.assertGreater(abs(diff).max(),1.)
        np.testing.assert_allclose(diff[:,:,0],diff[:,:,2],atol=2.e-5)
        diff[52:124,64:192]=0.
        self.assertFalse(diff.any())

    def test_track_separates_recorded_speech_from_camera_and_head(self):
        from face_pose import track_for, SOURCE_JAW, SOURCE_SEAM, CHIN
        for a in [*range(6),*range(7,19)]:
            tr=track_for(a)
            anchor=Take(a,False,4).anchor
            poses=np.stack([tr.sample(i,0.,anchor)[1] for i in range(239)])
            self.assertTrue(np.isfinite(poses).all())
            if 7<=a<=10:
                self.assertEqual(np.max(abs(poses[:,SOURCE_JAW])),0.)
                self.assertEqual(np.max(abs(poses[:,SOURCE_SEAM])),0.)
            else:
                self.assertGreater(np.percentile(poses[:,SOURCE_JAW],90),.034,a)
                self.assertLess(np.percentile(poses[:,CHIN],95)-np.percentile(poses[:,CHIN],5),.041,a)
                self.assertGreater(np.max(poses[:,SOURCE_SEAM]),.025,a)

    def test_speaking_input_cannot_replay_teeth(self):
        t=Take(2,False,4)
        b=LipBlend(t)
        _,_,p=t.sample(1.,continuous=True)
        for n in [144,192,256]:
            b.input=np.full((n,n,3),103,np.uint8)
            orig=b.input.copy()
            orig[round(.31*n):round(.4*n),round(.4*n):round(.6*n)]=240
            orig[:,0]=153
            pred=b.reference(orig,b.input,p,0.)
            self.assertLess(np.max(pred[round(.35*n),round(.5*n)]),110)
            self.assertGreater(pred[0,0,0],135)

    def test_aperture_and_jaw_are_bounded_and_recover_after_an_outlier(self):
        from linkage import Motion, opening_limit
        self.assertLess(opening_limit(2,110,.0),opening_limit(12,360,.0))
        self.assertLess(opening_limit(5,220,.37),opening_limit(5,220,.0))
        m=Motion(2)
        def step(i,gap,rest=0.):
            return m.advance(i/50.,(gap,.36,-.027),np.zeros(6),rest,200,.01)
        first=step(0,.04)
        second=step(1,.21)
        self.assertLess(second.gap-first.gap,.045)
        self.assertLess(step(2,.04).gap,.065)
        for i in range(3,14):last=step(i,.15)
        self.assertGreater(last.jaw,.03)
        self.assertLessEqual(last.gap,opening_limit(2,200,.01))
        for i in range(14,23):closed=step(i,.006,1.)
        self.assertEqual(closed.jaw,0.)
        self.assertEqual(closed.gap,0.)
        self.assertAlmostEqual(step(100,.05).gap,.05,places=4)

    def test_corner_direction_and_silent_hold(self):
        from linkage import Motion
        def sample(k,rest=0):
            cue=np.zeros(6)
            cue[k]=1.
            return Motion(5).advance(0,(.05,.363,-.031),cue,rest,240,.015)
        self.assertLess(sample(1).corner,0.)
        self.assertGreater(sample(4).corner,0.)
        self.assertLess(sample(0).gap,sample(4).gap)
        self.assertEqual(sample(4,1).corner,0.)

    def test_bilabial_reaches_contact_without_holding_back_the_release(self):
        from linkage import Motion
        def syllable(bilabial):
            motion=Motion(10)
            rows=[]
            for i,(gap,seal) in enumerate(zip([.062,.039,.023,.017,.011,.024,.058,.080],
                                              [.15,.62,1.,.87,.48,.13,0.,0.])):
                rows.append(motion.advance(i/50.,(gap,.33,-.022),
                         np.array([seal*bilabial,0.,0.,0.,0.,0.]),0.,200.,0.))
            return rows
        seal,plain=syllable(1),syllable(0)
        self.assertLessEqual(seal[2].gap,.016)
        self.assertLessEqual(seal[3].gap,.012)
        self.assertAlmostEqual(seal[4].gap,plain[4].gap,places=5)
        self.assertGreaterEqual(seal[6].gap,plain[6].gap-.002)
        self.assertGreater(plain[2].gap,.020)
        self.assertLessEqual(max(s.squeeze for s in seal),.016)

    def test_fast_close_does_not_get_a_second_push_from_bilabial_cue(self):
        from linkage import Motion
        def trace(weight):
            m=Motion(9)
            return np.array([m.advance(i*.02,(v,.36,-.027),[w*weight,0.,0.,0.,0.,0.],0.,185.,0.).gap
                for i,(v,w) in enumerate(zip([.064,.063,.055,.030,.017,.011,.009],
                                             [.0,.27,.75,1.,.74,.23,0.]))])
        with_cue,raw=trace(1.),trace(0.)
        self.assertLessEqual(raw[3]-with_cue[3],.003)
        self.assertLessEqual(np.max(-np.diff(with_cue)),.026)
        self.assertLessEqual(with_cue[4],.014)

    def test_deep_profile_keeps_the_far_corner_inside_the_face(self):
        from lips import profile_projection
        center,sides=profile_projection(-.65,-.022,np.array([.114,.244]))
        self.assertGreater(center-sides[0],-.091)
        self.assertGreater(sides[1],.21)
        r,halves=profile_projection(.65,.022,np.array([.244,.114]))
        np.testing.assert_allclose(halves,sides[::-1])
        self.assertAlmostEqual(r,-center)
        c,w=profile_projection(.15,.004,np.array([.20,.17]))
        self.assertEqual(c,.004)
        np.testing.assert_allclose(w,[.20,.17])

    def test_jaw_shape_falls_off_continuously_at_cheeks(self):
        from linkage import State,articulate
        from face_pose import CHIN, SOURCE_JAW, SOURCE_SEAM, SOURCE_WIDTH
        p=np.zeros(SOURCE_WIDTH+1,'f')
        p[CHIN]=.28;p[46]=1.
        p[SOURCE_JAW]=.124;p[SOURCE_SEAM]=.065
        row=np.arange(370,dtype='f')[:,None,None]
        face=np.broadcast_to(row,(370,400,3)).copy()
        articulate(face,200,150,200,p,State(0.,0.,0.,0.,0.,0.,.38))
        curve=face[206,200:290,0]-206.
        self.assertGreater(curve[0],22)
        self.assertLess(curve[42],.76*curve[0])
        self.assertLess(np.abs(np.diff(curve)).max(),.61)
        self.assertGreater(np.min(np.diff(face[145:290,200,0])),0.)

    def test_contour_moves_but_neck_eyes_and_alpha_stay_registered(self):
        from linkage import Motion, articulate
        from face_pose import CHIN, SOURCE_JAW, SOURCE_SEAM, SOURCE_WIDTH
        b=np.zeros((384,400,4),'uint8')
        b[:,:,:3]=np.arange(len(b),dtype=np.uint8)[:,None,None]
        b[:,:,3]=255
        b[:,:96,3]=197
        p=np.zeros(SOURCE_WIDTH+1,'f')
        p[CHIN]=.28;p[46]=1.
        frame=b.copy()
        state=Motion(2).advance(0,(.099,.38,-.035),np.zeros(6),0.,200,0.)
        articulate(frame,200,150,200,p,state)
        self.assertLess(frame[206,200,0],200)
        np.testing.assert_array_equal(b[:,:,3],frame[:,:,3])
        np.testing.assert_array_equal(b[:112],frame[:112])
        np.testing.assert_array_equal(b[280:],frame[280:])
        p[SOURCE_JAW]=.085;p[SOURCE_SEAM]=.04
        frame=b.copy()
        state=Motion(2).advance(0,(0,.38,-.03),np.zeros(6),1.,200,0.)
        articulate(frame,200,150,200,p,state)
        self.assertGreater(frame[206,200,0],218)

    def test_fast_release_uses_current_image_even_before_and_after(self):
        from articulation import SpeechFrames, protection
        from types import SimpleNamespace
        class Fake:
            rest=np.zeros(120,'f')
            def infer(self,img,at):
                return np.full((144,144,3),img,'f')
        m=Fake()
        cues=np.zeros((120,6),'f');cues[20,0]=1.
        m.guard=protection(np.full(120,.14,'f'),cues,m.rest)
        self.assertTrue(np.all(m.guard[8:13]))
        b=SpeechFrames(SimpleNamespace(fps=50,adaptive=True))
        for i in range(20):
            z=b.predict(m,i,np.zeros(42,'f'),i/50.,0.)
            if 8<=i<=12:self.assertAlmostEqual(z.mean(),i,places=4)
        self.assertGreater(b.tweens,0)
        self.assertGreaterEqual(b.protected,5)
        cues.fill(0.)
        power=np.r_[np.full(40,.002,'f'),np.full(80,.19,'f')]
        self.assertTrue(protection(power,cues,m.rest)[18:23].all())

    def test_meter_on_cpu_distinguishes_a_real_seal_and_open_vowel(self):
        from linkage import readout,meter
        from face_pose import canonical,track_for,SOURCE_SEAM
        self.assertEqual(meter().get_providers(),['CPUExecutionProvider'])
        t=Take(2,False,5)
        tr=track_for(2)
        for n in [144,192,256]:
            gaps=[]
            for idx in (238,215):
                ref=t.get(idx)[0]
                box,p=tr.sample(min(idx,238),max(0,idx-238),t.anchor)
                # The meter sees the decoder output, centred at the gap.
                # Restore the original recording's offset for this raw fixture.
                xy=box[3:5]+box[2]*p[SOURCE_SEAM]*np.array([-np.sin(p[42]),np.cos(p[42])])
                patch=canonical(ref,*xy,box[2],p[42],n)
                gaps.append(readout(patch)[0])
            self.assertLess(gaps[0],.034)
            self.assertGreater(gaps[1],.08)


if __name__=='__main__':unittest.main()
