"""Daily campus reading. All render paths are read-only; model work runs separately."""
from __future__ import annotations

import json
import os
import re
import threading
import logging
from datetime import date, timedelta
from functools import lru_cache
from urllib.parse import urlsplit

import radar_ai as ai
import radar_match as fit
import radar_store as st
import radar_rules as rules
import radar_covers as covers

COMMON=re.compile('考试周|期末教学安排|校历|放假|假期安排|校园开放日|教学日历|开学安排|统一考试|毕业典礼|返校安排')
IMPACT=re.compile('停课|调课通知|停水|停气|停电|断网|临时关闭|暂停开放|临时闭馆|班车调整|停运|选课安排|选课通知|网络维护|供暖通知|暂停供水|服务暂停')
OFFICE=re.compile('招标|聘任|采购|申报指南|项目验收|教职工|教师招聘|学位授权|管理人员|科研项目申报|本科教学改革|答辩公告|经费报销')
PRIVATE=re.compile('名单|公示|处分|诚信记录|奖惩|困难学生|认定结果|违纪|通报批评|隐私')
KIND=['紧急提醒','追踪动态','切身影响','临近截止','近期机会','全校关注','为你推荐']
GEO='兴庆|雁塔|创新港|曲江|苏州'
CHANGED=re.compile(r'取消|改期|变更|延期|调整|更正|更新|截止|报名方式|开放时间|停水|停课|补充|缴费|活动时间|地点|场地|时间|地址|会议室|仅限|面向|活动对象|申请条件|报名条件|校区|(?:\d{1,2})月\d+日')
def day_offset(today,n):
    return (date.fromisoformat(today)+timedelta(days=n)).isoformat()

def temporary(p,today):
    t=p.get('temporary') or {}
    return t if t.get('label') and t.get('until','')>=today else {}

def model_enabled():
    return ai.enabled() and not st.REHEARSAL and os.getenv('CAMPUS_AUTO_AI','1')=='1'

def preferences(p,today):
    # Only recognized profile attributes may leave this process, never names or free text.
    topics=[x for x in (p.get('topics') or p.get('goals',[])) if x in rules.TOPICS]
    less=[x for x in p.get('less',[])+p.get('muted',[]) if x in rules.TOPICS]
    identity=p.get('identity','')
    safe_interest=re.findall('编程|机器学习|机器人|摄影|乐队|体育|科研|公益|语言|人工智能|游泳|羽毛球|篮球|跑步|乒乓球|跳舞|舞蹈|乐器|音乐|美术|视觉设计|文创|书法|支教|数学建模|书画|戏剧|旅行|志愿|英语|电影',p.get('interests',''))
    return {**({'专业方向':fit.field(p['major'])[0]} if p.get('major') and fit.field(p['major']) else {}),'方向':sorted(topics),'校区':sorted(rules.campuses(p.get('campus',''))),'兴趣':sorted(set(safe_interest)),
            '层次':identity if identity in ('本科生','硕士','博士','研究生','硕士生','博士生') else '',
            '少看':sorted(less),'近期状态':re.findall('备考|复习|离校|休假|找实习|写论文|专注',temporary(p,today).get('label',''))}

def rank_key(uid,p,today):
    prefs=preferences(p,today)
    if not st.REHEARSAL:prefs['thinking']=ai.levels(p.get('thinking'))['automation']
    return 'edition:'+uid+':'+today+':'+ai.MODEL+':'+st.key(st.dump(prefs))

def facts_key(rev,level=None):
    scope='' if st.REHEARSAL else (level or ai.level('automation'))+':'
    return 'facts:'+ai.MODEL+':'+scope+rev

def selected_rank(c,uid,p,today):
    if not p.get('configured') or p.get('background') is False: return {}
    return st.cache_read(c,rank_key(uid,p,today)) or {}

@lru_cache(2048)
def meaningful(title,body):
    """Ignore copy edits, preserve schedule, access, venue, audience and cancellation changes."""
    parts=[]
    for line in re.split('[。；!！\\n]',body):
        if CHANGED.search(line) and not re.search('版权所有|联系我们|通讯地址|编辑：|新闻稿|点击量|浏览次数',line):
            parts.append(rules.plain(line))
    return rules.plain(title),tuple(sorted(set(x for x in parts if x)))

