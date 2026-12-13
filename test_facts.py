"""Examples from notice details and scoped operations, with the public demo snapshot."""
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from lxml import html
import radar_agent as agent
import radar_actions as act
import radar_store as st
import radar_service as svc
import radar_sources as src
import radar_facts as fields
import radar_match as match

class FieldFacts(unittest.TestCase):
    def test_footer_and_similar_addresses(self):
        text='活动地点另行通知。\n联系我们\nEmail:contest@example.org\n地址：北京市东城区东方经贸城C1-308\n关注我们'
        self.assertNotIn('东城区',fields.core(text))
        page=html.fromstring('<article><p>讲座地点：兴庆校区图书馆</p><div class="site-footer">地点：上海市办公楼</div><footer>版权</footer></article>')
        fields.drop_layout(page)
        self.assertEqual(page.text_content(),'讲座地点：兴庆校区图书馆')
        for phrase in ('下载地址','下载地址：https://example.com/a','报名地址：请按说明填写','地址：北京市东城区东方经贸城C1-308',
                       '联系人地址：兴庆校区南门','材料提交地点：教学楼','联系方式\n地点：兴庆校区办公楼','活动地点：详见附件',
                       '考试地点以准考证为准','工作地点：西安市创新港','原比赛地点：雁塔校区','报名地点：行政楼',
                       '现场报名地址：兴庆校区图书馆','比赛地点：待定','活动地点：另行通知','活动地点：暂无','上交地点：办公室'):
            self.assertFalse(fields.places(phrase),phrase)
        self.assertFalse(fields.backed_location('考场设在北京市东城区东方经贸城C1-308',[text]))
        self.assertFalse(fields.ASK_PLACE.search('下载地址'))
        self.assertTrue(fields.ASK_PLACE.search('活动具体地址呢？'))
        self.assertNotIn('创新港',fields.safe_areas('校园分享会','工作地点：西安市创新港'))

    def test_roles_conflict_and_attachment_scope(self):
        doc=dict(title='冬日歌手比赛',url='https://xjtu.edu.cn/1',body='比赛地点：兴庆校区图书馆。',files=[dict(url='v1'),dict(url='v2')])
        data=fields.fields(doc,[dict(url='different',txt='比赛地点：雁塔校区')])
        self.assertEqual(data['where'],'兴庆校区图书馆')
        self.assertEqual(data['unreadFiles'],2)
        self.assertEqual(data['fieldProof'][0]['url'],doc['url'])
        conflict=fields.fields(doc,[dict(url='v1',txt='比赛地点：雁塔校区')])
        self.assertEqual((conflict['placeState'],conflict['where']),('conflict',''))
        self.assertEqual(conflict['unreadFiles'],1)
        self.assertEqual({v['url'] for v in conflict['fieldProof']},{doc['url'],'v1'})
        d=fields.fields(dict(doc,body='活动地点由图书馆改为兴庆校区科学馆。'))
        self.assertEqual(d['where'],'兴庆校区科学馆')
        d=fields.fields(dict(doc,body='初赛地点：A楼。\n复赛地点：B楼。'))
        self.assertEqual(d['placeState'],'confirmed')
        self.assertIn('初赛 · A楼',d['where'])
        self.assertIn('复赛 · B楼',d['where'])
        d=fields.fields(dict(doc,body='初赛阶段，提交材料包括报名表和演示视频。\n决赛阶段，提交材料包括作品汇报PPT。'))
        self.assertEqual(d['materialGroups'][0]['items'],['报名表','演示视频'])
        self.assertEqual(d['materialGroups'][1]['items'],['作品汇报PPT'])

    def test_table_columns_are_not_event_venues(self):
        body='数学专业类\n时间\n地点\n授课教师\n内容\n10月17日（周六）19:00-22:00\n主楼D-204\n甲老师\n数学分析\n非数学专业类\n10月18日（周日）19:00-22:00\n主楼D-204\n乙老师\n高等数学'
        def check(text):
            v=fields.fields(dict(title='数学竞赛培训',body=text))
            for row in v['fieldProof']:
                self.assertIn(row['quote'],text)
                self.assertNotIn('老师',row['quote'])
            return v
        v=check(body)
        self.assertEqual(v['where'],'主楼D-204')
        self.assertIn('10月17日',v['fieldProof'][0]['quote'])
        v=check(body.replace('主楼D-204','米兰楼101会议室',1))
        self.assertEqual((v['where'],v['placeState']),('','conflict'))
        self.assertEqual(len(v['fieldProof']),2)
        for sep in (' | ','\t','｜'):
            text=sep.join(('日期','地点','主讲人'))+'\n'+sep.join(('12月16日 15:00','主楼B-108','甲老师'))
            self.assertEqual(check(text)['where'],'主楼B-108')
        for s in ['地点\n授课教师','活动地点：无需教室','地点：主讲人','地点：各校区，由学院选定','地点：学术报告时间待定',
                  '时间\n地点\n授课教师\n10月10日\n讲座内容\n主楼A101','时间 | 地点 | 姓名\n12月16日 | | 教学楼']:
            self.assertFalse(fields.places(s),s)

    def test_prose_stage_and_repeated_heading(self):
        for x in ['雁塔校区顺利举行','四大发明广场成功举办','兴庆校区科学馆隆重举行']:
            self.assertEqual(fields.places('活动在'+x)[0][1],x[:-4])
        d=fields.fields(dict(title='招生宣讲会',body='3.地点：\n线下地点：米兰楼101会议室'))
        self.assertEqual(d['where'],'米兰楼101会议室')
        d=fields.fields(dict(title='数学竞赛',body='启动仪式在南楼举行。初赛在线上进行。决赛将在主楼举行。'))
        self.assertEqual(d['where'],'初赛 · 线上；决赛 · 主楼')
        d=fields.fields(dict(title='数学建模大赛',body='在西安交通大学举行本届数学建模大赛决赛现场答辩会和颁奖大会。'))
        self.assertEqual(d['where'],'决赛 · 西安交通大学')
        r=dict(cards=[{**d,'title':'数学建模大赛'},{'title':'数学建模附加赛','placeState':'pending'}])
        fields.answer_place(r)
        self.assertIn('其余通知',r['headline'])

    def test_profile_obligation_is_explicit(self):
        p=dict(identity='本科生',grade='大二',major='软件工程')
        def label(s,title='学期登记'):
            return match.relation(dict(title=title,body=s,validity='active',nextSlot=dict(date='2026-12-18')),p).get('label','')
        self.assertEqual(label('大二学生必须完成登记。'),'必须办理')
        for text in ('大三学生必须完成登记。','全体研究生必须提交申请书。','全体本科生自愿参加。','大二学生如有意向必须参加测试。','参赛学生必须提交作品。'):
            self.assertNotEqual(label(text),'必须办理')
        self.assertEqual(label('活动面向全校学生，欢迎参加。','校园读书活动'),'可以参加')
        self.assertEqual(label('暂未公布具体对象。','校园读书活动'),'条件待核实')
        self.assertIn('本科生课程',match.relation(dict(title='停课通知',body='本科生课程停课。\n研究生课程原则上不停课。'),p)['reason'])

