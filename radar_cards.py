"""Compact grounded answer cards. Raw quotes live exclusively under references."""
from __future__ import annotations
import re
from datetime import date
import radar_store as st
import radar_match as fit
import radar_rules as rules
import radar_facts as facts

LEVELS={'direct':'有关','near':'部分有关','pending':'暂无法判断','low':'关系不大'}
LABELS={'direct':'符合要求','near':'间接相关','pending':'待核实','low':'关系不大'}
UNKNOWN_SOURCE=re.compile('这个渠道|那个渠道|这一渠道|该渠道|此渠道|这个来源|这个栏目|这个网站|这个网页|该栏目|该网站|这里的通知|此栏目|这条渠道|这个平台|这个链接|本栏目|本渠道|上面这个渠道')
UNKNOWN_ITEM=re.compile('这条|这则|这个通知|那条|这篇|上面的|这个活动|这项')
JOB=re.compile('竞赛|比赛|报名|参赛|赛事|大赛|实习|活动|招募|志愿|实践|讲座|社团|工作坊|演出|证明|证书')
REDACT=re.compile(r'https?://[^\s，。；）)]+|[\w.+-]+@[\w.-]+|\d{7,}|<[^>]*>|\[[0-9,，、 ]+\]|【(?:证据|来源).*?】|\*{1,2}|#+')
MATERIALS=facts.MATERIALS

def clip(text,n=46):
    s=' '.join(REDACT.sub('',str(text or '')).split()).strip(' ：:；，。、“”#-')
    s=re.sub(r'^(?:原文摘录|原文指出|核实结果|查证结果|结论|已核对的指南摘要|答复|适用人群|下一步建议|下一步|时间|要求|建议)[：:]\s*','',s)
    if len(s)<=n:return s
    i=max(s.rfind(k,0,n) for k in '。；，,、 ')
    return (s[:i] if i>n*.6 else s[:n].rstrip())+'…'

def first(text,pattern,skip='',n=46):
    for s in re.split(r'[。\n；;！？]',text or ''):
        if skip and re.search(skip,s):continue
        m=re.search(pattern,s)
        if m:
            if m.start()>15:s=re.split('[，,]',s[:m.start()])[-1]+s[m.start():]
            return clip(s,n)
    return ''

def temp_profile(profile,q):
    p=dict(profile)
    g=re.findall(r'大[一二三四五]|研[一二三]|博[一二三四]',q)
    if g:p.update(grade=g[-1],identity={'大':'本科生','研':'硕士生','博':'博士生'}[g[-1][0]])
    if re.search('我是本科|我读本科',q):p.update(identity='本科生',grade=g[-1] if g else '')
    if re.search('我是(?:研究生|硕士|博士)',q):p.update(identity='博士生' if '我是博士' in q else '研究生',grade=g[-1] if g else '')
    if fit.major_in(q):p['major']=fit.major_in(q)
    return p

def enrich(d,p,now=None):
    """A fresh read must not retain a cached slot or old eligibility flag."""
    now=now or st.now()
    x=dict(d)
    if x.get('guide'):
        x.update(validity='guide',slots=[],nextSlot={},gaps=[],status='办事指南',areas=[],tags=['生活'],section='校园生活',subsection='办事指南',date=x.get('date',''))
        return x
    for k in ('date','event','body','owner','id','seen','updated','expiredBefore'):
        x[k]=x.get(k) or ''
    x.update(copies=x.get('copies') or [x['id']],refs=x.get('refs') or [],variants=[],expiredBefore='')
    # Keep source restrictions, never inherit actions on unrelated opportunities.
    rules.enrich(x,p if x['id'] else dict(p,watches=[]),now)
    x.update(feedScore=x.get('score',0),priority=99,urgent=False)
    fit.attach(x,p,now)
    return x

def in_source(d,sid):
    return not sid or any(r.get('site')==sid for r in d.get('refs',[]))

