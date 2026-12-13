"""Durable site queue, watches, daily digests and independent background checks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
import time
import os
import traceback

import radar_store as st
import radar_sources as src
import radar_rules as rules
import radar_feed as feed

def message(c,uid,code,kind,title,body,items):
    c.execute('insert or ignore into inbox(uid,code,kind,title,text,items,ts) values(?,?,?,?,?,?,?)',
            (uid,code,kind,title,body,st.dump(items),st.now()))

def action(a):
    n=a.get('nextSlot') or {}
    date=n.get('date','')
    if n.get('clock'): date+=' '+n['clock']
    if n.get('before'): date+='前'
    return ' · '.join(v for v in [a.get('track'),n.get('label'),date or a.get('status')] if v)

def matches(w,rows):
    return sorted((a for a in rows if w['id'] in a['watches']),
            key=lambda a:(bool(a['nextSlot']),a['date'] or a['event'],len(a['slots'])),reverse=True)

def refresh_inbox(c,uid,manual=False,instant=None):
    instant=instant or st.now()
    today=instant[:10]
    p=st.profile(c,uid)
    if p.get('configured') is False: return []
    rows=rules.feed(c,uid,p,instant)
    fresh=[]
    for w in p['watches']:
        if w.get('paused') or (w.get('until') and w['until']<today): continue
        found=matches(w,rows)
        for item in found:
            if item.get('replacedBy') or item.get('validity') in ('expired','stale'):
                c.execute("update inbox set kind='历史提醒',read=1 where uid=? and code like ? and kind='临近提醒'",(uid,'due:'+w['id']+':'+item['id']+':%'))
        if w.get('autoStar'):
            import radar_cards as cards,radar_library as library
            for a in found[:12]:
                if (a.get('owner') or a['fav'] or a['updated']<=w.get('sinceAuto',w['created']) or a['date']<w['created'][:10]
                      or a.get('validity') not in ('current','active') or a.get('unavailable') or a.get('watchWarning')):continue
                if cards.match(a,w,p,w['q'],now=instant)[0]=='direct' and library.preserve(c,uid,a['id']):
                    if a['id'] not in p['star']:p['star'].append(a['id']);a['fav']=True;st.save(c,uid,p)
        active=[d for d in found if d['deadline'] or d['date']>=w['created'][:10] or d['conflict']
                or d['change'] or d['watchWarning'] or d['owner'] or w.get('target') or d.get('occurs','')>=today]
        for a in active:
            if a.get('validity') in ('expired','stale'):
                c.execute("update inbox set read=1,kind='历史提醒' where uid=? and code like ? and kind='临近提醒'",(uid,'due:'+w['id']+':'+a['id']+':%'))
                if a['status']!='已取消' or not (a['change'] or w.get('target')):continue
            code='follow:'+w['id']+':'+a['id']+':'
            past=c.execute("select count(*) from inbox where uid=? and code like ?",(uid,code+'%')).fetchone()[0]
            if a['conflict']: kind='待核实'
            else: kind='原文变更' if past or any(x in a['title'] for x in ('补报','更正','延期','调整')) else '追踪动态'
            previous=c.execute("select text from inbox where uid=? and code like ? order by rowid desc limit 1",
                               (uid,code+'%')).fetchone()
            desc=a['risk'] or a['watchWarning'] or action(a) or '有新原文，请核对适用要求。'
            if past and previous and desc!=previous[0].split(' → ')[-1] and not (a['risk'] or a['watchWarning']):
                desc=previous[0].split(' → ')[-1]+' → '+desc
            # Repeated polls, extra whitespace, byline and punctuation edits are not new events.
            if not past or a['change'] or a['risk'] or a['watchWarning']:
                message(c,uid,code+a['revKey'],kind,a['short'],desc,[a['id']])
            due_prefix='due:'+w['id']+':'+a['id']+':'
            slot=a['nextSlot']
            latest=(due_prefix+slot['kind']+':'+slot['date']+slot['clock']+':') if slot else 'none'
            c.execute("update inbox set read=1,kind='历史提醒' where uid=? and code like ? and code not like ? and kind='临近提醒'",
                      (uid,due_prefix+'%',latest+'%'))
            if not a['nextSlot'] or a['conflict'] or a.get('validity') not in ('active','future') or a['status']=='报名已截止': continue
            fresh.append(a)
            n=a['nextSlot']
            days=a['remain']
            if 0<=days<=int(w.get('leadDays',7)):
                window=int(w.get('leadDays',1 if days<=1 else (3 if days<=3 else 7)))
                # A new watch close to the deadline gets one current reminder, not a backlog.
                message(c,uid,'due:'+w['id']+':'+a['id']+':'+n['kind']+':'+n['date']+n['clock']+':'+str(window),
                        '临近提醒',a['short'],action(a)+'，请核对原文和办理状态。',[a['id']])
    if (p['digest'] and instant[11:16]>='08:00') or manual:
        edition=feed.daily(c,uid,rows,p,instant)
        ids=edition['ids']
        totals=edition['totals']
        date=today[5:7]+' 月 '+today[8:]+' 日'
        code='daily:'+today
        title=date+'校园日报'
        desc=f"{len(ids)} 条与你相关的消息，含 {totals['urgent']} 条紧急提醒、{totals['follow']} 项追踪进展"
        if not ids: desc='今天暂未发现适用的信息，可以继续关注你需要的事项。'
        index={a['id']:a for a in rows}
        # Preserve the published headline and original schedule, never archive private pasted text.
        snapshot=[{k:index[i][k] for k in ('id','title','revKey','feedKind','impact','url')}
                  for i in ids if not index[i]['owner']]
        key='daily_public:'+uid+':'+today
        if st.state(c,key)!=st.dump(snapshot):
            st.set_state(c,key,st.dump(snapshot))
        c.execute("""update inbox set text=?,items=?,ts=?,read=case when ? then 0 else read end
                     where uid=? and code=? and (text<>? or items<>? or ?)""",
                (desc,st.dump(ids),st.now(),manual,uid,code,desc,st.dump(ids),manual))
        message(c,uid,code,'日报',title,desc,ids)
    return rows

def notify():
    with st.db(True) as c:
        if not st.REHEARSAL and st.state(c,'retention:last')<st.later(-60) and os.getenv('CAMPUS_RETENTION','1')!='0':
            from radar_library import cleanup
            cleanup(c,preview=False)
        for (uid,) in c.execute('select id from profiles'):
            refresh_inbox(c,uid)
        if c.total_changes: st.set_state(c,'changed',st.now())

def enqueue(c,sids,mode='manual'):
    before=c.total_changes
    for sid in dict.fromkeys(sids):
        c.execute("insert or ignore into jobs(site,mode) select id,? from sites where id=?",(mode,sid))
    return c.total_changes-before

def heartbeat(c):
    beat=st.state(c,'beat')
    return {'active':bool(beat and beat>=st.later(-2)),'beat':beat,
            'pending':[r[0] for r in c.execute('select site from jobs')],
            'last':st.state(c,'last'),'error':st.state(c,'worker_error')}

def worker():
    st.init()
    import radar_covers,threading
    if os.getenv('CAMPUS_COVERS','auto')!='local':
        threading.Thread(target=radar_covers.media_loop,name='cover-guard',daemon=True).start()
    parent=os.getppid()
    if os.getenv('CAMPUS_PARENT_PIPE')=='1':
        import sys,threading
        def parent_guard():
            sys.stdin.buffer.read()
            os._exit(0)
        threading.Thread(target=parent_guard,daemon=True).start()
    with st.db(True) as c:
        c.execute("update jobs set started=''")
        st.set_state(c,'worker_error','')
    next_update=0
    dirty=False
    pool=ThreadPoolExecutor(max_workers=4)
    work={}
    try:
        while os.getppid()==parent:
            try:
                with st.db(True) as c:
                    st.set_state(c,'beat',st.now())
                    for sid,future in list(work.items()):
                        if not future.done(): continue
                        c.execute('delete from jobs where site=?',(sid,))
                        del work[sid]
                        dirty=True
                        if future.exception():
                            st.set_state(c,'worker_error','来源处理失败，稍后自动再试')
                        else:
                            st.set_state(c,'last',future.result() or '')
                        st.set_state(c,'changed',st.now())
                    if not work and time.monotonic()>=next_update:
                        due=[r[0] for r in c.execute("select id from sites where enabled=1 and due<=? order by period,due",(st.now(),))]
                        enqueue(c,due,'auto')
                        next_update=time.monotonic()+30
                        dirty=True
                    if len(work)<4:
                        batch=c.execute("select site,mode from jobs where started='' order by case when mode='auto' then 1 else 0 end,rowid limit ?",(4-len(work),)).fetchall()
                        for sid,mode in batch:
                            c.execute('update jobs set started=? where site=?',(st.now(),sid))
                            work[sid]=pool.submit(st.poll,sid,mode)
                if dirty and not work:
                    notify()
                    dirty=False
            except Exception:
                traceback.print_exc()
            time.sleep(2 if not work else 1)
    finally:
        pool.shutdown(wait=False,cancel_futures=True)

if __name__=='__main__': worker()
