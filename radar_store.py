"""SQLite is the durable state for the local demo, shared by the web and poller processes."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime,timedelta, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import radar_sources as src

HOME = Path(os.environ.get('CAMPUS_HOME',src.ROOT/'.radar'))
ZONE = timezone(timedelta(hours=8))
REHEARSAL = ''
def use_snapshot_clock():
    """Pin only a disposable rehearsal database to the day of its public snapshot."""
    global REHEARSAL
    data=json.loads((src.ROOT/'demo_public.json').read_text('utf-8'))
    REHEARSAL=datetime.fromisoformat(data['date']+'T14:30:00+08:00').isoformat()
def now(): return REHEARSAL or datetime.now(ZONE).isoformat(timespec='seconds')
def day(): return now()[:10]
def later(minutes): return (datetime.fromisoformat(now())+timedelta(minutes=minutes)).isoformat(timespec='seconds')
def dump(x): return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def key(x): return hashlib.sha256(x.encode()).hexdigest()[:20]

@contextmanager
def db(write=False):
    con=sqlite3.connect(HOME/'campus.sqlite',timeout=15)
    con.row_factory=sqlite3.Row
    try:
        if write: con.execute('begin immediate')
        yield con
        con.commit()
    finally: con.close()

def init():
    HOME.mkdir(parents=True,exist_ok=True)
    import radar_library as lib
    import radar_covers as covers
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript("""
          CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY, meta TEXT, enabled INT, due TEXT, checked TEXT DEFAULT '',
            success TEXT DEFAULT '',streak INT DEFAULT 0, error TEXT DEFAULT '', n INT DEFAULT 0, full INT DEFAULT 0,
            pages TEXT DEFAULT '[]', capped INT DEFAULT 0, faults INT DEFAULT 0, period INT DEFAULT 180);
          CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,title TEXT,url TEXT,stamp TEXT,body TEXT,
            files TEXT, seen TEXT,rev TEXT,updated TEXT,event TEXT,owner TEXT DEFAULT '');
          CREATE TABLE IF NOT EXISTS versions(id TEXT,rev TEXT,title TEXT,body TEXT,files TEXT,ts TEXT,PRIMARY KEY(id,rev,ts));
          CREATE TABLE IF NOT EXISTS refs(site TEXT,id TEXT,origin TEXT,page TEXT, PRIMARY KEY(site,id));
          CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY,data TEXT);
          CREATE TABLE IF NOT EXISTS inbox(uid TEXT,code TEXT,kind TEXT,title TEXT,text TEXT,items TEXT,
            ts TEXT,read INT DEFAULT 0, PRIMARY KEY(uid,code));
          CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY,content TEXT,ts TEXT);
          CREATE TABLE IF NOT EXISTS runtime(k TEXT PRIMARY KEY, v TEXT);
          CREATE TABLE IF NOT EXISTS jobs(site TEXT PRIMARY KEY,mode TEXT,started TEXT DEFAULT '');
          CREATE TABLE IF NOT EXISTS checks(site TEXT,ts TEXT,n INT,full INT,error TEXT,trigger TEXT,pages INT);
        """)
        c.executescript(lib.SCHEMA)
        c.executescript(covers.SCHEMA)
        for sid,s in src.BASE.items():
            c.execute('INSERT OR IGNORE INTO sites(id,meta,enabled,due,period) VALUES(?,?,?,?,?)',
                    (sid,dump(s),int(sid in src.FIRST),'',30 if sid in src.CORE else 240))
        if not state(c,'expanded:20261212'):
            for j,sid in enumerate(src.EXPANDED):
                c.execute("update sites set enabled=1,period=?,due=? where id=? and (checked='' or enabled=1)",
                          (360 if sid in ('46','48','163','293','286','287') else 720,later(j//6),sid))
            set_state(c,'expanded:20261212',now())
        if not state(c,'lecture-fields:v2'):
            c.execute("update sites set due='' where id='8' and enabled=1")
            set_state(c,'lecture-fields:v2',now())
        for uid,name,grade,school,interests in [('lin','小林','大二','软件学院','编程、人工智能'),('yu','小余','大三','人居学院','视觉设计、文创')]:
            p={'name':name,'grade':grade,'college':school,'house':'','campus':'兴庆校区','goals':['竞赛','保研'] if uid=='lin' else ['竞赛','实习'],
               'interests':interests,'watches':[],'done':[],'hidden':[],'star':[],'digest':True}
            c.execute('INSERT OR IGNORE INTO profiles VALUES(?,?)',(uid,dump(p)))
        first=dict(name='同学',identity='',grade='',campus='',college='',house='',goals=[],topics=[],interests='',
                   watches=[],done=[],hidden=[],star=[],digest=True,configured=False,background=True)
        c.execute('INSERT OR IGNORE INTO profiles VALUES(?,?)',('me',dump(first)))
        if not state(c,'snapshot') and not c.execute('SELECT 1 FROM docs LIMIT 1').fetchone() and (src.ROOT/'demo_public.json').exists():
            data=json.loads((src.ROOT/'demo_public.json').read_text('utf-8'))
            for row in data['articles']:
                refs=row.pop('refs')
                if not refs: record(c,'',row,row['seen'])
                for ref in refs: record(c,ref['site'],dict(row,page=ref['page'],url=ref['url']),row['seen'])
            for item in data.get('cache',[]):
                c.execute('insert or ignore into cache values(?,?,?)',item)
            set_state(c,'snapshot',data['date'])
            archive=src.ROOT/'demo_analysis.json'
            if REHEARSAL and archive.is_file():
                c.executemany('insert or ignore into cache values(?,?,?)',json.loads(archive.read_text('utf-8')))

        lib.migrate(c)
        covers.migrate(c)

def state(c,k):
    r=c.execute('select v from runtime where k=?',(k,)).fetchone()
    return r[0] if r else ''

def set_state(c,k,v):
    c.execute('insert or replace into runtime values(?,?)',(k,v))

def get_sites(c):
    rows=[]
    for s in c.execute('select * from sites'):
        entry=dict(s)
        item=json.loads(entry.pop('meta'))
        entry['pages']=json.loads(entry['pages'])
        rows.append({**item,**entry})
    return rows

def profile(c,uid):
    row=c.execute('select data from profiles where id=?',(uid,)).fetchone()
    if not row: raise ValueError('未选择演示档案')
    from radar_personal import defaults
    return defaults(json.loads(row[0]))

def save(c,uid,p):
    c.execute('update profiles set data=? where id=?',(dump(p),uid))

def record(c,sid,doc,ts,owner=''):
    url=doc['url']
    ident=key(src.canonical(url)) if not owner else key(owner+doc['title']+doc['body'])
    existing=c.execute('select * from docs where id=?',(ident,)).fetchone()
    if not owner and c.execute('select 1 from retired where id=? limit 1',(ident,)).fetchone():
        if not doc.get('body') or c.execute('select 1 from retired where id=? and rev=?',(ident,key(re.sub(r'\s+','',doc['title']+doc['body']+dump(doc.get('files',[])))))).fetchone():return ident
    if sid:
        c.execute('insert or replace into refs values(?,?,?,?)',(sid,ident,url,doc.get('page','')))
    if existing and not doc.get('body') and existing['body']:
        return ident
    stamp=doc.get('date') or (existing and existing['stamp']) or ''
    files=dump(doc.get('files',[]))
    body=doc.get('body','')
    title=doc['title']
    rev=key(re.sub(r'\s+','',title+body+files))
    if existing and rev==existing['rev']:
        c.execute('update docs set seen=?,stamp=? where id=?',(ts,stamp,ident))
        if not owner and 'pictures' in doc:
            import radar_covers
            radar_covers.register(c,dict(doc,id=ident,rev=rev,owner=owner),update=True)
        return ident
    if not owner:
        c.execute('insert or ignore into versions values(?,?,?,?,?,?)',(ident,rev,title,body,files,ts))
    c.execute('insert or replace into docs values(?,?,?,?,?,?,?,?,?,?,?)',
        (ident,title,url,stamp,body,files,ts,rev,ts,doc.get('event',''),owner))
    if not owner:
        import radar_covers
        radar_covers.register(c,dict(doc,id=ident,rev=rev,owner=owner,body=body))
    if body:
        from radar_library import preserve
        for (u,) in c.execute('select uid from saved where id=?',(ident,)).fetchall():preserve(c,u,ident)
    return ident

def docs(c,uid=''):
    links={}
    for r in c.execute('select site,id,origin,page from refs'):
        links.setdefault(r['id'],[]).append(dict(site=r['site'],url=r['origin'],page=r['page']))
    values=[]
    for r in c.execute("select * from docs where owner='' or owner=? order by rowid",(uid,)):
        if '/lecturer/' in r['url']: continue
        a=dict(r)
        if '下一条：' in a['body'] and len(a['body'].split('下一条：')[0].split('上一条：')[0])<120: a['body']=''
        a['date']=a.pop('stamp')
        a['files']=json.loads(a['files'])
        a['refs']=links.get(a['id'],[])
        values.append(a)
    return values

def cache_read(c,k):
    r=c.execute('select content,ts from cache where k=?',(k,)).fetchone()
    return dict(json.loads(r[0]),at=r[1]) if r else None

def _read_order(batch,known,watches,site,limit,blocked):
    """Use the existing detail budget for watched, new, missing and changed notices."""
    sid=site['id']
    indexes={src.canonical(d['url']):d for d in batch}
    fresh=later(-site['period']+1)
    targets={w['target'] for w in watches if w.get('target')}
    topics=[w['q'] for w in watches if not w.get('target') and w.get('q')]
    def watched(title,entry):
        return entry.get('id') in targets or any(q in title for q in topics)
    # Keep the original source URL for a watch even when the listing title has changed.
    # Only the most overdue recent off-page gap competes with the current listing.
    cutoff=(datetime.fromisoformat(now())-timedelta(days=30)).date().isoformat()
    gap=None
    for url,entry in known.items():
        if url in indexes or entry['seen']>fresh or key(url) in blocked:continue
        if watched(entry['title'],entry):
            indexes[url]=dict(url=entry['origin'],title=entry['title'],page=entry['page'],date=entry['stamp'])
        elif batch and not entry['body'] and entry['stamp']>=cutoff and (not gap or entry['seen']<gap['seen']):
            gap=entry
    if gap:
        indexes[src.canonical(gap['origin'])]=dict(url=gap['origin'],title=gap['title'],page=gap['page'],date=gap['stamp'])
    groups=[[],[],[],[]]
    skipped=[]
    for url,d in indexes.items():
        old=known.get(url,{})
        repair=sid=='8' and old and ('讲座时间' not in old['body'] or len(old['body'])<130)
        if old and (key(url) in blocked or (old['body'] and old['seen']>fresh and not repair)):
            skipped.append(d)
            continue
        group=0 if watched(d['title'],old) else 1 if not old else 2 if not old['body'] or repair else 3
        groups[group].append((old.get('seen',''),d))
    for group in groups:
        group.sort(key=lambda x:x[0])
    ordered=[]
    # Alternate queues instead of spending every slot on the same first few links.
    for i in range(max(map(len,groups))):
        ordered.extend(group[i][1] for group in groups if i<len(group))
    return ordered[:limit],ordered[limit:]+skipped

def poll(sid, mode='auto'):
    with db() as c:
        row=dict(c.execute('select * from sites where id=?',(sid,)).fetchone())
        s=json.loads(row['meta'])
        known={src.canonical(r['origin']):dict(r) for r in c.execute("select d.id,d.seen,d.stamp,d.body,d.title,r.origin,r.page from refs r join docs d on d.id=r.id where site=? and d.owner=''",(sid,))}
        watches=[w for u in c.execute('select data from profiles') for w in json.loads(u[0])['watches']
                 if not w.get('paused') and (not w.get('until') or w['until']>=day()) and (not w.get('sourceId') or w['sourceId']==sid)]
        state_key='detail:defer:'+sid
        held=json.loads(state(c,state_key) or '{}')
        blocked={k:v for k,v in held.items() if v>now()}
    if not s['can']: return
    try:
        deep=mode=='deep' or (not row['success'] and sid in src.CORE)
        if s.get('verifiedPage'):
            import radar_web
            doc=radar_web.read(s['url'])
            if not doc.get('official'):raise ValueError('当前页面未能通过公开来源核验')
            batch,pages,cap=[doc],[s['url']],False
        else:
            batch,pages,cap=src.scan(s,day(),deep,known)
        if not batch: raise ValueError('未读到有效通知')
        if sid in src.EXPANDED:
            # Do not seed older releases on initial activation. Keep current-year undated
            # listings for inspection, but never turn them into dated evidence by default.
            floor=(datetime.fromisoformat(now())-timedelta(days=95)).date().isoformat()
            active=[d for d in batch if not d.get('date') or d['date']>=floor or src.canonical(d['url']) in known]
            batch=active[:18] if active else []
        def priority(d):
            return (not any(w.get('q') and w['q'] in d['title'] for w in watches),src.canonical(d['url']) in known,not bool(d.get('date')))
        batch.sort(key=priority)
        if sid=='8':
            batch.sort(key=lambda d:(not d.get('event'),(d.get('event') or '')<day(),d.get('event') if (d.get('event') or '')>=day() else ''))
        count=full=attempts=0
        limit=24 if sid in src.CORE else (10 if deep else 4)
        if mode=='pilot': limit=2
        if mode=='auto' and s['template']=='公开列表' and not s.get('verifiedPage'):
            chosen,unread=_read_order(batch,known,watches,row,limit,blocked)
            batch=chosen+unread
            limit=len(chosen)
        for doc in batch[:110]:
            u=src.canonical(doc['url'])
            entry=known.get(u)
            repair=bool(sid=='8' and entry and ('讲座时间' not in entry['body'] or len(entry['body'])<130))
            if not repair and entry and entry['body'] and entry['seen']>later(-row['period']+1) and mode=='auto' and s['template']!='固定详情':
                count+=1
                full+=1
                continue
            if attempts>=limit:
                if entry:
                    count+=1
                    full+=bool(entry['body'])
                    continue
            else:
                attempts+=1
                try:
                    if not s.get('verifiedPage'):doc=src.fetch_detail(doc)
                    if doc.get('body'):blocked.pop(key(u),None)
                except Exception as exc:
                    if s['template']=='固定详情': raise
                    if isinstance(exc,src.PublicAccessError) or getattr(exc,'code',None) in (401,403):
                        blocked[key(u)]=later(24*60)
            if not doc.get('body') and s['template']=='固定详情': raise ValueError('暂未读到主办方正文')
            if doc.get('body'): full+=1
            count+=1
            with db(True) as c: record(c,sid,doc,now())
        if blocked!=held:
            with db(True) as c:set_state(c,state_key,dump(blocked))
        if batch and row['full'] and not full: raise ValueError('正文读取异常，已保留历史版本')
        with db(True) as c:
            instant=now()
            c.execute("""update sites set checked=?,success=?,streak=streak+1,error='',faults=0,
                    n=?,full=?,pages=?,capped=?,due=? where id=?""",
                    (instant,instant,count,full,dump(pages),cap,later(row['period']),sid))
            c.execute('insert into checks values(?,?,?,?,?,?,?)',(sid,instant,count,full,'',mode,len(pages)))
        return f"{s['name']} · {count} 条 / {full} 正文 / {len(pages)} 页"
    except Exception as e:
        error=src.issue(e)
        with db(True) as c:
            c.execute("""update sites set checked=?,streak=0,faults=faults+1,error=?,due=? where id=?""",
                (now(),error,later(min(720,15*2**min(6,row['faults']))),sid))
            c.execute('insert into checks values(?,?,?,?,?,?,?)',(sid,now(),0,0,error,mode,0))
        return f"{s['name']} · {error}"

def run_many(sids,mode='auto',workers=5):
    with ThreadPoolExecutor(workers) as pool:
        for report in pool.map(lambda sid:poll(sid,mode),dict.fromkeys(sids)): print(report,flush=True)

if __name__=='__main__':
    import sys
    init()
    run_many(sys.argv[1:] or src.FIRST)
