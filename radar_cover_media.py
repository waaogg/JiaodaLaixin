"""Bounded official-media harness. Run in a low-priority, credential-free child only."""
from __future__ import annotations

from datetime import datetime,timedelta
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit

import radar_covers as covers
import radar_files as files
import radar_store as st
import radar_web as web

LIMIT_BYTES=64*1024*1024
WRONG=re.compile(r'往届|上届|回顾|去年|往年|扫码|二维码|扫一扫|微信群|获奖名单|证件照|联系电话|联系方式|个人简历|咨询群|报名群|入群|QQ群|禁止转载|版权所有.{0,5}禁止|(?:^|\D)1[3-9]\d{9}(?:\D|$)',re.I)
EDITION=re.compile(r'第([一二三四五六七八九十百零〇两\d]{1,6})届')
YEAR=re.compile(r'(?<!\d)(20[1-4]\d)(?:年|[.\/\-]|(?!\d))')
DATE=re.compile(r'(?<!\d)(?:(20\d\d)[年./-])?(\d{1,2})[月./-](\d{1,2})(?:日|\b)')
MEDIA_HINT=re.compile('主视觉|海报|宣传图|宣传画|封面|现场图|场地实拍|活动图片|宣传照|poster|cover',re.I)
def digits(text):
    def number(m):
        t=m[1]
        if t.isdigit():return '第'+str(int(t))+'届'
        if '百' in t:return m[0]
        table=str.maketrans('一二三四五六七八九〇零两','123456789002')
        t=t.translate(table)
        try:
            if '十' in t:
                a,b=t.split('十')
                return '第'+str(int(a or '1')*10+int(b or 0))+'届'
            return '第'+str(int(t))+'届'
        except ValueError:return m[0]
    return EDITION.sub(number,re.sub(r'[\s·“”「」()（）《》,，]','',text)).lower()

def same_event(d,text,*,cross=False):
    """Require event-specific evidence and never accept an explicit conflicting edition."""
    text=digits(text)
    if WRONG.search(text) or covers.NO_IMAGE.search(text):return False
    title=digits(d['title'])
    expected=set(EDITION.findall(title))
    found=set(EDITION.findall(text))
    if found and (not expected or not found.issubset(expected)):return False
    year=set(YEAR.findall(title))
    if not year and d.get('stamp'):year.add(d['stamp'][:4])
    candidate=set(YEAR.findall(text))
    if candidate and not candidate.issubset(year):return False
    if cross and not (expected&found or year&candidate):return False
    if cross and expected and not expected&found:return False
    for keys in [('兴庆','雁塔','创新港','曲江'),('软件赛','电子赛','视觉艺术设计赛','人工智能赛','数字化建模赛')]:
        wanted={x for x in keys if x in title}
        seen={x for x in keys if x in text}
        if seen and wanted and not seen&wanted:return False
    erase=r'关于|组织|举办|参加|开展|工作的通知|报名通知|宣传海报|报名工作|西安交通大学|报名|通知|全国大学生|全国高校|在校大学生|大学生|同学们|全校|20\d\d年?|第\d+届|的|大赛|竞赛|比赛|活动安排|活动时间|活动地点|参赛须知|校内选拔赛|选拔赛|创新创业大赛'
    main=re.sub(erase,'',title)
    clean=re.sub(erase,'',text)
    width=5 if cross else 4
    return any(main[i:i+width] in clean for i in range(len(main)-width+1)) or (
        len(main)>=3 and main in clean and ('杯' in main or len(main)>=width))

def dates_valid(d,text):
    # Dates printed on posters must be supported by this version's article.
    def dates(s):
        return {(int(m[2]),int(m[3])) for m in DATE.finditer(re.sub(r'\s+','',s))
                if 1<=int(m[2])<=12 and 1<=int(m[3])<=31}
    if not dates(text).issubset(dates(d['title']+'\n'+d['body'])):return False
    def clocks(s):
        return set(re.findall(r'(?<!\d)(\d{1,2})[:：](\d{2})(?!\d)',s))
    if clocks(text) and not clocks(text).issubset(clocks(d['body'])):return False
    return not WRONG.search(text)

def extract_candidates(d):
    """Check article and embedded public images before trying related official sources."""
    for item in d.get('pictures',[]):
        if item.get('kind')=='image':
            yield dict(item,origin=d['url'],cross=False)
    for f in d['files'][:12]:
        label=f.get('title','')[:100]
        if not files.allowed(d,f) or covers.NO_IMAGE.search(label):continue
        if not re.search(r'\.(?:png|jpg|jpeg)\b',label+' '+f.get('url',''),re.I) and not (MEDIA_HINT.search(label) and re.search(r'\.pdf\b',label,re.I)):continue
        yield dict(url=f['url'],hint=label,origin=d['url'],cross=False,kind='attachment',file=f)