class SourcePriority(unittest.TestCase):
    def test_bounded_queue_and_exact_target(self):
        instant=st.later(-1000)
        site=dict(id='1',period=30)
        def url(i):return f'https://oa.xjtu.edu.cn/info/{i}.htm'
        known={url(i):dict(id=str(i),origin=url(i),seen=instant,stamp=st.day(),body='' if i in (5,6,7) else '原文',
                           title='已更名的公告',page='') for i in range(8)}
        batch=[dict(url=url(i),title='公开事项',date=st.day()) for i in (1,2,3,4,5,6,8,9,10,11)]
        chosen,rest=st._read_order(batch,known,[dict(target='0',q='旧名称')],site,4,{st.key(url(5)):st.later(80)})
        self.assertEqual([d['url'] for d in chosen],[url(0),url(8),url(6),url(1)])
        self.assertIn(url(5),[d['url'] for d in rest])
        self.assertEqual(len({d['url'] for d in chosen+rest}),len(chosen+rest))
        self.assertEqual(len(chosen),4)
        known[url(7)]['stamp']=st.later(-31*1440)[:10]
        a,b=st._read_order(batch,known,[],site,4,{})
        self.assertNotIn(url(7),[d['url'] for d in a+b])

    def test_incomplete_and_access_limited_notice_rotation(self):
        import json
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(st,'HOME',Path(tmp.name)))
        self.enterContext(patch.object(st,'REHEARSAL',''))
        self.enterContext(patch.dict(os.environ,CAMPUS_OFFLINE='1'))
        st.use_snapshot_clock();st.init()
        sid='1'
        def url(n):return f'https://oa.xjtu.edu.cn/info/fixture/{n}.htm'
        def item(i):return dict(url=url(i),title=f'公开校园安排第{i}期',date=st.day())
        before=st.later(-1440)
        with st.db(True) as c:
            c.execute('delete from refs where site=?',(sid,))
            for i in range(10):
                v=item(i)
                if i in (0,1,2,3,4):v.update(body='已读到的公开内容。')
                st.record(c,sid,v,before)
        seen=[]
        def read(doc):
            seen.append(doc['url'])
            if doc['url']==url(5):raise src.PublicAccessError('原文限制访问')
            return dict(doc,body='补读到的公开原文，周五在主楼报告厅召开会议。')
        def scan(*args,**kwargs):return [item(i) for i in range(11)],['https://oa.xjtu.edu.cn/'],False
        with patch.object(src,'scan',side_effect=scan),patch.object(src,'fetch_detail',side_effect=read):
            st.poll(sid)
            self.assertEqual(len(seen),4)
            self.assertIn(url(10),seen)
            self.assertIn(url(5),seen)
            seen.clear()
            st.poll(sid)
            self.assertLessEqual(len(seen),4)
            self.assertNotIn(url(5),seen)
            self.assertIn(url(7),seen)
        with st.db() as c:
            self.assertIn(st.key(url(5)),json.loads(st.state(c,'detail:defer:'+sid)))
            self.assertFalse(c.execute('select error from sites where id=?',(sid,)).fetchone()[0])
            self.assertTrue(c.execute("select body from docs where url=?",(url(7),)).fetchone()[0])
            self.assertFalse(c.execute("select body from docs where url=?",(url(5),)).fetchone()[0])

