"""Offline coverage for poster selection, edition safety, cache and load deferral."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lxml import html

import radar_covers as cv
import radar_cover_media as media
import radar_sources as src
import radar_store as st

ROOT='https://jwc.xjtu.edu.cn/info/1172/10507.htm'
DOC=dict(title='2026年第十八届云端编程挑战赛',body='报名截止2026年12月20日 16:00',url=ROOT,stamp='2025-12-01',files=[])

class CoverSelection(unittest.TestCase):
    def test_topic(self):
        for phrase,key in [('阅读分享会','read'),('校园十佳歌手大赛','music'),('机器人比赛','robot'),('AI 黑客松','ai'),
            ('志愿者招募','volunteer'),('无人机竞速赛','flight'),('关于举办数学建模竞赛的通知','math'),
            ('个人信息公示','plain'),('考试期间停课','plain'),('科技创新奖获奖名单','plain')]:
            self.assertEqual(cv.topic(phrase),key,phrase)
        self.assertEqual(cv.topic('飞行体验活动','征集校园风景影像，以照片形式提交'),'camera')
        self.assertGreaterEqual(len(cv.THEMES),26)

    def test_no_manual_or_private_search(self):
        with patch.object(media,'search_event_images',side_effect=AssertionError):
            for attrs in [dict(owner='lin'),dict(title='比赛获奖名单'),dict(body='不允许转载'),dict(url='https://example.org/a')]:
                self.assertIsNone(media.choose({**DOC,**attrs}))

    def test_html_candidate_controls(self):
        node=html.fromstring('<article><img src="/event.jpg" alt="海报"><img src="/logo.png"><img src="/qr.png" alt="二维码">'
            '<img src="/too.png" width="60"><img src="https://outside.example/photo.jpg"><img src="data:text/plain,x">'
            '<a href="/abc">大赛官网</a><img src="/unknown.svg"></article>')
        hints=cv.extract_images(node,ROOT)
        self.assertEqual([x['kind'] for x in hints],['image','page'])
        self.assertTrue(hints[0]['url'].endswith('/event.jpg'))
        self.assertEqual(cv.extract_images(node,'https://unknown.example/a'),[])

    def test_search_checked_edition(self):
        origin='https://jwc.xjtu.edu.cn/else.htm'
        rows=[dict(url=origin,title=DOC['title'],official=True),dict(url=ROOT,title='2026年别的挑战赛',official=True)]
        def page(u,d,cross):
            return ([dict(origin=u)] if cross else []),[]
        with patch.object(media,'read_page',side_effect=page),patch.object(media.web,'discover',return_value=dict(rows=rows)):
            self.assertEqual(list(media.search_event_images(DOC)),[dict(origin=origin)])
        self.assertTrue(media.same_event(DOC,'第18届云端编程挑战赛',cross=True))
        for text in ('第17届云端编程挑战赛','云端编程挑战赛','2025年第18届云端编程挑战赛','第18届云端编程挑战赛扫码进群'):
            self.assertFalse(media.same_event(DOC,text,cross=True))
        self.assertFalse(media.dates_valid(DOC,'12月21日 16:00'))
        self.assertFalse(media.dates_valid(DOC,'12月20日 18:00'))
        self.assertTrue(media.dates_valid(DOC,'12月20日 16:00'))

    def test_high_load_and_offline_skip_before_network(self):
        with patch.object(cv,'room_for_media',return_value=False),patch.object(media,'choose',side_effect=AssertionError):
            media.run_once()
        with patch.dict(os.environ,CAMPUS_OFFLINE='1'):
            self.assertFalse(cv.room_for_media(0))

    def test_qr_and_size(self):
        try:
            import zxingcpp
            from PIL import Image,ImageDraw
        except ImportError:self.skipTest('Optional media dependencies are not installed')
        im=Image.new('RGB',(1000,710),'#80388A')
        ImageDraw.Draw(im).rectangle((50,25,800,315),fill='#FFCC77')
        def png(im):
            stream=io.BytesIO();im.save(stream,'PNG');return stream.getvalue()
        label=dict(hint='宣传海报',origin=ROOT,cross=False)
        with patch.object(media,'recognize',return_value=DOC['title']):
            result=media.validate_image(png(im),DOC,label)
            self.assertLessEqual(len(result['tiny']),80*1024)
            self.assertLessEqual(len(result['full']),460*1024)
            self.assertEqual(result['full'][:2],b'\xff\xd8')
            self.assertRegex(result['tint'],r'^#[0-9a-f]{6}$')
            self.assertIsNone(media.validate_image(png(im.resize((100,70))),DOC,label))
            matrix=zxingcpp.create_barcode('cover-test',zxingcpp.BarcodeFormat.QRCode).to_image(scale=20)
            qr=Image.frombytes('L',(matrix.shape[1],matrix.shape[0]),bytes(matrix))
            self.assertIsNone(media.validate_image(png(qr),DOC,label))

class CoverStore(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(st,'HOME',Path(tmp.name)))
        self.enterContext(patch.object(st,'REHEARSAL',''))
        self.enterContext(patch.dict(os.environ,CAMPUS_PUBLIC_HOST='',CAMPUS_OFFLINE='1'))
        st.use_snapshot_clock();st.init()
        self.c=self.enterContext(st.db(True))
        self.d=dict(self.c.execute('select * from docs where url=?',(src.OFFICIAL,)).fetchone())

    def test_selection_and_limits(self):
        c,d=self.c,self.d
        cv.attach(c,[d])
        self.assertEqual(d['cover']['theme'],'blue')
        self.assertFalse(cv.apply_model(c,d,'https://example.org/i.jpg'))
        self.assertFalse(cv.apply_model(c,d,'music'))
        self.assertTrue(cv.apply_model(c,d,'blue'))
        cv.manual(c,d['id'],'music',1)
        self.assertFalse(cv.apply_model(c,d,'blue'))
        cv.attach(c,[d]);self.assertEqual(d['cover']['picked'],'manual')
        cv.manual(c,d['id'],'auto')
        cv.attach(c,[d]);self.assertEqual(d['cover']['theme'],'blue')
        with patch.dict(os.environ,CAMPUS_PUBLIC_HOST='site.example'):
            with self.assertRaises(ValueError):cv.manual(c,d['id'],'read')

    def test_paper_presets_survive_refresh_and_reset(self):
        c,d=self.c,self.d
        for choice in range(6):
            cv.manual(c,d['id'],'plain',choice)
            cv.attach(c,[d])
            self.assertNotIn('cover',d)
            self.assertEqual(d['paperVariant'],choice)
            self.assertFalse(cv.apply_model(c,d,'blue'))
        for choice,n in [('plain',6),('read',3),('plain',-1)]:
            with self.assertRaises(ValueError):cv.manual(c,d['id'],choice,n)
        cv.manual(c,d['id'],'auto')
        cv.attach(c,[d])
        self.assertNotIn('paperVariant',d)
        self.assertEqual(d['cover']['theme'],'blue')
        with patch.dict(os.environ,CAMPUS_PUBLIC_HOST='site.example'):
            with self.assertRaises(ValueError):cv.manual(c,d['id'],'plain',0)

    def test_media_version_and_cleanup(self):
        c,d=self.c,self.d
        d['candidates']=c.execute('select candidates from cover_cards where id=?',(d['id'],)).fetchone()[0]
        sample=dict(tiny=b'tiny',full=b'full',hash='a'*64,origin=d['url'],tint='#194337')
        self.assertFalse(media.store_result(c,dict(d,rev='old'),sample))
        self.assertFalse(media.store_result(c,dict(d,candidates='old'),sample))
        self.assertTrue(media.store_result(c,d,sample))
        self.assertEqual(cv.image(c,sample['hash']),b'tiny')
        self.assertEqual(cv.image(c,sample['hash'],True),b'full')
        d['validity']='expired';cv.attach(c,[d]);self.assertNotIn('photo',d['cover'])
        cv.manual(c,d['id'],'blue',0)
        self.assertFalse(media.store_result(c,d,sample))
        cv.prune(c)
        self.assertIsNone(cv.image(c,sample['hash']))
        self.assertEqual(c.execute('select count(*) from cover_media').fetchone()[0],0)

if __name__=='__main__':unittest.main()
