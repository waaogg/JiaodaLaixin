"""Offline regression tests for public facts, time-limited context, tracking and publication."""
from __future__ import annotations
import os, tempfile, json, unittest
from pathlib import Path
from unittest.mock import patch
import radar_store as st
import radar_service as svc
import radar_rules as rules
import radar_feed as feed
import radar_jobs as jobs
import radar_personal as personal
import radar_ai as ai
from test_demo import frozen_clock, AT

class Daily(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=st.src.ROOT,prefix='.radar-feed-')
        self.addCleanup(temp.cleanup)
        for p in (patch.object(st,'HOME',Path(temp.name)),frozen_clock(),
                  patch.dict(os.environ,{'CAMPUS_OFFLINE':'1','CAMPUS_AUTO_AI':'1','CAMPUS_AI_BUDGET':'10'})):
            p.start()
            self.addCleanup(p.stop)
        st.init()
        self.profile(identity='本科生',campus='兴庆校区',grade='大一',topics=[])
    def profile(self,**values):
        with st.db(True) as c:
            p=st.profile(c,'me')
            personal.profile_update(p,values)
            st.save(c,'me',p)
    def create(self,k,title,body,stamp='2026-12-12',host='jwc'):
        with st.db(True) as c:
            doc=dict(title=title,body=body,date=stamp,url=f'https://{host}.xjtu.edu.cn/post/{k}.htm')
            return st.record(c,'2',doc,AT)
    def read(self,instant=AT):
        with st.db() as c:
            p=st.profile(c,'me')
            rows=rules.feed(c,'me',p,instant)
            edition=feed.daily(c,'me',rows,p,instant)
            return {a['id']:a for a in rows},edition
    def watch(self,q,**kwargs):
        with st.db(True) as c:
            p=st.profile(c,'me')
            p['watches'].append(dict(id=q,q=q,next=False,paused=False,created=AT,**kwargs))
            st.save(c,'me',p)
            jobs.refresh_inbox(c,'me')
    def count(self,kind):
        with st.db() as c:
            return c.execute('select count(*) from inbox where uid=? and kind=?',('me',kind)).fetchone()[0]

    def test_no_interests_different_students(self):
        rows,d=self.read()
        articles=[rows[i] for i in d['ids']]
        self.assertFalse(any(a['category']=='竞赛' for a in articles))
        course=next(a for a in articles if '停课' in a['title'])
        self.assertIn('本科生课程',course['impact'])
        self.assertGreaterEqual(len(course['refs']),2)
        self.assertTrue(d['totals']['common'])
        self.assertIn('关闭校园网',articles[0]['title'])
        self.profile(identity='硕士',grade='研一')
        rows,d=self.read()
        self.assertIn('原则上不停课',rows[course['id']]['impact'])
        _,d=self.read('2026-12-12T18:01:00+08:00')
        self.assertNotIn(articles[0]['id'],d['ids'])
        _,d=self.read('2026-12-13T10:00:00+08:00')
        self.assertNotIn(course['id'],d['ids'])
    def test_strict_conditions_and_change(self):
        mandatory=dict(campus='兴庆',weekend=True,beginner=True,solo=True,free=True,
                      since='2026-12-12',until='2026-12-13')
        def activity(i,where,conditions):
            return self.create(i,'少儿艺术之外的创意讲座'+str(i),
                '活动时间：2026年12月13日14:00。\n活动地点：'+where+'校区。\n'+conditions)
        desc='零基础也可以参加，无需组队，免费开放。'
        ident=activity(1,'兴庆',desc)
        missing=activity(2,'兴庆','欢迎报名。')
        wrong=activity(3,'雁塔',desc)
        self.watch('讲座',filters=mandatory)
        rows,d=self.read()
        self.assertTrue(rows[ident]['active'])
        self.assertFalse(rows[wrong]['active'])
        self.assertFalse(rows[missing]['active'])
        self.assertIn(missing,[x['id'] for x in d['pendingByWatch']['讲座']])
        self.assertEqual(self.count('追踪动态'),1)
        self.assertEqual(rows[d['ids'][1]]['id'],ident)
        activity(1,'创新港',desc)
        jobs.notify();jobs.notify()
        rows,d=self.read()
        self.assertIn('创新港',rows[ident]['change'])
        self.assertTrue(rows[ident]['watchWarning'])
        self.assertEqual(self.count('原文变更'),1)
        rows,d=self.read('2026-12-14T10:00:00+08:00')
        self.assertFalse(rows[ident]['active'])
    def test_typo_and_cancel(self):
        title='专题创意实践课程活动'
        text='活动时间：2026年12月13日。\n主办方说明。'
        i=self.create(1,title,text)
        self.watch(title)
        self.create(1,title,text+'编辑：内部。')
        jobs.notify()
        self.assertEqual(self.count('原文变更'),0)
        self.create(1,title,text+'本次活动取消。')
        jobs.notify()
        rows,d=self.read()
        self.assertEqual(rows[i]['status'],'已取消')
        self.assertEqual(self.count('原文变更'),1)
    def test_urgent_feedback_and_temporary(self):
        self.profile(topics=['讲座','教务'])
        ids=[self.create(i,'本期人文讲座第'+str(i)+'场','活动时间：2026年12月13日。欢迎大家前来参加。') for i in range(1,4)]
        other=self.create(5,'讲座安排第五场','欢迎大家前来参加本次讲座。')
        urgent=self.create(6,'关于课程选课安排通知','选课截止时间为2026年12月12日14:20。')
        self.watch('选课')
        old,d=self.read()
        self.assertTrue(old[urgent]['urgent'])
        for i in ids:
            with st.db(True) as c:
                x=personal.feedback(c,'me','dismiss',{'id':i})
        self.assertIn('讲座',x['muted'])
        rows,d=self.read()
        self.assertNotIn(ids[0],d['ids'])
        self.assertLess(rows[other]['feedScore'],old[other]['feedScore'])
        with st.db(True) as c:
            personal.feedback(c,'me','undoDismiss',{'id':ids[2]})
            personal.feedback(c,'me','handle',{'id':urgent})
        rows,d=self.read()
        self.assertIn(ids[2],d['ids'])
        self.assertNotIn(urgent,d['ids'])
        self.profile(temporary={'label':'备考','until':'2026-12-12'})
        self.assertNotIn(other,self.read()[1]['ids'])
        self.assertIn(other,self.read('2026-12-13T07:00:00+08:00')[1]['ids'])
    def test_conflict_and_college_scope(self):
        title='关于本学年校内奖学金评选的申请通知'
        self.create(1,title,'学校面向全体本科生开放，申请截止时间为2026年12月25日。')
        self.create(2,title,'本院申请截止时间为2026年12月20日。\n软件学院',host='se')
        self.watch('奖学金')
        def entry():
            return next(a for a in self.read()[0].values() if a['title']==title)
        self.assertTrue(entry()['conflict'])
        self.assertIn('2026-12-20',entry()['risk'])
        self.assertFalse(entry()['nextSlot'])
        self.profile(college='软件学院')
        row=entry()
        self.assertFalse(row['conflict'])
        self.assertEqual(row['deadline'],'2026-12-20')
        self.assertIn('2026-12-25',row['risk'])
    def test_same_day_digest_update(self):
        jobs.notify()
        with st.db(True) as c: c.execute('update inbox set read=1 where uid=?',('me',))
        i=self.create(5,'关于教学场所停课通知','安排在12月12日第5节的本科生课程停课。')
        jobs.notify();jobs.notify()
        self.assertEqual(self.count('日报'),1)
        with st.db() as c:
            row=c.execute("select items,read from inbox where uid='me' and code='daily:2026-12-12'").fetchone()
            self.assertIn(i,json.loads(row['items']))
            self.assertTrue(row['read'])
            self.assertIn(i,st.state(c,'daily_public:me:2026-12-12'))

    def test_background_model_call_use_and_limits(self):
        self.profile(name='私密昵称',interests='私密兴趣',topics=['教务'],college='私密学院')
        with st.db(True) as c:
            st.record(c,'',dict(title='私人通知测试',url='',body='仅供私下转发个人信息',date=st.day()),AT,'me')
        def response(spec,payload):
            self.assertNotIn('私密',st.dump(payload))
            self.assertNotIn('私人通知测试',st.dump(payload))
            return dict(docs=[dict(i=int(i),label='公共安排',paragraph=1,delta='新发布') for i in payload['docs']],
               editions=[dict(user=int(i),items=[dict(i=d['candidates'][0],why='与你常去的校区有关')]) for i,d in payload['users'].items()])
        with patch.object(ai,'enabled',return_value=True),patch.object(ai,'complete',side_effect=response) as call,patch.dict(os.environ,{'CAMPUS_AI_BUDGET':'1'}):
            self.assertTrue(feed.tick())
            self.assertFalse(feed.tick())
            self.assertEqual(call.call_count,1)
            rows,d=self.read()
            self.assertEqual(d['mode'],'AI 编排')
            for a in rows.values():
                if a['aiFact']:
                    self.assertIn(a['aiFact']['quote'],a['body'])
            self.profile(background=False)
            self.assertEqual(self.read()[1]['mode'],'规则')
        with patch.object(ai,'enabled',return_value=False):
            self.assertFalse(feed.tick())
    def test_background_small_batch_retries_bad_output_and_skips_failed_cache(self):
        calls=[]
        def respond(spec,payload):
            calls.append(payload)
            self.assertEqual(len(payload['users']),1)
            self.assertEqual(ai.SCENE.get(),'automation')
            if len(calls)==1:
                return {'docs':[{'i':1,'label':'预告','paragraph':1}],'editions':[]}
            return dict(docs=[dict(i=1,label='申请开放',paragraph=1,delta='新发布')],
                        editions=[dict(user=1,items=[dict(i=1,why='面向在校学生的活动')])])
        with patch.object(ai,'enabled',return_value=True),patch.object(ai,'complete',side_effect=respond):
            self.assertFalse(feed.tick())
            self.assertLessEqual(len(calls[0]['docs']),5)
            self.assertFalse(feed.tick())
            self.assertEqual(len(calls),1)
            with st.db() as c:
                self.assertEqual(c.execute("select count(*) from cache where k like 'automation:%'").fetchone()[0],0)
                self.assertEqual(st.state(c,'feed:budget:'+st.day()),'1')
            with patch.object(st,'now',return_value=st.later(2)):
                self.assertTrue(feed.tick())
            self.assertLessEqual(len(calls[1]['docs']),3)
            self.assertEqual(self.read()[1]['mode'],'AI 编排')
            with st.db() as c:
                self.assertFalse(st.state(c,'feed:retry:'+st.day()+':'+ai.level('automation')))
                self.assertEqual(st.state(c,'feed:budget:'+st.day()),'2')

    def test_background_budgets_leave_chat_alone(self):
        for effort in ['low','high','off']:
            with ai.scope(dict(automation=effort,agent=effort)):
                with ai.task('automation'):
                    b=ai.params();seconds=ai.request_timeout()
                with ai.task('agent'):
                    self.assertEqual(ai.request_timeout(),52 if effort=='high' else 36)
                    if effort=='off':
                        self.assertEqual(b['thinking']['type'],'disabled')
                    else:
                        self.assertGreater(b['max_tokens'],ai.params()['max_tokens'])
                        self.assertGreater(seconds,ai.request_timeout())
                        self.assertEqual(b['reasoning_effort'],effort)

    def test_later_editions_use_own_model_settings(self):
        with st.db(True) as c:
            p=st.profile(c,'lin')
            p.update(configured=True,thinking={'automation':'high'})
            st.save(c,'lin',p)
        efforts=[]
        def reply(spec,payload):
            efforts.append(ai.level())
            self.assertEqual(len(payload['users']),1)
            return dict(editions=[dict(user=1,items=[dict(i=1,why='与你的兴趣匹配')])])
        with patch.object(ai,'enabled',return_value=True),patch.object(ai,'complete',side_effect=reply):
            self.assertTrue(feed.tick())
            self.assertTrue(feed.tick())
            self.assertEqual(efforts,[ai.level('automation'),'high'])
            with st.db() as c:
                self.assertTrue(feed.selected_rank(c,'lin',st.profile(c,'lin'),st.day())['ranks'])

    def test_bad_ai_output_and_offline(self):
        with patch.object(ai,'enabled',return_value=True),patch.object(ai,'complete',return_value={'docs':[{'i':2,'label':'预告','paragraph':199}]}):
            self.assertFalse(feed.tick())
            self.assertEqual(self.read()[1]['mode'],'规则')
        with patch.object(ai,'enabled',return_value=True),patch.object(ai,'complete',side_effect=ValueError('超时')):
            self.assertFalse(feed.tick())
            self.assertGreater(len(self.read()[1]['ids']),0)

    def test_exclude_irrelevant_notices_without_hiding_student_services(self):
        self.profile(grade='大二',topics=['教务','讲座','生活','交流','奖助'])
        tests=[
            ('公开课混合式教学计划申请','申请人需为下一学年课程主讲教师。'),
            ('教学先进个人申报','一、评选范围\n全日制教学管理人员。'),
            ('联合培养博士双学位通知','请符合条件的博士研究生踊跃报名。'),
            ('青年讲座信息','青年讲座信息\n发布时间：2026/12/01\n点击量：'),
            ('英语模拟考试报名','报名时间为11月23日12:00到11月28日14:00。'),
            ('学科暑期交流项目通知','参加对象\n工业设计专业大四学生'),
            ('学院召开教学交流会','12月7日下午，学院召开教学交流会。'),
        ]
        ids=[self.create(i,title,body,'2026-12-10') for i,(title,body) in enumerate(tests)]
        action=self.create(90,'课程补课安排','面向本科生，请联系主讲教师确认补课地点。')
        rows,d=self.read()
        for i in ids: self.assertNotIn(i,d['ids'],rows[i]['title'])
        self.assertIn(action,d['ids'])
        self.profile(identity='博士',grade='博一')
        self.assertIn(ids[2],self.read()[1]['ids'])

if __name__=='__main__': unittest.main()
