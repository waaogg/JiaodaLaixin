"""Application operations shared by the local HTTP API and acceptance tests."""
from __future__ import annotations
from datetime import date
import os
import json
import re
import secrets
from urllib.parse import urlsplit
from threading import Lock

import radar_ai as ai
import radar_sources as src
import radar_store as st
import radar_rules as rules
import radar_jobs as jobs
import radar_personal as personal
import radar_match as fit
import radar_library as lib
import radar_cards as cards
import radar_covers as covers
import radar_facts as fields

AI_LOCKS=[Lock() for _ in range(32)]
BACKGROUND_LOCK=Lock()

def txt(x,n=70):
    return x.strip()[:n] if isinstance(x,str) else ''

def stamp(a):
    return {**rules.public(a),'next':jobs.action(a),'hasBody':bool(a['body']),
            'sites':list(dict.fromkeys(r['site'] for r in a['refs']))}

def inbox(c,uid):
    result=[]
    for r in c.execute('select * from inbox where uid=? order by ts desc,rowid desc limit 80',(uid,)):
        x={**dict(r),'items':json.loads(r['items'])}
        if r['code'].startswith('daily:') and r['code'][6:]<st.day():
            x['snapshot']=json.loads(st.state(c,'daily_public:'+uid+':'+r['code'][6:]) or '[]')
        result.append(x)
    return result

def alerts(rows):
    return sorted([x for x in rows if x['nextSlot'] and x.get('validity') in ('active','future') and not x['conflict'] and x['status']!='报名已截止'
        and (x['eligible'] or x['active']) and x['category']!='校园'],
        key=lambda a:(not a['active'],a['deadline'],-a['score']))

def dashboard(c,uid):
    import radar_feed
    p=st.profile(c,uid)
    rows=rules.feed(c,uid,p,archive=True)
    daily=radar_feed.daily(c,uid,rows,p)
    sites=st.get_sites(c)
    watches=[]
    keep=set(daily['ids'])
    keep.update(a['id'] for group in daily.get('pendingByWatch',{}).values() for a in group)
    keep.update(d['id'] for d in p['dismissed'])
    keep.update(p['handled'])
    for w in p['watches']:
        matches=jobs.matches(w,rows)
        selected=[a for a in matches if cards.current(a) and not a.get('archived')][:16]
        if w['next'] or not matches:
            hist=[a for a in rows if cards.current(a) and cards.in_source(a,w.get('sourceId')) and rules.fits(w['q'],a) and a['date'] and '启动' not in a['title'] and not a['owner']]
        else: hist=[]
        coverage=[s for s in sites if s['enabled'] and ((s['id']==w.get('sourceId')) if w.get('sourceId') else (s['id'] in {r['site'] for a in selected for r in a.get('refs',[])} or w['q'] in s['name']+s['group']+s['desc']))]
        watches.append(dict(w,checked=max([s['success'] for s in coverage] or ['']),due=min([s['due'] for s in coverage if s['due']] or ['']),covered=len(coverage),failures=sum(bool(s['error']) for s in coverage),items=[a['id'] for a in selected],history=[a['id'] for a in hist[:2]]))
        keep.update(a['id'] for a in selected+hist[:2])
    picks=rules.picks(rows)
    rec=sorted((a for a in rows if a['eligible']),key=lambda a:-a['score'])[:40]
    events=alerts(rows)[:15]
    campus=[a for a in rows if a['must']][:5]
    msgs=inbox(c,uid)
    keep.update(i for m in msgs for i in m['items'])
    keep.update(a['id'] for a in picks+events+rec+campus)
    keep.update(a['id'] for a in rows if a['owner'] or a['fav'] or a['done'] or a['hidden'])
    keep.update(a['id'] for a in rows[:16])
    chosen=[a for a in rows if a['id'] in keep]
    covers.attach(c,chosen)
    entries={a['id']:dict(stamp(a),suit=fit.relation(a,p)) for a in chosen}
    for a in rows:
        if a['id'] in entries:
            for alias in a['copies']:
                if alias in keep: entries[alias]=entries[a['id']]
    return dict(profile=p,channels=[dict(id=s['id'],name=s['name'],url=s['url']) for s in sites if s.get('can')],aiLevels=ai.levels(p.get('thinking')),aiDefaults=ai.defaults(),shared=bool(os.getenv('CAMPUS_PUBLIC_HOST')),watches=watches,messages=msgs,today=st.day(),at=st.now(),data=entries,daily=daily,
             picks=[a['id'] for a in picks],more=[a['id'] for a in rec],calendar=[a['id'] for a in events],
             campus=[a['id'] for a in campus],sites={s['id']:s['name'] for s in sites},
             personal=[a['id'] for a in rows if a['owner']], profiles={r['id']:json.loads(r['data'])['name'] for r in c.execute('select * from profiles')},
             summary=dict(total=len(sites),checked=sum(bool(s['checked']) for s in sites),success=sum(bool(s['success']) for s in sites),
                          readable=sum(bool(s['full']) for s in sites),errors=sum(bool(s['error']) for s in sites),
                          enabled=sum(s['enabled'] for s in sites),live=sum(bool(s['enabled'] and s['streak']>=2) for s in sites),
                          count=len(rows),body=sum(bool(a['body']) for a in rows),last=max([s['success'] for s in sites] or [''])),
             worker=jobs.heartbeat(c),AI=ai.MODEL if ai.enabled() else '',changed=st.state(c,'changed'),snapshot=st.state(c,'snapshot'))

