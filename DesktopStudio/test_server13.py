"""Run python server/prepare.py and then python test_server13.py."""
import os
import unittest
os.environ.setdefault('STUDIO_TEST_BUILD','ServerV13')
from test_server12 import Directing, Replacements, Take, config, Scene, ROOT, cut, load_image, setup, tracks, np
from gestures import eyes, apply_blink, expression, speech_expression, lid_frame
from support import PalmProp, hand_layers, support_track
from direction import orient, bounds


class ContactAndExpression(unittest.TestCase):
    def test_subpixel_and_roll(self):
        self.assertEqual(ROOT.name, os.environ['STUDIO_TEST_BUILD'])
        for action,side in ((7,1),(8,-1)):
            path = support_track(action)[88:176]
            self.assertTrue((path[:,2]*side>.18).all())
            self.assertLess(np.abs(np.diff(path[:,2])).max(),.016)
            self.assertGreater(np.std(path[:,0]%1),.14)
            self.assertLess(np.linalg.norm(np.diff(path[:,:2],axis=0),axis=1).max(),2.2)

    def test_depth_and_shadow(self):
        for a in (7,8):
            b,_ = Take(a,False,6.).get(120)
            hand = tracks()[a,120,a-7]
            x,y,s = support_track(a)[120]
            yy,xx = np.ogrid[:b.shape[0],:b.shape[1]]
            depth = ((yy-y)-(xx-x)*s).astype('f')
            skin, front = hand_layers(b,hand,1.,depth)
            u,v = np.rint(hand[4]).astype(int)
            self.assertLess(front[v,u],.01)
            self.assertGreater(skin.sum(),700)
            self.assertGreater(front.sum(),90)
            self.assertFalse((front[depth < -8]>.01).any())
            self.assertFalse(skin[:340].any())

    def test_prop_modes(self):
        for a in (7,8):
            take=Take(a,False,9.75)
            setup(take,9.75,False)
            frame=take.get(120)[0]
            for k in ('brush','small','tiny','phone'):
                key='brush' if k=='brush' else 'earbuds'
                item=orient(cut(load_image(ROOT/f'examples/{key}.png')),k)
                for size in (50,160):
                    prop=PalmProp(item,k,*bounds(k,size),1)
                    b=frame.copy()
                    prop.draw(b,take,.05,1,0,0)
                    self.assertTrue(np.array_equal(frame,b))
                    prop.draw(b,take,5-take.start,1,0,0)
                    self.assertGreater(np.count_nonzero(b!=frame),500)
                    # The tall profile can extend above chin height at 160%.
                    # Check the actual face region and frame boundary.
                    face = slice(360,720) if a==7 else slice(0,360)
                    self.assertTrue(np.array_equal(b[:360,face],frame[:360,face]))
                    self.assertTrue(np.array_equal(b[:120],frame[:120]))
                    self.assertTrue(np.array_equal(b[:,[0,-1]],frame[:,[0,-1]]))
                    self.assertTrue(np.array_equal(b[540:],frame[540:]))

    def test_prosody(self):
        pcm=np.zeros(64000,'f')
        self.assertIsNone(speech_expression(pcm))
        pcm[16000:36500]=.2*np.sin(np.arange(20500)*.08)
        env=speech_expression(pcm)
        self.assertEqual(env.shape,(200,2))
        self.assertLess(env[-1].max(),.001)
        self.assertGreater(env[45:60,0].max(),.45)
        for a in range(7,11):
            take=Take(a,True,4.)
            setup(take,4.,False)
            im,g,p=take.sample(1)
            ref=im.copy()
            expression(im,take,1,None,1)
            self.assertTrue(np.array_equal(im,ref))
            expression(im,take,1,env,1)
            self.assertTrue(np.array_equal(im[:,:,3],ref[:,:,3]))
            self.assertTrue(np.array_equal(im[g[4]-11:],ref[g[4]-11:]))
            if abs(p[40])<.1:
                self.assertGreater(np.count_nonzero(im!=ref),100)

    def test_independent_switches(self):
        pcm = np.zeros(64000,'f')
        pcm[16000:25000]=.1
        item=cut(load_image(ROOT/'examples/earbuds.png'))
        for blink in (False,True):
            for expr in (False,True):
                sc=Scene(config(name='耳机',mix='右站左展',expression=expr,blink=blink),item,4.,pcm)
                sc.draw(1.)
                self.assertEqual(sc.drive is not None,expr)
                self.assertEqual(bool(sc.take.blinks),blink)

    def test_lid_interpolation(self):
        for variant in (0,1):
            for pos in np.arange(.05,8,.29):
                patch=lid_frame(variant,pos)
                self.assertEqual(patch.shape,(64,148,3))
                self.assertEqual(patch.dtype,np.uint8)
        take=Take(7,True,5.)
        setup(take,5.,False)
        t=take.blinks[0][0]
        for dt in (-.15,-.046,0,.065,.21):
            im,g,_=take.sample(t+dt)
            ref=im.copy()
            apply_blink(im,take,t+dt)
            self.assertEqual(np.array_equal(im,ref),dt in (-.15,.21))
            self.assertTrue(np.array_equal(im[g[4]-18:],ref[g[4]-18:]))
            self.assertTrue(np.array_equal(im[:,:,3],ref[:,:,3]))


if __name__=='__main__':
    unittest.main(verbosity=2)

