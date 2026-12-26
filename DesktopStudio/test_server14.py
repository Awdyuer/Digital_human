"""CPU regression suite. Run server/prepare.py before this test file."""
import os
import unittest
import json
import sys
from pathlib import Path

os.environ.setdefault('STUDIO_TEST_BUILD','ServerV14')
from test_server13 import Directing, Replacements, ContactAndExpression, config, Take, ROOT, Scene, setup, cut, load_image, np
from direction import camera
from compose import room
import cv2 as cv

class FloorShots(unittest.TestCase):
    def test_all_full_length_anchors(self):
        for a in [0,1,2,3,4,5,7,8,9,10]:
            take=Take(a,True,6.)
            setup(take,6.,True)
            poses=[camera(take,t,t/6,True) for t in (.02,1.,2.75,4.,5.95)]
            self.assertLess(np.ptp([dx for s,dx,dy in poses]),.1)
            for s,dx,dy in poses:
                self.assertTrue(980<take.ground*s+dy<1030,(a,s,dy))
    def test_studio_has_both_shadows(self):
        for mix in ['轻移迎宾','右站左展','左站右展','侧身回眸']:
            for h in (1280,1920):
                item=cut(load_image(ROOT/'examples/chair.png'))
                sc=Scene(config(name='折叠椅',mix=mix,height=h),item,4.)
                b=sc.draw(2.)
                q=h/1280
                x=round({7:507,8:213,9:452,10:507}[sc.take.a]*q)
                base=room(q,True)
                for side in (-1,1):
                    cx=x+round(side*25*q); y=round(1002*q)
                    shoe=b[y-round(22*q):y+1,cx-round(13*q):cx+round(13*q)]
                    self.assertLess(shoe.mean(),110)
                    strip=np.s_[y+1:y+round(6*q),cx-12:cx+12]
                    self.assertGreater((base[strip].astype('f')-b[strip]).mean(),6)
    def test_ankles_and_holes(self):
        from grounding import recover
        for a in [0,1,2,3,4,5,7,8,9,10]:
            take=Take(a,True,5.)
            setup(take,5.,True)
            for idx in (3,61,127,177,236):
                im=take.get(idx)[0].copy()
                recover(im,take)
                l,r=take.soles
                zone=im[take.ground-95:take.ground-25,l:r]  # exclude wooden furniture in the legacy backgrounds
                b,g,r,a0=cv.split(zone.astype('f'))
                skin=(r-b>32)&(r-g>20)&(g>85)
                if skin.sum()>200:
                    self.assertGreater(np.mean(a0[skin]>165),.96,(a,idx))
                self.assertTrue(np.all(im[:5,:,3]<30))