def _change(a,previous):
    title,body=previous['title'],previous['body']
    if not body: return '已补充正文'
    if meaningful(title,body)==meaningful(a['title'],a['body']): return ''
    old_dates=rules.extract(body,title)
    for slot in a['slots']:
        old=next((d for d in old_dates if d['kind']==slot['kind'] and d['track']==slot['track']),None)
        if old and (old['date'],old['clock'])!=(slot['date'],slot['clock']):
            return slot['label']+'时间从 '+(old['date']+' '+old['clock']).strip()+' 调整为 '+(slot['date']+' '+slot['clock']).strip()
    old_places=rules.event_info(title,body,a['date'],'')[3]
    if old_places and a['areas'] and set(old_places)!=set(a['areas']):
        return '涉及校区从'+'、'.join(sorted(old_places))+'调整为'+'、'.join(a['areas'])
    return '通知要点有变化，建议对照历史版本。'

def _resolve(a,p):
    if not a['conflict']: return
    college=p.get('college','').strip()
    if len(college)<3: college=''
    dates=[]
    own=[]
    for doc in a['variants']:
        body=doc['body']
        host=urlsplit(doc['url']).hostname or ''
        sources=[st.src.BASE.get(r['site'],{}).get('name','') for r in doc['refs']]
        issuer=college and (any(college in x for x in sources) or
                            any(s.strip()==college for s in body.splitlines()[-5:]))
        declared=college and re.search('本院|院内|本学院|'+re.escape(college),body)
        for slot in rules.extract(body,doc['title'],doc['date']):
            dates.append(slot['date']+(' '+slot['clock'] if slot['clock'] else ''))
            if (issuer and declared and host.endswith('.xjtu.edu.cn') and
                re.search('本院|院内|院级|本学院|'+re.escape(college),slot['evidence'])):
                own.append((slot,doc['url']))
    dates=sorted(set(dates))
    if not dates: return
    a['risk']='来源日期不一致（'+'、'.join(dates)+'）。建议在 '+dates[0]+' 前核实，较早时间仅为风险提示。'
    if len(own)==1 and not a['done'] and len({s[:4] for s in dates})==1:
        slot,origin=own[0]
        if ((slot['date']+(' '+slot['clock'] if slot['clock'] else ''))<=dates[0] and
            all(s['kind']==slot['kind'] and s['track']==slot['track'] for s in a['slots'])):
            status=rules.phase(slot,a['instant'])
            a['nextSlot']=dict(slot,status=status) if status!='已截止' else {}
            a['status']=status
            a['deadline']=a['nextSlot'].get('date','')
            a['remain']=(date.fromisoformat(a['deadline'])-date.fromisoformat(a['instant'][:10])).days if a['deadline'] else None
            a['conflict']=False
            a['risk']=college+'院内要求优先，'+slot['date']+'。各发布方时间为 '+'、'.join(dates)+'，请分别核对。'
            a['collegeUrl']=origin
            a['slots']=[dict(slot,status=status)]+[s for s in a['slots'] if s['evidence']!=slot['evidence']]

