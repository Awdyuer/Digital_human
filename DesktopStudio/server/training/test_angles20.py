"""A reference cannot reveal the target lips or mix training and holdout clips."""
import json
import unittest
import numpy as np
from geometry20 import BASE,OUT,groups


class AngleSchedule(unittest.TestCase):
    def test_release_calibration_checks_both_inner_contours_and_motion(self):
        from geometry20 import accept_contact
        import copy
        part=dict(cupid=1.,aperture=2.1,corners=1.6,shape_velocity=.88,enamel=5.1,
                  inner_gap=2.3,gap_speed=1.8,lips=7.4)
        parent={'score':.123,'front':part.copy(),'side':part.copy()}
        candidate=copy.deepcopy(parent)
        self.assertFalse(accept_contact(candidate,parent))
        for group in ('front','side'):
            candidate[group]['inner_gap']-=.04
            candidate[group]['aperture']-=.03
        self.assertTrue(accept_contact(candidate,parent))
        for key in part:
            other=copy.deepcopy(candidate)
            other['side'][key]+=.30
            self.assertFalse(accept_contact(other,parent),key)
        candidate['front']['inner_gap']=float('nan')
        self.assertFalse(accept_contact(candidate,parent))

    def test_refinement_must_preserve_lip_tracking_while_improving_openings(self):
        from geometry20 import accept_calibration
        import copy
        old={'score':.124,'front':dict(cupid=1.,aperture=2.2,corners=1.65,shape_velocity=.86),
               'side':dict(cupid=1.27,aperture=2.3,corners=1.57,shape_velocity=.91)}
        trial=copy.deepcopy(old)
        self.assertFalse(accept_calibration(trial,old))
        trial['front']['aperture']=2.08
        self.assertTrue(accept_calibration(trial,old))
        trial['side']['cupid']=1.58
        self.assertFalse(accept_calibration(trial,old))
        trial['side']['cupid']=1.28
        trial['side']['aperture']=2.45
        self.assertFalse(accept_calibration(trial,old))

    def test_no_leaks_or_crossed_cuts_and_both_pose_groups_sampled(self):
        import geometry20 as geo
        self.assertTrue(hasattr(geo,'sequences'),'missing per-angle sequence sampler')
        s=json.loads((BASE/'spans.json').read_bytes())
        pose=np.load(BASE/'pose.npy')
        ids,ref=geo.sequences(s,pose)
        self.assertEqual(set(ids),{'train','test','val'})
        have=set()
        for role in ids:
            last=-1
            for i in ids[role]:
                cut=next(r for r in s if r['lo']<=i<r['hi'])
                self.assertEqual(cut['role'],role)
                self.assertLessEqual(i+11,cut['hi'])
                self.assertTrue(all(cut['lo']<=j<cut['hi'] for j in ref[i]))
                self.assertTrue(all(j<=i-10 or j>=i+20 for j in ref[i]))
                if role!='train':
                    self.assertGreater(i,last)
                    last=i+10
        epoch=geo.balanced(ids['train'],pose,0,np.random.default_rng(11))
        self.assertGreater(len(epoch),800)
        self.assertTrue(set(epoch).issubset(ids['train']))
        self.assertGreater((abs(pose[epoch+5,3])>.047).mean(),.27)
        self.assertLess((abs(pose[epoch+5,3])>.047).mean(),.55)

    def test_trained_visual_checkpoint_was_validated_before_export(self):
        path=OUT/'training.json'
        self.assertTrue(path.exists(),'No paired V2.0 training results')
        data=json.loads(path.read_bytes())
        self.assertGreater(data['steps'],500)
        self.assertGreater(data['selected'],0)
        self.assertLess(data['selected_val']['score'],data['initial_val']['score'])
        self.assertLess(data['onnx_max_abs'],.001)
        self.assertEqual(data['split']['M04'],'test')
        self.assertEqual(data['split']['M17'],'test')
        self.assertEqual(data['split']['M14'],'val')
        self.assertEqual(data['split']['M02'],'val')
        self.assertGreater(data['test']['side']['n'],100)
        self.assertGreater(data['test']['front']['n'],100)


if __name__=='__main__':unittest.main()
