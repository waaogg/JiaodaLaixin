"""Deterministic tests of agent web/OCR boundaries. No actual provider keys required."""
import json
import os
import socket
import unittest
from unittest.mock import patch

import radar_web as web
import radar_ocr as ocr


class WebTools(unittest.TestCase):
    def setUp(self):
        state=patch.dict(os.environ,{'CAMPUS_OFFLINE':'0','CAMPUS_PAID_SEARCH':'0',
                                    'DEEPSEEK_API_KEY':'','OPENCODE_GO_API_KEY':''})
        state.start()
        self.addCleanup(state.stop)

    def test_official_urls(self):
        for bad in ('https://xjtu.edu.cn.attacker.invalid/path','https://www.xjtu.edu.cn:8989/login',
                    'https://127.0.0.1/', 'https://www.xjtu.edu.cn@localhost/page',
                    'https://nic.xjtu.edu.cn/%6cogin', 'https://nic.xjtu.edu.cn/a/../auth',
                    'https://nic.xjtu.edu.cn/%256Cogin','https://webvpn.xjtu.edu.cn/student',
                    'https://xjtu.edu.cn/abc?token=123','javascript:foo','file://localhost/a',
                    'https://nic.xjtu.edu.cn/a?url=http://localhost','https://xjtu.edu.cn/%5cpath'):
            self.assertFalse(web.is_official(bad),bad)
        self.assertTrue(web.is_official('https://nic.xjtu.edu.cn/info/1681/8596.htm'))
        self.assertTrue(web.is_official('https://tuanwei.xjtu.edu.cn/passage?id=4810'))

    def test_non_public_dns_and_redirect(self):
        conn=web._PublicHTTPS('nic.xjtu.edu.cn')
        for ip in ('192.168.31.1','::1','::ffff:127.0.0.1','169.254.169.254','100.64.0.10'):
            with patch.object(socket,'getaddrinfo',return_value=[(socket.AF_INET,1,0,'',(ip,443))]):
                self.assertRaisesRegex(ValueError,'非公开',conn.connect)
        with patch.object(web,'_PublicHTTPS') as fake:
            reply=fake.return_value.getresponse.return_value
            reply.status=302
            reply.getheader.return_value='https://127.0.0.1/'
            self.assertRaisesRegex(ValueError,'跳转',web.read,web.guides()[0]['url'])
            self.assertEqual(fake.call_count,1)

    def test_offline_guides_and_discovery(self):
        os.environ['CAMPUS_OFFLINE']='1'
        with patch.object(web,'_request',side_effect=AssertionError('unexpected web request')):
            self.assertFalse(web.search('活动')['rows'])
            res=web.discover('学生缓考')
            self.assertEqual(res['mode'],'local')
            self.assertFalse(res['visited'])
            d=web.read(next(g['url'] for g in web.guides() if '教务处' in g['body']))
            self.assertEqual(d['mode'],'local')
            self.assertIn('提前一天',d['body'])
            self.assertIn('校园卡',web.discover('补办校园卡')['rows'][0]['title'])
            self.assertIn('研究生',web.discover('研究生缓考')['rows'][0]['title'])
            events=web.discover('兴庆校区 周末 活动')['rows']
            self.assertTrue(events)
            for row in events:
                self.assertNotRegex(row['title'],'校园卡|缓考|能源服务|校区管理办公室')

    def test_guide_image_revision_and_failure(self):
        guide=next(g for g in web.guides() if g.get('image'))
        page=('<html><img src="'+guide['image']+'"></html>').encode()
        with patch.object(web,'_request',side_effect=[(page,guide['url']),(b'changed',guide['image'])]):
            self.assertRaisesRegex(ValueError,'不一致',web.read,guide['url'])
        with patch.object(web,'_request',side_effect=OSError('network')):
            self.assertRaisesRegex(ValueError,'无法读取',web.read,guide['url'])

    def test_known_lecture_dates_and_locations_are_not_ignored(self):
        origin='https://meeting.xjtu.edu.cn/lecturenotice/'
        q='兴庆校区 周末 讲座'
        first=web._hit('讲座预告 · A',origin+'1.htm')
        wrong=web._hit('讲座预告 · B',origin+'2.htm')
        weekday=web._hit('讲座预告 · C',origin+'3.htm')
        rows=[dict(first,event='2030-04-06',place='兴庆校区'),
              dict(wrong,event='2030-04-06',place='创新港'),wrong,
              dict(weekday,event='2030-04-08',place='兴庆校区'),weekday,
              web._hit('公开讲座',origin.replace('lecturenotice','lecturevideo')+'4.htm')]
        self.assertEqual([r['url'] for r in web._rank(rows,q,5)],[first['url']])

    def test_public_links_and_discovery(self):
        page='<html><li><h3><a data-mdurl="http://new.xjtu.edu.cn/info/121/101.htm">补考与缓考</a></h3><p class="res-desc">审核要求</p></li><h3><a data-mdurl="https://forum.example.org/q">如何申请缓考</a></h3></html>'
        with patch.object(web,'_request',return_value=(page.encode(),web._ENGINE)) as req:
            result=web.search('缓考 手机号: 13000000000 姓名：张同学')
            self.assertEqual([i['official'] for i in result['rows']],[True,False])
            self.assertEqual(result['rows'][0]['summary'],'审核要求')
            self.assertNotIn('张同学',web.unquote(req.call_args.args[0]))
            self.assertNotIn('13000000000',req.call_args.args[0])
            self.assertEqual(req.call_args.kwargs['kind'],'public')
        page='<a href="/info/101/11.htm">本科课程缓考登记</a><a href="https://example.com/invalid.html">学生缓考办理</a>'
        with patch.object(web,'_request',return_value=(page.encode(),web._TEACHING)):
            res=web.discover('缓考')
            self.assertEqual(res['mode'],'live')
            self.assertTrue(all(x['official'] for x in res['rows']))
            self.assertIn('https://jwc.xjtu.edu.cn/info/101/11.htm',[x['url'] for x in res['rows']])

    def test_public_search_falls_back_to_rss(self):
        rss=('<?xml version="1.0"?><rss version="2.0"><channel><item>'
             '<title>校园卡申领</title><link>https://jwc.xjtu.edu.cn/info/1023/1234.htm</link>'
             '<description>新生指南</description></item></channel></rss>').encode()
        with patch.object(web,'_request',side_effect=[ValueError('跳转需要核实'),(rss,web._BING_RSS)]) as request:
            result=web.search('校园卡')
            self.assertEqual(result['mode'],'live')
            self.assertIn('Bing RSS',result['provider'])
            self.assertTrue(result['rows'][0]['official'])
            self.assertEqual(request.call_args.kwargs['kind'],'rss')

    def test_public_search_falls_back_to_official_discovery_when_no_match(self):
        row=web._hit('本科生转专业申请通知','https://jwc.xjtu.edu.cn/info/1093/1234.htm')
        with patch.object(web,'_public_search',return_value=[]), patch.object(
                web,'discover',return_value={'rows':[row],'visited':[web._TEACHING],'mode':'live'}):
            result=web.search('转专业')
            self.assertEqual(result['mode'],'live')
            self.assertTrue(result['rows'][0]['official'])
            self.assertIn(web._TEACHING,result['visited'])

    def test_opt_in_paid_search_and_no_credential_reuse(self):
        os.environ['DEEPSEEK_API_KEY']='demo_search'
        os.environ['OPENCODE_GO_API_KEY']='demo_chat'
        self.assertFalse(web._paid())
        os.environ['CAMPUS_PAID_SEARCH']='1'
        reply={'results':[{'title':'学生活动','url':'https://news.xjtu.edu.cn/info/11/55.htm','snippet':'预告'}]}
        with patch.object(web,'_request',return_value=(json.dumps(reply).encode(),web._DS)) as req:
            result=web.search('学生活动')
            self.assertEqual(req.call_args.kwargs['kind'],'paid')
            self.assertNotIn(b'demo_chat',req.call_args.kwargs['body'])
            self.assertTrue(result['rows'][0]['official'])
        os.environ['DEEPSEEK_API_KEY']='demo_chat'
        self.assertFalse(web._paid())

    def test_official_is_not_model_snippet(self):
        result={'results':[{'title':'学生缓考办法','url':'https://unconfirmed.example.com/path','snippet':'未核实的日期'}]}
        with patch.dict(os.environ,{'DEEPSEEK_API_KEY':'demo','CAMPUS_PAID_SEARCH':'1'}):
            with patch.object(web,'_request',return_value=(json.dumps(result).encode(),web._DS)):
                row=web.search('缓考')['rows'][0]
                self.assertFalse(row['official'])
                self.assertRaises(ValueError,web.read,row['url'])

    def test_ocr_limits_and_spacing(self):
        self.assertRaises(ValueError,ocr.extract,b'abc')
        self.assertRaises(ValueError,ocr.extract,b'\xff\xd8\xff'+b'x'*(6*1024*1024))
        with patch.object(ocr,'_recognize',return_value='通 知\r\n1 2 月 1 6 日 1 5 ： 0 0\nEnglish words'):
            self.assertEqual(ocr.extract(b'\xff\xd8\xff'),'通知\n12月16日15:00\nEnglish words')

    @unittest.skipUnless(os.getenv('CAMPUS_OCR_TEST')=='1','Optional local Windows OCR check with Pillow')
    def test_real_winrt_ocr(self):
        from PIL import Image,ImageDraw,ImageFont
        from io import BytesIO
        im=Image.new('RGB',(1100,230),'white')
        d=ImageDraw.Draw(im)
        font=ImageFont.truetype(os.environ['SystemRoot']+'/Fonts/msyh.ttc',48)
        d.text((50,26),'校园通知  学术讲座',fill='black',font=font)
        d.text((50,120),'开放时间  12月16日  15:00',fill='black',font=font)
        for fmt in ['PNG','JPEG']:
            b=BytesIO()
            im.save(b,fmt)
            res=ocr.extract(b.getvalue())
            self.assertIn('校园通知',res)
            self.assertIn('12月16日15:00',res)


if __name__=='__main__':
    unittest.main()