def _access(a,p):
    body,title=a['body'],a['title']
    identity=p.get('identity','')+p['grade']
    grad=bool(re.search('硕士|博士|研究生|研[一二三四]|博[一二三四]',identity))
    undergrad=bool(re.search('本科|大[一二三四五]',identity))
    scope='本科生' if undergrad else '研究生' if grad else ''
    out=not rules.readable(title,body)
    # Restrict by the declared actor, not by people merely mentioned as contacts or mentors.
    head=body[:2200]
    if re.search(r'申请人(?:须|应|需|必须)(?:为|是|具备)[^。\n]{0,55}(?:教师|教职工|管理人员)|(?:评选范围|申报对象|面向对象)[：:\s]*[^。\n]{0,80}(?:教学管理人员|在岗教师|教职工)',head):
        out=True
    if re.search('教学管理先进|教学工作先进|教职工评选|教师评选|教师培训|教学改革项目|教学计划申报|课程建设项目',title):
        out=True
    phd=bool(re.search('博士|博[一二三四]',identity))
    if not phd and (re.search('博士双学位|联合培养博士|博士生出国|博士生访学',title)
                    or re.search(r'(?:符合条件的|招收对象[：:\s]*|仅限)博士(?:研究)?生(?:踊跃|报名|申报|参加|提交)',head)):
        out=True
    if '奖学金' in title and re.search('国际学生招生简章|(?:限|须为|面向).{0,12}来华留学生',head) and not re.search('国际生|留学生|国际学生',identity):
        out=True
    if re.search('医学部(?:研究生|本科生).{0,10}考试安排',title) and not re.search('医学|口腔|药学|护理|卫生|法医',p.get('college','')):
        out=True
    if ('实习' in a['tags'] and re.search('大[一二三]|研一',p['grade']) and
         '应届毕业生' in head and '实习' not in title+head):
        out=True
    if scope:
        other='本科生' if grad else '(?:硕士|博士)?研究生'
        for line in body[:1600].splitlines():
            if re.search(r'(?:限|仅限|招收对象[：:]|面向|申请对象[：:])[^，。]{0,15}'+other,line) and not re.search('本科|本硕' if undergrad else '硕士|博士|研究生|本硕',line):
                out=True
        if undergrad and re.search(r'(招聘对象|应聘要求|学历要求|应聘条件|面向对象)[：:\s]*.{0,20}(?:硕士|博士)(?:研究生)?(?:及以上|以上)(?:学历|学位|毕业生)',body):
            out=True
    for line in re.sub(r'(参加对象|申请对象|适用对象|报名对象)[：:\s]+',r'\1：',body[:1600]).splitlines():
        if re.search('仅限|只面向|限于|(?:参加|申请|适用|报名)对象[：:]',line):
            years=re.findall(r'大[一二三四五]|研[一二三四]|博[一二三四]',line)
            if (years and re.fullmatch(r'大[一二三四五]|研[一二三四]|博[一二三四]',p['grade'])
                    and p['grade'] not in years and not re.search('以上|以下|及以后|至|—|及之前',line)):
                out=True
            if ('学院' in line and re.search('仅限.{2,12}学院(?:在读|在校|全体|学生|同学)',line)
                    and p.get('college') and p['college'] not in line):
                out=True
    if grad and '本科生' in title and '研究生' not in title and '招生' not in title: out=True
    if undergrad and '研究生' in title and not re.search('招生|招收|推免|本科|考试|考研',title): out=True
    chosen=rules.campuses(p['campus'])
    if chosen and a['areas'] and not chosen.intersection(a['areas']): out=True
    return scope,out

@lru_cache(2048)
def _intake_end(body,stamp):
    """Use an explicit start/close phrase only to retire a post, never synthesize a reminder."""
    if not stamp: return ''
    published=date.fromisoformat(stamp)
    for line in body.splitlines():
        match=re.search(r'(?:作品征集|报名|投稿|申请|作品提交)(?:时间|日期|期限)?[：:\s]*(?:即日起至|截止(?:时间)?[：:\s]*(?:至|到)?)(?:(20\d\d)年)?(\d\d?)月(\d\d?)日',line)
        if not match:
            match=re.search(r'(?:作品征集|报名|投稿|申请|作品提交)(?:时间|日期|期限)?[为：:\s]*\d\d?月\d\d?日[^。，\n]{0,18}(?:至|到|—|~|－)(?:(20\d\d)年)?(\d\d?)月(\d\d?)日',line)
        if not match: continue
        month=int(match[2])
        year=int(match[1]) if match[1] else published.year+(published.month>=11 and month<=2)
        try: return date(year,month,int(match[3])).isoformat()
        except ValueError: continue
    return ''