def find(c,uid,ident):
    for a in rules.feed(c,uid,archive=True):
        if ident in a['copies']: return a
    raise ValueError('没有找到通知，请刷新')

def detail(c,uid,ident):
    rows=rules.feed(c,uid,archive=True)
    a=next((v for v in rows if ident in v['copies']),None)
    if a is None:raise ValueError('没有找到通知，请刷新')
    covers.attach(c,[a])
    versions=[dict(r) for r in c.execute('select rev,ts,title,body from versions where id=? order by ts desc limit 4',(a['id'],))]
    others=[]
    for v in a.pop('variants'):
        if v['id']!=a['id']: others.append({k:v[k] for k in ('url','title','body','id')})
    related_sources=[]
    if cards.current(a) and not a.get('owner') and fields.EVENT.search(a['title']):
        related_sources=fields.related(a,(v for v in rows if not v.get('owner') and cards.current(v)))
        links={rec['url'] for rec in related_sources}
        for v in rows:
            if v['url'] in links and not any(x['url']==v['url'] for x in others):
                others.append({k:v[k] for k in ('url','title','body','id')})
    analysis=st.cache_read(c,cache_key('ai:'+ai.MODEL+':'+a['rev'],'ai')) if cards.current(a) else None
    saved=next((lib.snapshot(c,uid,i) for i in a['copies'] if i in st.profile(c,uid)['star']),None) if a['fav'] else None
    if saved and saved['rev']==a['rev'] and not a.get('archived'):saved=dict(saved,body='')
    todo=c.execute('select items from todo where uid=? and id=?',(uid,a['id'])).fetchone()
    attachments=[dict(r) for r in c.execute('select url,name,txt,ts from attachments where id=? and rev=?',(a['id'],a['rev']))]
    related=personal.compare(c,uid,a['title'],a['body']) if a['owner'] else None
    info=fields.fields(a,attachments)
    adjust=not (os.getenv('CAMPUS_PUBLIC_HOST') or a.get('archived') or a.get('owner') or covers.PRIVATE.search(a['title']) or covers.PLAIN.search(a['title']))
    return dict(stamp(a),related=related,**{k:a[k] for k in ('body','slots','how','conditions','files','gaps','copies')},
               revKey=a.get('revKey'),verified=info,canAdjustCover=adjust,relatedSources=related_sources,suit=fit.relation(a,st.profile(c,uid)),
               versions=versions,others=others,analysis=analysis,saved=saved,checklist=info['materials'],checked=json.loads(todo[0]) if todo else [],attachmentText=attachments)

