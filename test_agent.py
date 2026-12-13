"""Harness contract tests. All websites and inference providers are mocked."""
import os
import tempfile
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import radar_agent as ag
import radar_ai as ai
import radar_rules as rules
import radar_sources as src
import radar_store as st

AT='2026-12-12T14:15:00+08:00'
GUIDE='https://jwc.xjtu.edu.cn/info/1023/4769.htm'
EXAMPLE='星河轻运动体验营'
DETAIL='https://jwc.xjtu.edu.cn/info/1111/99999.htm'
TEXT='活动时间为2026年12月13日，地点为兴庆校区。新手和零基础同学可免费个人参加。'


class Harness(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=src.ROOT,prefix='.radar-agenttest-')
        self.addCleanup(tmp.cleanup)
        self.events=[]
        empty={'rows':[],'mode':'live','note':'','provider':'模拟服务','visited':[]}
        self.web=SimpleNamespace(guides=lambda:[],read=Mock(),search=Mock(return_value=empty),discover=Mock(return_value=empty))
        self.complete=Mock()
        self.scan=Mock(return_value=([],[GUIDE],False))
        self.fetch=Mock()
        for p in (patch.multiple(st,HOME=Path(tmp.name),REHEARSAL='',now=lambda:AT,day=lambda:AT[:10],
                                  later=lambda m:(datetime.fromisoformat(AT)+timedelta(minutes=m)).isoformat()),
                  patch.dict(os.environ,{'CAMPUS_OFFLINE':'0'}),
                  patch.object(ag,'_web_module',return_value=self.web),
                  patch.object(ai,'complete',self.complete),
                  patch.object(ai,'enabled',return_value=True),
                  patch.object(src,'scan',self.scan),
                  patch.object(src,'fetch_detail',self.fetch)):
            p.start()
            self.addCleanup(p.stop)
        st.init()

    def ask(self,q='今天第5节还上课吗？',**kwargs):
        return ag.run('lin',q,self.events.append,**kwargs)

    def test_keep_subject_across_query_and_subscription(self):
        q='帮我去教务处官网查一下最近关于转专业的通知，报名和条件怎么规定的？'
        result=self.ask(q,online=False)
        self.assertEqual(result['intent']['q'],'转专业')
        self.assertFalse(result['evidence'])
        self.assertFalse(ag._on_subject('转专业','校园微专业报名'))
        d=self.ask('帮我盯着本周末兴庆校区零基础的公益活动',online=False)
        self.assertEqual(d['intent']['q'],'公益活动')
        self.assertFalse(rules.fits('公益活动',{'title':'校园职业规划大赛活动预告'}))
        self.assertTrue(rules.fits('公益活动',{'title':'图书馆志愿者招募'}))

    def test_two_rounds_and_cached_replay(self):
        def model(_,payload):
            self.assertNotIn('小林',str(payload))
            if not payload['已执行']:
                return dict(tool='local',keyword='停课')
            proof=payload['证据表']
            ref=next(k for k,v in proof.items() if '本科生课程停课' in v[-1])
            return dict(tool='finish',answer='本科生课程停课，请核对课程类型。',cite=[ref])
        self.complete.side_effect=model
        d=self.ask()
        self.assertEqual(d['mode'],'model')
        self.assertEqual(self.complete.call_count,2)
        self.assertIn('第1-8节',d['evidence'][0]['quote'])
        self.assertEqual([e['mode'] for e in self.events if e['step']=='decide' and e['mode']!='pending'],['model','model'])
        self.assertFalse(self.fetch.called or self.scan.called or self.web.read.called)
        d=self.ask()
        self.assertEqual(self.complete.call_count,2)
        self.assertEqual(d['mode'],'cached')
        self.assertEqual(d['cacheHits'],2)
        self.assertFalse(d['intent']['auto'])

    def test_novel_request_missing_local_data_and_search_followup(self):
        q='帮我找兴庆校区这周末的零基础活动，要能个人参加，免费'
        def model(_,data):
            if not data['已执行']:return dict(tool='local',keyword=EXAMPLE)
            if len(data['已执行'])==1:
                self.assertEqual(data['证据表'],{})
                return dict(tool='discover',keyword='星河轻运动')
            if len(data['已执行'])==2:
                self.assertEqual(data['证据表'],{})
                return dict(tool='search',keyword='星河轻运动')
            self.assertIn(TEXT,data['证据表']['1'])
            return dict(tool='finish',cite=[1],answer='活动在兴庆校区，12月13日可免费个人参加。')
        self.complete.side_effect=model
        self.web.discover.return_value=dict(rows=[],provider='校方',visited=[GUIDE],note='',mode='live')
        self.web.search.return_value=dict(rows=[dict(title='非官方线索',url='https://invalid.example',official=False),
                                                 dict(title=EXAMPLE,url=DETAIL,official=True)],mode='live',visited=[])
        self.web.read.return_value=dict(title=EXAMPLE,url=DETAIL,body=TEXT,date='2026-12-11',official=True)
        d=self.ask(q)
        self.assertEqual(d['mode'],'model')
        self.assertEqual(d['modelCalls'],4)
        self.assertEqual(d['newSources'],[dict(title=EXAMPLE,url=DETAIL)])
        self.assertEqual(d['evidence'][0]['quote'],TEXT)
        self.assertEqual(d['evidence'][0]['mode'],'live')
        self.assertEqual(d['intent']['until'],'2026-12-13')
        self.assertTrue(all(d['intent']['filters'][k] for k in ('solo','free','beginner','weekend')))
        self.assertFalse(d['intent']['auto'])
        self.web.read.assert_called_once_with(DETAIL)
        self.assertIn(GUIDE,[e['url'] for e in self.events])
        with st.db() as c:
            self.assertFalse(c.execute('select 1 from docs where url=?',(DETAIL,)).fetchone())

    def test_skip_repeated_detail_on_cross_source_discovery(self):
        item=dict(title='星河轻运动体验营',url=DETAIL,date='2026-12-11')
        alt=dict(item,title='星河轻运动体验营补充安排',url=DETAIL+'a')
        self.scan.return_value=([item],[GUIDE],False)
        self.fetch.return_value=dict(item,body=TEXT)
        self.web.discover.return_value=dict(rows=[dict(x,official=True) for x in (item,alt)],visited=[],mode='live')
        self.web.read.return_value=dict(alt,body=TEXT,official=True)
        a=ag.Agent('lin',EXAMPLE,self.events.append)
        a.scan(next(iter(a.site_options)),EXAMPLE)
        a.discover('discover',EXAMPLE)
        self.web.read.assert_called_once_with(alt['url'])
        self.assertEqual(a.network,4)

    def test_scan_real_site_id_and_reject_unsupported_answer(self):
        def model(_,data):
            if not data['已执行']:return dict(tool='scan',id=next(iter(data['栏目'])),keyword='体验营')
            return dict(tool='finish',answer='1月20日请到雁塔领取材料。',cite=[1,999])
        self.complete.side_effect=model
        self.scan.return_value=([dict(url=DETAIL,title=EXAMPLE,date='')],[GUIDE],False)
        self.fetch.return_value=dict(url=DETAIL,title=EXAMPLE,date='2026-12-01',body=TEXT)
        d=self.ask('星河轻运动体验营活动在哪？')
        self.assertNotIn('1月20日',d['answer'])
        self.assertEqual(d['mode'],'local')
        self.assertTrue(any('未通过原文校验' in x for x in d['gaps']))
        self.assertEqual(len(d['evidence']),1)
        self.fetch.assert_called_once()

    def test_no_live_calls_when_disabled(self):
        undergrad=self.ask(online=False)
        self.assertIn('本科生课程停课',undergrad['answer'])
        with st.db(True) as c:
            p=st.profile(c,'lin')
            p.update(identity='硕士',grade='研一')
            st.save(c,'lin',p)
        graduate=self.ask(online=False)
        self.assertIn('研究生课程原则上不停课',graduate['answer'])
        self.assertFalse(self.complete.called or self.scan.called or self.web.search.called)

    def test_unknown_result_and_explicit_watch(self):
        self.complete.side_effect=[dict(tool='local',keyword='星河夜跑通知',auto=True)]+[
                                   dict(tool='finish',answer='明天一定有活动',cite=[99])]*3
        d=self.ask('帮我找星河夜跑通知')
        self.assertEqual(d['evidence'],[])
        self.assertNotIn('一定',d['answer'])
        self.assertFalse(d['intent']['auto'])
        self.assertTrue(self.web.discover.called)
        self.assertTrue(ag._intent('帮我盯着周末不用组队的活动')['auto'])
        self.assertFalse(ag._intent('请帮我找周末活动，别追踪')['auto'])
        self.assertFalse(ag._intent('看看这个','帮我盯着周末活动')['auto'])
        self.assertFalse(ag._intent('有没有适合我的讲座，告诉我具体地点')['auto'])
        self.assertTrue(ag._intent('周末的讲座有变化告诉我')['auto'])
        self.assertTrue(ag._intent('一旦官网发布新的通知，请提醒我')['auto'])
        self.assertFalse(ag._intent('若没有新的报名通知，请告诉我哪些条件待核实。')['auto'])
        self.assertFalse(ag._intent('如果你知道，请告诉我去哪里办')['auto'])

    def test_refuse_generated_addresses_and_repeats(self):
        self.complete.side_effect=[dict(tool='read',id='https://not-a-tool.invalid/cmd')]*2
        d=self.ask('找北清园区通知')
        self.assertFalse(self.fetch.called or self.web.read.called)
        self.assertIn('只能读取本次找到的原文',str(d['gaps']))
        self.assertEqual(self.complete.call_count,2)

    def test_combined_query_clock_ranges_and_enrollment(self):
        def model(_,data):
            if not data['已执行']:return dict(tool='local',keyword='停课')
            quotes=data['证据表']
            cites=[k for k,v in quotes.items() if '本科生课程停课' in v[-1] or '断网时间' in v[-1]]
            return dict(tool='finish',answer='第5节本科生课程停课，校园网08:00至18:00暂停。',cite=cites)
        self.complete.side_effect=model
        d=self.ask('12月12日第5节上课和校园网分别受什么影响？')
        self.assertEqual(d['mode'],'model')
        self.assertGreaterEqual(len(d['evidence']),2)
        self.assertFalse(ag._factual('第9节停课',d['evidence']))

    def test_timeout_model_and_unsupported_tool(self):
        self.complete.side_effect=TimeoutError()
        self.assertIn('模型',self.ask()['error'])
        self.complete.side_effect=None
        self.complete.return_value=dict(tool='shell',id='run')
        self.assertIn('权限',self.ask()['error'])
        self.assertFalse(self.fetch.called)

    def test_detail_followup_focus_and_versions(self):
        with st.db(True) as c:
            d=dict(url=DETAIL,title=EXAMPLE+'招募',date='2026-12-11',body='招募活动安排在雁塔校区举行。')
            st.record(c,'3',d,'2026-12-11T10:00:00+08:00')
            ident=st.record(c,'3',dict(d,body=TEXT),AT)
        def model(_,data):
            self.assertEqual(data['上次问题'],'在哪里？')
            self.assertIn(EXAMPLE,data['用户指定原文'])
            if not data['已执行']:return dict(tool='versions',id='d1')
            self.assertIn('雁塔',str(data['已执行']))
            self.assertNotIn('雁塔',str(data['证据表']))
            return dict(tool='finish',answer='新版通知写明在兴庆校区举行。',cite=[1])
        self.complete.side_effect=model
        d=self.ask('跟之前比呢？',ident=ident,context='在哪里？')
        self.assertEqual(d['mode'],'model')
        self.assertEqual(d['evidence'][0]['id'],ident)
        self.assertIn('兴庆',d['answer'])

    def test_failed_read_switches_to_another_tool(self):
        self.fetch.side_effect=TimeoutError()
        self.complete.side_effect=[dict(tool='read',id='d1'),dict(tool='scan',id='2',keyword='停课'),
                                   dict(tool='finish',answer='本科生课程停课。',cite=[1])]
        d=self.ask('四级考试本科停课安排？')
        self.assertTrue(self.fetch.called and self.scan.called)
        self.assertEqual(d['evidence'][0]['mode'],'local')
        self.assertTrue(any(e['mode']=='error' and e['step']=='read' for e in self.events))
        self.assertIn('不可用',str(d['gaps']))

    def test_never_export_private_or_protected_text(self):
        with st.db(True) as c:
            i=st.record(c,None,dict(title='星河夜跑通知',body='私密群聊口令请保护',date=st.day(),url=''),AT,'lin')
        with self.assertRaises(ValueError):self.ask(ident=i)
        self.complete.side_effect=[dict(tool='local',keyword='星河夜跑通知'),
                                   dict(tool='clarify',question='请确认是哪个校区？')]
        d=self.ask('我叫张某，找星河夜跑通知')
        self.assertNotIn('私密群聊',str(self.complete.call_args_list))
        self.assertNotIn('张某',str(self.complete.call_args_list))
        self.assertEqual(d['question'],'请确认是哪个校区？')
        with self.assertRaises(ValueError):ag._discoverable('学号12345678')

    def test_campus_conflict_and_cross_edition(self):
        school=dict(title='2026年度秋季创新奖学金报名',source='教务处',url=GUIDE,
                    quote='学校报名截止时间为2026年12月25日。')
        dept=dict(title='软件学院2026年度秋季创新奖学金报名',source='软件学院',url='https://www.se.xjtu.edu.cn/x.htm',
                  quote='本院报名截止时间为2026年12月20日。')
        self.assertIn('优先',ag._conflict([school,dept],dict(college='软件学院')))
        self.assertIn('风险提醒',ag._conflict([school,dict(dept,title=school['title'])],dict(college='')))
        self.assertFalse(ag._conflict([school,dict(dept,title='2025年度秋季创新奖学金报名')],dict(college='软件学院')))

    def test_unknown_condition_is_not_a_match(self):
        with st.db(True) as c:
            st.record(c,'3',dict(url=DETAIL,title=EXAMPLE+'活动',date='2026-12-01',
                body='活动时间为2026年12月13日，地点为兴庆校区。请按时到场。'),AT)
        self.complete.side_effect=[dict(tool='local',keyword=EXAMPLE)]+[dict(tool='finish',answer='符合全部要求。',cite=[1])]*3
        d=self.ask('本周末有零基础可以参加的活动吗')
        self.assertNotIn('符合全部要求',d['answer'])
        self.assertIn('参与门槛',str(d['gaps']))
        self.assertFalse(d['evidence'])

if __name__=='__main__':
    unittest.main()

