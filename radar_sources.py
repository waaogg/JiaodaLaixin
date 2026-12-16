"""Public notice sources. Network requests never carry campus credentials."""
from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit, urlunsplit, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

from lxml import html
import collector as legacy

ROOT = Path(__file__).resolve().parent
AWARDS = 'https://jwc.xjtu.edu.cn/jxxx/jxtz2/jxsb.htm'
OFFICIAL = 'https://dasai.lanqiao.cn/pages/v7/dasai/competition/individual_competition.html'
CORE = ('284','3','4','2','7','285')
FIRST = CORE + ('24','88','125','6','5','8','10','15','23','86','32','138','181','129','142','97','11','14','112','40','90','1','0','9','12','13')
# Newly verified public columns. Keep old stable identifiers for existing watch tasks.
EXTRA_COLUMNS=[["宗濂书院 · 社会实践","https://zlsy.xjtu.edu.cn/xsfw/shsj.htm","志愿实践"],
    ["崇实书院 · 社会实践","https://cssy.xjtu.edu.cn/sytj/shsj.htm","志愿实践"],
    ["崇实书院 · 实践服务","https://cssy.xjtu.edu.cn/xsfw/shsj.htm","志愿实践"],
    ["能动学院 · 社会实践","https://epe.xjtu.edu.cn/szgz/shsj.htm","志愿实践"],
    ["钱学森学院 · 社会实践","https://bjb.xjtu.edu.cn/syfc/shsj.htm","志愿实践"],
    ["钱学森学院 · 办事指南","https://bjb.xjtu.edu.cn/fwzn/bszn.htm","生活服务"],
    ["电子与信息学部 · 学生工作","https://eie.xjtu.edu.cn/dzxxxb/xbxw1/xsgz.htm","志愿实践"],
    ["软件学院 · 创新实践","https://se.xjtu.edu.cn/rcpy/cxsj.htm","竞赛大创"],
    ["文明网 · 通知公告","https://wmw.xjtu.edu.cn/zl1/tzgg.htm","志愿实践"],
    ["体育学院 · 学生活动","https://tyzx.xjtu.edu.cn/xsgz/xghd.htm","志愿实践"],
    ["西部计划 · 通知公告","https://xibu.youth.cn/tzgg/","志愿实践"],
    ["崇实书院 · 团委","https://cssy.xjtu.edu.cn/sytj/tw.htm","志愿实践"]]
EXPANDED=tuple('22 25 26 27 28 29 41 46 48 61 71 72 74 89 118 131 139 144 146 147 148 150 152 156 157 158 160 161 163 164 166 172 173 176 177 179 180 182 184 195 220 238 286 287 289 293 296 297'.split())
FIRST=FIRST+EXPANDED
ALIAS = {'dean.xjtu.edu.cn': 'jwc.xjtu.edu.cn','due.xjtu.edu.cn':'jwc.xjtu.edu.cn'}
KNOWN = {s.url: s for s in legacy.SOURCES}
LOCKS = defaultdict(Lock)
LAST = defaultdict(float)

def catalogue():
    rows = json.loads((ROOT / "channels.json").read_text('utf-8'))['渠道']
    result = {}
    for i, row in enumerate(rows):
        url = row['入口或指引']
        mode = row['建议用途']
        eligible = (mode in ('公开栏目', '首批推荐', '访问待核', '校外参考')
                    and url.startswith('https://') and '校内系统' not in row['访问方式'])
        result[str(i)] = dict(id=str(i), name=row['名称'], url=url, group=row['分类'],
            desc=row['主要信息'], access=row['访问方式'], mode=mode, note=row['核验说明'],
            can=eligible, template='就业日历' if i==125 else '公开列表')
    for n, name, url, template in [('284','教务处奖项申报',AWARDS,'公开列表'),
                                     ('285','蓝桥杯个人赛 · 主办方',OFFICIAL,'固定详情')]:
        result[n] = dict(id=n, name=name, url=url, template=template, group='竞赛大创',
                         desc='竞赛与选拔通知' if n=='284' else '蓝桥杯个人赛赛程、报名方式',
                         access='公开网页', mode='补充来源', note='单独核验',can=True)
    for n,(name,url,group) in enumerate(EXTRA_COLUMNS,286):
        result[str(n)] = dict(id=str(n),name=name,url=url,group=group,desc=name+'公开信息',access='公开网页',mode='补充来源',template='公开列表',note='按公开栏目核对，招募与活动报道分开，证明以原文为准',can=True)
    return result