def catalog(c,uid,args):
    q=txt(args.get('q'),150)
    cat=txt(args.get('cat'))
    source=txt(args.get('source'))
    offset=max(0,min(10000,int(args.get('offset',0))))
    rows=rules.feed(c,uid,archive=bool(args.get('fav')))
    if args.get('history'):rows=[a for a in rows if a.get('validity') in ('expired','stale')]
    elif not args.get('fav') and not args.get('all'):rows=[a for a in rows if a.get('validity') not in ('expired','stale')]
    for field in ('section','subsection','companyGroup','level','proof'):
        val=txt(args.get(field))
        if val:
            if field=='section' and val=='全校关注':rows=[a for a in rows if a['must']]
            elif field=='proof' and val=='提供集体活动证明':rows=[a for a in rows if val in a['proof']]
            else:rows=[a for a in rows if a.get(field)==val]
    if q: rows=rules.results(q,rows)
    if cat: rows=[a for a in rows if cat in a['tags']]
    if source: rows=[a for a in rows if any(r['site']==source for r in a['refs'])]
    if args.get('open'): rows=[a for a in rows if a['status']=='报名中']
    if args.get('body'): rows=[a for a in rows if a['body']]
    if args.get('fav'): rows=[a for a in rows if a['fav']]
    if args.get('order')=='deadline': rows.sort(key=lambda a:a['deadline'] or '9999')
    selected=rows[offset:offset+24]
    covers.attach(c,selected)
    p=st.profile(c,uid)
    for a in selected:a['suit']=fit.relation(a,p)
    return {'total':len(rows),'rows':[stamp(a) for a in selected],'intent':rules.parse_query(q) if q else None}

def cache_key(cache_id,scene):
    if st.REHEARSAL or os.getenv('CAMPUS_OFFLINE')=='1':return cache_id
    tag,sep,tail=cache_id.partition(':')
    return tag+':v2:'+scene+':'+ai.level(scene)+sep+tail

def cache_decision(cache_id,fn,scene=None):
    scene=scene or cache_id.split(':',1)[0]
    with ai.task(scene):return _cache_decision(cache_key(cache_id,scene),fn)

def _cache_decision(cache_id,fn):
    # A long background analysis must not stall an unrelated interactive call.
    lock=BACKGROUND_LOCK if cache_id.startswith('automation:') else AI_LOCKS[hash(cache_id)%len(AI_LOCKS)]
    with lock:
        with st.db() as c:
            result=st.cache_read(c,cache_id)
            if result:
                ai.note('cached')
                return dict(result,cached=True)
        if not ai.enabled(): raise ValueError('未启用模型，仍可查看原文与本地提取的时间')
        with st.db(True) as c:
            count=int(st.state(c,'budget:'+st.day()) or 0)
            if count>=ai.day_limit(): raise ValueError('今天已达到演示模型调用上限，仍可使用本地结果')
            st.set_state(c,'budget:'+st.day(),str(count+1))
        result=fn()
        with st.db(True) as c:
            c.execute('insert or replace into cache values(?,?,?)',(cache_id,st.dump(result),st.now()))
        return result

def explain(uid,ident):
    with st.db() as c: a=find(c,uid,ident)
    if not cards.current(a):raise ValueError('已结束的通知仅供手动核对原文')
    if a['owner'] or not a['body']: raise ValueError('仅能解读有正文的公开通知')
    if re.search('名单|公示|奖惩|处分',a['title']): raise ValueError('名单和公示仅供本地查阅')
    return cache_decision('ai:'+ai.MODEL+':'+a['rev'],lambda:ai.summarize(a))

def recommend(uid):
    with st.db() as c:
        p=st.profile(c,uid)
        candidates=sorted((a for a in rules.feed(c,uid,p) if a['eligible'] and not a.get('owner') and a.get('body') and cards.current(a) and not re.search('名单|公示|处分|奖惩|学号',a['title'])),key=lambda a:-a['score'])
    rows=[]
    for a in candidates:
        if any(x['topic']==a['topic'] for x in rows): continue
        rows.append(a)
        if len(rows)==12: break
    if not rows: raise ValueError('当前没有足够的匹配，试试调整偏好')
    prefs={'方向':p['goals'],'兴趣':ai.clean(p['interests']),'关注':p.get('topics',[])}
    prefs.update({label:ai.clean(p[k]) for k,label in (('identity','身份'),('grade','年级'),('campus','校区'),('major','专业')) if p.get(k)})
    pool={str(i+1):[ai.clean(a['title']),jobs.action(a),a['status'],a['remain']] for i,a in enumerate(rows)}
    result=cache_decision('rank:'+uid+':'+ai.MODEL+':'+st.key(st.dump([prefs,pool])),lambda:ai.shortlist(prefs,pool))
    return {'items':[dict(article=stamp(rows[x['index']-1]),reason=x['reason']) for x in result['items']],'model':ai.MODEL,'cached':bool(result.get('cached'))}

