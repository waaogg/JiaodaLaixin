"""Per-profile saved originals and expiry of public notices. Only confirmed dates are purged."""
from __future__ import annotations
from datetime import datetime,date,time,timedelta
import json
import re
import radar_store as st

SCHEMA="""
 CREATE TABLE IF NOT EXISTS saved(uid TEXT,id TEXT,rev TEXT,ts TEXT,snapshot TEXT,PRIMARY KEY(uid,id));
 CREATE TABLE IF NOT EXISTS retired(id TEXT,rev TEXT,ts TEXT,PRIMARY KEY(id,rev));
 CREATE TABLE IF NOT EXISTS attachments(id TEXT,rev TEXT,url TEXT,name TEXT,txt TEXT,ts TEXT,PRIMARY KEY(id,rev,url));
 CREATE TABLE IF NOT EXISTS plans(uid TEXT,token TEXT,ts TEXT,data TEXT,PRIMARY KEY(uid,token));
 CREATE TABLE IF NOT EXISTS todo(uid TEXT,id TEXT,items TEXT,PRIMARY KEY(uid,id));
 CREATE INDEX IF NOT EXISTS idx_versions_ident ON versions(id,ts DESC);
 CREATE INDEX IF NOT EXISTS idx_refs_ident ON refs(id);
 CREATE INDEX IF NOT EXISTS idx_inbox_uid ON inbox(uid,ts DESC);
 CREATE INDEX IF NOT EXISTS idx_docs_stamp ON docs(stamp);
"""
def snapshot(c,uid,ident):
    r=c.execute("select * from saved where uid=? and id=?",(uid,ident)).fetchone()
    if r:return dict(json.loads(r['snapshot']),savedAt=r['ts'],savedRev=r['rev'])

def preserve(c,uid,ident):
    old=snapshot(c,uid,ident)
    r=c.execute("select * from docs where id=? and (owner='' or owner=?)",(ident,uid)).fetchone()
    if not r:return bool(old)
    if old and old.get('body'):return True
    d=dict(r)
    d['date']=d.pop('stamp')
    d['files']=json.loads(d['files'])
    d['refs']=[dict(site=s,url=l,page=p) for s,l,p in c.execute('select site,origin,page from refs where id=?',(ident,))]
    d['attachments']=[dict(x) for x in c.execute('select url,name,txt,ts from attachments where id=? and rev=?',(ident,d['rev']))]
    c.execute('insert or replace into saved values(?,?,?,?,?)',(uid,ident,d['rev'],st.now(),st.dump(d)))
    return bool(snapshot(c,uid,ident))

def unstar(c,uid,ids):
    c.executemany('delete from saved where uid=? and id=?',[(uid,k) for k in ids])

def migrate(c):
    count=0
    for uid,content in c.execute("select id,data from profiles").fetchall():
        for ident in json.loads(content).get('star',[]):
            if not snapshot(c,uid,ident) and preserve(c,uid,ident):count+=1
    return count

def archived(c,uid):
    return [dict(json.loads(s),archived=True,savedAt=ts) for s,ts in c.execute(
        'select snapshot,ts from saved s where uid=? and not exists(select 1 from docs d where s.id=d.id)',(uid,))]

def final_time(d):
    """Use the last evidenced action, not the date of publication or the enrolment cutoff."""
    import radar_rules as rr
    import radar_match as fit
    if d.get('owner') or d.get('archived') or d.get('conflict'):return None
    title=d['title'];body=d.get('body','');stamp=d.get('date','')
    if re.search('管理办法|规定|细则|政策|办事指南|服务指南|办事流程|操作指南|常见问题|办事指引|长期有效|常年开放|长期招募',title):return None
    try:
        if fit.CANCEL.search(title+body[:160]) and stamp:
            t=max(stamp,d.get('updated','')[:10] or stamp)
            return datetime.combine(date.fromisoformat(t),time.max,st.ZONE)
        if re.search('延期至另行|时间另行|截止时间待定|无限期|另行通知|延期举办',body) and not re.search('报名截止.{0,10}20\\d\\d|提交截止.{0,10}20\\d\\d',body):return None
        times=[]
        def add(day,clock=''):
            if not day:return
            dt=datetime.combine(date.fromisoformat(day),time.min,st.ZONE)
            if clock=='24:00':dt+=timedelta(days=1)
            elif clock:dt+=timedelta(hours=int(clock[:2]),minutes=int(clock[3:]))
            else:dt+=timedelta(days=1)
            times.append(dt)
        slots=rr.extract(body,title,stamp)
        for x in slots:add(x['date'],x.get('clock',''))
        day,end,line,_=rr.event_info(title,body,stamp,d.get('event',''))
        if day and (d.get('event') or re.search('活动时间|活动日期|开课时间|比赛时间|讲座时间|演出时间|举办时间|会议时间|停电时间|停水时间|断网时间|上课时间|具体时间|报告时间|宣讲时间|举办于|举行时间|^时间[：:]|停运时间|执行时间|考试时间',line)):
            add(day,end)
        if not times:return None
        # A date later in the text may belong to another round of the same event.
        for match in rr.DATE.finditer(body):
            dt=rr.check_date(match)
            if dt and dt[0]>max(times).date().isoformat():add(*dt)
        import radar_dates
        horizon=radar_dates.late_horizon(body,stamp)
        if horizon and horizon>max(times).date():add(horizon.isoformat())
        if radar_dates.has_later_month(body,max(times).date()):return None
        return max(times)
    except (TypeError,IndexError,ValueError,OverflowError):return None

