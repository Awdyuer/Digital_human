"""CPU requirements for the 2.0 release. Run against a prepared build."""
import json
import os
import sys
import unittest
from pathlib import Path

import numpy as np

os.environ.setdefault('STUDIO_TEST_BUILD','ServerV20')
os.environ.setdefault('STUDIO_THREADS','2')
sys.path.insert(0,str(Path(__file__).resolve().parent/os.environ['STUDIO_TEST_BUILD']))
from engine import Take,A,cv
import natural
import lips
import face_pose


class RoutingAndAssets(unittest.TestCase):
    def test_release_matches_the_validated_decoder_and_lip_detector(self):
        import hashlib
        base=Path(__file__).parent/'review20/training'
        if not (base/'detector.json').exists():
            weights=json.loads((Path(__file__).parent/'server/fit20/weights.json').read_bytes())
            self.assertEqual(set(weights), {'feathertalk_256.onnx','lip_points.onnx'})
            for name,digest in weights.items():
                self.assertEqual(digest,hashlib.sha256((A/name).read_bytes()).hexdigest())
            return
        live=base/'calibration'
        if not (live/'training.json').exists():live=base
        for folder,name,meta in ((live,'feathertalk_256.onnx','training.json'),
                                 (base,'lip_points.onnx','detector.json')):
            report=json.loads((folder/meta).read_bytes())
            self.assertEqual(report['sha256'],hashlib.sha256((A/name).read_bytes()).hexdigest())
            if folder!=base:
                self.assertEqual(report['parent'],hashlib.sha256((base/'feathertalk_256.pth').read_bytes()).hexdigest())

    def test_shot_uses_known_pose_before_selecting_the_decoder(self):
        self.assertTrue(hasattr(natural,'shot_policy'),'A large profile still routes by width alone')
        self.assertEqual(natural.shot_policy({},231,.12)[0],256)
        self.assertEqual(natural.shot_policy({},177,.04)[0],192)
        self.assertEqual(natural.shot_policy({},231,.43)[0],192)
        self.assertEqual(natural.shot_policy({'lip_quality':'natural'},153,.48)[0],256)
        self.assertEqual(natural.shot_policy({'lip_quality':'light'},243,.06)[0],192)
        self.assertEqual(natural.shot_policy({'detail':False},240,.04)[0],144)

    def test_trajectory_samples_current_projected_mesh_on_all_actions(self):
        for action in [*range(6),*range(7,19)]:
            take=Take(action,False,5)
            blend=lips.LipBlend(take)
            track=take.face_track
            self.assertTrue(hasattr(track,'mesh'),'no 3D mesh')
            self.assertTrue(np.isfinite(track.mesh).all())
            for k in (0,55,101,121,187,238):
                box,p=track.sample(k,.5,take.anchor)
                xyz=p[50:].reshape(32,3)
                self.assertLess(xyz[0,0],-.045,action)
                self.assertGreater(xyz[10,0],.045,action)
                self.assertLess(xyz[20,1],-.04,action)
                np.testing.assert_allclose(xyz,(track.mesh[k]+track.mesh[k+1])*.5,atol=1e-6)
            self.assertGreater(blend.pose_risk,0.)
        take=Take(1,False,8)
        take.start=0.
        self.assertGreater(lips.LipBlend(take).pose_risk,.36)

    def test_generated_landmarks_ignore_colour_fields_and_follow_real_motion(self):
        self.assertTrue((A/'lip_points.onnx').is_file(),'new CPU landmark weights missing')
        from lip_fit import observe,observer
        self.assertEqual(observer().get_providers(),['CPUExecutionProvider'])
        self.assertIsNone(observe(np.full((256,256,3),115,'f')))
        take=Take(10,False,6)
        blend=lips.LipBlend(take)
        img=face_pose.canonical(blend.ref_input,*blend.ref_key,256)
        a=observe(img)
        b=observe(np.roll(img,7,axis=1))
        self.assertEqual(a.shape,(40,2))
        self.assertAlmostEqual(float((b[4:7,0]-a[4:7,0]).mean()*256*152/144),7.,delta=1.75)

    def test_large_turn_uses_local_reference_and_respects_frame_range(self):
        t=Take(1,True,7)
        t.start=0.
        b=lips.LipBlend(t)
        self.assertTrue(hasattr(b,'pose_risk'))
        self.assertGreater(b.pose_risk,.38)
        t.start=6.8
        small=lips.LipBlend(t)
        self.assertLess(small.pose_risk,b.pose_risk)