class MatteAndStage(unittest.TestCase):
    def test_transparent_input_and_crop(self):
        from isolation import isolate
        p=load_image(ROOT/'examples/chair.png')
        matte,meta=isolate(p,{'name':'椅子'})
        self.assertEqual(meta['source'],'alpha')
        self.assertTrue(np.array_equal(matte,cut(p)))
        plain=np.full((96,128,4),255,np.uint8)
        b,meta=isolate(plain,{'auto':False,'crop':(.25,0,.75,.5)})
        self.assertEqual(b.shape,(48,64,4))
        with self.assertRaises(ValueError):
            isolate(plain,{'crop':(.45,.5,.47,.52)})
    def test_dont_discard_long_product(self):
        from screenshot import hero_rect,find_controls
        b=np.full((890,290,4),252,'uint8')
        b[111:712,125:175,:3]=[79,138,171]
        self.assertIsNone(hero_rect(b))
        cv.circle(b,(104,240),23,(255,255,255,255),-1)
        self.assertFalse(any(icon.kind=='play' for icon in find_controls(b)))
    def test_play_control_must_have_ring_and_triangle(self):
        from screenshot import find_controls
        b=np.full((540,540,3),80,'uint8')
        cv.circle(b,(270,270),56,(255,255,255),2)
        cv.fillConvexPoly(b,np.int32([[257,246],[257,294],[294,270]]),(255,255,255))
        self.assertTrue(any(c.kind=='play' for c in find_controls(b)))
        cv.circle(b,(270,270),56,(80,80,80),5)
        self.assertFalse(any(c.kind=='play' for c in find_controls(b)))
    def test_adjacent_folding_frames(self):
        from isolation import Candidate, separate_frame
        a=np.zeros((300,410),'uint8')
        cv.fillConvexPoly(a,np.int32([[13,10],[92,10],[193,113],[193,145],[14,151]]),255)
        fabric=a.copy()
        cv.line(a,(165,143),(83,221),255,5)
        cv.line(a,(69,148),(187,221),255,5)
        cv.line(a,(35,148),(51,222),255,5)
        cv.line(a,(185,143),(197,162),255,9)
        seat=Candidate(fabric,(13,10,181,142),.91,'fastsam-s')
        first=Candidate(a,(13,10,190,216),.94,'yolo11n-seg')
        second=Candidate(np.roll(a,152,1),(165,10,190,216),.86,'yolo11n-seg')
        self.assertTrue(np.array_equal(a,separate_frame(a,first,[first,seat])))
        out=separate_frame(a,first,[first,seat,second])
        self.assertEqual(out[160,196],0)
        self.assertGreater(out[219,185],130)
        self.assertGreater(out[150,158],130)
        self.assertEqual(out[155,172],0)
    def test_kettle_glint_preserves_handle(self):
        import isolation
        alpha=np.zeros((400,350),'uint8')
        cv.rectangle(alpha,(45,38),(294,366),255,-1)
        cv.rectangle(alpha,(181,91),(253,245),0,-1)
        cv.rectangle(alpha,(18,91),(75,136),255,-1)
        other=alpha.copy()
        cv.fillConvexPoly(alpha,np.int32([[23,90],[44,90],[34,126]]),0)
        other[91:245,181:253]=255
        fixed=isolation.reflective_spout(alpha.copy(),other)
        self.assertEqual(fixed[109,33],255)
        self.assertEqual(fixed[130,202],0)
        self.assertEqual(isolation.reflective_spout(alpha.copy(),alpha)[109,33],0)
    def test_power_and_kettle(self):
        from direction import category
        self.assertEqual(category(config(name='USB多孔插座')),'power')
        self.assertEqual(category(config(name='电热水壶')),'kettle')
    def test_shadows_follow_oblique_underside(self):
        from shadow import low_profile
        alpha=np.zeros((120,190),'f')
        cv.fillConvexPoly(alpha,np.int32([[0,55],[66,2],[189,58],[130,119]]),1.)
        x,y,m=low_profile(alpha)
        for i in [10,60,115,160]:
            bottom=np.flatnonzero(alpha[:,i])[-1]+1
            self.assertLess(m[bottom-120-y,i-x,0],.88)
    def test_steady_and_dynamic_views(self):
        from product import Display
        from direction import soft_room
        item=load_image(ROOT/'examples/earbuds.png')
        for mode in ['steady','auto','macro']:
            d=Display(item,'small',104,116,False,False,mode)
            b=soft_room(1,False,False).copy()
            first=d.detail(b.copy(),0,0.,'盒盖')
            last=d.detail(b.copy(),0,.96,'盒盖')
            self.assertEqual(np.array_equal(first,last),mode=='steady')
            first[100:300]=0
            self.assertFalse(np.array_equal(first,d.detail(b.copy(),0,0.,'盒盖')))