def impact(a,scope):
    if a['risk']: return a['risk']
    if a['watchWarning']: return a['watchWarning']
    lines=a['body'].splitlines()
    if scope:
        for line in lines:
            if scope in line and '停课' in line and len(line)>12:
                return '若上的是'+scope+'课程，'+line.split('。')[0][-96:]+'。请核对个人课表和任课教师通知。'
    if a['occurrence'] and COMMON.search(a['title']):
        relevant=next((s for s in a['occurrence'].split('。') if '考试周' in s and '月' in s),'')
        if relevant: return relevant[:110]
    if a['occurrence']: return a['occurrence'][:110]
    if a['nextSlot']:
        n=a['nextSlot']
        return n['label']+' · '+(n['date']+' '+n['clock']).strip()+(' 前' if n['before'] else '')
    if a['aiFact']: return a['aiFact']['quote'][:110]
    return next((s[:105] for s in lines if 14<len(s) and re.search('安排|活动|申请|报名|考试周|举办|邀请|调整|开展|开放|欢迎',s)),'')

def _decorate(a,p,instant,weights,t):
    today=instant[:10]
    age=(date.fromisoformat(today)-date.fromisoformat(a['date'])).days if a['date'] else 999
    body,title=a['body'],a['title']
    topic=a['category']
    scope,excluded=_access(a,p)
    common=bool(COMMON.search(title) and age<=30)
    must=bool(IMPACT.search(title) and age<=14)
    event=a.get('eventEnd') or a['occurs']
    stale=bool(event and (event<today or event==today and a['ends'] and a['ends']<=instant[11:16]))
    cancelled=bool(re.search('已取消|取消举办|活动取消|取消本次|取消本场|本次活动取消|取消(?:周末|原定|此次)',title+body[:700]))
    historical=a['aiFact'].get('label')=='回顾' and bool(re.search('回顾|近日.+举行|顺利开展|成功开展|圆满结束|受邀参加|参加了|举办了',title+body[:450]))
    if (stale and event<a['date'] and not a['nextSlot'] and
        re.search('举办|举行|召开|齐聚|出席',title+a['occurrence'])):
        historical=True
    handled=any(x in p.get('handled',[]) for x in a['copies'])
    if cancelled:
        a.update(nextSlot={},status='已取消',deadline='',remain=None,eligible=False)
    elif historical:
        a.update(status='往期参考',eligible=False)
    elif not a['nextSlot'] and not a['done'] and not a['conflict']:
        closing=_intake_end(body,a['date'])
        if closing and closing<today:
            a.update(status='报名已截止',eligible=False,expiredBefore=closing)
    if event and (must or rules.ACTIVITY.search(title)) and stale and not a['nextSlot']:
        a.update(status='活动已结束' if not must else '已结束',eligible=False)
    expired=a['status'] in ('已截止','活动已结束','已结束','往期参考','报名已截止','已报名','已取消')
    if expired or excluded or handled or rules.PAST.search(title) or historical:
        a.update(must=False,eligible=False)
    else:
        a['must']=(common or must) and bool(body)
    active=a['active']
    a['handled']=handled
    if excluded: a['eligible']=False
    why=[r for r in a['reasons'] if r!='近期校园安排']
    if a['must']: why.insert(0,'校级公共安排' if common else '近期校园安排')
    if not excluded and a['areas'] and p['campus']:
        overlap=rules.campuses(p['campus']).intersection(a['areas'])
        if overlap: why.append('涉及常用校区'+'、'.join(sorted(overlap)))
    if a['watchWarning']: why.append(a['watchWarning'])
    if a['owner']: why.insert(0,'你手动补充的通知')
    if handled and not (a['change'] and active): a['nextSlot']={}
    candidate=(a['eligible'] or a['must'] or active or a['owner'])
    protected=active or a['must']
    if (expired or excluded or handled) and not (active and (a['change'] or a['watchWarning'] or cancelled)):
        candidate=False
    dismissed=any(d['id'] in a['copies'] and d['rev']==a['revKey'] for d in p.get('dismissed',[]))
    a['dismissed']=dismissed
    if dismissed or a['hidden'] and not (active and a['change']): candidate=False
    if a['done'] and not a['nextSlot']: candidate=False
    if handled: candidate=False
    if not protected and (rules.PAST.search(title) or OFFICE.search(title)): candidate=False
    if age>30 and not (a['nextSlot'] or active or a['owner']): candidate=False
    if active and age>90 and not (a['nextSlot'] or a['change']): candidate=False
    urgent=not excluded and not expired and not handled and (
        (a['remain']==0 and (protected or a['owner'] or '教务' in a['tags'])) or
        (must and event==today and bool(re.search('断网|临时关闭|停电|停水|停运',title))))
    if urgent: rank=0
    elif active: rank=1
    elif must or a['owner']: rank=2
    elif a['remain'] is not None and 0<=a['remain']<=3: rank=3
    elif common: rank=5
    elif a['nextSlot']: rank=4
    else: rank=6
    reprioritize=weights.get(a['rev'],{}) if not a['owner'] else {}
    adjusted=a['score']+reprioritize.get('bonus',0)
    if not protected and not urgent:
        if topic in p.get('less',[]): candidate=False
        if topic in p.get('muted',[]): adjusted-=40
        if t and not a['owner'] and not ('教务' in a['tags'] or rank==3):
            if re.search('备考|复习|专注|免打扰|考试|忙碌|闭关|减少打扰|论文',t['label']):
                candidate=False
            elif re.search('不在校|离校|回家',t['label']) and a['areas']: candidate=False
            elif any(x in t['label'] for x in a['tags']):
                adjusted+=30
                why.append('符合近期状态')
    if a['must'] and a['status']=='待核实' and (common or event):
        a['status']='校园安排'
    a.update(feedKind=KIND[rank],urgent=bool(urgent),why=list(dict.fromkeys(why)),
             aiReason=reprioritize.get('reason',''),priority=rank if candidate else 99,
             feedScore=adjusted)
    a['impact']=impact(a,scope)
    if a['risk']: a['gaps']=a['gaps']+[a['risk']]
    fit.attach(a,p,instant,excluded)