BASE = catalogue()
HOSTS = {urlsplit(s['url']).hostname for s in BASE.values() if s['can']} | set(ALIAS)
class PublicAccessError(ValueError):
    """An access boundary, distinct from an incomplete or temporarily unavailable page."""

def safe(url:str, origin:str='') -> str:
    parts = urlsplit(url)
    h = parts.hostname or ''
    if (parts.scheme not in ('http','https') or h not in HOSTS or parts.netloc.lower()!=h
        or any(x in url for x in ('\\','\r','\n','\t'))):
        raise PublicAccessError('链接超出登记的公开站点')
    if origin:
        original = urlsplit(origin).hostname
        if not (h==original or h.endswith('.xjtu.edu.cn') and original and original.endswith('.xjtu.edu.cn')):
            raise PublicAccessError('已停在跨站链接，请手动核验')
    if re.search(r'/(?:login|cas|authserver|logout|delete)(?:[./]|$)',parts.path,re.I):
        raise PublicAccessError('已停在非公开入口')
    return urlunsplit(('https',h,parts.path or '/',parts.query,''))

def canonical(url):
    u = urlsplit(url)
    return urlunsplit((u.scheme,ALIAS.get(u.netloc,u.netloc),u.path,u.query,''))

class PublicRedirect(HTTPRedirectHandler):
    max_redirections = 3
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, safe(newurl,req.full_url))

def load(url):
    url = safe(url)
    host = urlsplit(url).hostname
    with LOCKS[host]:
        time.sleep(max(0, LAST[host]+0.45-time.monotonic()))
        LAST[host]=time.monotonic()
        with build_opener(PublicRedirect()).open(Request(url,headers={
            'User-Agent':'Mozilla/5.0 (compatible; CampusNotices/1.0; public notice reader)',
            'Accept':'text/html, application/xhtml+xml'}),timeout=9) as resp:
            if resp.headers.get_content_type() not in ('text/html','application/xhtml+xml'):
                raise ValueError('不是可读网页')
            data=resp.read(3000001)
            if len(data)>3000000:
                raise ValueError('原文超过 3 MB')
            final = safe(resp.url,url)
    try:
        body = data.decode('utf-8-sig')
    except UnicodeError:
        body = data.decode('gb18030','replace')
    page=html.fromstring(body)
    if page.xpath("//input[@type='password']") and not page.xpath("//a[contains(@href,'info/')]"):
        raise PublicAccessError('仅提供登录入口')
    if page.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' cont403 ')]"):
        raise PublicAccessError('原文限制访问，请在校方页面核实')
    return page,final

