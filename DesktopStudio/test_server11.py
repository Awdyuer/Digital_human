"""Offline regression suite. Assemble the local ServerV11 package before running."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / os.environ.get('STUDIO_TEST_BUILD','ServerV11')))
os.environ.setdefault('STUDIO_THREADS', '2')
import numpy as np
import cv2 as cv
from compose import Scene, Mouth
from engine import ROOT, MIX, SINGLE, Take, cut, load_image, plan
from lips import CLOSED
from direction import category, bounds, shots, orient
from shadow import Shadow


def config(**kw):
    defaults = dict(name='红色运动鞋', text='试试这双运动鞋，看鞋面，喜欢就点链接吧。',
                    studio=True, sub=False, mix='自然讲解', smart=True, size=100,
                    height=1280, fps=25, gpu=False)
    return {**defaults, **kw}


class Directing(unittest.TestCase):
    def test_short_shoe(self):
        self.assertEqual(len(plan("自然讲解", 4.33, True)), 2)  # legacy desktop unchanged
        self.assertEqual(shots(config(), 4.33, 'shoe', None), [(0., 4.33, 14)])

    def test_pause_without_subtitles(self):
        pcm = np.ones(160000, 'f')*.1
        pcm[57600:62400] = 0
        s = shots(config(text='试试这双鞋'), 10, 'shoe', pcm)
        self.assertEqual(s[1][2], 6)
        self.assertLessEqual(abs(s[1][0]-3.75), .021)
        self.assertEqual(shots(config(text='两款对比'), 4, 'shoe', pcm)[0][2], 17)

    def test_all_edits(self):
        for mix in [*MIX, *SINGLE]:
            for fps in (25, 50):
                for length in (1,4.33,6.59,6.6,9.75,9.76,15.69,15.7,19.51,23.89,23.9,29.3,30):
                    for kind in ('floor', 'small', 'shoe'):
                        s = shots(config(mix=mix, fps=fps), length, kind, None)
                        self.assertEqual(s[-1][1], length)
                        cursor = 0
                        for i,(start,end,a) in enumerate(s):
                            self.assertEqual(cursor, start)
                            self.assertAlmostEqual(start*fps, round(start*fps))
                            self.assertTrue(0 < end-start <= 9.75)
                            self.assertEqual(a==6, i%2==1)
                            if a!=6 and mix in SINGLE:
                                self.assertEqual(a, SINGLE[mix])
                            if a!=6 and mix in MIX and kind=='floor':
                                self.assertLess(a, 11)
                            cursor = end

    def test_multilingual_size(self):
        for a,b in [('earbuds','蓝牙耳机'),('brush','牙刷'),('红色运动鞋','sneaker'),
                    ('solar_light','太阳能灯'),('folding chair','折叠椅'),
                    ('หูฟัง','魔方'),('เก้าอี้','chair'),('STEAMER','蒸锅')]:
            self.assertEqual(category(config(name=a)),category(config(name=b)))
        self.assertEqual(bounds(category(config(name='earbuds')),100)[0],104)
        self.assertEqual(category(config(name='IMG_123',text='ลองใช้แปรงสีฟัน')),'brush')
        self.assertEqual(category(config(name='Chair cover')),'regular')
        self.assertEqual(category(config(name='earbuds',category='pot')),'pot')
        self.assertLess(bounds('small',100)[0],bounds('pot',100)[0])
        self.assertLess(bounds('shoe',50)[0],bounds('shoe',160)[0])

    def test_support(self):
        a = np.zeros((200,200),'f')
        a[50:200,20:38] = 1
        a[20:180,161:180] = 1
        b = np.full((400,400,3),255,'uint8')
        paint = Shadow(True)
        paint(b,a,100,300)
        self.assertLess(b[299,127,0],b[299,200,0])
        self.assertLess(b[279,269,0],b[279,200,0])
        self.assertTrue(np.all(b[:200]==255))

    def test_assets_and_mouth(self):
        item = cut(load_image(ROOT/'examples/brush.png'))
        brush = orient(item,'brush')
        self.assertGreater(brush.shape[1],brush.shape[0]*4)
        pcm = np.zeros(64000,'f')
        pcm[:24000] = .1*np.sin(np.arange(24000)*.096)
        mouth = Mouth(pcm,False,False,per_take=True)
        self.assertEqual(mouth.net.get_providers(),['CPUExecutionProvider'])
        self.assertEqual(set(CLOSED),set(SINGLE.values()))
        for mix,action in SINGLE.items():
            take = Take(action,False,4.)
            at = take.lip[CLOSED[action]]
            self.assertLess(at[31]-at[11],.126)
            scene = Scene(config(mix=mix, name='brush'),item,4.,pcm)
            scene.draw(.2)
            for time in (1.0,1.51,1.95):
                b=scene.draw(time,mouth)
                self.assertEqual(b.shape,(1280,720,3))
            self.assertTrue(np.array_equal(mouth.blender.pose,at))
        for mix in ('双掌托底','侧身回眸'):
            sc = Scene(config(mix=mix,studio=False,name='brush'),item,4.,pcm)
            self.assertEqual(sc.draw(1.4,mouth).shape,(1280,720,3))


if __name__ == '__main__':
    unittest.main(verbosity=2)