def load_more(uid,ident):
    with st.db() as c: a=find(c,uid,ident)
    if a['owner'] or not a['refs'] or a['body']: raise ValueError('仅支持已收录的公开标题')
    d=src.fetch_detail(dict(url=a['url'],title=a['title'],date=a['date']))
    if not d.get('body'): raise ValueError('图片或受限内容暂不能提取，请从原文查看')
    with st.db(True) as c:
        # Retain the same stable id on validated redirects.
        d['url']=a['url']
        st.record(c,'',d,st.now())
        st.set_state(c,'changed',st.now())
        return detail(c,uid,ident)

def ask(uid,q,online):
    if not q: raise ValueError('先输入一个问题')
    with st.db() as c:
        rows=rules.feed(c,uid)
        sites=st.get_sites(c)
    intent=rules.parse_query(q)
    matches=rules.results(q,[r for r in rows if not r['owner'] and cards.current(r)])
    if intent['next']: matches=[a for a in matches if rules.fits(intent['q'],a)]
    if intent['track']:
        for a in matches:
            relevant=[d for d in a['slots'] if intent['track'] in d['track']]
            if relevant:
                n=relevant[0]
                a.update(nextSlot=n,track=n['track'],status=n['status'],deadline=n['date'])
    ctx=[]
    evidence=[x for x in matches if x['body'] and not re.search('名单|公示|奖惩|处分',x['title'])]
    edition=re.search(r'第?([0-9一二三四五六七八九十百]+届)',q)
    if evidence and intent['q']==evidence[0]['topic'] and evidence[0]['slots'] and not edition and not re.search('历届|往届|去年|院赛|以往',q):
        evidence=evidence[:1]
    if edition or '去年' in q:
        evidence=[x for x in evidence if (edition[1] in x['title'] if edition else x['date'].startswith(str(int(st.day()[:4])-1)))]
        matches=evidence
    for a in evidence[:5]:
        lines=[d['evidence'] for d in a['slots']]+a['conditions']+[a['how']]
        for p in dict.fromkeys(lines+ai.candidates(a)):
            if p and len(p)<=300 and not rules.SKIP.search(p):
                ctx.append((a,p))
            if sum(b['id']==a['id'] for b,_ in ctx)>=7: break
    preferred='报名|截止|时间'
    if re.search('资格|要求|人数|组队|队友|人|导师|老师|能不能',q): preferred='指导教师|团队人数|参赛对象|在籍|学籍|全日制'
    elif re.search('入口|哪里|怎么|网址',q): preferred='官网|系统报名|报名链接|报名方式'
    ctx.sort(key=lambda t:(matches.index(t[0]),not (intent['track'] and intent['track'] in t[1]),not re.search(preferred,t[1])))
    ctx=ctx[:18]
    index=0
    decision={}
    error=''
    if online and ctx:
        try:
            samples=[a['title'][:80]+' — '+p for a,p in ctx]
            decision=cache_decision('q:'+ai.MODEL+':'+st.key(ai.clean(q)+st.dump(samples)),lambda:ai.answer(q,samples))
            if decision['index']>=0: index=decision['index']
            else: error='模型未找到明确答案，请核实下列本地相关资料。'
        except ValueError as e: error=str(e)
    quote=''
    selected=''
    if ctx and not intent['next']:
        a,quote=ctx[index]
        selected=a['id']
        if not error and (not decision or decision.get('index',-1)>=0):
            matches=[a]+[x for x in matches if x['id']!=a['id']]
    if intent['next']: answer='已知通知只作历届参考。保存后会留意新发布的安排，往届时间不会自动沿用。'
    elif matches:
        a=matches[0]
        answer= a['short']+'。'+(jobs.action(a)+'。' if a['nextSlot'] else a['status']+'，请对照原文。')
        if intent['mentor']=='缺少' and '指导教师' in a['body']: answer+='你还缺指导老师，建议先联系老师，并核实具体要求。'
        if len({s.get('track') for s in a['slots'] if s.get('track')})>1: answer+='不同赛道请在详情中逐项核对。'
        if a['category']=='实习' and '实习' not in a['title']: answer+='这是招聘或宣讲线索，实习岗位需要另核。'
    else: answer='目前在可用通知中未找到明确匹配。可以先保存追踪，之后有相关信息时再提醒。'
    if decision.get('answer') and not intent['next']: answer=decision['answer']
    if fields.ASK_PLACE.search(q) and matches and not intent['next']:
        a=next((x for x in matches if fields.active_track(x,q)),None)
        with st.db() as c:
            info=fields.fields(a,fields.cached_files(c,a),ask=True) if a else {}
        answer=info.get('where') or info.get('placeNote') or '具体地点待核实'
        quote=next((z['quote'] for z in info.get('fieldProof',[]) if z['field']=='地点'),'')
        decision={}
        selected=a['id'] if a else ''
    if decision.get('topic') and decision.get('topic') in q and intent['q']==q: intent['q']=decision['topic']
    return dict(answer=answer,quote=quote,selected=selected,decision=decision,error=error,intent=intent,
                rows=[stamp(a) for a in matches[:6]],scope=dict(ok=[s['name'] for s in sites if s['success'] and not s['error']],
                failed=[s['name'] for s in sites if s['error']],rest=sum(not s['checked'] for s in sites)))

