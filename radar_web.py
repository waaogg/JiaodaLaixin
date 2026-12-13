"""Public discovery tools. No browser session, campus account or chat model credentials."""
from __future__ import annotations

import base64
from datetime import date, datetime, timedelta, timezone
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
import time
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit

from lxml import html, etree
import radar_sources as src

_GUIDES = json.loads(Path(__file__).with_name('guides_public.json').read_text('utf8'))
_EXTERNAL = {urlsplit(s['url']).hostname for s in src.BASE.values()
             if s['mode']=='校外参考' and 'saikr.com' not in s['url']} | {'www.chsi.com.cn'}
_TEACHING = 'https://jwc.xjtu.edu.cn/search.jsp?wbtreeid=1023'
_ENGINE = 'https://www.so.com/s'
_BING_RSS = 'https://www.bing.com/search?format=rss&q='
_DS = 'https://api.deepseek.com/v1/tools/search'
_UA = 'Mozilla/5.0 (compatible; CampusNotices/1.0; public notice reader)'
_READABLE = re.compile(r'^[a-z0-9-]+(?:\.[a-z0-9-]+)+$')
_BAD_ROUTE = re.compile(r'(^|[/?&._=-])(authserver|cas|login|logout|oauth2?|sso|admin|user|token|private|reset|register|delete|remove|submit|upload|update|edit|redirect|api|system|mail|vpn|auth|pay)(?=$|[/?&._=-])', re.I)


def guides():
    """Time-bounded, reviewed summaries. Never claim a live DOM read."""
    import radar_store as st
    today=st.day()
    return [dict(g,official=True,mode='local',files=[],visited=[],summary=g['body'][:100])
            for g in _GUIDES if g.get('validFrom','')<=today<=min(g.get('validUntil','9999'),g.get('reviewBy','9999'))]


def _public_url(url):
    if not isinstance(url,str) or len(url)>1200 or re.search(r'[\s\\\x00-\x1f\x7f]',url):
        return ''
    try:
        p=urlsplit(url)
    except ValueError:
        return ''
    host=p.hostname or ''
    if (p.scheme not in ('http','https') or p.netloc.lower()!=host or
            not _READABLE.fullmatch(host) or not re.search(r'\.[a-z]{2,}$',host)):
        return ''
    path=unquote(p.path)
    if ('..' in path or '\\' in path or '%' in path or '//' in path or
            re.search(r'[\x00-\x1f\x7f?#]',path) or host.endswith(('.local','.localhost','.internal'))):
        return ''
    return urlunsplit(('https',host,quote(path or '/',safe='/-._~'),p.query,''))


def is_official(url):
    """Return whether the candidate may be read. DNS is also checked at connection time."""
    url=_public_url(url)
    if not url:
        return False
    p=urlsplit(url)
    h=p.hostname
    if not (h=='xjtu.edu.cn' or h.endswith('.xjtu.edu.cn') or h in _EXTERNAL):
        return False
    if _BAD_ROUTE.search(h+p.path) or h.startswith(('webvpn.', 'ids.', 'id.', 'jwxt.', 'ehall.', 'ywtb.')):
        return False
    if p.query:
        if h=='www.lib.xjtu.edu.cn' and any(g['url']==url and g.get('browserSnapshot') for g in guides()):return True
        args=parse_qsl(p.query,keep_blank_values=True)
        if h=='tuanwei.xjtu.edu.cn' and p.path=='/catalog':
            args=[(k,v) for k,v in args if k!='name' or not re.fullmatch(r'[\u3400-\u9fff]{1,24}',v)]
        if not args or any(k not in {'id','wbtreeid','processInsId','urltype','type','page','newsid','articleId'}
                           or not re.fullmatch(r'[a-zA-Z0-9._-]{1,80}',v) for k,v in args):
            return False
    return True