class MotionAndSkin(unittest.TestCase):
    def test_ridge_flow_reports_signed_motion_without_teeth_or_head_translation(self):
        from lip_fit import upper_flow, texture_adjustment
        rng=np.random.default_rng(66)
        for n in [192,256]:
            a=cv.GaussianBlur(rng.integers(0,255,(n,n),np.uint8),(9,9),2.)
            peak=np.float32([.00,-.040])
            for dx,dy in [(1.6,.3),(-1.2,1.9),(.25,-1.0),(0.,2.2)]:
                b=cv.warpAffine(a,np.float32([[1.,0.,dx],[0.,1.,dy]]),(n,n))
                f=upper_flow(a,b,peak)
                self.assertAlmostEqual(f*n*152/144,dx,delta=.09)
            self.assertIsNone(upper_flow(a,np.zeros_like(a),peak))
            self.assertIsNone(upper_flow(a,np.full_like(a,127),peak))
        # Equal pixel movement and projected face movement cancel exactly.
        self.assertAlmostEqual(texture_adjustment(.002,0.,0.,.002,0.,.02),0.,places=7)
        self.assertLess(texture_adjustment(.002,0.,.007,0.,0.,.02),-.003)
        self.assertGreaterEqual(texture_adjustment(.05,0.,.05,0.,0.,.02),-.006)
        self.assertEqual(texture_adjustment(.008,.008,.1,0.,.002,.1),0.)

    def test_texture_correction_is_only_in_face_space_and_resets_at_a_cut(self):
        from lip_fit import Fit
        from linkage import Motion
        t=Take(10,False,5)
        lips.LipBlend(t)
        _,p=t.face_track.sample(127,0.,t.anchor)
        cue=np.zeros(6,'f')
        state=Motion(10).advance(.12,(.065,.39,-.02),cue,0.,220.,p[40])
        pts=np.zeros((40,2),'f')
        pts[0,0],pts[10,0]=-.21,.18
        pts[15,1]=.08
        pts[4:7,1]=-.04
        fit=Fit()
        img=cv.GaussianBlur(np.random.default_rng(19).integers(0,255,(256,256,3),np.uint8),(7,7),1.5)
        shift=np.roll(img,1,axis=1)
        fit.update(.12,p,pts,state,cue,True,0.,img)
        self.assertEqual(fit.correction,0.)
        fit.update(.14,p,pts,state,cue,True,0.,shift)
        self.assertLess(fit.correction,0.)
        self.assertEqual(fit.src[1,1],fit.dst[1,1])
        self.assertTrue(np.all(np.diff(fit.dst[:,0])>=.05199))
        fit.update(.16,p,None,state,cue,True,1.,None)
        self.assertIsNone(fit.previous_texture)
        fit.update(.18,p,pts,state,cue,True,0.,img)
        self.assertEqual(fit.correction,0.)
        fit.update(.44,p,pts,state,cue,True,0.,shift)
        self.assertEqual(fit.correction,0.)

    def test_measured_inner_lip_aperture_recovers_a_fast_approaching_contact(self):
        from lip_fit import measured_shape
        meter=(8.6/220,.35,-.022)
        x=np.zeros((40,2),'f')
        x[24:27,1]=-.035
        x[34:37,1]=.043
        near=measured_shape(meter,x,True)
        self.assertGreater(near[0],.067)
        self.assertEqual(near[1:],meter[1:])
        x[34:37,1]=-.035
        self.assertLess(measured_shape(meter,x,True)[0],.009)
        x[34:37,1]=.32
        self.assertEqual(measured_shape(meter,x,True),meter)
        self.assertEqual(measured_shape(meter,None,False),meter)

    def test_bounded_speech_lookahead_cannot_enter_a_cut_or_a_silent_hold(self):
        from natural import contact_soon
        cues=np.zeros((100,6),'f')
        levels=np.ones(100,'f')
        rest=np.zeros(100,'f')
        self.assertFalse(contact_soon(20,50,cues,levels,rest))
        cues[52,0]=.91
        self.assertTrue(contact_soon(20,50,cues,levels,rest))
        self.assertFalse(contact_soon(20,21,cues,levels,rest))
        self.assertFalse(contact_soon(20,24,cues,levels,rest))
        rest[42]=1.
        self.assertFalse(contact_soon(20,50,cues,levels,rest))
        rest[:]=0.
        cues[:]=0.
        levels[50:56]=.04
        self.assertTrue(contact_soon(20,50,cues,levels,rest))
        self.assertFalse(contact_soon(49,50,cues,levels,rest))

    def test_precise_ridge_tracks_lift_but_does_not_shift_both_corners(self):
        from lip_fit import project
        from linkage import State
        mesh=np.zeros((32,3),'f')
        mesh[0,0],mesh[10,0]=-.2,.18
        mesh[31]=[.57,0.,.15]
        mesh[20,0],mesh[21,0]=.026,.019
        x=np.zeros((40,2),'f')
        x[0,0],x[10,0]=-.2,.18
        x[15,1]=.08
        cue=np.zeros(6,'f')
        def solve(gap):
            return project(mesh,State(gap,0.,0.,0.,0.,0.,.38),cue,x,True)[1]
        shut,open_=solve(0.),solve(.075)
        self.assertGreater(open_[1,0]-shut[1,0],.012)
        self.assertLess(np.max(abs(open_[[0,2],0]-shut[[0,2],0])),.006)

    def test_aperture_rejects_alternating_noise_and_preserves_release(self):
        from linkage import Motion
        m=Motion(10)
        def drive(i,g,seal=0.):
            return m.advance(i/50,(g,.36,-.028),[seal,0.,0.,0.,0.,0.],0.,220.,0.)
        h=[drive(i,.066+(-1)**i*.004).gap for i in range(16)]
        self.assertLess(np.ptp(h[6:]),.0033)
        self.assertLess(abs(np.mean(h[6:])-.066),.001)
        opened=drive(16,.09)
        almost=drive(17,.023)
        self.assertLess(opened.gap-almost.gap,.051)
        self.assertEqual(drive(18,0.,1.).gap,0.)
        self.assertGreater(drive(19,.041).gap,.025)
        self.assertGreater(drive(20,.074).gap,.057)

    def test_far_profile_reuses_skin_from_outside_a_former_smile(self):
        from lip_fit import skin_mix
        yy,xx=np.indices((115,170))
        native=((xx-86)/48)**2+((yy-59)/19)**2<=1.
        driven=((xx-96)/36)**2+((yy-59)/17)**2<=1.
        face=np.full((115,170,3),[103,117,152],'uint8')
        pred=np.full(face.shape,[145,159,186],'f')
        face[native]=[28,31,83]
        pred[driven]=[54,62,124]
        alpha=np.clip((39.-abs(yy-59))/12.,0.,1.).astype('f')
        adjusted=skin_mix(face,pred,driven,native,alpha,220,
                          far=np.clip((92.-xx)/25.,0.,1.).astype('f'))
        self.assertLess(abs(float(adjusted[59,46,1])-117),9)
        self.assertLess(abs(float(adjusted[59,80,1])-62),4)
        np.testing.assert_array_equal(adjusted[0],face[0])

    def test_philtrum_lock_does_not_pass_through_alternating_decoder_error(self):
        from lip_fit import Fit
        from linkage import Motion
        t=Take(10,False,7)
        lips.LipBlend(t)
        _,p=t.face_track.sample(127,.0,t.anchor)
        cue=np.zeros(6,'f')
        state=Motion(10).advance(.3,(.061,.37,-.025),cue,0.,220.,p[40])
        fit=Fit()
        x=np.zeros((40,2),'f')
        x[0,0],x[10,0],x[15,1]=-.18,.19,.08
        targets=[]
        for i in range(12):
            x[4:7,0]=(-1)**i*.005
            fit.update(i/50.,p,x,state,cue,True,0.)
            self.assertTrue(fit.active)
            targets.append(float(fit.dst[1,0]))
        self.assertLess(np.ptp(targets[4:]),.003)

    def test_pause_closes_the_observed_seam_even_when_teeth_are_off_centre(self):
        from lip_fit import seal_uv
        points=np.zeros((40,2),'f')
        left=np.linspace(-.17,.17,11)
        top=20+np.arange(11)
        bottom=20+(-np.arange(11))%20
        gap=.081*(1.-(left/.17)**2)
        centre=.012+.04*left
        points[top]=np.column_stack([left,centre-.5*gap])
        points[bottom]=np.column_stack([left,centre+.5*gap])
        v=48.7+152*np.linspace(-.225,.225,1001,dtype='f')
        for x in (0.,.068):
            u=np.full_like(v,71.5+152*x)
            h=.081*(1.-(x/.17)**2)
            mid=.012+.04*x
            sizes=[]
            for f in (0.,.28,.47,.67,.86):
                y=seal_uv(u,v,points,f)
                self.assertTrue(np.all(np.diff(y)>0))
                np.testing.assert_allclose(y[[0,-1]],v[[0,-1]],atol=.01)
                width=(np.abs((y-48.7)/152-mid)<.5*h).sum()
                sizes.append(width)
            ratios=np.array(sizes)/sizes[0]
            self.assertTrue(np.all(np.diff(ratios)<-.09),ratios)
            self.assertLess(abs(ratios[2]-.53),.08)
            self.assertLess(ratios[-1],.22)
        # A real closed mouth needs no synthetic opening or displacement.
        points[bottom,1]=points[top,1]
        np.testing.assert_allclose(v,seal_uv(u,v,points,.65),atol=.01)

    def test_legacy_pause_keeps_projection_and_skips_the_speech_model(self):
        pcm=np.sin(np.arange(3*16000)*.081).astype('f')*.12
        m=natural.NaturalMouth(pcm,dict(lip_quality='auto',detail=True))
        t=Take(1,False,3.)
        t.start=3.
        t.fps=50
        m.blender=lips.LipBlend(t)
        raw,g,p=t.sample(.76,continuous=True)
        x,y=np.rint(g[3:]).astype(int)
        r=round(.28*g[2])
        frames=[]
        for i,rest in enumerate([.996,1.,1.]):
            m.rest[:]=rest
            m.mark_shot(0.,3.,1)
            dst=raw.copy()
            m.draw(dst,g,p,.76+i/50.)
            frames.append(dst[y-r:y+r,x-r:x+r,:3].astype('f'))
            if i==0:inferences=m.report['inferences']
        self.assertEqual(m.report['inferences'],inferences)
        self.assertLess(np.abs(frames[1]-frames[0]).mean(),1.5)
        self.assertLess(np.abs(frames[2]-frames[1]).mean(),.5)
        self.assertEqual(m.report['restMeshFrames'],2)
        self.assertFalse(m.blender.fit.active)

    def test_exposed_shadow_is_replaced_only_under_a_receding_lower_lip(self):
        from lip_fit import cover_shadow
        yy,xx=np.indices((125,165))
        native=((xx-82)/39)**2+((yy-58)/25)**2<=1.
        driven=((xx-82)/34)**2+((yy-55)/13)**2<=1.
        actual=cover_shadow(native,driven,220)
        self.assertTrue(actual[91,82])
        self.assertFalse(actual[99,82])
        self.assertFalse(actual[32,82])
        self.assertFalse(actual[81,15])
        self.assertTrue((actual[native]).all())
        np.testing.assert_array_equal(cover_shadow(driven,native,220),driven)

    def test_close_profile_corner_is_constrained_without_switching_warps(self):
        from lip_fit import Fit
        from linkage import Motion
        take=Take(1,False,6)
        lips.LipBlend(take)
        _,p=take.face_track.sample(95,.24,take.anchor)
        x=np.zeros((40,2),'f')
        x[0,0],x[10,0]=-.20,.178
        x[4:7,0]=.007
        x[15,1]=.08
        cue=np.zeros(6,'f')
        state=Motion(1).advance(1.,(.06,.36,-.02),cue,0.,220.,p[40])
        fit=Fit()
        fit.update(1.,p,x,state,cue,False,0.)
        self.assertTrue(fit.active)
        x[0,0]=-.184
        fit.update(1.02,p,x,state,cue,False,0.)
        self.assertTrue(fit.active)
        self.assertGreaterEqual(fit.dst[1,0]-fit.dst[0,0],.0519)
        self.assertTrue(fit.stabilized)

    def test_chin_lighting_blends_even_when_the_previous_lip_was_bigger(self):
        from lip_fit import skin_mix
        yy,xx=np.indices((100,156))
        # A neutral patch has diffuse frontal illumination while the actor
        # turns into shade. The former lower lip exposes a crescent of skin.
        native=((xx-78)/43)**2+((yy-50)/24)**2<=1.
        driven=((xx-78)/35)**2+((yy-44)/10)**2<=1.
        img=np.repeat((165-20*yy/100)[:,:,None],3,axis=2).astype('uint8')
        pred=img.astype('f')+np.clip((yy-46)*1.4,-16,30)[:,:,None]
        img[native]=82
        pred[driven]=117.
        alpha=np.clip((31.-abs(yy-50))/7.,0.,1.).astype('f')
        out=skin_mix(img,pred,driven,native,alpha,220)
        self.assertLess(abs(float(out[73,78,0])-150),9.)
        self.assertEqual(out[44,78,0],117)
        np.testing.assert_array_equal(img[85:],out[85:])

    def test_old_smile_does_not_return_as_a_sharp_contour_on_a_rounded_vowel(self):
        from lip_fit import skin_mix
        yy,xx=np.indices((81,141))
        native=((xx-70)/45)**2+((yy-40)/10)**2<=1.
        driven=((xx-70)/27)**2+((yy-40)/18)**2<=1.
        img=np.full((81,141,3),164,'uint8')
        # Simulate a three-pixel landmark underestimate at the far corner.
        img[(xx-25)**2+(yy-40)**2<14]=50
        pred=np.full_like(img,170,dtype='f')
        pred[driven]=94.
        alpha=np.ones_like(xx,dtype='f')
        out=skin_mix(img,pred,driven,native,alpha,220)
        self.assertGreater(out[40,22,0],155)
        self.assertLess(abs(np.diff(out[40,16:28,0].astype('f'))).max(),10.)

    def test_horizontal_smoothing_releases_on_a_rest_and_does_not_hold_a_fast_vowel(self):
        from lip_fit import Fit
        from linkage import Motion
        take=Take(10,False,5)
        lips.LipBlend(take)
        _,p=take.face_track.sample(127,0.,take.anchor)
        fit=Fit()
        x=np.zeros((40,2),'f')
        x[0,0],x[10,0]=-.21,.18
        x[15,1]=.08
        cue=np.zeros(6,'f')
        motion=Motion(10)
        state=motion.advance(.12,(.065,.39,-.02),cue,0.,220.,p[40])
        x[4:7,0]=-.025
        fit.update(.12,p,x,state,cue,True,0.)
        self.assertTrue(fit.active)
        self.assertLess(abs(fit.dst[1,0]),.016)
        first=fit.filtered.copy()
        x[4:7,0]-=.004
        fit.update(.14,p,x,state,cue,True,0.)
        self.assertTrue(fit.stabilized)
        self.assertLess(abs(fit.filtered[2]-first[2]),.003)
        self.assertEqual(fit.src[1,1],fit.dst[1,1])
        fit.update(.16,p,None,state,cue,True,1.)
        self.assertFalse(fit.active)
        self.assertIsNone(fit.filtered)
        fit.update(.18,p,x,state,cue,True,0.)
        self.assertFalse(fit.stabilized)
        self.assertTrue(fit.active)

    def test_full_pipeline_uses_bound_and_measured_lips_then_releases_on_hold(self):
        samples=np.zeros(3*16000,'f')
        samples[:26000]=np.sin(np.arange(26000)*.071)*.14
        m=natural.NaturalMouth(samples,dict(detail=True,lip_quality='natural'))
        take=Take(10,True,3)
        take.start=4.5
        take.fps=50
        m.blender=lips.LipBlend(take)
        self.assertIn('measuredFrames',m.report,'no output tracking counters')
        for i in [*range(35,43),112]:
            m.mark_shot(0.,3.,10)
            src,g,p=take.sample(i/50,continuous=True)
            dst=src.copy()
            m.draw(dst,g,p,i/50)
            np.testing.assert_array_equal(dst[:,:,3],src[:,:,3])
            if i==112:np.testing.assert_array_equal(dst,src)
        self.assertGreaterEqual(m.report['measuredFrames'],7)
        self.assertEqual(m.report['measuredFrames'],m.report['meshFrames'])
        self.assertEqual(m.report['skinFrames'],m.report['meshFrames'])
        self.assertEqual(m.report['shots'][0]['model'],'feathertalk_256')
        self.assertIn('reason',m.report['shots'][0])
        json.dumps(m.report,allow_nan=False)

    def test_control_mesh_pins_apex_independently_without_folding(self):
        self.assertTrue((A/'lip_points.onnx').exists(),'requires detector and fit implementation')
        from lip_fit import surface
        x=np.linspace(-.33,.33,251,dtype='f')[None,:]
        y=np.zeros_like(x)
        # The two corners stay where they were. Only the upper centre was 6 px off.
        src=np.float32([[-.18,0],[-.027,0],[.18,0]])
        dst=np.float32([[-.18,0],[0,0],[.18,0]])
        u,v=surface(x,y,src,dst)
        self.assertAlmostEqual(float(u[0,125]),-.027,delta=.002)
        self.assertLess(abs(float(u[0,57]-x[0,57])),.003)
        self.assertLess(abs(float(u[0,-58]-x[0,-58])),.003)
        self.assertTrue(np.all(np.diff(u,axis=1)>.0006))
        np.testing.assert_allclose(v,y,atol=1e-6)
        u,v=surface(x,y,src,src)
        np.testing.assert_allclose(u,x,atol=.0001)

    def test_large_profile_preserves_a_monotone_sampling_map_and_bounds_the_far_corner(self):
        from lip_fit import Fit,surface
        from linkage import Motion
        take=Take(1,False,6)
        lips.LipBlend(take)
        _,p=take.face_track.sample(89,0.,take.anchor)
        x=np.zeros((40,2),'f')
        x[0,0],x[10,0]=-.207,.205
        x[15,1]=.1
        cue=np.zeros(6,'f')
        state=Motion(1).advance(1.,(.072,.411,-.02),cue,0.,220.,p[40])
        fit=Fit()
        fit.update(1.,p,x,state,cue,False,0.)
        self.assertTrue(fit.active)
        # At this location the far mouth corner is only 10 px from the
        # centreline on a 220px face. A 28px half-width reaches the backdrop.
        self.assertGreater(fit.dst[0,0],-.079)
        self.assertLess(fit.dst[0,0],-.036)
        self.assertGreater(fit.dst[2,0],.215)
        xx=np.linspace(-.36,.36,641,dtype='f')[None,:]
        xy,_=fit.map(xx,np.zeros_like(xx))
        self.assertTrue((np.diff(xy)>.00009).all())
        # Also check a mirrored, asymmetric field on the opposite side.
        src=-fit.src[::-1]
        dst=-fit.dst[::-1]
        uv,_=surface(xx,np.zeros_like(xx),src,dst)
        self.assertTrue((np.diff(uv)>.00009).all())

    def test_layers_preserve_skin_texture_and_never_reinsert_the_old_teeth(self):
        self.assertTrue((A/'lip_points.onnx').exists(),'requires skin compositing implementation')
        from lip_fit import skin_mix
        yy,xx=np.indices((80,120))
        img=np.full((80,120,3),145,'uint8')
        img[::2]=155
        target=np.full_like(img,100,dtype='f')
        hard=np.hypot(xx-60,yy-40)<16
        native=hard.copy()
        native[38:42,34:87]=True
        img[native]=251
        alpha=np.clip(1.-(np.hypot(xx-60,yy-40)-25)/8,0,1).astype('f')
        out=skin_mix(img,target,hard,native,alpha,220)
        np.testing.assert_array_equal(out[alpha==0],img[alpha==0])
        self.assertLess(np.max(out[native]),115)
        self.assertGreater(np.std(out[19:24,58:62,0]),1.)
        self.assertTrue(np.isfinite(out).all())


if __name__=='__main__':unittest.main(verbosity=2)