def current(d,instant=None):
    if d.get('archived') or d.get('replacedBy') or d.get('validity') in ('expired','stale'):return False
    now=instant or st.now()
    if d.get('guide'):return d.get('validFrom','')<=now[:10]<=min(d.get('validUntil','9999'),d.get('reviewBy','9999'))
    if d.get('slots'):
        slots=[dict(s,status=rules.phase(s,now)) for s in d['slots']]
        if any(s['kind']=='signup' for s in slots) and not d.get('done') and all(s['status']=='已截止' for s in slots if s['kind']=='signup'):return False
        if all(s['status']=='已截止' for s in slots) and not (d.get('occurs') and d['occurs']>=now[:10]):return False
    return fit.state(d,now)[0] not in ('expired','stale')

def match(d,w,p,q,focused=False,now=None):
    """Gate hard constraints before the model sees evidence. Empty level means exclude."""
    if not current(d,now) or not in_source(d,w.get('sourceId')):return '',[]
    if focused:return 'direct',[]
    if d.get('guide') and not w.get('kind'):
        if not re.search('图书馆|阅览室|自习室|借书处|钱学森馆|图书资料中心',q) and d.get('browserSnapshot'):return '',[]
        return 'direct',[]
    kind=w.get('kind')
    if d.get('guide') and kind:return '',[]
    if fit.OLD.search(d['title']):return '',[]
    strict=bool(w.get('filters',{}).get('strict'))
    if not kind and not w.get('sourceOnly') and w.get('q') in ('活动','校园活动','讲座','演出','社团','音乐会','展览','志愿'):
        if not rules.fits(w['q'],d):return '',[]
    if kind or JOB.search(q) or w.get('sourceOnly'):
        if fit.role_issue(d,p) and not w.get('sourceOnly'):return '',[]
        t=dict(d,pendingConditions={})
        # Check the actual requested topic for opportunities, not each result's own title.
        probe=dict(w,id='probe',next=False,**({} if kind else {'q':d['title']}))
        if not rules.evaluate_watch(probe,t,(now or st.now())[:10],False,discovery=True):
            needs=t['pendingConditions'].get('probe',[])
            if not needs:return '',[]
        else:needs=[]
        f=w.get('filters') or {}
        if kind=='竞赛':
            if d.get('done') and re.search('能报|可报|还能参加|报名中',q):return '',[]
            if not d.get('done') and not any(s['kind']=='signup' for s in d.get('slots',[])):needs.append('报名截止时间')
            if not fit.has_audience(d.get('body','')):
                needs.append('参赛对象')
        if d.get('conflict'):needs.append('不同来源的时间有出入')
        if d.get('validity')=='future':needs.append('尚未开放')
        if d.get('validity')=='pending' and not needs:
            needs.append('今天截止的具体时刻' if d.get('nextSlot') else '有效时间')
        level='direct'
        if kind=='竞赛' and f.get('major'):
            level=fit.area_match(f['major'],d['title'],d['body'],d.get('track',''))
            if level=='none':return '',[]
            if level=='unknown':needs.append('专业方向')
        if needs:level='pending'
        if strict and level!='direct':return '',[]
        return level,list(dict.fromkeys(needs))
    return 'direct',[]

def date_line(d):
    s=d.get('nextSlot') or {}
    if not s and (d.get('handled') or d.get('done')) and d.get('validity') in ('active','future','pending') and not d.get('conflict'):
        s=min((v for v in d.get('slots',[]) if v.get('status')!='已截止' and v['date']>=st.day()),
              key=lambda v:(v['date'],v.get('clock') or '23:59'),default={})
    if s:
        def fmt(k,h):
            return ' '.join(t for t in [s.get(k,''),s.get(h,'')] if t)
        if d.get('validity')=='future':return fmt('start','startClock')+' 起开放'
        if s['kind']=='event' and d.get('occurrence'):return clip(d['occurrence'])
        label=s['label']+('' if s['kind']=='event' else '截止')
        if s.get('clock')=='24:00':
            from datetime import timedelta
            nxt=date.fromisoformat(s['date'])+timedelta(days=1)
            return label+' '+fmt('date','clock')+f'（即{nxt.month}月{nxt.day}日 00:00）'
        return label+' '+fmt('date','clock')+(' · 时刻待核' if not s.get('clock') and s['kind']!='event' else '')
    if d.get('conflict'):return '来源时间不一致，请确认执行单位'
    if d.get('occurrence'):return clip(d['occurrence'])
    if d.get('occurs'):return d['occurs']
    return ''