class _PublicHTTPS(http.client.HTTPSConnection):
    """Pin a public DNS answer before connecting, retaining TLS hostname verification."""
    def connect(self):
        records=socket.getaddrinfo(self.host,443,type=socket.SOCK_STREAM)
        for _,_,_,_,sa in records:
            addr=ipaddress.ip_address(sa[0])
            if getattr(addr,'ipv4_mapped',None):
                addr=addr.ipv4_mapped
            if not addr.is_global or addr.is_multicast or addr.is_loopback:
                raise ValueError('已拒绝非公开网络地址')
        for family,kind,proto,_,sa in sorted(records,key=lambda r:r[0]!=socket.AF_INET)[:2]:
            s=socket.socket(family,kind,proto)
            s.settimeout(self.timeout)
            try:
                s.connect(sa)
                self.sock=self._context.wrap_socket(s,server_hostname=self.host)
                return
            except ssl.SSLError:
                s.close()
                raise
            except OSError:
                s.close()
        raise OSError('无法访问公开网页')


def _request(url,visited,*,body=None,kind='official',image=False):
    if os.getenv('CAMPUS_OFFLINE')=='1':
        raise ValueError('处于离线模式')
    for _ in range(3):
        if kind=='official':
            if not is_official(url) or not url.startswith('https://'):
                raise ValueError('链接未通过公开来源检查')
            url=_public_url(url)
        host=urlsplit(url).hostname
        headers={'User-Agent':_UA,'Accept-Language':'zh-CN,zh;q=0.9','Accept-Encoding':'identity'}
        if kind=='paid':
            if url!=_DS or not _paid():
                raise ValueError('未启用独立搜索')
            headers.update({'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY'],
                            'Content-Type':'application/json'})
        elif kind=='campus':
            if url!=_TEACHING:
                raise ValueError('无效的搜索地址')
            headers['Content-Type']='application/x-www-form-urlencoded'
        elif kind=='public' and not url.startswith(_ENGINE+'?q='):
            raise ValueError('无效的检索入口')
        elif kind=='rss' and not url.startswith(_BING_RSS):
            raise ValueError('无效的检索入口')
        elif kind=='official' and body is not None:
            raise ValueError('只能读取公开页面')
        if kind=='rss':
            headers.pop('Accept-Language',None)
        p=urlsplit(url)
        with src.LOCKS[host]:
            time.sleep(max(0,src.LAST[host]+0.5-time.monotonic()))
            src.LAST[host]=time.monotonic()
            con=_PublicHTTPS(host,timeout=5)
            try:
                visited.append(url.split('?')[0] if kind in ('public','rss','paid') else url)
                con.request('POST' if body else 'GET',p.path+('?' + p.query if p.query else ''),body,headers)
                resp=con.getresponse()
                if 300<=resp.status<400:
                    new=urljoin(url,resp.getheader('Location') or '')
                    if kind!='official' or new==url or not new.startswith('https://') or urlsplit(new).hostname!=host:
                        raise ValueError('跳转需要核实，已停止访问')
                    url=new
                    continue
                if resp.status!=200:
                    raise ValueError('服务返回 HTTP '+str(resp.status))
                mime=resp.headers.get_content_type()
                if image and mime not in ('image/png','image/jpeg'):
                    raise ValueError('流程图格式变更')
                if kind=='rss' and mime not in ('application/rss+xml','application/xml','text/xml'):
                    raise ValueError('未返回 RSS 检索结果')
                if not image and kind not in ('paid','rss') and mime not in ('text/html','application/xhtml+xml'):
                    raise ValueError('未读到公开 HTML 原文')
                b=resp.read(3_000_001)
                if len(b)>3_000_000:
                    raise ValueError('公开原文过大')
                return b,url
            finally:
                con.close()
    raise ValueError('重定向次数过多')