def links(page,url):
    result={}
    nexturl=''
    for node in page.xpath('//a[@href or @onclick]'):
        target=node.get('href','').strip()
        if 'zxgg_index' in url:
            m = re.search(r"gotodetail\('([^']+)'\)",node.get('onclick',''))
            if not m: continue
            target='/zxgg_infonew.jsp?'+urlencode({'processInsId':m[1]})
        if not target or target.startswith(('#','javascript:', 'mailto:')):
            continue
        try:
            href=safe(urljoin(url,target),url)
            path=urlsplit(href).path
        except ValueError:
            continue
        title=legacy.clean(node.get('title') or node.text_content())
        if title in ('下页','下一页','下一頁','Next','>','下一页>') and urlsplit(url).hostname==urlsplit(href).hostname:
            nexturl = href
            continue
        if '/lecturer/' in path: continue
        day=legacy.list_day(node)
        if not (legacy.ARTICLE_PATH.search(path) or re.search(r'/(?:zxgg_infonew\.jsp|(?:detail|article|news)/[\w.-]+|[\d_-]{4,}\.s?html?)$',path,re.I)
                or day and re.search(r'(\d+\.s?html?|\.jsp|\.aspx?|\.php|/\d+)$',path,re.I)):
            continue
        title=re.sub(r'^\s*[\[【][^\]】]{1,12}[\]】]\s*|\s*20\d\d[-/.]\d\d[-/.]\d\d\s*$','',title)
        if len(title)<7 or title.lower().startswith('http') or re.search(r'中标|招标|采购|遴选供应商|同志任职',title):
            continue
        item=dict(url=href,title=title[:240],date=day)
        if '/lecturenotice/' in path:
            row=node.getparent()
            if row is not None and row.getparent() is not None:
                row=row.getparent()
                if len(row.xpath('.//a[contains(@href,"lecturenotice/")]'))==1:
                    item['event']=legacy.pick_date(row.text_content())
        result.setdefault(canonical(href),item)
    return list(result.values()),nexturl

def article(doc,page,final,*,images=True):
    if images:
        from radar_covers import extract_images
    else:
        # The public worker needs only the presence of a possible poster.
        def extract_images(node, origin):
            return bool(node.xpath('.//img[@src]'))
    import radar_facts
    radar_facts.drop_layout(page)
    for el in page.xpath('//script|//style|//noscript|//nav|//footer'):
        el.drop_tree()
    if '/lecturenotice/' in final and urlsplit(final).hostname=='meeting.xjtu.edu.cn':
        # The site renders a different .content element for each named field.
        # Selecting the first one reads only the lecture title or speaker.
        nodes=page.xpath("//*[@id='main']//*[contains(concat(' ',normalize-space(@class),' '),' article ')]")
        for node in nodes:
            lines=legacy.body_lines(node)
            if not lines:continue
            text='\n'.join(lines)[:36000]
            m=re.search(r'(?:讲座时间|报告时间|时间)[：:\s]+(20\d\d[年.\-/]\d\d?[月.\-/]\d\d?日?)',text)
            if not m:continue
            ident=node.xpath(".//span[contains(concat(' ',normalize-space(@class),' '),' subtit ')]")
            if ident:doc['title']=legacy.clean(ident[0].text_content())[:240]
            if len(text)<30 or re.search('访问过于频繁|请完成验证码|请先登录后查看',text[:180]):continue
            doc.update(body=text,files=legacy.attachments(node,final),url=final,event=legacy.pick_date(m[1]))
            doc['pictures']=extract_images(node,final)
            return doc
    if doc['url']==OFFICIAL:
        selectors=('//main','//body')
    else:
        selectors=legacy.DETAIL_SELECTORS+(
            "//*[contains(@class,'article-content') or @id='content' or contains(@class,'TRS_Editor') or contains(@class,'TRS_UEDITOR') or @id='articleText' or @class='wp_articlecontent']",
            "//form[@name='_newscontent_fromname']","//main")
    raw=page.xpath("//form[@name='_newscontent_fromname']//h1 | //span[@class='noa_title'] | //h2[@class='headline'] | //*[contains(@class,'cont-tit')]/h3 | //meta[@property='og:title']/@content")
    if raw:
        name=legacy.clean(raw[0] if isinstance(raw[0],str) else raw[0].text_content())
        if len(name)>=7: doc['title']=name[:240]
    if not doc.get('date'):
        for txt in page.xpath("//meta[@property='article:published_time']/@content | //*[contains(text(),'发布日期') or contains(text(),'发布于') or contains(text(),'发布时间')]/text()"):
            if day:=legacy.pick_date(txt):
                doc['date']=day
                break
    for sel in selectors:
        for body in page.xpath(sel):
            lines=legacy.body_lines(body)
            if len(''.join(lines))<22: continue
            text='\n'.join(lines)[:36000]
            if re.search(r'访问过于频繁|请完成验证码|请先登录后查看',text[:180]): continue
            if '/lecturenotice/' in final:
                head=page.xpath("//*[@id='main']//h3[@class='title']/text()")
                if head: doc['title']=legacy.clean(head[0])
                for i,line in enumerate(lines):
                    if line.startswith(('讲座时间','报告时间','时间')):
                        doc['event']=legacy.pick_date(' '.join(lines[i:i+2]))
                        break
            if not doc.get('date'):
                found=re.search(r'日期[：:]\s*(\d{4}-\d+-\d+)',text[:160])
                if found: doc['date']=legacy.pick_date(found.group(1))
            if '下一条：' in text and len(text.split('下一条：')[0].split('上一条：')[0])<120: continue
            text=re.split(r'(?:\n|^)\s*(?:上一条|下一条|上一篇|下一篇)[：:]|(?:\n|^)【打印本页】',text)[0].strip()
            if len(text)<22:continue
            text=radar_facts.core(text)
            if len(text)<22:continue
            doc.update(body=text,files=legacy.attachments(body,final),url=final)
            doc['pictures']=extract_images(body,final)
            return doc
    return doc