def preflight(source):
    if not source.get('can'): raise ValueError('这个渠道仅提供入口指引')
    batch,pages,_=src.scan(source,st.day(),preview=True)
    previews=[]
    for d in batch[:5]:
        if len(previews)<2:
            try: d=src.fetch_detail(d)
            except Exception: pass
        previews.append(dict(title=d['title'],url=d['url'],sample=d.get('body','')[:180]))
    if not previews: raise ValueError('未识别到通知，请核对栏目')
    passed=any(d['sample'] for d in previews)
    if passed:
        with st.db(True) as c: st.set_state(c,'preview:'+source['id'],st.now())
    return dict(rows=previews,passed=passed,source=source)

def custom(args):
    raw=txt(args.get('url'),600)
    if not raw.startswith('https://') or not (urlsplit(raw).hostname or '').endswith('.xjtu.edu.cn'):
        raise ValueError('新增栏目限已登记的西交公开站点 HTTPS 地址')
    url=src.safe(raw)
    if not re.fullmatch(r'/[\w./-]*\.htm[l]?',urlsplit(url).path) or urlsplit(url).query:
        raise ValueError('请提供 .htm 或 .html 格式的公开栏目地址')
    return dict(id='local'+st.key(url),url=url,name=txt(args.get('name'),36) or urlsplit(url).hostname,
        group='自选栏目',desc='自定义公开栏目',mode='补充来源',can=True,template='公开列表',access='公开网页',note='本机添加')

