"""Read only indexed public attachments. The document parser runs with no app credentials."""
from __future__ import annotations
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from urllib.parse import parse_qs,urlsplit
import zipfile

MAX_FILE=6*1024*1024
MAX_CHARS=18000
LOCK=threading.BoundedSemaphore(1)
SENSITIVE=re.compile('公示|名单|通讯录|奖惩|处分|拟推荐|个人信息|隐私|考生信息|学号汇总|成绩排名|签名表|学生情况表|信息汇总表')
EXT=re.compile(r'\.(pdf|docx|xlsx|png|jpe?g)(?:$|[）)\s])',re.I)

def allowed(row,f):
    """Both URLs must come from the same campus site. No user- or model-provided URL."""
    import radar_web as web
    if row.get('owner') or SENSITIVE.search(row['title']+f.get('title','')):return False
    url=web._public_url(f.get('url'))
    if not url or not f.get('url','').startswith('https://'):return False
    host=urlsplit(row['url']).hostname
    dest=urlsplit(url)
    if not host or not host.endswith('.xjtu.edu.cn') or host!=dest.hostname or not EXT.search(f.get('title','')+' '+dest.path):return False
    if dest.path=='/system/_content/download.jsp':
        parts=parse_qs(dest.query,keep_blank_values=True)
        return set(parts)=={'owner','wbfileid','urltype'} and parts['urltype']==['news.DownloadAttachUrl'] and all(
            len(parts[k])==1 and re.fullmatch(r'[0-9]{1,16}',parts[k][0]) for k in ('owner','wbfileid'))
    return bool(not dest.query and EXT.search(dest.path) and web.is_official(url))

def fetch(url):
    from radar_web import _public_url,_PublicHTTPS,_UA
    p=urlsplit(_public_url(url))
    con=_PublicHTTPS(p.hostname,timeout=8)
    try:
        con.request('GET',p.path+('?' + p.query if p.query else ''),headers={'User-Agent':_UA,'Accept-Encoding':'identity'})
        r=con.getresponse()
        if r.status!=200 or r.headers.get_content_type() in ('text/html','application/xhtml+xml'):
            raise ValueError('官网未提供直读附件，请从原页手动核对')
        payload=r.read(MAX_FILE+1)
        if not payload or len(payload)>MAX_FILE:raise ValueError('只支持 6 MB 以内的公开附件')
        return payload
    finally:con.close()