def _page(b):
    try:
        text=b.decode('utf-8-sig')
    except UnicodeDecodeError:
        text=b.decode('gb18030','replace')
    try:
        p=html.fromstring(re.sub(r'^\s*<\?xml[^>]*\?>','',text))
    except (ValueError,etree.ParserError):
        raise ValueError('无法读取网页') from None
    if p.xpath('//input[@type="password"]') or re.search(
            '登录认证|统一身份认证系统|请输入验证码|访问过于频繁|人机验证|安全验证',p.findtext('.//title') or ''):
        raise ValueError('该入口需要登录或验证')
    return p


def _label(s):
    return re.sub(r'\s+',' ',str(s or '')).strip()


def read(url: str):
    """Read a confirmed public address, preserving provenance for guide summaries."""
    if not is_official(url):
        raise ValueError('仅能读取通过核验的官方公开链接')
    url=_public_url(url)
    guide=next((g for g in guides() if g['url']==url),None)
    visited=[]
    if guide and (guide.get('browserSnapshot') or os.getenv('CAMPUS_OFFLINE')=='1'):
        return guide
    try:
        data,final=_request(url,visited)
        p=_page(data)
        if guide and guide.get('image'):
            # A modified guide must be reviewed again, even if the public URL didn't change.
            imgs={urljoin(final,u) for u in p.xpath('//img/@src')}
            if guide['image'] not in imgs:
                raise ValueError('官网流程图已更改，旧摘要停止使用，请查原图')
            raw,_=_request(guide['image'],visited,image=True)
            if hashlib.sha256(raw).hexdigest()!=guide['sha256']:
                raise ValueError('流程图内容不一致，旧摘要停止使用，请重新核对')
            return dict(guide,mode='live',visited=visited,note='官网流程图与已核对的摘要版本一致')
        title=_label(p.findtext('.//title'))[:200]
        d=src.article(dict(title=title,url=final,date=''),p,final)
        if not d.get('body'):
            for el in p.xpath('//article|//*[@id="vsb_content" or @class="content" or @id="content"]'):
                lines=[_label(i.text_content()) for i in el.xpath('.//p|.//li')]
                if len(''.join(lines))>=30:
                    d['body']='\n'.join(dict.fromkeys(x for x in lines if x))[:36000]
                    break
        if not d.get('body') or not d['title']:
            raise ValueError('未识别到可核验的公开正文，请查看原页')
        d.update(mode='live',official=True,visited=visited)
        d.setdefault('files',[])
        return d
    except (OSError,http.client.HTTPException,ValueError) as e:
        if isinstance(e,ValueError):
            raise
        raise ValueError('暂时无法读取官方页面') from None

def _keywords(query):
    q=re.sub(r'https?://\S+|\S+@\S+|(?:\+?\d[\s.-]?){6,}|(?:学号|住址|姓名|手机号|微信|QQ|身份证|密码|密钥|我叫|我是)[是：: ]*[^，,。！？\s]{1,32}', ' ', str(query)[:320], flags=re.I)
    q=re.sub(r'(?:宿舍|公寓|楼栋)\s*[A-Za-z0-9-]+|[A-Za-z0-9_-]{19,}',' ',q)
    q=re.sub(r'[^\u3400-\u9fff\w -]',' ',q)
    return _label(re.sub('帮我看看|帮我查一下|请问|怎么|如何|有没有|什么时候|我想|谢谢',' ',q))[:110]


_ROUTES = [
    ('校园卡|补卡|一卡通', '校园卡 一卡通 补卡'),
    ('校园网|宿舍网|断网|网络维护', '校园网 停网 断网 网络维护 网信中心'),
    ('停水|停电|供暖|停暖', '停水 停电 供暖 停暖 能源服务 水电暖'),
    ('讲座|讲堂|报告会', '讲座 演讲 讲堂 论坛 报告会 学术资源平台'),
    ('演出|演唱会|音乐会|文艺', '文明网 演出 戏剧 音乐会 文艺 汇演'),
    ('学籍|成绩单|毕业证', '学籍 成绩单 毕业证 学生综合业务'),
    ('图书馆|座位预约|借书', '图书馆 分馆 读者服务'),
    ('缓考|补考', '缓考 补考 课程考试'),
    ('校车|班车','校车 班车 通勤'),
    ('公益|志愿活动|志愿服务','公益 志愿 招募 支教 无偿献血 团学快讯'),
    ('活动|社团|志愿服务','活动 报名 讲座 招募 社团 团学快讯 演出 讲座预告 志愿服务'),
]
_ACTIVITY=re.compile('活动|音乐会|讲座|演出|讲堂|志愿|社团|报告会')
_REPORT=re.compile('举办了|顺利|成功举办|圆满|纪实|支部|学习贯彻|活动总结|主题党日|回顾|开展了|召开|公示|名单|签约|评选活动|卫生月|先进单位|合辑|合集')


