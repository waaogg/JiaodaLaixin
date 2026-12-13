"""Manual expectations captured before scoring. Public 2026-12-12 snapshot only.

Run with python -X utf8 test_matrix.py. No live database, network or model.
A = first-year undergraduate in Suzhou with no interests.
B = senior undergraduate in Xingqing following 2027 admissions and seeking work/competitions.
C = final-year graduate student in Xingqing/Innovation Harbour seeking work and talks.
显 = include in the personal feed (not a claim of eligibility).
排 = do not proactively recommend. 待 = unresolved targeted information, not a confirmed match.
"""
import unittest, tempfile, os
from pathlib import Path
from unittest.mock import patch

import radar_store as st
import radar_rules as rules
import radar_feed as feed
from test_demo import AT,frozen_clock

CASES=[
    ('/1093/10698.htm','四六级停课','显显显','按课程层次说明，校区仅限制考场，不限制本科停课范围'),
    ('SQQWUPT','校园网临时关停','排显显','范围限兴庆、雁塔、创新港，14 时仍在关停时段'),
    ('/1093/10707.htm','期末教学安排','显显显','学校考试周公告，保留原文，不推断个人课表'),
    ('80fb0069ce214adb9b7d2172c0aa021c','喀什招才引智','排排显','要求硕士研究生及以上，不能推荐给本科生'),
    ('9017be5dee824b1391f18caeaf01da3b','新东方招聘宣讲','排显显','兴庆 12 月 24 日，可作就业线索，不保证岗位或录用'),
    ('/1085/4408.htm','2027 硕士招生章程','排待排','已明确追踪但快照只有标题，须待核实，不能据此推断招生条件'),
    ('/1172/10686.htm','三维数字化设计赛','排显排','12 月 31 日截止，竞赛兴趣，校内两处转发只出现一次'),
    ('/1017/2212.htm','大学生信息安全竞赛','排显排','面向在校学生，12 月 13 日截止，已选竞赛者可关注'),
    ('?id=4809','实验室安全短视频','排排排','征集 12 月 6 日已结束，不能把评审或公示当作投稿窗口'),
    ('/1030/16932.htm','人居学院师生午餐会','排排排','12 月 2 日举办，事后报道，含本院学生也不推荐为新机会'),
    ('/1007/2918.htm','建筑设计研讨会','排排排','创新港 12 月 11 日已结束，不能因兴趣相符推荐'),
    ('SQQPPZW','职业规划大赛决赛','排排排','兴庆 12 月 9 日观赛已结束，不能因竞赛和就业双重匹配而保留'),
]
PEOPLE=[
    dict(identity='本科生',grade='大一',campus='苏州校区',college='',topics=[],watches=[]),
    dict(identity='本科生',grade='大四',campus='兴庆校区',college='人居学院',topics=['考研','竞赛','实习'],
         watches=[dict(q='硕士研究生招生章程',id='admissions',created=AT,next=False,paused=False)]),
    dict(identity='硕士',grade='研三',campus='兴庆校区、创新港',college='',topics=['实习','讲座'],watches=[]),
]
class Matrix(unittest.TestCase):
    def test_public_notices(self):
        with tempfile.TemporaryDirectory(dir=st.src.ROOT,prefix='.radar-matrix-') as tmp, \
             patch.object(st,'HOME',Path(tmp)),frozen_clock(),patch.dict(os.environ,{'CAMPUS_OFFLINE':'1'}):
            st.init()
            errors=[]
            expected={'显':0,'排':0,'待':0}
            with st.db() as c:
                for name,person in zip('ABC',PEOPLE):
                    profile=dict(st.profile(c,'me'),**person)
                    profile['configured']=True
                    rows=rules.feed(c,'me',profile,AT)
                    daily=feed.daily(c,'me',rows,profile,AT)
                    pending={d['id'] for w in daily['pendingByWatch'].values() for d in w}
                    output=''
                    for url,topic,manual,why in CASES:
                        match=[a for a in rows if any(d['url'].endswith(url) for d in a['variants'])]
                        self.assertEqual(len(match),1,topic+' 来源失配')
                        a=match[0]
                        wanted=manual['ABC'.index(name)]
                        expected[wanted]+=1
                        visible=a['id'] in daily['ids']
                        actual='显' if visible else '待' if a['id'] in pending else '排'
                        output+=actual
                        if wanted!=actual:
                            errors.append(f"{name} {topic} 预期{wanted} 实际{actual}。{why}。状态 {a['status']}。理由 {a['why']}")
                        if topic=='四六级停课' and visible:
                            self.assertIn('研究生课程' if name=='C' else '本科生课程',a['impact'])
                            self.assertEqual(len(a['copies']),2)
                        if topic=='三维数字化设计赛':
                            self.assertEqual(len(a['copies']),2)
                    if __name__=='__main__': print(name,output)
            if __name__=='__main__': print('人工期望',expected,'符合',36-len(errors),'差异',len(errors))
            self.assertEqual(sum(expected.values()),36)
            self.assertFalse(errors,'\n'+'\n'.join(errors))

if __name__=='__main__': unittest.main()