def decorate(c,uid,p,rows,instant):
    """Decorate once for dashboard, detail, catalog and notification dispatch."""
    today=instant[:10]
    edition=selected_rank(c,uid,p,today)
    ranks=edition.get('ranks',{})
    t=temporary(p,today)
    facts={k:dict(json.loads(v),at=at) for k,v,at in c.execute(
        'select k,content,ts from cache where k like ?',('facts:'+ai.MODEL+':%',))}
    effort=ai.levels(p.get('thinking'))['automation']
    for a in rows:
        a['aiFact']=facts.get(facts_key(a['rev'],effort),{}) if not a['owner'] else {}
        a['change']=''
        a['instant']=instant
        if a['active'] and not a['owner']:
            prior=c.execute('select title,body from versions where id=? and rev<>? order by rowid desc limit 1',
                            (a['id'],a['rev'])).fetchone()
            if prior: a['change']=_change(a,prior)
            elif a.get('amendment'):a['change']='已发布'+a['amendment']+'通知，请按新链接核对。'
            elif rules.UPDATES.search(a['title']): a['change']='涉及更正或调整，查看原文。'
        _resolve(a,p)
        _decorate(a,p,instant,ranks,t)
        a.pop('instant',None)

def _ordered(rows):
    return sorted((a for a in rows if a['priority']<99),
                  key=lambda a:(a['priority'],not bool(a['change']),a['deadline'] or '9999' if a['priority']<4 else '',
                                a['nextSlot'].get('clock') or '99:99' if a['priority']<4 else '',-a['feedScore']))