def _topics(q):
    # Campus and date affect applicability, but are not evidence of the topic itself.
    for pattern,words in _ROUTES:
        match=re.search(pattern,q)
        if match:
            return list(dict.fromkeys([match[0],*words.split()]))
    stripped=re.sub(r'兴庆|雁塔|曲江|创新港|校区|周末|本周|周六|周日|本月|今天|明天|新手|零基础|免费|怎么|办理|申请|流程|指南',' ',q)
    q=stripped if stripped.strip() else q
    result=[]
    for word in re.findall(r'[\u3400-\u9fff]{2,}|[a-zA-Z0-9]{2,}',q.lower()):
        if word in ('西安交通大学','西安交大','交大','西交','xjtu'):
            continue
        result.append(word)
        if len(word)>2:
            result.extend(word[i:i+2] for i in range(len(word)-1))
    return list(dict.fromkeys(x for x in result if x not in ('西安','交通','大学','交大','西交','通知','关于','校园')))


def _score(text,topics):
    return sum(min(len(t),8) for t in topics if t in text.lower())


def _hit(title,url,summary=''):
    url=_public_url(url)
    title=_label(title)
    if not url or not title:
        return None
    return dict(title=title[:180],url=url,official=is_official(url),summary=_label(summary)[:280])


def _rank(rows,q,limit):
    terms=_topics(q)
    today=datetime.now(timezone(timedelta(hours=8))).date()
    campus=next((x for x in ('兴庆','雁塔','创新港','曲江') if x in q),'')
    active=bool(_ACTIVITY.search(q) and not re.search('往届|往年|历届|去年|回顾|回放',q))
    weekend='周末' in q and '不限周末' not in q
    def rank(x):
        intent=0
        if active:
            if campus and campus in x['summary']+x['title']:
                intent+=20
            if x.get('event'):
                intent+=16
                if '周末' in q and date.fromisoformat(x['event']).weekday()>=5:
                    intent+=25
            if re.search('招募|报名|预告|开放|讲座',x['title']):
                intent+=6
        exact=sum(len(t)*6 for t in terms if t in q and t in x['title'])
        detail=20 if x['url'] not in directory else 0
        level=35 if re.search('研究生|硕士|博士|研[一二三]',q) and '研究生' in x['title'] else 0
        return intent+exact+detail+level+3*_score(x['title'],terms)+_score(x['summary'],terms)
    directory={r['url'] for r in src.BASE.values()}
    dated={row['url'] for row in rows if row and row.get('event')}
    hits={}
    for row in rows:
        if not row:
            continue
        if row['url'] in dated and not row.get('event'):
            continue
        if active and (_REPORT.search(row['title']) or re.search('/lecturevideo/|/lecturer/',row['url'])):
            continue
        if active and row.get('event') and (row['event']<today.isoformat() or
                campus and not re.search('不限|跨校区',q) and row.get('place') and campus not in row['place']):
            continue
        if active and row.get('event') and weekend:
            day=date.fromisoformat(row['event'])
            if day.weekday()<5:
                continue
            if re.search('这周末|本周末|下周末|这个周末',q):
                end=today+timedelta(days=6-today.weekday()+(7 if '下周末' in q else 0))
                if not end-timedelta(days=1)<=day<=end:
                    continue
        if not terms or _score(row['title']+' '+row['summary'],terms)>0:
            hits.setdefault(src.canonical(row['url']),row)
    return sorted(hits.values(),key=lambda r:(r['official'],rank(r)),reverse=True)[:max(1,min(10,limit))]