def mutate(c,uid,action,args):
    p=st.profile(c,uid)
    ident=txt(args.get('id'))
    if action=='profile':
        personal.profile_update(p,args)
    elif action=='watch':
        q=txt(args.get('q'),48)
        sid=txt(args.get('sourceId'),64)
        site=next((x for x in st.get_sites(c) if x['id']==sid and x['can']),None) if sid else None
        if sid and not site:raise ValueError('请重新选择一个可公开查证的渠道')
        target=txt(args.get('target'))
        if site and (args.get('sourceOnly') or not fit.valid_topic(q)):q=site['name'][:48]
        if not q or not (sid or target) and (not fit.valid_topic(q) or cards.UNKNOWN_SOURCE.search(q) or cards.UNKNOWN_ITEM.fullmatch(q)):
            raise ValueError('先选具体渠道或说明想追踪的事项')
        if target:
            target_doc=find(c,uid,target)
            if target_doc.get('archived'):raise ValueError('历史收藏不能开启原文追踪')
            if not cards.in_source(target_doc,sid):raise ValueError('通知与指定渠道不符')
        from radar_run import same
        if any(w['id']!=ident and same(w,args) for w in p['watches']):
            raise ValueError('这个目标已在追踪中，可在追踪页修改')
        if len(p['watches'])>=50 and not ident: raise ValueError('演示档案最多保留 50 个目标')
        previous=next((w for w in p['watches'] if w['id']==ident),{})
        if ident and not previous: raise ValueError('未找到这个追踪目标')
        w=dict(id=ident or secrets.token_hex(7),q=q,target=target,created=previous.get('created',st.now()),
            paused=False,team=max(0,min(99,int(args.get('team') or 0))),mentor=txt(args.get('mentor'),6),
            next=bool(args.get('next')),track=txt(args.get('track'),16))
        raw=args.get('filters') if isinstance(args.get('filters'),dict) else {}
        for k in ('campus','when','until','conditions'):
            w[k]=txt(args.get(k),110 if k=='conditions' else 26)
        if w['until']: date.fromisoformat(w['until'])
        w['filters']={'campus':w['campus'],'until':w['until'],'since':txt(raw.get('since'),10),
                      'weekend':'周末' in w['when'] or bool(raw.get('weekend')),
                      'beginner':bool(re.search('零基础|初学|新手',w['conditions']) or raw.get('beginner')),
                      'solo':bool(re.search('单人|独自|个人可?参加|不用组队|不组队|无需组队',w['conditions']) or raw.get('solo')),
                      'free':bool('免费' in w['conditions'] or raw.get('free')),
                      'extra':[txt(x) for x in raw['extra'][:5]] if isinstance(raw.get('extra'),list) else []}
        for k in ('major','proof','companyGroup','period','endBy','freeTime','season','grade','identity'):
            if txt(raw.get(k)):w['filters'][k]=txt(raw[k],32)
        for k in ('strict','intern','hours'):
            if raw.get(k):w['filters'][k]=True
        if raw.get('maxTeam')==2:w['filters']['maxTeam']=2
        if isinstance(raw.get('facets'),list):
            import radar_research as research
            values=[x for x in raw['facets'][:6] if isinstance(x,str) and x in research.FACETS]
            if values:w['filters']['facets']=list(dict.fromkeys(values))
        if w['filters']['since']:date.fromisoformat(w['filters']['since'])
        if args.get('kind') in ('竞赛','实践','实习'):w['kind']=args['kind']
        if site:w.update(sourceId=sid,sourceName=site['name'],sourceOnly=bool(args.get('sourceOnly') or q==site['name'][:48]))
        if args.get('leadDays') is not None and args.get('leadDays')!='':
            n=int(args['leadDays'])
            if not 0<=n<=30:raise ValueError('提醒提前量需在 0 至 30 天之间')
            w['leadDays']=n
        w['autoStar']=args.get('autoStar') is True and not target
        if w['autoStar']:
            w['sinceAuto']=previous.get('sinceAuto',st.now())
        if args.get('gaps') and isinstance(args['gaps'],list):w['gaps']=[txt(t,50) for t in args['gaps'][:3]]
        if previous:
            w['paused']=previous.get('paused',False)
            if previous.get('leadDays')!=w.get('leadDays'):
                c.execute("update inbox set kind='历史提醒',read=1 where uid=? and code like ? and kind='临近提醒'",(uid,'due:'+ident+':%'))
        p['watches']=[w]+[x for x in p['watches'] if x['id']!=ident]
        if args.get('grade'): p['grade']=txt(args['grade'],10)
        if not ident and not target and not st.REHEARSAL and os.environ.get('CAMPUS_OFFLINE')!='1':
            relevant=[s['id'] for s in st.get_sites(c) if s['enabled'] and s['checked']<st.later(-12)
                      and any(t in s['name']+s['group']+s['desc'] for t in re.findall('奖学金|助学金|图书馆|场馆|选课|课程|考试|校车|交通|停水|期末|讲座|社团|活动|竞赛|招生|硕士|推免|实习|就业|志愿|'+re.escape(q),q))]
            if site:relevant=[sid] if site['enabled'] and site['checked']<st.later(-12) else []
            jobs.enqueue(c,relevant[:4],'deep')
    elif action in ('pause','cancel'):
        for w in p['watches']:
            if w['id']==ident: w['paused']=not w['paused']
        if action=='cancel': p['watches']=[w for w in p['watches'] if w['id']!=ident]
        if action=='cancel' or any(w['id']==ident and w['paused'] for w in p['watches']):
            c.execute("update inbox set read=1,kind='历史提醒' where uid=? and (code like ? or code like ?) and kind='临近提醒'",(uid,'due:'+ident+':%','follow:'+ident+':%'))
    elif action in ('star','hidden','done'):
        a=find(c,uid,ident)
        if action=='star':
            if isinstance(args.get('selected'),bool) and args['selected']==a['fav']:return
            if a['fav']:lib.unstar(c,uid,a['copies'])
            elif not lib.preserve(c,uid,a['id']):raise ValueError('未能保存原文，请刷新后重试')
        if action=='done' and a.get('archived'):raise ValueError('历史收藏不能用于报名')
        p[action]=[x for x in p[action] if x not in a['copies']] if any(i in p[action] for i in a['copies']) else p[action]+[a['id']]
    elif action=='checklist':
        a=find(c,uid,ident)
        keys=fields.fields(a,fields.cached_files(c,a))['materials']
        values=args.get('checked')
        if not isinstance(values,list):raise ValueError('请选择材料项')
        c.execute('insert or replace into todo values(?,?,?)',(uid,a['id'],st.dump([k for k in keys if k in values])))
    elif action=='read':
        if ident: c.execute('update inbox set read=1 where uid=? and code=?',(uid,txt(args.get('id'),256)))
        else: c.execute('update inbox set read=1 where uid=?',(uid,))
        return
    elif action=='import':
        title=txt(args.get('title'),160)
        body=txt(args.get('body'),12000)
        if not body or not title: raise ValueError('请填写标题和通知内容')
        key=st.record(c,None,dict(title=title,body=body,date=st.day(),url=''),st.now(),uid)
        if args.get('watch'):
            if not any(w.get('target')==key for w in p['watches']):
                p['watches'].insert(0,dict(id=secrets.token_hex(7),target=key,q=title[:48],next=False,paused=False,
                       created=st.now(),team=0,mentor='',track=''))
    elif action=='remove':
        if not c.execute('select 1 from docs where owner=? and id=?',(uid,ident)).fetchone():raise ValueError('只能移除自己的补充')
        lib.unstar(c,uid,[ident])
        c.execute('delete from docs where owner=? and id=?',(uid,ident))
        for k in ('hidden','star','done'): p[k]=[i for i in p[k] if i!=ident]
        p['watches']=[w for w in p['watches'] if w.get('target')!=ident]
        for r in c.execute('select code,items from inbox where uid=? and items like ?',(uid,'%"'+ident+'"%')).fetchall():
            if r['code'].startswith('daily:'):
                ids=[k for k in json.loads(r['items']) if k!=ident]
                c.execute('update inbox set items=? where code=? and uid=?',(st.dump(ids),r['code'],uid))
            else:
                c.execute('delete from inbox where code=? and uid=?',(r['code'],uid))
    elif action!='digest':
        raise ValueError('未知操作')
    st.save(c,uid,p)
    if action in ('watch','cancel','pause','done','digest','import','remove','profile'): jobs.refresh_inbox(c,uid,action in ('digest','profile'))