def office(raw):
    from lxml import etree
    result=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        listing=z.infolist()
        if len(listing)>450 or sum(x.file_size for x in listing)>20*1024*1024:raise ValueError()
        if any('vbaProject' in x.filename for x in listing):raise ValueError()
        names=z.namelist()
        def parse(path):
            content=z.read(path)
            if b'<!DOCTYPE' in content or b'<!ENTITY' in content or len(content)>5000000:raise ValueError()
            return etree.fromstring(content,etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
        if 'word/document.xml' in names:
            doc=parse('word/document.xml')
            for e in doc.xpath("//*[local-name()='p']")[:800]:
                text=''.join(e.xpath(".//*[local-name()='t']/text()")).strip()
                if text:result.append(text)
        elif 'xl/workbook.xml' in names:
            pool=[]
            if 'xl/sharedStrings.xml' in names:
                for s in parse('xl/sharedStrings.xml').xpath("//*[local-name()='si']")[:6000]:
                    pool.append(''.join(s.xpath(".//*[local-name()='t']/text()")))
            for n in sorted(name for name in names if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',name))[:6]:
                for row in parse(n).xpath("//*[local-name()='row']")[:120]:
                    line=[]
                    for col in row[:30]:
                        if col.xpath("./*[local-name()='f']"):continue
                        v=''.join(col.xpath(".//*[local-name()='v']/text()|.//*[local-name()='t']/text()"))
                        if col.get('t')=='s' and v.isdigit() and int(v)<len(pool):v=pool[int(v)]
                        if v:line.append(v.strip())
                    if line:result.append(' · '.join(line))
    return '\n'.join(result)[:MAX_CHARS]

def parse(raw):
    if raw.startswith(b'%PDF-'):
        sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:raise ValueError()
        text=[]
        for i,page in enumerate(reader.pages):
            if i>=16:break
            text.append((page.extract_text() or '')[:MAX_CHARS])
            if sum(map(len,text))>MAX_CHARS:break
        return '\n'.join(text)[:MAX_CHARS]
    if raw.startswith(b'PK\x03\x04'):return office(raw)
    raise ValueError()

def isolated(raw):
    if raw.startswith((b'\x89PNG',b'\xff\xd8\xff')):
        import radar_ocr
        return radar_ocr.extract(raw)[:MAX_CHARS]
    env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','TMPDIR','LANG')}
    try:
        r=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(Path(__file__).resolve()),'--parse'],input=raw,
                         stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,timeout=10,
                         creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode:raise ValueError('附件加密、格式不受支持或解析服务未就绪，请查看原文件')
        return r.stdout.decode('utf8','replace').strip()[:MAX_CHARS]
    except (OSError,subprocess.TimeoutExpired):raise ValueError('附件解析超时，请查看原文件') from None

def read(uid,b):
    import radar_service as svc,radar_cards as cards,radar_store as st
    ident=svc.txt(b.get('id'),40)
    with st.db() as c:
        a=svc.find(c,uid,ident)
        ix=b.get('index')
        if type(ix)!=int or not 0<=ix<len(a['files']) or not cards.current(a):raise ValueError('请选择当前有效通知的公开附件')
        f=a['files'][ix]
        if not allowed(a,f):raise ValueError('仅支持同一学校站点公开的 PDF、DOCX、XLSX 和图片，其他附件请查看原文')
        prior=c.execute('select 1 from attachments where id=? and rev=? and url=?',(a['id'],a['rev'],f['url'])).fetchone()
        if prior:return dict(ok=True,cached=True)
    if os.environ.get('CAMPUS_OFFLINE')=='1':raise ValueError('离线模式无法读取新附件')
    if not LOCK.acquire(False):raise ValueError('正在处理另一份附件，请稍后再试')
    try:
        raw=fetch(f['url'])
        text=isolated(raw).replace('\x00','')
        text=re.sub(r'[\w.-]+@[\w.-]+|(?<!\d)\d{7,}(?!\d)','[已隐去]',text)
        if not text or len(text.strip())<5:raise ValueError('未读到足够文字，可能是扫描件，请手动核对')
        if SENSITIVE.search(text[:160]) or len(re.findall(r'\[已隐去\]',text))>8:raise ValueError('可能包含名单或个人信息，请仅在原页查看')
        name=svc.txt(f.get('title'),100) or '通知附件'
        at=st.now()
        with st.db(True) as c:
            if not c.execute("select 1 from docs where id=? and rev=? and owner=''",(a['id'],a['rev'])).fetchone():raise ValueError('通知版本已更新，请刷新后重新核对')
            c.execute('insert or replace into attachments values(?,?,?,?,?,?)',(a['id'],a['rev'],f['url'],name,text,at))
            for u,snap in c.execute('select uid,snapshot from saved where id=? and rev=?',(a['id'],a['rev'])).fetchall():
                saved=json.loads(snap)
                saved['attachments']=[x for x in saved.get('attachments',[]) if x['url']!=f['url']]+[dict(url=f['url'],name=name,txt=text,ts=at)]
                c.execute("update saved set snapshot=? where id=? and uid=?",(st.dump(saved),a['id'],u))
            st.set_state(c,'changed',at)
        return dict(ok=True,cached=False,chars=len(text))
    finally:LOCK.release()

def import_text(b):
    import base64
    try:raw=base64.b64decode(b.get('file',''),validate=True)
    except (ValueError,TypeError):raise ValueError('文件格式不正确') from None
    if len(raw)>MAX_FILE or not raw.startswith((b'%PDF-',b'PK\x03\x04')):raise ValueError('请选择 6 MB 内的 PDF、DOCX 或 XLSX 文件')
    if not LOCK.acquire(False):raise ValueError('正在处理另一份附件，请稍后再试')
    try:
        text=isolated(raw).strip()
        if len(text)<5:raise ValueError('没有提取到文字，请校对文件或上传清晰截图')
        return dict(text=text[:12000],truncated=len(text)>12000)
    finally:LOCK.release()

if __name__=='__main__' and '--parse' in sys.argv:
    if os.name=='posix':
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(200*1024*1024,200*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(7,7))
    sys.stdout.buffer.write(parse(sys.stdin.buffer.read(MAX_FILE+1)).encode('utf8'))
