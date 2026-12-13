"""Uploads are never selected by a background job. Only the explicit recognition call can send them."""
import base64
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import radar_ai as ai
import radar_import as imp
import radar_store as st

NOTE='冬日校园分享会\n活动地点：兴庆校区图书馆\n报名截止：12月21日 12:00\n报名材料：报名表、学生证复印件\n下载地址：表格\n地址：北京市某办公楼'
MODEL=dict(title='未在原文出现的错误标题',text=NOTE,points=[
    dict(field='报名截止',quote='报名截止：12月21日 12:00'),dict(field='费用',quote='报名费300元'),
    dict(field='地点',quote='地址：北京市某办公楼'),dict(field='地点',quote='下载地址：表格'),
    dict(field='时间',quote='12月31日'),dict(field='材料',quote='报名表')])
class RecognizeNotice(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(st,'HOME',Path(tmp.name)))
        self.enterContext(patch.object(st,'REHEARSAL',''))
        self.enterContext(patch.dict(os.environ,CAMPUS_OFFLINE='1'))
        st.init()
        self.enabled=self.enterContext(patch.object(ai,'enabled',return_value=True))
        self.call=self.enterContext(patch.object(ai,'complete',return_value=MODEL))
    def test_direct_vision_no_ocr_and_no_auto_save(self):
        encoded=base64.b64encode(b'\x89PNG\r\n\x1a\n'+b'x'*150).decode()
        def counts():
            with st.db() as c:return [c.execute('select count(*) from '+t).fetchone()[0] for t in ('cache','docs','cover_cards')]
        before=counts()
        with patch.object(imp.files,'isolated',side_effect=AssertionError):
            d=imp.recognize(dict(file=encoded,consent=True))
        self.call.assert_called_once()
        self.assertEqual(self.call.call_args.kwargs['image'],'data:image/png;base64,'+encoded)
        self.assertNotIn('原文',self.call.call_args.args[1])
        self.assertEqual(d['title'],'冬日校园分享会')
        self.assertEqual(d['kind'],'image')
        self.assertEqual(d['model'],'deepseek-v4.1-flash')
        self.assertEqual([p['quote'] for p in d['points'] if p['field']=='地点'],['活动地点：兴庆校区图书馆'])
        self.assertTrue(all(p['quote'] in NOTE for p in d['points']))
        self.assertEqual(before,counts())
        with st.db() as c:self.assertEqual(int(st.state(c,'budget:'+st.day())),1)
    def test_original_document_sent_to_model(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('word/document.xml','<body>'+''.join('<p><t>'+t+'</t></p>' for t in NOTE.splitlines())+'</body>')
        data=imp.recognize(dict(file=base64.b64encode(buf.getvalue()).decode(),consent=True))
        self.call.assert_called_once()
        self.assertIsNone(self.call.call_args.kwargs['image'])
        self.assertIn('兴庆校区',self.call.call_args.args[1]['原文'])
        self.assertEqual(data['kind'],'document')
    def test_text_redaction_and_model_errors(self):
        text=NOTE+'\n学号：12345678\n电话：13912345678\n联系人：测试同学'
        data=imp.recognize(dict(text=text,consent=True))
        for s in ('12345678','13912345678','测试同学'):
            self.assertNotIn(s,self.call.call_args.args[1]['原文'])
            self.assertNotIn(s,data['text'])
        self.call.return_value=None
        with self.assertRaisesRegex(ValueError,'识别服务'):imp.recognize(dict(text=text,consent=True))
        self.call.return_value=MODEL
        self.assertTrue(imp.recognize(dict(text=text,consent=True))['points'])
    def test_requires_selection_limits_and_consent(self):
        for args in [dict(text=NOTE),dict(text=NOTE,consent=1),dict(file='???',consent=True),
                     dict(file='YQ==',consent=True),dict(consent=True,text='hi')]:
            with self.assertRaises(ValueError):imp.recognize(args)
        with patch.object(ai,'day_limit',return_value=0),self.assertRaisesRegex(ValueError,'额度'):
            imp.recognize(dict(consent=True,text=NOTE))
        self.enabled.return_value=False
        with self.assertRaisesRegex(ValueError,'未连接'):imp.recognize(dict(text=NOTE,consent=True))
        self.call.assert_not_called()

if __name__=='__main__':unittest.main()