def read_page(origin,d,cross):
    if not web.is_official(origin) or not origin.startswith('https://'):return [],[]
    raw,page=web._request(origin,[])
    node=web._page(raw)
    name=web._label(node.findtext('.//title'))[:230]
    doc=web.src.article(dict(title=name,url=page,date=''),node,page)
    if not doc.get('body') or not covers.eligible(doc):return [],[]
    if cross and not same_event(d,doc['title'],cross=True):return [],[]
    if not cross and d['title']!=doc['title'] and not same_event(d,doc['title']):return [],[]
    hints=doc.get('pictures',[])
    return [dict(x,origin=page,cross=cross) for x in hints if x['kind']=='image'],[x['url'] for x in hints if x['kind']=='page']

def search_event_images(d):
    links=[x['url'] for x in d.get('pictures',[]) if x.get('kind')=='page']
    if not d.get('pictures'):
        candidates,more=read_page(d['url'],d,False)
        yield from candidates
        links.extend(more)
    if not links:
        results=web.discover(d['title'][:70],limit=5)
        links=[x['url'] for x in results['rows'] if x.get('official') and x.get('url')!=d['url']
               and same_event(d,x['title'],cross=True)]
    for url in list(dict.fromkeys(links))[:1]:
        if web.is_official(url):
            matches,_=read_page(url,d,True)
            yield from matches

def read_media(d,candidate):
    url=candidate['url']
    if candidate['kind']=='attachment':
        if not files.allowed(d,candidate['file']) or candidate['file']['url']!=url:raise ValueError('unindexed attachment')
        raw=files.fetch(url)
        if raw.startswith(b'%PDF'):
            from pypdf import PdfReader
            pdf=PdfReader(io.BytesIO(raw),strict=True)
            if pdf.is_encrypted or len(pdf.pages)!=1 or len(pdf.pages[0].images)!=1:raise ValueError('not a single poster')
            raw=pdf.pages[0].images[0].data
    else:
        if not web.is_official(candidate['origin']) or urlsplit(url).hostname!=urlsplit(candidate['origin']).hostname:
            raise ValueError('unverified host')
        if not web.is_official(url) or not re.search(r'\.(?:jpe?g|png)$',urlsplit(url).path,re.I):
            raise ValueError('unsupported source image')
        raw,_=web._request(url,[],image=True)
    if len(raw)>4*1024*1024:raise ValueError('image too large')
    return raw

def recognize(im):
    """No cloud OCR. Missing verification tools cause a safe illustration fallback."""
    if not shutil.which('tesseract'):raise ValueError('no OCR')
    buf=io.BytesIO()
    im.save(buf,format='PNG',compress_level=1)
    env={**os.environ,'OMP_THREAD_LIMIT':'1','OMP_NUM_THREADS':'1'}
    task=subprocess.run(['tesseract','stdin','stdout','-l','chi_sim+eng','--psm','11'],
        input=buf.getvalue(),capture_output=True,timeout=7,check=True,env=env)
    return task.stdout.decode('utf8','replace')[:2800]