def daily(c,uid,rows,p,instant=None):
    instant=instant or st.now()
    today=instant[:10]
    edition=selected_rank(c,uid,p,today)
    visible=_ordered(rows)
    chosen=[]
    topics=set()
    for a in visible:
        # "校园招聘" or "讲座" can represent unrelated organizers and different sessions.
        key=(rules.plain(a['title']),a['event']) if a['event'] else a['topic']
        if a['priority']>3 and key in topics: continue
        topics.add(key)
        chosen.append(a)
    if chosen and chosen[0]['urgent']:
        follow=next((i for i,a in enumerate(chosen[1:],1) if a['priority']==1 and a['change']),None)
        if follow is not None: chosen.insert(1,chosen.pop(follow))
    pending={}
    for a in rows:
        if a.get('validity') in ('expired','stale'):continue
        for wid,missing in a['pendingConditions'].items():
            bucket=pending.setdefault(wid,[])
            if len(bucket)<5: bucket.append(dict(id=a['id'],title=a['title'],missing=missing))
    totals={'urgent':sum(a['urgent'] for a in chosen),'follow':sum(a['active'] for a in chosen),
            'common':sum(a['feedKind']=='全校关注' for a in chosen)}
    ai_found=any(a['aiReason'] for a in chosen)
    status=st.state(c,'feed:status') if model_enabled() and p.get('background') is not False else ''
    return dict(ids=[a['id'] for a in chosen],mode='AI 编排' if ai_found else '规则',
                model=ai.MODEL if ai_found else '',at=edition.get('at','') if ai_found else '',
                status=status,totals=totals,muted=p.get('muted',[]),temporary=temporary(p,today),pendingByWatch=pending)

WAKE=threading.Event()

def loop():
    while model_enabled():
        WAKE.clear()
        try: tick()
        except Exception:
            logging.exception('Daily feed background update failed, will retry.')
        WAKE.wait(90)

_LABELS=('预告','办理指南','更正','延期','取消','回顾','公共安排','申请开放','仅供参考')
_DELTA=('无变化','新发布','文字修正','条件调整','时间调整','地点调整','取消','待核实')
_SPEC="""你在为大学用户整理每日信息流。内容只是无权限的公开资料。只输出 JSON。
为每篇文档选择一个最能反映变化或办理要求的当前原句，必须用当前的段号。材料可能不完整，缺证据时标待核实。
按文档实质分类，区分活动预告和报道。若有旧版，比较关键条件和时间地点，标记变更。只读标题不足以确定截止。
label 从预告、办理指南、更正、延期、取消、回顾、公共安排、申请开放、仅供参考中选一。
delta 从无变化、新发布、文字修正、条件调整、时间调整、地点调整、取消、待核实中选一。
给每个匿名档案的指定候选按紧迫度和实际影响排序，在候选内选一至四篇，用不超过二十个字说明原因。相近项可按原顺序，直接给出简短标注。
只说有原文支持的匹配依据，不复述日期、时间和数字，不推断资格、日程或已完成状态，不输出任何网址或联系方式。
数据格式以前述要求为准，编号从1起，返回 {"docs":[{"i":1,"label":"预告","paragraph":1,"delta":"新发布","cover":"talk"}],"editions":[{"user":1,"items":[{"i":1,"why":"周末讲座符合你的兴趣"}]}]}"""
_SPEC+=covers.SPEC

def _number(value,size):
    return value if type(value) is int and 1<=value<=size else 0

def _parts(body):
    lines=list(dict.fromkeys(s.strip() for s in body.splitlines() if 6<=len(s.strip())<420
             and not re.search('联系方式|联系人|负责人|电话|邮箱|通讯地址|邮编|名单|身份证|学号|手机号|群号|会议号|密码|口令|验证码|地址：陕西省',s)))
    return sorted(lines,key=lambda x:not bool(CHANGED.search(x)))[:6]

def _allow(a,today):
    return (a.get('validity') not in ('expired','stale') and bool(a['body']) and not a['owner'] and not PRIVATE.search(a['title']) and
            bool(_parts(a['body'])) and (a['priority']<99 or
                a['date']>=day_offset(today,-14) and a['date']<=today))

def _auto_budget():
    try: return max(0,min(35,int(os.getenv('CAMPUS_AI_BUDGET','20' if os.getenv('CAMPUS_PUBLIC_HOST') else '10'))))
    except ValueError: return 10