def _campus_results(p,base,terms):
    rows=[]
    if '讲座' in terms:
        for a in p.xpath('//tr//a[contains(@href,"/lecturenotice/")]')[:40]:
            cells=[_label(c.text_content()) for c in a.xpath('ancestor::tr[1]/td')]
            if len(cells)<6:
                continue
            try:
                day=date.fromisoformat(cells[3]).isoformat()
            except ValueError:
                continue
            hit=_hit('讲座预告 · '+(a.get('title') or cells[0]),urljoin(base,a.get('href')),
                     '学术资源平台讲座预告 · '+day+' '+cells[5])
            if hit and hit['official']:
                rows.append(dict(hit,event=day,place=cells[5]))
    extracted={x['url'] for x in rows}
    rows.extend(_hit(r['title'],r['url']) for r in src.links(p,base)[0] if
          is_official(r['url']) and _score(r['title'],terms) and r['url'] not in extracted)
    for a in p.xpath('//a[@href]')[:500]:
        name=_label(a.get('title') or a.text_content())
        if len(name)<4 or not _score(name,terms):
            continue
        try:
            dest=_public_url(urljoin(base,a.get('href','')))
        except ValueError:
            continue
        if dest in extracted or not is_official(dest) or not re.search(r'/(?:info/|[^/]+\.s?html?$|[^/]+\.jsp|passage\?)',urlsplit(dest).path,re.I):
            continue
        rows.append(_hit(name,dest))
    return rows


def discover(query: str, limit: int=5):
    """Find previously unseen notices via the university's own search and directory links."""
    q=_keywords(query)
    terms=_topics(q)
    rows=[_hit(g['title'],g['url'],g['body']) for g in guides() if _score(g['title'],terms)]
    roots=[r for r in src.BASE.values() if (r['can'] or r['mode']=='导航与指南')
           and is_official(r['url']) and urlsplit(r['url']).hostname.endswith('.xjtu.edu.cn')]
    def score(s):
        return 5*_score(s['name'],terms)+_score(s['desc'],terms)+int(s['mode']=='导航与指南')+sum(
            len(t)*8 for t in terms if t in q and t in s['name'])
    roots=sorted([r for r in roots if score(r)>1],key=score,reverse=True)
    visited=[]
    live=False
    note=[]
    if q and terms and os.getenv('CAMPUS_OFFLINE')!='1':
        probes=[]
        if re.search('缓考|补考|考试|四六级|选课|教务|修读|成绩|学分|专业|学籍|转学|教学|课程|竞赛|学位|毕业',q):
            term=re.sub(r'西安交通大学|西安交大|西交|交大','',q).strip()
            payload=urlencode(dict(lucenenewssearchkey=base64.b64encode(term.encode()),
                                    _lucenesearchtype=1,searchScope=0,showkeycode=term,
                                    _w_v_l_s_n_s_kstype=1)).encode()
            probes.append((_TEACHING,payload))
        probes.extend((r['url'],None) for r in roots[:2])
        for url,body in probes[:2]:
            try:
                data,final=_request(url,visited,kind='campus' if body else 'official',body=body)
                rows.extend(_campus_results(_page(data),final,terms))
                live=True
            except (OSError,http.client.HTTPException,ValueError):
                note.append(urlsplit(url).hostname+' 暂未读到')
    rows.extend(_hit(r['name'],r['url'],r['desc']) for r in roots[:3])
    ranked=_rank(rows,q,limit)
    if not ranked:
        note.append('现有官网目录未找到明确匹配')
    elif not live:
        note.append('仅检索本地登记的指南与目录，未核对实时网页')
    return dict(rows=ranked,visited=visited,provider='交大官网与指南',note='；'.join(note),
                mode='live' if live else 'local' if ranked or not visited else 'error')


