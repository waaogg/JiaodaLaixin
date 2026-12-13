"""Student-controlled preferences, temporary context, local inbox intake and feedback."""
from __future__ import annotations
from datetime import date,timedelta
import re
import radar_store as st
import radar_rules as rules
import radar_ai as ai
import radar_jobs as jobs

TOPICS=['教务','生活','场馆','文体','讲座','志愿','奖助','交流','科研','保研','考研','实习','竞赛']
LABELS=['选课考试','生活服务','场馆交通','文体社团','讲座论坛','志愿实践','奖助学金','国际交流','科研项目','保研','考研','实习就业','学科竞赛']
CAMPUS=['兴庆校区','雁塔校区','创新港','曲江校区','苏州校区']
def short(s,n=70): return s.strip()[:n] if isinstance(s,str) else ''
def unique(xs,allowed):
    return [x for x in allowed if x in xs] if isinstance(xs,list) else []
def defaults(p):
    result=dict(major='',skills='',freeTime='',companies={},identity='研究生' if '研' in p.get('grade','') else '本科生',topics=p.get('goals',[]),
                configured=True,temporary={},less=[],muted=[],dismissed=[],handled=[],watchedAt='',firstVisit='',lastVisit='',preview={})
    result.update(p)
    if (result.get('temporary') or {}).get('until','')<st.day():
        result['temporary']={}
    return result

def interpret(text, online):
    """Draft only. No student data saved before explicit confirmation."""
    import radar_service as svc
    text=short(text,170)
    if not text: raise ValueError('请先写一句近况')
    terms=['课程|选课|考试|学籍','食堂|宿舍|停水|生活','场馆|馆|班车|交通','社团|乐|摄影|演出|球|运动','讲座|讲坛','志愿|实践','奖学金|助学','留学|交流','科研|研究','保研|推免','考研','实习|求职|就业','比赛|竞赛']
    period=14 if re.search('两周|二周|2周',text) else 7
    label=next((x for x in ['备考','复习','离校','休假','找实习','写论文'] if x in text),'')
    themes=re.findall(r'(?:喜欢|热爱|关注|感兴趣的?是|想学|常去|爱好)([^，。；,!！\s]{1,18})',text)
    data={'topics':[x for x,t in zip(TOPICS,terms) if re.search(t,text)],'interests':'、'.join(themes),
          'label':label,'days':period,'query':text if re.search('留意|帮我|想参加|盯着|帮忙|提醒',text) else ''}
    mode='本地提取'
    if online:
        try:
            clean=ai.clean(text)
            result=svc.cache_decision('onboard:'+ai.MODEL+':'+st.key(clean),lambda: ai.complete(
                '只识别用户明确说出的信息，区分长期兴趣、限时状态和具体想追踪的事项。没有则空。返回 {"topics":["分类"],"interests":"长期兴趣用顿号分隔","label":"不超过10字的临时状态如备考","days":14,"query":"具体关注的事项及限制，如只看周末讲座"}。不要把短期情况当长期偏好。',{'可选分类':TOPICS,'陈述':clean}))
            data.update({k:result.get(k,v) for k,v in data.items()})
            mode='模型缓存' if result.get('cached') else ai.MODEL
        except (ValueError,OSError):
            mode='本地提取 · 模型暂不可用或没有缓存'
    days=min(90,max(1,int(str(data['days'])))) if str(data['days']).isdigit() and len(str(data['days']))<4 else period
    from radar_match import major_in
    return dict(mode=mode,major=major_in(text),topics=unique(data['topics'],TOPICS),interests=short(data['interests']),
                label=short(data['label'],24),until=(date.fromisoformat(st.day())+timedelta(days=days-1)).isoformat(),
                query=short(data['query'],160))