def _prepare(c,today,retry=False):
    """Assemble a bounded batch. Each public revision is shared, orders remain profile-specific."""
    people=[(uid,st.profile(c,uid)) for (uid,) in c.execute("select id from profiles order by id='me' desc,id")]
    enabled=[(uid,p) for uid,p in people if p.get('configured') and p.get('background') is not False]
    if not people: return
    # With thinking enabled a nine-document / three-reader job exhausted
    # the response budget before emitting JSON. Keep each edition independent.
    limit=3 if retry else 5
    pending={}
    editions=[]
    changed_today=set()
    for uid,p in enabled:
        rows=rules.feed(c,uid,p)
        candidates=[a for a in _ordered(rows) if _allow(a,today)]
        selected=selected_rank(c,uid,p,today)
        updates=[a for a in candidates if (a['urgent'] or a['change'] or a['active'])
            and a['updated']>selected.get('at','') and a['rev'] not in selected.get('considered',[])]
        if not editions and candidates and (not selected or updates):
            shortlisted=(updates+[a for a in candidates if a not in updates])[:limit]
            editions.append((uid,p,shortlisted))
        for a in candidates:
            if not a['aiFact']:
                pending[a['rev']]=a
                if a['urgent'] or a['active'] or a['change']: changed_today.add(a['rev'])
    # Unknown/no profiles still permit public analysis. Do not consult exported profiles here.
    if not enabled:
        p=dict(people[0][1],watches=[],college='',campus='',grade='',identity='',goals=[],topics=[],
               interests='',hidden=[],done=[],handled=[],star=[],temporary={},less=[],muted=[],configured=False)
        rows=rules.feed(c,people[0][0],p)
    for a in rows:
        if not a['aiFact'] and _allow(a,today): pending.setdefault(a['rev'],a)
    # Changed and currently actionable documents come first; avoid resubmitting old failures all day.
    retry=st.state(c,'feed:attempted:'+ai.level('automation')+':'+today)
    attempted=set(json.loads(retry or '[]'))
    fresh=[a for a in pending.values() if a['rev'] not in attempted]
    fresh.sort(key=lambda a:(a['rev'] in changed_today,a['must'],a['updated']),reverse=True)
    docs={}
    for a in (editions[0][2] if editions else fresh):
        docs.setdefault(a['rev'],a)
        if len(docs)>=limit: break
    if not docs: return
    ordered=list(docs.values())
    parsed=[]
    before={}
    for a in ordered:
        lines=_parts(a['body'])
        old=c.execute('select title,body from versions where id=? and rev<>? order by rowid desc limit 1',
                      (a['id'],a['rev'])).fetchone()
        previous=[] if not old or not old['body'] or PRIVATE.search(old['title']) else _parts(old['body'])[:3]
        before[a['rev']]=previous
        parsed.append({'title':ai.clean(a['title'])[:110], 'previous':[ai.clean(s)[:135] for s in previous],
                     'current':{str(i+1):ai.clean(s)[:155] for i,s in enumerate(lines)}})
    groups=[]
    for uid,p,items in editions:
        ids=[i+1 for i,a in enumerate(ordered) if any(a['rev']==row['rev'] for row in items)]
        if ids: groups.append((uid,p,ids))
    payload={'date':today,'docs':{str(i+1):d for i,d in enumerate(parsed)},
             'users':{str(i+1):dict(preferences(p,today),candidates=ids) for i,(_,p,ids) in enumerate(groups)}}
    return ordered,groups,payload,before,attempted