class SpeechAndCues(unittest.TestCase):
    def test_scripts_follow_without_forcing_single(self):
        import story
        from direction import shots
        self.assertEqual(story.intent('两边都有把手'),'局部细节')
        cfg=config(mix='小羽新版组合')
        self.assertEqual(shots({**cfg,'text':'看左边的手柄。'},4,'kettle',None)[0][2],7)
        self.assertEqual(shots({**cfg,'text':'看看右侧的这双鞋。'},4,'shoe',None)[0][2],8)
        self.assertEqual(shots({**cfg,'mix':'轻移迎宾','text':'右边'},4,'shoe',None)[0][2],9)
        self.assertEqual(shots({**cfg,'follow':False,'text':'右边'},4,'shoe',None)[0][2],9)
    def test_keep_presenter_for_named_hand(self):
        from direction import shots
        from story import intent
        parts=[[0,2.6,'来个挑战吗？'],[2.7,4.13,'看看我手里的魔方。'],[4.20,6.05,'先拼好一面。'],[6.12,8.42,'再试试六面。']]
        cfg=config(name='三阶魔方',mix='小羽新版组合',fps=50,_segments=parts,text=''.join(i[2] for i in parts))
        flow=shots(cfg,8.42,'small',None)
        self.assertEqual(flow[1][2],6)
        self.assertGreaterEqual(flow[1][0],4.12)
        self.assertIn(flow[0][2],(7,8))
        self.assertEqual(intent('上面是太阳能板'),'局部细节')
    def test_adjust_macro_duration_for_short_speech(self):
        from direction import shots
        parts=[[0,2.1,'想来个挑战吗？'],[2.21,4.52,'看看我手里的三阶魔方。'],[4.6,6.05,'先拼好一面。'],[6.12,8.2,'再试试六面。']]
        for fps in (25,50):
            cfg=config(name='三阶魔方',mix='小羽新版组合',fps=fps,_segments=parts,text=''.join(i[2] for i in parts))
            first,insert,last=shots(cfg,8.2,'small',None)
            self.assertGreater(insert[0],4.52)
            self.assertAlmostEqual(insert[0],first[1])
            self.assertAlmostEqual(insert[1],last[0])
            self.assertGreaterEqual(insert[1]-insert[0],1.1)
            self.assertGreater(last[1]-last[0],2.2)
    def test_spoken_breaks_drive_shots_and_captions(self):
        text='早上好。近看这个手柄。点开链接吧。'
        parts=[[.01,3.6,'早上好。'],[3.72,5.72,'近看这个手柄。'],[5.86,9.8,'点开链接吧。']]
        c=config(name='水壶',mix='小羽新版组合',sub=True,_segments=parts,text=text)
        sc=Scene(c,load_image(ROOT/'examples/earbuds.png'),10)
        self.assertLess(abs(sc.shots[1][0]-3.72),.03)
        self.assertEqual(sc.timeline[1]['tag'],'局部细节')
        self.assertEqual(sc.timeline[-1]['action'],8)
        self.assertTrue(np.allclose(sc.ends,[3.6,5.72,9.8]))
        self.assertEqual(sc.words[0],'早上好')
    def test_glance_returns_to_camera_and_respects_blinks(self):
        from gestures import plan_attention,glance
        shot={'start':0.,'end':5.,'tag':'展示','cue':1.7}
        for i in (7,8,9):
            take=Take(i,True,5.)
            setup(take,5.,False)
            plan_attention(take,shot,False,True)
            t=take.attention[0]
            im,g,_=take.sample(t);ref=im.copy()
            glance(im,take,t+.45)
            self.assertTrue(np.array_equal(im,ref))
            glance(im,take,t)
            pixels=np.any(ref!=im,axis=2)
            self.assertTrue(10<pixels.sum()<670)
            self.assertFalse(pixels[g[4]-15:].any())
            self.assertTrue(np.array_equal(ref[:,:,3],im[:,:,3]))
            take.blinks=[(t,0)]
            glance(ref,take,t)
            self.assertTrue(np.array_equal(ref,take.sample(t)[0]))
            plan_attention(take,shot,False,False)
            self.assertIsNone(take.attention)
    def test_timing_and_transient_guard(self):
        from articulation import SpeechFrames
        from types import SimpleNamespace
        class Fake:
            rest=np.zeros(120,dtype='f')
            def infer(self,src,at):
                return np.full((144,144,3),100*at,'f')
        for fps in [25,50]:
            predictor=SpeechFrames(SimpleNamespace(fps=fps))
            pose=np.zeros(42,dtype='f')
            for i in range(7):
                x=predictor.predict(Fake(),None,pose,i/fps,0.)
                self.assertAlmostEqual(x.mean(),100*i/fps,places=4)
            self.assertEqual(predictor.steps,7 if fps==25 else 4)
        pose[40]=.36
        for i in range(7,12):predictor.predict(Fake(),None,pose,i/50,0.)
        self.assertEqual(predictor.steps,9)
    def test_prosody_fades_and_emphasis(self):
        import prosody
        sr=24000
        tones=np.sin(np.arange(sr,dtype='f')*.054)*.3
        def clip(s,f=''):return prosody.shape(tones,sr,'看看这款红色运动鞋。',s,f,False)
        base=clip('natural')
        alt=clip('natural','红色')
        self.assertGreater(alt[9000:15000].std(),base[9000:15000].std()*1.05)
        for s in prosody.PARAMS:
            a=clip(s)
            self.assertLess(max(abs(a[0]),abs(a[-1])),1e-5)
            self.assertTrue(np.isfinite(a).all())
        self.assertIn('1.25',''.join(prosody.units('尺寸是1.25厘米。')))