def profile_update(p,args):
    p.update(defaults(p))
    for k in ['name','identity','grade','college','house','campus','interests','major','skills','freeTime']:
        if k in args: p[k]=short(args[k],70 if k in ['interests','campus'] else 25)
    if p.get('freeTime'):
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d',p['freeTime']) or p['freeTime'][:5]>=p['freeTime'][6:]:
            raise ValueError('请用 18:00-21:00 格式填当天的空闲时段')
    if 'thinking' in args:p['thinking']=ai.settings(args.get('thinking'))
    if 'companies' in args and isinstance(args['companies'],dict):
        groups={}
        for key in ('大厂','1.5 线','中大厂','初创企业','国企央企','科研院所'):
            words=args['companies'].get(key,'')
            if isinstance(words,list):words='、'.join(short(s,35) for s in words[:30])
            groups[key]=list(dict.fromkeys(v for v in re.split('[，,、\n]',short(words,900)) if 2<=len(v.strip())<=35))[:30]
        p['companies']=groups
    p['name']=p.get('name') or '同学'
    if 'topics' in args:
        p['topics']=unique(args['topics'],TOPICS)
        p['goals']=[v for v in p['topics'] if v in ('保研','考研','竞赛','实习')]
    elif 'goals' in args:
        p['goals']=unique(args['goals'],['保研','考研','竞赛','实习'])
        p['topics']=list(dict.fromkeys([x for x in p['topics'] if x not in ('保研','考研','竞赛','实习')]+p['goals']))
    p['digest']=bool(args.get('digest',p['digest']))
    if 'background' in args: p['background']=bool(args['background'])
    if 'temporary' in args:
        v=args['temporary']
        p['temporary']={}
        if isinstance(v,dict) and short(v.get('label')):
            until=date.fromisoformat(short(v.get('until'),10))
            if until<date.fromisoformat(st.day()):raise ValueError('结束日期不能早于今天')
            p['temporary']={'label':short(v['label'],24),'until':until.isoformat()}
    p['configured']=True
    if not p['firstVisit']: p['firstVisit']=st.now()

def feedback(c,uid,op,args):
    import radar_service as svc
    p=defaults(st.profile(c,uid))
    ident=short(args.get('id'),64)
    category=short(args.get('category'),24)
    if op=='visit':
        p['lastVisit']=st.now()
    if op=='learnReset':
        p.update(muted=[],less=[],dismissed=[])
    if op in ('less','restore'):
        if not category:raise ValueError('请选择类别')
        for k in ('less','muted'): p[k]=[a for a in p[k] if a!=category]
        if op=='less':p['less'].append(category)
        else:p['dismissed']=[x for x in p['dismissed'] if x['category']!=category]
    if op in ('dismiss','undoDismiss','handle'):
        a=svc.find(c,uid,ident)
        category=a['category']
        if op=='handle':
            if a['id'] in p['handled']:p['handled'].remove(a['id'])
            else:p['handled'].append(a['id'])
        else:
            cutoff=st.later(-7*24*60)
            trail=[d for d in p['dismissed'] if d['id']!=a['id'] and d['ts']>=cutoff]
            if op=='dismiss':
                trail.append(dict(id=a['id'],rev=a['revKey'],ts=st.now(),category=category))
            p['dismissed']=trail[-150:]
            if len(trail)>=3 and all(d['category']==category for d in trail[-3:]):
                if category not in p['muted']:p['muted'].append(category)
            elif op=='undoDismiss' and category in p['muted'] and sum(d['category']==category for d in trail)<3:
                p['muted'].remove(category)
    st.save(c,uid,p)
    if op!='visit':
        st.set_state(c,'changed',st.now())
        if op=='handle': jobs.refresh_inbox(c,uid)
    return {'ok':True,'muted':p['muted']}

def compare(c,uid,title,text):
    """Only the in-process index sees the private text. No network or model call here."""
    title=short(title,160);text=short(text,12000)
    if not title or not text:raise ValueError('请确认标题和内容')
    slots=rules.inspect(title,text,'','',st.day())[1]
    raw=rules.plain(title)
    key=set(raw[i:i+2] for i in range(len(raw)-1))
    options=[]
    for a in rules.feed(c,uid):
        if a['owner'] or not a['body'] or a.get('validity') in ('expired','stale'):continue
        score=sum(x in rules.plain(a['title']) for x in key)/max(1,len(key))
        if (len(key)>=2 and score>=.45) or (len(raw)>=3 and raw in rules.plain(a['title'])):
            options.append((score,a))
    links=[]
    for _,a in sorted(options,key=lambda x:(x[0],x[1]['date']),reverse=True)[:3]:
        different=any(s['kind']==other['kind'] and (s['date'],s['clock'])!=(other['date'],other['clock']) for s in slots for other in a['slots'])
        links.append({'id':a['id'],'title':a['title'],'url':a['url'],'slots':a['slots'],'different':different})
    return {'slots':slots,'matches':links,'dates':list(dict.fromkeys(re.findall(r'(?:20\d\d[年./-])?\d{1,2}[月./-]\d{1,2}日?(?:\s*\d{1,2}[:：]\d\d)?',text)))[:10]}
