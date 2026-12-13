"""Bounded, profile-scoped agent executions. No transcripts are written to the shared public data."""
import base64
import os
import re
import secrets
import threading
import time
from urllib.parse import urlsplit
import radar_store as st
import radar_service as svc
import radar_jobs as jobs
import radar_personal as personal

RUNS={}
LOCK=threading.RLock()
def start(uid,b):
    q=svc.txt(b.get('q'),320)
    if not q:raise ValueError('请说说想查什么')
    ident=svc.txt(b.get('id'),40)
    if ident:
        with st.db() as c:
            if svc.find(c,uid,ident)['owner']:raise ValueError('个人补充仅支持本机对照')
    with LOCK:
        for k,r in list(RUNS.items()):
            if r['done'] and (time.monotonic()-r['start']>3600 or len(RUNS)>=36):
                del RUNS[k]
        if sum(not r['done'] for r in RUNS.values())>=3:raise ValueError('已有 3 项正在查证，请稍后再试')
        key=secrets.token_hex(10)
        rec=RUNS[key]=dict(uid=uid,start=time.monotonic(),events=[],done=False,result=None,error='')
    def emit(e):
        with LOCK:
            if e.get('assessment'):
                e=dict(e)
                rec['assessment']=e.pop('assessment')
            if len(rec['events'])<120:
                rec['events'].append({**e,'ms':int((time.monotonic()-rec['start'])*1000)})
    def run():
        try:
            import radar_actions
            import radar_ai as ai
            with st.db() as c:config=ai.settings(st.profile(c,uid).get('thinking'))
            if b.get('effort') in ai.LEVELS:
                config.update({name:b['effort'] for name in ('plan','agent','resolve','cards','impact')})
            with ai.scope(config) as meter:
                d=radar_actions.run(uid,key,q,b,emit)
                d['thinking']=meter
            if not rec['events'] or rec['events'][-1]['step']!='finish':
                emit(dict(step='finish',label='完成核对',detail=d.get('headline',''),mode=d.get('mode','local')))
            with LOCK: rec['result']=d
        except Exception as exc:
            with LOCK:rec['error']=str(exc)[:110] if isinstance(exc,ValueError) else '查证未完成，请重试或查看通知库。'
            if not isinstance(exc,ValueError):
                import traceback
                traceback.print_exc()
        finally:
            with LOCK: rec.update(done=True,end=time.monotonic())
    threading.Thread(target=run,daemon=True).start()
    return dict(run=key)

def same(a,b):
    def signature(w):
        main=tuple(str(w.get(k) or '').strip() for k in ('q','campus','conditions','when','until','target','track','mentor','sourceId','kind'))
        fields=w.get('filters') if isinstance(w.get('filters'),dict) else {}
        extras=fields.get('extra')
        more=sorted(svc.txt(x) for x in extras if svc.txt(x)) if isinstance(extras,list) else []
        more_fields=tuple(fields.get(k) or '' for k in ('major','proof','hours','companyGroup','season','period','endBy','strict','intern','maxTeam','freeTime','grade','identity','solo','free','weekend','beginner'))
        facets=sorted(svc.txt(x) for x in fields.get('facets',[]) if svc.txt(x)) if isinstance(fields.get('facets'),list) else []
        return main,facets,bool(w.get('next')),int(w.get('team') or 0),svc.txt(fields.get('since'),10),more,more_fields,bool(w.get('sourceOnly')),str(w.get('leadDays','')),bool(w.get('autoStar'))
    return signature(a)==signature(b)

def check(uid,key):
    with LOCK:
        r=RUNS.get(key)
        if not r or r['uid']!=uid:raise ValueError('查证记录已过期，请重新提问')
        preview=next((e['titles'] for e in r['events'] if e.get('titles')),[])
        matches=next((e['preview'] for e in r['events'] if e.get('preview')),[])
        return dict(run=key,preview=preview,candidates=matches,assessment=None if r['done'] else r.get('assessment'),events=list(r['events']),result=r['result'],error=r['error'],done=r['done'],
                    ms=int((r.get('end',time.monotonic())-r['start'])*1000))

def adopt(uid,b):
    """Opt-in tracking of a single validated page referenced by the current run."""
    import radar_web
    data=check(uid,b.get('run'))['result'] or {}
    uri=svc.txt(b.get('url'),1300)
    if not uri or uri not in [s['url'] for s in data.get('newSources',[])]:raise ValueError('请从本次查证发现的来源中添加')
    if not radar_web.is_official(uri):raise ValueError('未能验证来源，无法开启定时检查')
    doc=radar_web.read(uri)
    if not doc.get('body') or not doc.get('official') or doc.get('mode')!='live':raise ValueError('暂无实时可核验的公开正文')
    url=doc['url']
    sid='watch'+st.key(url)
    with st.db(True) as c:
        if any(s['url']==url for s in st.get_sites(c)):raise ValueError('该来源已在目录中')
        s=dict(id=sid,name=(doc.get('title') or urlsplit(url).hostname)[:50],url=url,can=True,group='新发现',
               desc='确认加入的官方单页',template='固定详情',mode='补充来源',access='公开网页',note='查证后添加，仅检查本页',verifiedPage=True)
        c.execute("insert into sites(id,meta,enabled,due,period) values(?,?,1,?,720)",(sid,st.dump(s),st.later(720)))
        ident=st.record(c,sid,doc,st.now())
        st.set_state(c,'changed',st.now())
        jobs.enqueue(c,[sid])
    return dict(id=ident,site=sid)

def ocr(b):
    import radar_ocr
    data=base64.b64decode(b.get('file',''),validate=True)
    if len(data)>6*1024*1024 or not data.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')):
        raise ValueError('请选择 6 MB 以内的 JPG 或 PNG 截图')
    return {'text':radar_ocr.extract(data)[:12000]}

def configure_search(b):
    if b.get('enable') is True:
        key=svc.txt(b.get('key'),200) or os.getenv('DEEPSEEK_API_KEY','')
        if not re.fullmatch(r'[A-Za-z0-9_.-]{16,200}',key):raise ValueError('请输入有效的独立搜索密钥')
        if key==os.getenv('OPENCODE_GO_API_KEY'):raise ValueError('请使用独立搜索服务的凭据')
        os.environ['DEEPSEEK_API_KEY']=key
        os.environ['CAMPUS_PAID_SEARCH']='1'
    else:
        os.environ.pop('DEEPSEEK_API_KEY',None)
        os.environ.pop('CAMPUS_PAID_SEARCH',None)
    return {'ok':True}
