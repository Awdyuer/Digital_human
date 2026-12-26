"""Run against the assembled CPU release, with no network or speech worker."""
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

os.environ.setdefault('STUDIO_TEST_BUILD','ServerV19')
os.environ.setdefault('STUDIO_THREADS','2')
sys.path.insert(0, str(Path(__file__).resolve().parent / os.environ['STUDIO_TEST_BUILD']))

import natural
from articulation import SpeechFrames
from compose import Scene
from natural import NaturalMouth, model_size


class ShotRouting(unittest.TestCase):
    def test_explicit_quality_and_fast_preset_win_over_framing(self):
        for width,expected in ((120,192),(192,192),(193,256),(302,256)):
            self.assertEqual(model_size(dict(lip_quality='auto'),width),expected)
            for quality,size in [('natural',256),('light',192)]:
                self.assertEqual(model_size(dict(lip_quality=quality),width),size)
            for quality in ('auto','natural','light'):
                self.assertEqual(model_size(dict(lip_quality=quality,detail=False),width),144)

    def test_tween_does_not_infer_an_endpoint_in_a_product_shot(self):
        blend=SpeechFrames(SimpleNamespace(fps=50))
        blend.end_frame=2
        infer=Mock(return_value=np.zeros((192,192,3),'f'))
        mouth=SimpleNamespace(infer=infer,rest=np.zeros(100,'f'))
        for i in range(2):
            blend.predict(mouth,None,np.zeros(42,'f'),i/50,0.)
        self.assertEqual([call.args[1] for call in infer.call_args_list],[0.,.02])
        self.assertIsNone(blend.ahead)

    def test_real_scene_routes_both_directions_and_reuses_the_audio_and_decoders(self):
        # A03 (wide) -> product -> A04 (closer) -> product -> A01 / A02 (wide).
        # Sample the head of every shot, keeping the real 50 Hz speech clock.
        cfg=dict(name='',category='shoe',text='看鞋面，看看细节。',mix='迎宾亮相',
                 studio=True,sub=False,follow=False,smart=True,size=100,
                 height=1920,fps=50,gpu=False,detail=True,lip_quality='auto')
        pcm=(.12*np.sin(np.arange(24*16000)*.051)).astype('f')
        scene=Scene(cfg,np.full((70,100,4),255,np.uint8),24.,pcm)
        self.assertEqual([s[2] for s in scene.shots],[9,6,10,6,7,6,8])
        natural.visual.cache_clear()
        with patch('natural.feature_net',wraps=natural.feature_net) as features:
            mouth=NaturalMouth(pcm,cfg)
            self.assertEqual(natural.visual.cache_info().misses,0)
            for start,end,action in scene.shots:
                with patch.object(mouth,'infer',wraps=mouth.infer) as infer:
                    for i in range(2):
                        image=scene.draw(start+i/50,mouth)
                        self.assertEqual(image.shape,(1920,1080,3))
                    shot=mouth.report['shots'][-1]
                    self.assertEqual(shot['action'],action)
                    self.assertEqual(shot['frames'],2)
                    self.assertEqual(shot['inferences'],infer.call_count)
                    if action==6:
                        self.assertIsNone(shot['model'])
                        self.assertIsNone(mouth.blender)
                        infer.assert_not_called()
                    else:
                        size=256 if action==10 else 192
                        self.assertEqual(shot['model'],f'feathertalk_{size}')
                        self.assertEqual(mouth.ref.shape,(size,size,3))
                        self.assertEqual(mouth.blender.input.shape,(size,size,3))
                        self.assertGreater(infer.call_count,0)
                        self.assertEqual(mouth.net.get_providers(),['CPUExecutionProvider'])
            features.assert_called_once()
        self.assertEqual(natural.visual.cache_info().misses,2)
        report=json.loads(json.dumps(cfg['_mouth']))
        self.assertEqual(report['model'],'mixed')
        self.assertEqual(report['skippedFrames'],6)
        self.assertEqual(report['inferences'],sum(s['inferences'] for s in report['shots']))


if __name__=='__main__':
    unittest.main(verbosity=2)