def due(c,instant=None):
    import radar_rules as rr
    current=datetime.fromisoformat(instant or st.now())
    if current.tzinfo is None:current=current.replace(tzinfo=st.ZONE)
    cutoff=current-timedelta(days=7)
    pending={}
    for row in rr.combined(st.docs(c)):
        if row.get('owner'):continue
        end=[final_time(v) for v in row['variants']]
        if not all(end) or max(end)>cutoff:continue
        for v in row['variants']:pending[v['id']]=v['rev']
    return pending

def cleanup(c,instant=None,preview=True):
    current=instant or st.now()
    targets=due(c,current)
    stats=dict(expired=len(targets),favorites=0,removed=0,protected=0)
    stars={(uid,i) for uid,data in c.execute("select id,data from profiles") for i in json.loads(data).get('star',[]) if i in targets}
    stats['favorites']=len(stars)
    if preview:return stats
    for uid,i in stars:
        if not preserve(c,uid,i) or not snapshot(c,uid,i).get('body'):
            targets.pop(i,None)
            stats['protected']+=1
    if targets:
        revs=set()
        for i,rev in targets.items():
            versions={r[0] for r in c.execute('select rev from versions where id=?',(i,))}|{rev}
            revs.update(versions)
            c.executemany('insert or ignore into retired values(?,?,?)',[(i,r,current) for r in versions])
            for table in ('refs','versions','attachments'):
                c.execute('delete from '+table+' where id=?',(i,))
            c.execute("delete from docs where id=? and rev=? and owner=''",(i,rev))
            c.execute('delete from todo where id=? and uid not in (select uid from saved where id=?)',(i,i))
        for k,v in c.execute("select k,v from runtime where k like 'daily_public:%'").fetchall():
            items=json.loads(v)
            keep=[x for x in items if x['id'] not in targets]
            if len(keep)!=len(items):st.set_state(c,k,st.dump(keep))
        for uid,code,data in c.execute('select uid,code,items from inbox').fetchall():
            items=json.loads(data)
            keep=[i for i in items if i not in targets]
            if len(keep)==len(items):continue
            if code.startswith('daily:'):
                c.execute("update inbox set items=?,text=? where uid=? and code=?",(st.dump(keep),f'保留 {len(keep)} 条可查看消息，已清理过期内容。',uid,code))
            else:c.execute('delete from inbox where uid=? and code=?',(uid,code))
        # Retrieval/decision caches can contain quotes without stable identifiers.
        c.execute("delete from cache where k like 'agent:%' or k like 'q:%' or k like 'rank:%' or k like 'plan:%' or k like 'cards:%' or k like 'impact:%' or k like 'automation:%'")
        for k,content in c.execute("select k,content from cache where k like 'edition:%'").fetchall():
            if any(rev in content for rev in revs):c.execute("delete from cache where k=?",(k,))
        c.executemany('delete from cache where k like ?', [('%:'+r,) for r in revs])
        for uid,token,raw in c.execute('select uid,token,data from plans').fetchall():
            if any(i in raw for i in targets):c.execute('delete from plans where uid=? and token=?',(uid,token))
        stats['removed']=len(targets)
        st.set_state(c,'changed',current)
        # Flush memoized body parsers in this process.
        import radar_match as fit,radar_rules as rr
        import radar_dates
        for fn in (radar_dates.late_horizon,fit.proof,fit.audience,fit.category,rr.inspect,rr.event_info,rr.readable):
            if hasattr(fn,'cache_clear'):fn.cache_clear()
    c.execute('delete from plans where ts<?',((datetime.fromisoformat(current)-timedelta(days=1)).isoformat(),))
    c.execute("delete from cache where (k like 'agent:%' or k like 'q:%' or k like 'cards:%' or k like 'impact:%' or k like 'plan:%') and ts<?",((datetime.fromisoformat(current)-timedelta(days=7)).isoformat(),))
    import radar_covers
    radar_covers.prune(c)
    st.set_state(c,'retention:last',current)
    st.set_state(c,'retention:stats',st.dump(stats))
    return stats