def fetch_detail(doc,*,images=True):
    if 'job.xjtu.edu.cn/' in doc['url']:
        raw=dict(doc,details=[],attachments=[])
        legacy.read_job(raw)
        return dict(doc,body='\n'.join(raw['details'])[:36000],files=raw['attachments'])
    return article(doc,*load(doc['url']),images=images)

def scan(source, today, deep=False, previous=None, preview=False):
    """Discover candidates only via listing links. Return the actual routes traversed."""
    url=source['url']
    if source['template']=='就业日历':
        jobs=legacy.list_jobs(KNOWN[url],10)
        return [dict(url=j['url'],title=j['title'],date='',body='\n'.join(j['details']),
                     event=j.get('eventDate','')) for j in jobs],[url],False
    if source['template']=='固定详情':
        return [dict(url=url,title=source['name'],date='')],[url],False
    result={}
    pages=[]
    before=(date.fromisoformat(today)-timedelta(days=90)).isoformat()
    capped=False
    while url and url not in pages and len(pages)<(1 if preview else 5):
        page,final=load(url)
        batch,nexturl=links(page,final)
        if not batch:
            if not pages: raise ValueError('未识别到公开通知列表，可能需要登录或单独适配')
            capped=True
            break
        pages.append(url)
        for doc in batch[:35]:
            doc['page']=url
            result.setdefault(canonical(doc['url']),doc)
        dates = [d['date'] for d in batch if d['date']]
        if not deep and (not previous or any(canonical(d['url']) in previous for d in batch)):
            break
        if len(dates)>=3 and all(d < before for d in dates[-3:]): break
        url=nexturl
        if url and len(pages)>=5: capped=True
    return list(result.values()),pages,capped

def issue(e):
    if isinstance(e,HTTPError): return f'站点返回 HTTP {e.code}'
    if type(e) is ValueError or isinstance(e,PublicAccessError): return str(e)[:65]
    return '网络或页面暂不可用'

if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    def check(k):
        try:
            docs,pages,cap=scan(BASE[k],date.today().isoformat(),deep=k in ('3','284'))
            print(k,len(docs),[p.split('/')[-1] for p in pages],flush=True)
            for d in [d for d in docs if re.search('腾飞杯|蓝桥杯|攀登计划',d['title'])][:2] or docs[:1]:
                full=fetch_detail(d)
                print(k,d['title'],d.get('page'), len(full.get('body','')),full.get('body','')[:80],flush=True)
        except Exception as e: print(k,issue(e),flush=True)
    with ThreadPoolExecutor(4) as pool: list(pool.map(check,CORE))