class BatchManagement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp=tempfile.TemporaryDirectory()
        cls.saved=os.environ.get('STUDIO_DATA')
        os.environ['STUDIO_DATA']=cls.tmp.name
        from fastapi.testclient import TestClient
        import service
        cls.service=service
        cls.db=service.store
        cls.db.DATA=service.DATA=Path(cls.tmp.name).resolve()
        cls.client=TestClient(service.app) # No lifespan: explicitly control claim/finish races.
        cls.db.initialize()
        cls.cfg=dict(name='耳机',text='这款耳机适合通勤。',delivery='warm',motion='macro',subject=2,crop=[0,0,.9,.9])
    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.tmp.cleanup()
        if cls.saved is None:os.environ.pop('STUDIO_DATA',None)
        else:os.environ['STUDIO_DATA']=cls.saved
    def upload(self,**kwargs):
        return self.client.post('/api/jobs',data={'settings':json.dumps({**self.cfg,**kwargs})},
                  files={'image':('demo.png',(ROOT/'examples/earbuds.png').read_bytes(),'image/png')})
    def test_cancellation_before_atomic_publish(self):
        r=self.upload()
        self.assertEqual(r.status_code,202)
        key=r.json()['id']
        row,ev=self.db.claim()
        self.assertEqual(row['id'],key)
        p=self.db.folder(key)/'result.tmp';p.write_bytes(b'partial')
        self.assertEqual(self.client.post('/api/jobs/'+key+'/cancel').json()['state'],'cancelling')
        self.assertTrue(ev.is_set())
        self.db.finish(key,1.3,'done','ok',p)
        self.assertFalse((p.parent/'video.mp4').exists())
        self.assertEqual(self.client.get('/api/jobs/'+key).json()['state'],'cancelled')
        self.assertEqual(self.client.get('/api/jobs/'+key+'/video').status_code,409)
        self.assertEqual(self.client.post('/api/jobs/'+key+'/retry').status_code,200)
        self.assertEqual(self.client.post('/api/jobs/'+key+'/cancel').json()['state'],'cancelled')
    def test_history_snapshot_and_pins(self):
        key=self.upload().json()['id']
        row,_=self.db.claim()
        self.db.finish(key,.3,'failed','example')
        url='/api/history/preview?days=0&scope=all'
        keys=self.client.get(url).json()['keys']
        self.assertIn(key,keys)
        self.client.post('/api/jobs/'+key+'/pin?value=true')
        later=self.upload().json()['id']
        self.client.post('/api/jobs/'+later+'/cancel')
        pending=self.upload().json()['id']
        def remove(ids):return self.client.post('/api/history/remove',json={'keys':ids}).json()['deleted']
        self.assertNotIn(key,remove([*keys,pending,'../../unknown']))
        self.assertTrue(all((self.db.folder(i)/'input').exists() for i in [key,later,pending]))
        self.client.post('/api/jobs/'+key+'/pin?value=false')
        self.assertEqual(remove([key]),[key])
        self.assertEqual(self.client.get('/api/jobs/'+key).status_code,404)
        self.client.post('/api/jobs/'+pending+'/cancel')
    def test_invalid_input(self):
        for values in [{'crop':[.9,.9,.2,.4]},{'subject':-1},{'text':'   '},{'size':490},{'delivery':'bad'}]:
            self.assertEqual(self.upload(**values).status_code,422)
        self.assertEqual(self.client.post('/api/jobs',headers={'origin':'https://other.example'}).status_code,403)
    def test_template_roundtrip(self):
        payload={'title':'耳机直播','settings':{**self.cfg,'api_key':'never stored'}}
        res=self.client.post('/api/templates',json=payload)
        self.assertEqual(res.status_code,201)
        self.assertEqual(self.client.post('/api/templates',json=payload).status_code,409)
        self.db.initialize()
        data=self.client.get('/api/templates').json()
        self.assertEqual(data[0]['settings']['text'],self.cfg['text'])
        self.assertEqual(data[0]['settings']['delivery'],'warm')
        self.assertFalse(any(k in data[0]['settings'] for k in ['crop','subject','api_key']))
        self.assertEqual(self.client.post('/api/templates/'+data[0]['id']+'/delete').status_code,200)
        self.assertFalse(self.client.get('/api/templates').json())
    def test_worker_recovery(self):
        k=self.upload().json()['id']
        self.db.claim()
        self.db.initialize()
        self.assertEqual(self.db.summary(k)['state'],'queued')
        self.db.claim()
        self.db.cancel(k)
        self.db.initialize()
        self.assertEqual(self.db.summary(k)['state'],'cancelled')
        self.assertNotIn(k,self.client.get('/api/history/preview?days=1').json()['keys'])


if __name__=='__main__':
    unittest.main(verbosity=2)