class DetailAction(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(st,'HOME',Path(tmp.name)))
        self.enterContext(patch.object(st,'REHEARSAL',''))
        self.enterContext(patch.dict(os.environ,CAMPUS_OFFLINE='1'))
        st.use_snapshot_clock();st.init()
        with st.db() as c:self.ident=c.execute('select id from docs where url=?',(src.OFFICIAL,)).fetchone()[0]
    def ask(self,q,prev=''):
        return act.run('lin',secrets.token_hex(10),q,dict(id=self.ident,online=False,previous=prev),lambda e:None)
    def profile(self):
        with st.db() as c:return st.profile(c,'lin')

    def test_lanqiao(self):
        with st.db() as c:
            d=svc.detail(c,'lin',self.ident)
            self.assertTrue(d['relatedSources'])
        facts=d['verified']
        self.assertEqual((facts['where'],facts['placeState']),('','pending'))
        self.assertIn('以学校为单位报名',facts['signup']);self.assertIn('需指导教师',facts['signup'])
        self.assertIn('300元/人',facts['fee'])
        self.assertIn('报名系统上传',facts['upload'])
        self.assertEqual(facts['materials'],['报名表','身份证复印件','学生证复印件','2寸相片'])
        for item in facts['fieldProof']:self.assertIn(item['quote'],d['body'])
        answer=agent.run('lin','蓝桥杯个人赛的比赛地点在哪？',lambda e:None,online=False,compact=True)
        self.assertIn('地点',answer['headline'])
        self.assertTrue(answer['cards'])
        for card in answer['cards']:
            self.assertNotIn('数字科技创新赛',card['title'])
            self.assertNotIn('东城区',card['where'])
        self.assertNotIn('东城区',answer['headline'])

    def test_scoped_actions_and_undo(self):
        reply=self.ask('帮我收藏这条，提前三天提醒我')
        p=self.profile()
        self.assertIn(self.ident,p['star'])
        self.assertEqual([(w['target'],w['leadDays']) for w in p['watches']],[(self.ident,3)])
        self.assertTrue(reply['undo'])
        second=self.ask('改成提前两天提醒我')
        self.assertEqual([w['leadDays'] for w in self.profile()['watches']],[2])
        self.ask('撤销刚才的操作',second['undo'])
        self.assertEqual(self.profile()['watches'][0]['leadDays'],3)
        self.ask('撤销刚才的操作',reply['undo'])
        self.assertFalse(self.profile()['watches']);self.assertNotIn(self.ident,self.profile()['star'])
        self.assertEqual(self.ask('加入日历')['calendarId'],self.ident)
        for k,on,off in [('done','我已报名','撤销报名标记'),('handled','标记为已处理','撤销已处理'),('hidden','不感兴趣','恢复推荐')]:
            self.ask(on);self.assertIn(self.ident,self.profile()[k])
            with st.db() as c:self.assertEqual(svc.find(c,'lin',self.ident)['validity'],'active')
            self.ask(off);self.assertNotIn(self.ident,self.profile()[k])
        self.ask('追踪这条');self.ask('暂停追踪')
        self.assertTrue(self.profile()['watches'][0]['paused'])
        self.ask('恢复追踪');self.assertFalse(self.profile()['watches'][0]['paused'])
        self.ask('帮我盯着下一届')
        watches=self.profile()['watches']
        self.assertEqual(len(watches),2)
        self.assertTrue(watches[0]['next']);self.assertEqual(watches[0]['target'],'')
        self.assertEqual(watches[1]['target'],self.ident)
        self.ask('取消追踪')
        self.assertEqual(len(self.profile()['watches']),1)

    def test_speech_only_and_ambiguity(self):
        for phrase in ('如果我说收藏它呢','不要取消追踪','别人说“收藏一下”','能不能帮我收藏','怎么取消追踪','请不要标记为已报名',
                       '别帮我取消收藏','不用提醒我','假设你要收藏这条','请不要追踪','请不要收藏，也别提前三天提醒我'):
            cmd=act.detail_commands(phrase,act.commands(phrase))
            self.assertFalse(set(cmd)-{'leadDays'},(phrase,cmd))
        self.assertTrue(self.ask('提前一小时提醒我')['question'])
        self.assertFalse(self.profile()['watches'])

    def test_single_tap_is_reversible_and_idempotent(self):
        with st.db(True) as c:
            with self.assertRaises(ValueError):act.quick_track(c,'lin',self.ident,'oldrevision')
            first=act.quick_track(c,'lin',self.ident)
            self.assertTrue(first['undo'])
            self.assertTrue(act.quick_track(c,'lin',self.ident)['existing'])
            self.assertEqual(len(st.profile(c,'lin')['watches']),1)
            self.assertTrue(act.execute_undo(c,'lin',first['undo'])['ok'])
            self.assertFalse(st.profile(c,'lin')['watches'])

    def test_mixed_question_and_action(self):
        result=self.ask('查一下比赛地点并收藏这条')
        self.assertIn(self.ident,self.profile()['star'])
        self.assertTrue(result['placeQuery'])
        self.assertNotIn('东城区',result['headline'])
        self.assertTrue(result['undo'])

if __name__=='__main__':unittest.main()