def extract_palette(im):
    # Darken a representative colour enough for white titles, including over pale posters.
    small=im.copy()
    small.thumbnail((36,36))
    pixels=list(small.getdata()) if not hasattr(small,'get_flattened_data') else list(small.get_flattened_data())
    colorful=[p for p in pixels if max(p)-min(p)>23 and 50<max(p)<248] or pixels
    rgb=[sum(p[j] for p in colorful)//len(colorful) for j in range(3)]
    factor=min(.63,92/max(1,*rgb))
    return '#'+''.join('%02x'%max(14,int(v*factor)) for v in rgb)

def validate_image(raw,d,candidate):
    from PIL import Image,ImageOps,ImageStat
    import zxingcpp
    label=candidate.get('hint','')
    if covers.NO_IMAGE.search(label) or WRONG.search(label):return None
    Image.MAX_IMAGE_PIXELS=11_000_000
    with Image.open(io.BytesIO(raw),formats=['JPEG','PNG']) as img:
        w,h=img.size
        if not (min(w,h)>=280 and max(w,h)>=500 and .44<=w/h<=3 and w*h<=11_000_000 and getattr(img,'n_frames',1)==1):return None
        img.draft('RGB',(1152,1152))
        im=ImageOps.exif_transpose(img).convert('RGB')
        im.thumbnail((1300,1300))
    im.info.clear()
    if zxingcpp.read_barcodes(im):return None
    sample=im.copy()
    sample.thumbnail((80,80))
    stat=ImageStat.Stat(sample.convert('L'))
    if stat.stddev[0]<16:return None
    text=recognize(im)
    if not dates_valid(d,text):return None
    if not same_event(d,label+' '+text,cross=candidate['cross']):return None
    # A generic decorative image or an event-specific QR sign must not pass as a poster.
    if not text.strip() and (not MEDIA_HINT.search(label) or candidate['cross']):return None
    if len(text)>1300:return None
    def encode(width,height,budget):
        out=im.copy()
        out.thumbnail((width,height))
        for quality in (83,72,61,50):
            b=io.BytesIO()
            out.save(b,format='JPEG',quality=quality)
            if b.tell()<=budget:return b.getvalue()
        raise ValueError('media budget exceeded')
    full=encode(1200,1300,460*1024)
    return dict(tiny=encode(520,520,80*1024),full=full,hash=hashlib.sha256(full).hexdigest(),
                origin=candidate['origin'],tint=extract_palette(im))

def choose(d):
    if not covers.eligible(d):return None
    # Never submit an arbitrary upload or a student query to a search provider.
    seen=set()
    tried=0
    for tool in (extract_candidates,search_event_images):
        candidates=tool(d)
        for candidate in candidates:
            u=candidate.get('url','')
            if u in seen:continue
            seen.add(u)
            if tried>=3:return None
            tried+=1
            try:
                hit=validate_image(read_media(d,candidate),d,candidate)
                if hit:return hit
            except (ValueError,OSError,RuntimeError,subprocess.SubprocessError,ImportError):
                continue
    return None

def store_result(c,d,result,retry=False):
    old=c.execute("select rev,candidates,tries,picked from cover_cards where id=?",(d['id'],)).fetchone()
    if not old or old[0]!=d['rev'] or old[1]!=d['candidates'] or old[3]=='manual':return False
    n=old[2]+1
    due=st.later(60*n) if retry and n<3 else ''
    now=st.now()
    if result:
        c.execute('insert or ignore into cover_media(hash,tiny,full,ts) values(?,?,?,?)',
                  (result['hash'],result['tiny'],result['full'],now))
        c.execute("update cover_cards set photo=?,origin=?,tint=?,status='ready',tries=?,due='',checked=? where id=?",
                  (result['hash'],result['origin'],result['tint'],n,now,d['id']))
        st.set_state(c,'changed',now)
    else:
        c.execute("update cover_cards set status=?,tries=?,due=?,checked=? where id=?",
                  ('retry' if due else 'illustrated',n,due,now,d['id']))
    return True

def run_once():
    if not covers.room_for_media(.8):return
    with st.db(True) as c:
        day='cover:usage:'+st.day()
        count=int(st.state(c,day) or '0')
        if count>=16:return
        if c.execute('select coalesce(sum(length(tiny)+length(full)),0) from cover_media').fetchone()[0]>LIMIT_BYTES-560*1024:return
        row=c.execute("""select d.id,d.title,d.url,d.stamp,d.event,d.updated,d.body,d.files,d.rev,k.candidates
                    from cover_cards k join docs d on k.id=d.id and k.rev=d.rev
                    where k.due<>'' and k.due<=? and d.owner='' and k.picked<>'manual'
                    order by (k.candidates<>'[]') desc,d.updated desc,d.stamp desc limit 1""",(st.now(),)).fetchone()
        if not row:return
        d=dict(row)
        c.execute("update cover_cards set due=? where id=?",(st.later(45),d['id']))
        st.set_state(c,day,str(count+1))
    result=None
    retry=False
    try:
        from radar_library import final_time
        d.update(date=d['stamp'],pictures=json.loads(d['candidates']),files=json.loads(d['files']))
        end=final_time(d)
        now=datetime.fromisoformat(st.now())
        if not (end and end<now or not end and d.get('stamp','')<(now-timedelta(days=45)).date().isoformat()):
            result=choose(d)
    except Exception:
        retry=True
    with st.db(True) as c:store_result(c,d,result,retry)

if __name__=='__main__':
    if sys.platform.startswith('linux'):
        import resource
        os.nice(17)
        resource.setrlimit(resource.RLIMIT_CPU,(14,18))
        resource.setrlimit(resource.RLIMIT_AS,(320*1024*1024,)*2)
    run_once()