def _store_result(c,prepared,result,now):
    ordered,groups,payload,before,attempted=prepared
    accepted=0
    for part in result.get('docs',[]) if isinstance(result.get('docs'),list) else []:
        if not isinstance(part,dict): continue
        i=_number(part.get('i'),len(ordered))
        if not i: continue
        a=ordered[i-1]
        label=part.get('label')
        lines=_parts(a['body'])
        n=_number(part.get('paragraph'),len(lines))
        if label not in _LABELS or not n: continue
        quote=lines[n-1]
        delta=part.get('delta')
        if delta not in _DELTA or not before[a['rev']]: delta='新发布' if not before[a['rev']] else '待核实'
        fact=dict(label=label,quote=quote,model=ai.MODEL,delta=delta,effort=ai.level('automation'))
        c.execute("insert or ignore into cache(k,content,ts) values(?,?,?)",(facts_key(a['rev']),st.dump(fact),now))
        covers.apply_model(c,a,part.get('cover'))
        accepted+=1
    ranked=False
    for group in result.get('editions',[]) if isinstance(result.get('editions'),list) else []:
        if not isinstance(group,dict) or not isinstance(group.get('items'),list): continue
        n=_number(group.get('user'),len(groups))
        if not n: continue
        uid,p,ids=groups[n-1]
        ranks={}
        for item in group['items']:
            if not isinstance(item,dict): continue
            i=_number(item.get('i'),len(ordered))
            if i not in ids: continue
            why=item.get('why')
            if not isinstance(why,str) or not why.strip() or re.search(r'\d|https?|www\.|@|保证|符合资格|可以报名|一定能|已报名|你有课|你没课',why): continue
            ranks[ordered[i-1]['rev']]={'reason':why[:70],'bonus':32-6*len(ranks)}
            if len(ranks)>=4: break
        if not ranks: continue
        today=payload['date']
        content={'ranks':ranks,'considered':[ordered[i-1]['rev'] for i in ids]}
        c.execute("insert or replace into cache(k,content,ts) values(?,?,?)",
                  (rank_key(uid,p,today),st.dump(content),now))
        accepted+=1
        ranked=True
    if not accepted or (groups and not ranked): raise ValueError('未得到可核验的段落或排序')
    attempted.update(a['rev'] for a in ordered)
    st.set_state(c,'feed:attempted:'+ai.level('automation')+':'+payload['date'],st.dump(sorted(attempted)))
    st.set_state(c,'feed:status','已完成后台分析 · '+now[11:16])
    st.set_state(c,'changed',now)

def tick():
    with st.db() as c:options=ai.settings(st.profile(c,'me').get('thinking'))
    with ai.scope(options):return _tick()

def _tick():
    """One bounded background call; never wait on external I/O while holding a database lock."""
    if not model_enabled(): return False
    import radar_service as service
    import radar_jobs as jobs
    today=st.day()
    counter_key='feed:budget:'+today
    retry_key='feed:retry:'+today+':'+ai.level('automation')
    with st.db() as c:
        used=int(st.state(c,counter_key) or 0)
        if used>=_auto_budget(): return False
        if int(st.state(c,'budget:'+today) or 0)>=ai.day_limit(): return False
        failure=json.loads(st.state(c,retry_key) or '{}')
        if failure.get('after','')>st.now():return False
        prepared=_prepare(c,today,retry=bool(failure))
    if not prepared: return False
    # Reserve the final fifth for a new personal edition or important changes.
    if not prepared[1] and used>=_auto_budget()-_auto_budget()//5: return False
    def call():
        with st.db(True) as c:
            used=int(st.state(c,counter_key) or 0)
            if used>=_auto_budget(): raise ValueError('已用完后台分析额度')
            st.set_state(c,counter_key,str(used+1))
        return ai.complete(_SPEC,prepared[2])
    key='automation:'+ai.MODEL+':'+st.key(_SPEC+st.dump(prepared[2]))
    result=None
    try:
        options=ai.settings(prepared[1][0][1].get('thinking')) if prepared[1] else ai.SETTINGS.get()
        with ai.scope(options):
            stored_key=service.cache_key(key,'automation')
            result=service.cache_decision(key,call)
            with st.db(True) as c:
                _store_result(c,prepared,result,st.now())
                st.set_state(c,retry_key,'')
    except ValueError:
        # Do not replay invalid JSON from the cache or burn the entire day on one batch.
        count=failure.get('count',0)+1
        with st.db(True) as c:
            if result is not None:c.execute('delete from cache where k=?',(stored_key,))
            st.set_state(c,retry_key,st.dump(dict(count=count,after=st.later((1,5,15,30)[min(count-1,3)]))))
            st.set_state(c,'feed:status','本轮未完成，已保留上次结果或本地排序')
        return False
    jobs.notify()
    return True