def _paid():
    key=os.getenv('DEEPSEEK_API_KEY','').strip()
    return os.getenv('CAMPUS_PAID_SEARCH')=='1' and bool(key) and key!=os.getenv('OPENCODE_GO_API_KEY')


def _public_search(q,visited):
    data,_=_request(_ENGINE+'?q='+quote(q),visited,kind='public')
    p=_page(data)
    rows=[]
    for a in p.xpath('//h3//a[@data-mdurl]'):
        # Follow only explicitly listed originals, never a search-engine tracking redirect.
        snippet=' '.join(a.xpath('ancestor::li[1]//p[contains(@class,"res-desc")]//text()'))
        rows.append(_hit(a.text_content(),a.get('data-mdurl'),snippet))
    if not rows and not p.xpath('//h3'):
        raise ValueError('公开搜索暂时未返回可核对结果')
    return rows


def _deepseek(q,limit,visited):
    body=json.dumps({'query':q,'count':limit,'need_content':False},ensure_ascii=False).encode('utf8')
    raw,_=_request(_DS,visited,kind='paid',body=body)
    obj=json.loads(raw)
    if not isinstance(obj,dict) or not isinstance(obj.get('results'),list):
        raise ValueError('搜索返回格式异常')
    return [_hit(x.get('title'),x.get('url'),x.get('snippet') or x.get('summary'))
            for x in obj['results'] if isinstance(x,dict)]


def _bing_search(q,visited):
    raw,_=_request(_BING_RSS+quote(q),visited,kind='rss')
    parser=etree.XMLParser(resolve_entities=False,load_dtd=False,no_network=True)
    try:
        feed=etree.fromstring(raw,parser)
    except etree.XMLSyntaxError:
        raise ValueError('RSS 检索格式无效') from None
    if feed.tag!='rss' or feed.find('channel') is None:
        raise ValueError('RSS 检索缺少结果列表')
    return [_hit(item.findtext('title'),item.findtext('link'),item.findtext('description'))
            for item in feed.findall('channel/item')[:20]]


def search(query: str, limit: int=5):
    """Find public leads. No snippets constitute verified evidence. Paid search is opt-in."""
    q=_keywords(query)
    visited=[]
    if os.getenv('CAMPUS_OFFLINE')=='1' or not q:
        return dict(rows=[],provider='公开搜索',mode='local',visited=[],note='离线或没有可发送的公开关键词，未联网')
    key=q if re.search('交大|xjtu|全国|西交|主办方|官网|教育部',q,re.I) else '西安交通大学 '+q
    provider='360 公开检索'
    rows=[]
    note=[]
    failed=True
    if _paid():
        provider='DeepSeek Search'
        try:
            rows=_deepseek(key,max(1,min(limit,10)),visited)
            failed=False
        except (ValueError,OSError,http.client.HTTPException):
            note.append('独立搜索未完成，尝试公开检索')
            provider+=' → 360 公开检索'
    if failed:
        try:
            rows=_public_search(key,visited)
            failed=False
        except (ValueError,OSError,http.client.HTTPException):
            provider+=' → Bing RSS'
            try:
                rows=_bing_search(key,visited)
                failed=False
            except (ValueError,OSError,http.client.HTTPException):
                note.append('公开搜索暂不可用，请核对校方信息源')
    ranked=_rank(rows,q,limit)
    if not ranked and not _paid():
        campus=discover(q,limit=limit)
        if campus['rows']:
            provider+=' → 交大官网'
            visited=list(dict.fromkeys([*visited,*campus['visited']]))
            ranked=campus['rows']
            failed=failed and campus['mode']!='live'
            note=['公开搜索未找到匹配，已补查校方信息源']
    if not failed:
        note.append('结果仅作线索，须回源核对' if ranked else '未检索到匹配的公开线索')
    return dict(rows=ranked,visited=visited,provider=provider,mode='error' if failed else 'live',note='；'.join(note))
