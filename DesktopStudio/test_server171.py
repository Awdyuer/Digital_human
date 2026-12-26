"""Assemble with server/prepare.py before running the offline regression suite."""
import os
import unittest

os.environ.setdefault("STUDIO_TEST_BUILD", "ServerV171")
from test_server17 import (FaceFollow, StableLips, FloorShots, MatteAndStage,
    SpeechAndCues, BatchManagement, Directing, Replacements, ContactAndExpression,
    NaturalSpeech, config)
from direction import MIX, SINGLE, shots
import story


class ThemedShots(unittest.TestCase):
    # Openers and closers must both survive a 10-15 second script.
    pairs = {"迎宾亮相": (9, 8), "回眸种草": (10, 9), "小件托掌": (8, 7),
             "大件巡展": (7, 9), "挥手推荐": (0, 4), "重点促单": (2, 5),
             "细节精讲": (18, 14), "对比测评": (17, 16)}

    def people(self, name, seconds, kind="shoe", text="欢迎大家。这款值得推荐。点开链接。", **kw):
        cfg = config(mix=name, text=text, **kw)
        return tuple(a for _, _, a in shots(cfg, seconds, kind, None) if a != 6)

    def test_options_and_saved_settings(self):
        import service
        opts = service.options()
        self.assertEqual(opts["default_mix"], "小羽新版组合")
        self.assertTrue(self.pairs.keys() <= set(opts["mixes"]))
        shown = [k for entries in opts["mix_groups"].values() for k in entries]
        self.assertCountEqual(shown, opts["mixes"])
        self.assertEqual(len(shown), len(set(shown)))
        self.assertIn("经典棚拍", shown)
        for name in self.pairs:
            self.assertTrue(opts["mix_hints"][name])
            cfg = service.Settings(name="运动鞋", text="看看这双鞋", mix=name)
            service.validate_settings(cfg)
            self.assertEqual(service.Settings.model_validate_json(cfg.model_dump_json()).mix, name)

    def test_cadence_and_distinct_openers(self):
        for duration, n in [(4, 1), (12, 2), (18, 3), (26, 4)]:
            routes = set()
            for name, pair in self.pairs.items():
                ids = self.people(name, duration)
                self.assertEqual(len(set(ids)), n, (name, ids))
                self.assertEqual(ids[0], pair[0])
                if n > 1:
                    self.assertEqual(ids[-1], pair[-1])
                routes.add(ids)
            self.assertEqual(len(routes), len(self.pairs))

    def test_consistent_host_and_safe_floor(self):
        families = [set(range(6)), set(range(7, 11)), set(range(11, 19))]
        for name in self.pairs:
            for kind in ("shoe", "small", "floor", "solar", "brush", "pot"):
                for room in (True, False):
                    ids = self.people(name, 27, kind, "看左边。再看右边。对比细节。点开链接。", studio=room)
                    self.assertEqual(len(set(ids)), 4)
                    self.assertTrue(any(set(ids) <= family for family in families))
                    if kind == "floor":
                        self.assertLess(max(ids), 11)
        self.assertEqual(self.people("重点促单", 18), (2, 4, 5))
        self.assertEqual(self.people("挥手推荐", 18), (0, 2, 4))

    def test_explicit_sides_and_palm(self):
        for name in ("迎宾亮相", "回眸种草", "小件托掌", "大件巡展"):
            self.assertEqual(self.people(name, 4, text="先看左边的鞋带。"), (7,))
            self.assertEqual(self.people(name, 4, text="Look on the right."), (8,))
            self.assertEqual(self.people(name, 4, text="看看右边。", follow=False), self.pairs[name][:1])
            self.assertIn(self.people(name, 4, "small", "看看我手里的耳机。")[0], (7, 8))
        self.assertEqual(self.people("小件托掌", 12, "small", "左边是盒盖。右侧是耳机。"), (7, 8))
        self.assertEqual(self.people("小件托掌", 12, "small", "左边是盒盖。右侧是耳机。", follow=False), (8, 7))
        self.assertEqual(self.people("小件托掌", 4, "small", "看看这款"), (8,))
        self.assertEqual(self.people("轻移迎宾", 4, text="看右侧。"), (9,))

    def test_preview_label_matches_replacement(self):
        rows = story.describe([(0., 3., 9)], story.clauses("大家好", 3.), {})
        self.assertIn("双掌迎宾", rows[0]["label"])
        self.assertEqual(SINGLE["轻移迎宾"], 9)

    def test_earbuds_visible_from_first_frame_through_cut(self):
        from compose import Scene
        from gestures import palm
        import numpy as np
        item = np.full((64, 64, 4), 255, "uint8")
        for fps in (25, 50):
            for duration in (6.6, 8., 10.424, 10.7):
                cfg = config(mix="小件托掌", fps=fps, name="蓝牙耳机",
                             text="出门听歌，想让包里少一点零碎？看看这副白色蓝牙耳机。两只耳机收进同一个小盒子，放进随身的小包就能带走。")
                sc = Scene(cfg, item, duration)
                self.assertEqual([k for _,_,k in sc.shots], [8, 6, 7])
                for a, b, k in sc.shots[::2]:
                    sc.draw(a)
                    alpha = [palm(sc.take, t, 1, 0, 0)[2] for t in np.arange(0,b-a,1/fps)]
                    self.assertGreaterEqual(min(alpha), .99, (duration, fps, a, b, k))

    def test_short_takes_show_the_actual_gesture_above_the_desk(self):
        from compose import Scene, fingers
        from direction import camera
        import numpy as np
        item = np.full((80, 140, 4), 255, "uint8")
        for name, n, index, hand in (("挥手推荐", 6.6, 0, 0), ("挥手推荐", 6.6, -1, 0),
                                     ("重点促单", 6.6, -1, 1), ("重点促单", 24, 2, 0)):
            sc = Scene(config(mix=name, follow=False), item, n)
            a, b, _ = sc.shots[index]
            t = (b-a) * .54
            sc.draw(a+t)
            pos = camera(sc.take, t, .54, False)
            points = fingers(sc.take, t, *pos)[hand]
            x, y = points.mean(0)
            self.assertTrue(30 < x < 690 and 260 < y < 760, (name, index, x, y))
            self.assertLess(points[:,1].max(), 795, (name, index))


if __name__ == "__main__":
    unittest.main()