def terms(d):
    a=fit.audience(d.get('body',''))
    a=re.sub('^(?:大赛|本次大赛|本活动|本次活动|活动|赛事)?面向(?:高等院校)?','',a.strip())
    if not a or len(a)<2:
        a=first(d.get('body',''),'全体学生|全校学生|本校学生|在校大学生|全体同学|本科生|硕士生|博士生|本研学生|全日制|全校师生|所有同学|全校同学|面向全校','其他|负责|联系|研究生院|本科生院|工作组|秘书|院系|转发|教师',35)
    t=d.get('body','')
    parts=[]
    if re.search('禁止个人|不接受个人|团队赛|只接受团队|必须组队|至少[2-9]人|须组队',t):
        parts.append(first(t,'每队|团队人数|组队参赛|至少[2-9]人',n=25) or '需组队')
    elif facts.PERSONAL.search(t) and facts.UNIT.search(t):parts.append('个人参赛')
    elif re.search('个人参赛|个人赛|个人参加|个人可参加|单人|独立参加|独立参赛|无需组队|以个人|个人或团队',t):parts.append('可个人参加')
    if re.search('不收取.{0,6}费用|免报名费|免收报名费|免费|不收费|不收取报名费',t) and not re.search('非免费|不免费|不是免费|(?:报名费|参赛费).{0,7}[1-9]\\d*元',t):parts.append('免报名费' if fit.CONTEST.search(d['title']) else '免费')
    if '交通费自理' in t:parts.append('食宿交通自理' if '食宿' in t else '交通自理')
    if re.search('每支参赛队伍只允许有1名指导教师|必须有指导老师|须有指导教师|需配备指导教师',t):parts.append('需指导教师')
    if re.search('零基础|不限基础|新手友好|无需基础',t) and not re.search('不适合新手|不招新手',t):parts.append('零基础可参加')
    if d.get('proof'):parts.append(d['proof'])
    if not parts:
        r=first(t,'须提供|须提交|申请条件|报名要求|每队|参加条件|申报条件|需提交|参赛要求|限报|仅限|持本人|须携带|材料要求|所需材料|作品要求|需具备','教师|院系|秘书|审核单位|负责人',40)
        if r and r not in a:parts.append(r)
    return clip(a,38),clip(' · '.join(parts),52)

def next_step(d,needs,level):
    if level=='low':return '无需操作，按需保留原文。'
    if needs:return '先核实'+ '、'.join(needs[:2])+'。'
    if d.get('validity')=='expired':return '当前阶段已结束，留意后续安排。'
    if d.get('validity')=='future':return '等开放后再按原文办理。'
    t=d.get('body','')
    if facts.UNIT.search(t) and '选择院校报名' in t:
        return '选择院校报名，向学校确认指导教师安排。' if facts.MENTOR.search(t) else '按官网流程选择院校报名。'
    if re.search('参赛学生、指导教师均需在网上注册|网上注册.+指导教师',t):return '先联系指导教师，师生均须在竞赛官网注册。'
    step=first(t,'请登录|请登陆|请通过|请进入|请于|报名方式|报名入口|申请方式|办理地点|提交方式|提交至|登录.+系统|申请路径|持本人|扫码报名|点击报名|扫描.+二维码|网上预约','组织单位|上报|负责人|各学院|请于.*报送|工作组|教务员|教学秘书|联系人|@',50)
    if step and len(step)>5 and step not in date_line(d):return step+'。'
    if d.get('done'):return '已记录报名，核对下一阶段的提交要求。'
    if '停课' in d['title']:return '对照课表核对课程类型和节次。'
    if re.search('关闭校园网|校园网.{0,8}(?:中断|暂停|停用)|校园网络维护|断网',d['title']+t[:260]):return '提前下载课程资料，避开断网时段提交作业。'
    if re.search('教学安排|期末考试|考试安排',d['title']):return '核对自己的课程、考试时间和地点。'
    if re.search('选课|退课',d['title']):return '对照课表核对选课批次，再到教务系统办理。'
    if re.search('停水|停电|断网|网络维护',d['title']):return '核对受影响区域，提前做好准备。'
    s=d.get('nextSlot') or {}
    if s.get('kind')=='signup':return '打开原文，核对报名方式和材料。'
    if s.get('kind')=='submit':return '按原文要求准备材料，留意提交时间。'
    if d.get('guide'):return '打开办事指南核对办理入口。'
    if d.get('occurs'):return '核对地点和参加方式。'
    return '打开原文查看具体安排。'