def sources_action(c,action,args):
    sid=txt(args.get('id'))
    sites={s['id']:s for s in st.get_sites(c)}
    if action=='expand':
        newly=0
        for s in sites.values():
            if s['enabled'] or not s['can'] or s['error'] or not s['full'] or s['mode'] not in ('公开栏目','首批推荐'): continue
            newly+=1
            c.execute('update sites set enabled=1,period=720,due=? where id=?',(st.later(newly*2),s['id']))
            st.set_state(c,'extra:'+s['id'],'1')
        return dict(count=newly)
    if action=='reduce':
        for s in sites.values():
            if st.state(c,'extra:'+s['id'])=='1':
                c.execute('update sites set enabled=0 where id=?',(s['id'],))
                st.set_state(c,'extra:'+s['id'],'')
        return dict(ok=True)
    if action=='core':
        return dict(queued=jobs.enqueue(c,[k for k in src.CORE if sites[k]['enabled']]))
    if action=='new':
        x=custom(args)
        if not st.state(c,'preview:'+x['id']): raise ValueError('请先预览并确认信息')
        if any(z['url']==x['url'] for z in sites.values()): raise ValueError('目录已有此地址，请直接搜索启用')
        c.execute("insert into sites(id,meta,enabled,due) values(?,?,1,'')",(x['id'],st.dump(x)))
        return dict(queued=jobs.enqueue(c,[x['id']]))
    s=sites.get(sid)
    if not s or not s['can']: raise ValueError('仅开放公开栏目')
    if action=='scan':
        return dict(queued=jobs.enqueue(c,[sid],'deep' if args.get('deep') else 'manual'))
    if action=='enable':
        v=int(bool(args.get('enabled')))
        if v and not s['full'] and not st.state(c,'preview:'+sid): raise ValueError('请先预览可读的公开正文')
        period=int(args.get('period',s['period']))
        if period not in (30,60,180,240,360,720): raise ValueError('不支持这个时间间隔')
        c.execute('update sites set enabled=?,period=?,due=? where id=?',(v,period,st.later(period),sid))
        if v and not s['enabled']: jobs.enqueue(c,[sid])
        if not v: c.execute("delete from jobs where site=? and started=''",(sid,))
        return dict(ok=True)
    raise ValueError('未知来源操作')
