"""Server 1.2. Run after python server/prepare.py, with no network."""
import json
import os
import unittest

os.environ.setdefault('STUDIO_TEST_BUILD','ServerV12')
from test_server11 import Directing, config, Scene, Take, ROOT, cut, load_image, shots, np
from engine import A, offsets
from contact import tracks
from direction import setup, camera, LABELS
from gestures import apply_blink, eyes, palm
from lips import CLOSED, LipBlend


class Replacements(unittest.TestCase):
    def test_manifest(self):
        records = json.loads((A/'actions12.json').read_text('utf8'))
        self.assertEqual(ROOT.name,os.environ['STUDIO_TEST_BUILD'])
        for a in range(7,11):
            meta=records[str(a)]
            self.assertEqual(meta['faces'],240)
            self.assertLess(meta['max_drift'],1.)
            self.assertEqual(meta['neutral'],CLOSED[a])
            self.assertEqual(meta['hand_frames'],[240,240])
            self.assertTrue(np.all(tracks()[a,:,:,9,0]>0))
            self.assertEqual(len(offsets(a)),240)
            self.assertEqual((A/f'warp{a}.bin').stat().st_size,239*2*80*46*2)
            take=Take(a,True,6)
            self.assertTrue(np.isfinite(take.lip).all())
            for k in (0,60,120,180,239):
                b,g=take.get(k)
                w,x,y=g[2:]
                self.assertEqual(b.shape,(1260,720,4))
                self.assertGreater(b[y,x,3],240)
                self.assertLess(b[5,5,3],8)
                self.assertTrue(np.all(np.abs(take.lip[k,:40])<.42))
                self.assertGreater(w,60)

    def test_blinks(self):
        for a in range(7,11):
            take=Take(a,True,8.7)
            setup(take,8.7,False)
            self.assertTrue(take.blinks)
            original=eyes(a)
            gaps=np.linalg.norm(original[:,[4,6]]-original[:,[5,7]],axis=2).mean(1)
            native=np.flatnonzero(gaps<np.median(gaps)*.82)/24-take.start
            for t,variant in take.blinks:
                self.assertTrue(np.all(abs(native-t)>2.36))
                b,g,p=take.sample(t)
                before=b.copy()
                apply_blink(b,take,t)
                diff=(before!=b).any(axis=2)
                self.assertGreater(diff.sum(),180)
                self.assertLess(diff.sum(),3300)
                self.assertTrue(np.array_equal(b[:,:,3],before[:,:,3]))
                self.assertFalse(diff[g[4]-18:].any())
            if a==10:
                self.assertGreater(len(native),0)
            setup(take,8.7,False,blink=False)
            self.assertFalse(take.blinks)
            setup(take,1.,False)
            self.assertFalse(take.blinks)

    def test_preserve_live_pause(self):
        for a in range(7,11):
            take=Take(a,False,5)
            b,g,p=take.sample(1.75)
            before=b.copy()
            _,_,w,x,y=g
            q=b[y-round(.35*w):y-round(.35*w)+w,x-w//2:x-w//2+w]
            LipBlend(take).blend(q,w//2,round(.35*w),p,0,None,1)
            self.assertTrue(np.array_equal(before,b))

    def test_view_and_palm(self):
        for a in (7,8):
            for length in (1.,3.2,5.6,9.75):
                take=Take(a,True,length)
                setup(take,length,False)
                scale,dx,dy=camera(take,length/2,.5,False)
                x,y,opacity=palm(take,length/2,scale,dx,dy)
                self.assertTrue(x<240 if a==7 else x>480)
                self.assertTrue(355<y<685)
                self.assertGreater(opacity,.98)
                self.assertTrue(493-40<dx+scale*take.base[1]<493+40 if a==7
                                else 227-40<dx+scale*take.base[1]<227+40)
                if length>9:
                    self.assertEqual(palm(take,.05,scale,dx,dy)[2],0.)
                    self.assertEqual(palm(take,length-.05,scale,dx,dy)[2],0.)

    def test_combo(self):
        for kind in ('floor','shoe','brush','small'):
            cfg=config(mix='小羽新版组合')
            timeline=shots(cfg,26.,kind,None)
            self.assertEqual(sorted(a for _,_,a in timeline if a!=6),[7,8,9,10])
        for mix in LABELS:
            for room in (True,False):
                for item,name in [('earbuds','蓝牙耳机'),('chair','折叠椅')]:
                    sc=Scene(config(mix=mix,studio=room,name=name),cut(load_image(ROOT/f'examples/{item}.png')),5.)
                    self.assertEqual(sc.draw(2.5).shape,(1280,720,3))


if __name__=='__main__':
    unittest.main(verbosity=2)