def card(d,level,needs,w,p,mode='local',*,attachments=(),ask_place=False):
    a,r=terms(d)
    source=d.get('publisher') or next((x.get('name') for x in d.get('refs',[]) if x.get('name')),'')
    day=date_line(d)
    verified=facts.fields(d,attachments,ask=ask_place)
    if (ask_place and not verified['where'] or verified['placeState']=='conflict') and level in ('direct','near'):
        level='pending'
        needs=list(dict.fromkeys(['具体地点',*needs]))
    why=next(iter(d.get('reasons',[])),'')
    major=(w.get('filters') or {}).get('major') or p.get('major','')
    if major and (w.get('kind')=='竞赛' or d.get('specialty')):
        spec=fit.field(major)
        direct=level=='direct'
        found=spec[1 if direct else 2].search(d['title']+d.get('track','')) if spec else None
        subject=found[0] if found else (d.get('track') or '')
        if direct:why=(subject+'方向与' if subject else '赛题方向与')+major+'匹配'
        if level=='near':why=(('偏'+subject) if subject else '跨专业赛题')+'，适合拓展'+major+'之外的经验'
    if level=='pending':why='待核实'+ '、'.join(needs[:3])
    if d.get('companyGroup') and d['companyGroup']!='未分组':why='你的企业分组 · '+d['companyGroup']
    if w.get('kind')=='竞赛' and not a:a='参赛范围需核对原文'
    if d.get('guide') and not why:why='办事指南，办理前请核对最新安排'
    if d.get('inactiveReason'):why=d['inactiveReason']
    return dict(id=d.get('id',''),title=rules.short(d['title']) or d['title'],level=level,label=('临时安排' if d.get('validUntil') else '办事指南') if d.get('guide') else LABELS[level],
        audience=a,requirements=r,when=day,**verified,why=clip(why,50),next=next_step(d,needs,level),
        needs=needs,status=d.get('status',''),validity=d.get('validity',''),
        url=d['url'],source=source,date=d.get('date',''),checked=st.now() if mode=='live' else d.get('checked') or d.get('seen',''),mode=mode,rev=d.get('revKey',''),
        guide=bool(d.get('guide')),validUntil=d.get('validUntil',''),
        fav=d.get('fav',False),active=d.get('active',False),done=d.get('done',False),proof=d.get('proof',''),
        track=d.get('track',''),section=d.get('section',''),subsection=d.get('subsection',''))

def compact_answer(answer,question,cards,summary,conflict='',model=False):
    """One sentence in the header, concrete fields below. No evidence concatenation."""
    if question:return question
    if conflict:return clip(conflict,88)
    if summary:
        direct=sum(x['level']=='direct' for x in cards)
        near=sum(x['level']=='near' for x in cards)
        pending=sum(x['level']=='pending' for x in cards)
        parts=[f'{direct} 项符合要求' if direct else '暂未找到完全符合的通知']
        if near:parts.append(f'{near} 项间接相关')
        if pending:parts.append(f'{pending} 项待核实')
        return '，'.join(parts)+'。'
    if not cards:return '暂未找到能确认的有效通知。'
    if model and answer:
        t=re.split('[。；！\\n]',answer)[0]
        if 3<=len(t)<=70 and '摘录' not in t and not re.search('已为你|已帮你|已订阅|已创建|已成功|已完成报名',t):return clip(t,70)+'。'
    if len(cards)>1:return f'找到 {len(cards)} 条相关通知，已分开整理。'
    c=cards[0]
    return c['when'] or (c['next'] if c['next'] else '已找到相关通知。')
