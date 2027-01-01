"""Regression coverage for the offline release. Assemble ServerV19 first."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('STUDIO_TEST_BUILD','ServerV19')
from test_server18 import *
from test_server19_draft import OfflineDrafts
from test_server19_routing import ShotRouting
import backdrops
from compose import room, Scene
from engine import cv, load_image, ROOT
from direction import soft_room
import service
from fastapi import HTTPException
from pydantic import ValidationError

class LocalStudio(unittest.TestCase):
    def test_available_presets_and_input_boundaries(self):
        opts=service.options()
        self.assertEqual(opts['version'],'2.0' if Path(os.environ['STUDIO_TEST_BUILD']).name in ('ServerV20','ServerV20-build') else '1.9')
        self.assertEqual(len(opts['backgrounds']),6)
        for key in opts['backgrounds']:
            thumb=cv.imdecode(np.frombuffer(service.backdrop(key).body,np.uint8),cv.IMREAD_COLOR)
            self.assertEqual(thumb.shape,(288,162,3))
        with self.assertRaises(HTTPException):
            service.backdrop('not-a-plate')
        with self.assertRaises(HTTPException):
            service.validate_settings(service.Settings(name='鞋',text='看看',background='../other'))
        for style in range(len(opts['styles'])):
            data=service.write(service.Copy(name='牙刷',style=style,choices=True))
            self.assertEqual(len(set(data['choices'])),3)
            for variant,copy in enumerate(data['choices']):
                self.assertEqual(service.write(service.Copy(name='牙刷',style=style,variant=variant)),{'text':copy})
        for bad in ({'style':16},{'variant':3},{'style':-1}):
            with self.assertRaises(ValidationError):
                service.Copy(name='牙刷',**bad)

    def test_background_for_table_floor_detail_and_source(self):
        base=service.Settings(name='折叠椅',text='选一把折叠椅。',mix='大件巡展').model_dump()
        cfg=dict(base,smart=True,height=1280,fps=50,sub=False,gpu=False)
        chair=load_image(ROOT/'examples/chair.png')
        before=Scene(dict(cfg,studio=False),chair,3).draw(1.)
        after=Scene(dict(cfg,studio=False,background='apricot'),chair,3).draw(1.)
        np.testing.assert_array_equal(before,after)
        for floor in [True,False]:
            for flat in [False,True]:
                if floor and flat:continue
                main=set();close=set()
                for code in backdrops.BACKGROUNDS:
                    a=room(1,floor,code)
                    b=soft_room(1,floor,flat,code)
                    self.assertEqual(a.shape,b.shape)
                    self.assertEqual(a.shape,(1280,720,3))
                    main.add(a[::90,::90].tobytes())
                    close.add(b[::90,::90].tobytes())
                    if floor and code in backdrops.PLATES:
                        actual=Scene(dict(cfg,background=code),chair,3).draw(1.)
                        np.testing.assert_array_equal(actual[0,:20],a[0,:20])
                self.assertEqual(len(main),5)
                self.assertEqual(len(close),5)

    def test_saved_template_roundtrip(self):
        cfg=service.Settings(name='红鞋',text='看看红鞋',draft_style=15,background='glacier',preset='high')
        with tempfile.TemporaryDirectory() as tmp,patch.object(service.store,'DATA',Path(tmp)):
            service.store.initialize()
            service.save(service.Template(title='冰蓝示例',settings=cfg))
            saved=service.templates()[0]['settings']
            self.assertEqual((saved['background'],saved['draft_style'],saved['lip_quality']),('glacier',15,'auto'))
            legacy=service.Settings.model_validate(dict(name='耳机',text='戴上听听',studio=False,lip_quality='light'))
            self.assertFalse(legacy.studio)
            self.assertEqual(legacy.background,'studio')
            self.assertEqual(legacy.lip_quality,'light')

if __name__=='__main__':unittest.main()
