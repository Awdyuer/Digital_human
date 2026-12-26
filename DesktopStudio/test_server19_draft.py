"""Offline copy checks. No server, model, or network required."""
import unittest

import writing


class OfflineDrafts(unittest.TestCase):
    def test_legacy_indices_and_default_variant(self):
        self.assertEqual(writing.STYLES[:8], [
            '爆款带货', '痛点解决', '省钱推荐', '闺蜜种草',
            '场景营销', '专业讲解', '直播促单', '黄金三秒'])
        args = ('红色运动鞋', '红色鞋面', '运动鞋爱好者', 0)
        self.assertEqual(writing.draft(*args), writing.draft(*args, 0))
        self.assertEqual(writing.draft(*args), writing.draft(*args, writing.VARIANTS))

    def test_unique_templates_with_and_without_product_facts(self):
        self.assertEqual((len(writing.STYLES), writing.VARIANTS), (16, 3))
        for facts in ('', '同色系鞋带、红色鞋面。'):
            drafts = set()
            for style in range(len(writing.STYLES)):
                for variant in range(writing.VARIANTS):
                    with self.subTest(style=style, variant=variant, facts=facts):
                        text = writing.draft('红色运动鞋', facts, '运动鞋爱好者', style, variant)
                        self.assertIn('红色运动鞋', text)
                        self.assertEqual(text.count('运动鞋爱好者'), 1)
                        self.assertNotIn('这款运动鞋爱好者', text)
                        self.assertNotRegex(text, r'[{}]|[。，！？]{2}|全网|秒杀|销量|亲测|最低价')
                        if facts:
                            self.assertIn(facts, text)
                        else:
                            self.assertRegex(text, '鞋面|鞋底|鞋型|脚长')
                        self.assertLessEqual(len(text), 100)
                        drafts.add(text)
            self.assertEqual(len(drafts), 48)

    def test_name_selects_advice_not_an_unconfirmed_spec(self):
        for name, cues in [('蓝牙耳机', '耳机盒|佩戴|耳形'), ('折叠椅', '收纳|座面|支架'),
                           ('太阳能灯', '日照|安装|照明'), ('牙刷', '刷头|刷毛|手柄'),
                           ('蒸锅', '锅|灶台'), ('魔方', '阶数|转动|手掌'),
                           ('椅套', '椅背|座面|尺寸'), ('插座', '插孔|插头|间距')]:
            for variant in range(writing.VARIANTS):
                with self.subTest(name=name, variant=variant):
                    text = writing.draft(name, '', '', 0, variant)
                    self.assertRegex(text, cues)
                    self.assertNotRegex(text, r'\d|免费|包邮|赠送|防水|降噪|限时')

    def test_preserves_numbers_and_punctuation_without_extra_stops(self):
        text = writing.draft(' 试用装 ', ' 19.9元\r\n每包2支！ ', ' 上班族，', 10)
        self.assertIn('19.9元。每包2支！', text)
        self.assertNotRegex(text, r'[。，！？]{2}|\s')
        self.assertIn('试用装', text)


if __name__ == '__main__':
    unittest.main()
