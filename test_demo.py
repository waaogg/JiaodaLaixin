"""Offline contract tests. No API keys or website access required."""
import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timedelta
from lxml import html
import radar_store as st
import radar_service as svc
import radar_sources as src
import radar_rules as rules
import radar_jobs as jobs
import radar_ai as ai
import demo

AT='2026-12-12T14:00:00+08:00'
def frozen_clock():
    return patch.multiple(st,now=lambda:AT,day=lambda:AT[:10],
                       later=lambda m:(datetime.fromisoformat(AT)+timedelta(minutes=m)).isoformat())
class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=src.ROOT,prefix='.radar-tests-')
        self.addCleanup(self.tmp.cleanup)
        for p in (patch.object(st,'HOME',Path(self.tmp.name)),frozen_clock(),patch.dict(os.environ,{'CAMPUS_OFFLINE':'1'})):
            p.start();self.addCleanup(p.stop)
        st.init()
    def runop(self,op,uid='lin',**args):
        return demo.dispatch(op,uid,args)
    def tf(self):
        return self.runop('catalog',q='腾飞杯')['rows'][0]
    def test_demo_flow(self):
        intent=rules.parse_query('我是大二，想参加腾飞杯，三个人，还没有指导老师')
        self.assertEqual((intent['q'],intent['team'],intent['mentor']),('腾飞杯',3,'缺少'))
        self.runop('watch',**intent)
        x=self.runop('dashboard')
        d=self.runop('detail',id=x['watches'][0]['items'][0])
        self.assertEqual([s['date'] for s in d['slots']],['2027-01-08','2027-02-22'])
        self.assertTrue(all(s['before'] and not s['clock'] and s['evidence'] in d['body'] for s in d['slots']))
        self.assertIn('先联系',d['gaps'][1])
        self.assertTrue(all(p['quote'] in d['body'] for p in d['analysis']['points']))
        self.assertEqual(d['analysis']['model'],'deepseek-v4.1-flash')
        self.runop('done',id=d['id'])
        self.runop('profile',goals=['实习'])
        self.assertEqual(self.runop('detail',id=d['id'])['deadline'],'2027-02-22')
        self.assertTrue(self.runop('dashboard')['watches'])
        self.assertFalse(self.runop('dashboard','yu')['watches'])
        self.assertFalse(self.runop('detail','yu',id=d['id'])['done'])
    def test_prefs_and_track(self):
        a,b=[self.runop('dashboard',u) for u in ('lin','yu')]
        row=a['data'][a['picks'][0]]
        other=b['data'][b['picks'][0]]
        self.assertEqual(row['id'],other['id'])
        self.assertEqual(row['nextSlot']['clock'],'14:00')
        self.assertEqual((row['deadline'],other['deadline']),('2026-12-18','2027-04-26'))
        self.assertEqual(len(a['picks']),3)
        d=self.runop('detail',id=row['id'])
        self.assertEqual(d['slots'][2]['status'],'已截止')
        self.assertTrue(any('/jsap/' in r['page'] for r in d['refs']))
        self.assertEqual(rules.phase(d['slots'][0],'2026-12-18T13:59:59+08:00'),'报名中')
        self.assertEqual(rules.phase(d['slots'][0],'2026-12-18T14:00:00+08:00'),'已截止')
        self.assertTrue(any('主办方' in v['title'] for v in d['others']))
        self.runop('done','yu',id=row['id'])
        self.assertEqual(self.runop('detail','yu',id=row['id'])['nextSlot']['kind'],'submit')
    def test_grounds(self):
        answer=svc.ask('lin','腾飞杯报名什么时候截止？',True)
        self.assertIn('2027年1月8日',answer['quote'])
        self.assertIn('1月8日',answer['answer'])
        self.assertEqual(answer['decision']['model'],ai.MODEL)
        with patch.object(ai,'complete',return_value={'points':[dict(label='编造',paragraph=1137)]}):
            with self.assertRaises(ValueError): ai.summarize(dict(title='测试',body='大学生报名截止日期尚未发布。'))
    def test_dedup(self):
        rows=self.runop('catalog',q='三维数字化')['rows']
        hit=[a for a in rows if '19周年' in a['title']]
        self.assertEqual(len(hit),1)
        self.assertTrue({'3','4'}.issubset(hit[0]['sites']))
    def test_unpublished(self):
        self.runop('watch',q='腾飞杯',next=True)
        w=self.runop('dashboard')['watches'][0]
        self.assertFalse(w['items']);self.assertTrue(w['history'])
        self.assertEqual([x['date'] for x in self.runop('replay')],['2025-11-27','2026-12-07'])
        self.runop('watch',q='未来空间新生创意项目')
        self.assertEqual(self.runop('dashboard')['watches'][0]['items'],[])
    def test_private(self):
        self.runop('import',title='测试隐私保障',body='校内实践申请截止时间为2026年12月13日16:00。')
        x=self.runop('dashboard')['personal'][0]
        self.assertEqual(self.runop('detail',id=x)['deadline'],'2026-12-13')
        with self.assertRaises(ValueError): self.runop('detail','yu',id=x)
        with self.assertRaises(ValueError): self.runop('explain',id=x)
        self.runop('remove',id=x)
        self.assertFalse(self.runop('dashboard')['personal'])
    def test_site_types(self):
        self.assertGreaterEqual(len(src.BASE),298)
        self.assertTrue(all(src.BASE[str(i)]['id']==str(i) for i in range(286)))
        self.assertTrue(set(src.EXPANDED).issubset(src.FIRST))
        self.assertEqual(len({s['url'] for s in list(src.BASE.values())[:284]}),283)
        self.assertFalse(any(x['can'] for x in src.BASE.values() if x['mode'] in ('登录办理','关注或入群')))
        for u in ['http://127.0.0.1/', 'https://jwc.xjtu.edu.cn.evil.example/test','https://abc@jwc.xjtu.edu.cn/', 'https://jwc.xjtu.edu.cn:3005/foo','https://jwxt.xjtu.edu.cn/']:
            with self.assertRaises(ValueError): src.safe(u)
    def test_cross_page(self):
        pages=[('<ul><li>2026-12-10<a href="/info/222/1234.htm">这是一份校内报名说明</a></li></ul><a href="/list/b.htm">下页</a>',src.AWARDS),
               ('<li>2026-11-15<a href="/info/222/1235.htm">真实的第二页比赛通知</a></li>','https://jwc.xjtu.edu.cn/list/b.htm')]
        with patch.object(src,'load',side_effect=[(html.fromstring(p),u) for p,u in pages]):
            found,visited,_=src.scan(src.BASE['284'],st.day(),True)
            self.assertEqual((len(found),len(visited)),(2,2));self.assertIn('第二页',found[1]['title'])
    def test_retry_and_fallback(self):
        before=self.tf()
        with patch.object(src,'scan',side_effect=TimeoutError()):
            st.poll('284')
        self.assertEqual(self.tf()['id'],before['id'])
        self.assertTrue(next(x for x in self.runop('sources')['sources'] if x['id']=='284')['error'])
        with patch.object(ai,'enabled',return_value=False):
            x=svc.ask('lin','我想问腾飞杯截止的详细时间',True)
            self.assertTrue(x['rows'] and x['error'] and not x['decision'])
    def test_ambiguity(self):
        text='各学院于2026年12月16日前提交材料。\n学校于2026年12月24日前审核通过提交作品。'
        self.assertEqual(rules.extract(text,'校级选拔'),[])
        x=rules.extract('初赛拟于2026年12月27日举办，报名截止时间为12月13日24时。','比赛')
        self.assertEqual((x[0]['date'],x[0]['clock']),('2026-12-13','24:00'))
        self.assertEqual(rules.extract('报名截止时间为2027年2月30日。','竞赛'),[])
        self.assertEqual(rules.parse_query('我想追踪全国大学生英语竞赛')['q'],'全国大学生英语竞赛')
    def test_versions_pause_and_corrected_deadline(self):
        d={'url':'https://jwc.xjtu.edu.cn/info/1000/001.htm','title':'测试追踪修改走向','date':'2026-12-11','body':'报名截止到2026年12月14日。'}
        with st.db(True) as c: ident=st.record(c,'3',d,AT)
        self.runop('watch',q='测试追踪修改')
        jobs.notify();jobs.notify()
        def count(k): return [m for m in self.runop('dashboard')['messages'] if m['kind']==k]
        self.assertEqual(len(count('临近提醒')),1);self.assertEqual(len(count('追踪动态')),1)
        self.assertEqual(len(count('日报')),1)
        w=self.runop('dashboard')['watches'][0]
        self.runop('pause',id=w['id'])
        with st.db(True) as c: st.record(c,'3',dict(d,body='报名延长至2026年12月19日。'),AT)
        jobs.notify();self.assertEqual(count('原文变更'),[])
        self.runop('pause',id=w['id']);jobs.notify()
        self.assertEqual(len(count('原文变更')),1)
        self.assertEqual(len(count('历史提醒')),1)
        self.assertEqual(len(count('临近提醒')),1)
        self.assertEqual(len(self.runop('detail',id=ident)['versions']),2)
        self.runop('done',id=ident)
        self.assertEqual(count('临近提醒'),[])
        self.runop('cancel',id=w['id']);self.assertFalse(self.runop('dashboard')['watches'])
    def test_conflict(self):
        with st.db(True) as c:
            for i in (1,2):
                st.record(c,'3',dict(title='一项公开竞赛报名截止日期冲突',url=f'https://jwc.xjtu.edu.cn/info/1234/{i}.htm',
                         date=st.day(),body=f'报名截止至2026年12月2{i}日。'),AT)
        a=self.runop('catalog',q='日期冲突')['rows'][0]
        self.assertTrue(a['conflict']);self.assertFalse(a['nextSlot']);self.assertFalse(a['eligible'])

if __name__=='__main__': unittest.main()
