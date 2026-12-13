"""One shared, versioned cover per public notice. Never fetch media on a user request."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import time
from urllib.parse import urljoin,urlsplit
import radar_store as st

# The ID is the whole contract with the model. It cannot supply an image URL or CSS.
THEMES={
 'cyber':('网络与信息安全',r'网[络信安]*安全|信息安全|密码学|网数智安全|CTF\b|攻防赛|网络空间安全'),
 'math':('数学与建模',r'数学建模|数学竞赛|数学类|数模竞赛|数理|高等数学|MCM/ICM|统计建模'),
 'model':('三维建模',r'三维|3D|数字[化]*建模|工程制图|CAD\b|数字孪生|建筑设计'),
 'robot':('机器人与工程',r'机器人|智能车|机械设计|智能制造|机电|工程实践|工程训练|智能硬件|电子设计|芯片|集成电路'),
 'camera':('摄影与影像',r'摄影|影像|短视频|微电影|拍摄|摄像|影展|航拍'),
 'flight':('航空与无人机',r'无人机|飞行器|航空|航天|航模|航空模型|飞行大赛'),
 'music':('音乐与演出',r'歌手|唱歌|歌唱|歌咏|乐队|音乐|演唱|合唱|器乐|音乐剧|歌剧|戏剧|舞蹈|舞台|晚会|合奏|演出'),
 'read':('阅读与写作',r'读书|阅读|图书|征文|写作|书评|诗词|文学|朗诵|出版物|书展|书香'),
 'art':('艺术与设计',r'艺术|美术|设计大赛|文创|书法|绘画|画展|海报|创意设计|书画|插画|视觉传达|创作大赛'),
 'sport':('体育运动',r'体育|运动会|篮球|乒乓球|足球|羽毛球|排球|网球|田径|健身|跑步|乐跑|游泳|马拉松|拔河|骑行|登山'),
 'practice':('社会实践',r'社会实践|返家乡|三下乡|支教|调研团|实践团|社会调查|研学|乡村振兴|乡村发展'),
 'volunteer':('志愿公益',r'志愿|义工|公益|献血|募捐|爱心|义卖|关爱|招募服务队'),
 'exchange':('交流与留学',r'留学|访学|交换生|交换项目|海外|境外|出国|国际交流|国际组织|暑期学校|冬令营'),
 'award':('奖助资助',r'奖学金|助学|奖助|奖优|助困|困难补助|资助|勤工|评优|荣誉称号|助学贷款'),
 'career':('实习与就业',r'校招|招聘|宣讲|实习|就业|双选|用人单位|职业规划|上市公司|求职|就业创业|引才|选调生|人才引进'),
 'ai':('人工智能与黑客松',r'黑客松|人工智能|机器学习|深度学习|大模型|生成式|智能体|AIGC|(?<![a-z])AI(?![a-z])|hackathon'),
 'blue':('软件与编程',r'编程|软件|蓝桥杯|计算机|信息技术|程序设计|算法|开源|计算思维|代码|软件开发|数字技术'),
 'tf':('创新创业',r'创新创业|腾飞杯|挑战杯|互联网\+|创青春|创业|创新训练|创客|大创|创新实践|创新大赛'),
 'research':('科研与实验',r'科研|科学基金|研究计划|实验技能|实验室|课题|科技项目|基础研究|项目征集|科研项目|学术论文|创新研究'),
 'talk':('讲座论坛',r'讲座|研讨会|报告会|论坛|公开课|学术报告|沙龙|特邀报告|学术交流|讲堂|分享会|学术会议|培训'),
 'graduate':('升学深造',r'推免|招生|保研|硕士|博士|考研|入学考试|复试|升学|夏令营'),
 'language':('语言与辩论',r'英语|外语|演讲|辩论|翻译|外语|语种|语言|口语|配音|主持人'),
 'nature':('环保与自然',r'自然观察|环保|节能|生态|绿色|低碳|园艺|植物|环境保护|可持续'),
 'health':('健康与心理',r'心理|健康|急救|医疗|医学生|护理|生命科学'),
 'prize':('综合竞赛',r'比赛|竞赛|大赛|锦标赛|选拔赛|挑战赛|联赛|赛项|争霸赛|[一-龥]杯'),
 'campus':('校园文化',r'活动|招新|社团|嘉年华|开放日|文化节|体验营|文化交流|节日|招募|展览|迎新|庆典|校庆|巡游')
}
PATTERNS=[(k,re.compile(v[1],re.I)) for k,v in THEMES.items()]
PRIVATE=re.compile(r'公示|处分|奖惩|名单|个人信息|学号|身份证|通讯录|花名册|录取结果|资格审查结果|成绩排名|答辩公告表|拟推荐|拟录取|中标|采购|招标')
PLAIN=re.compile(r'停[课电水气网运暖]|临时关闭|断[网水电]|校车调整|关闭校园网|安全提示|放假安排|停考|调课|选课|缓考|补考|期末教学|考试安排|考试时间|教室调整|考试期间|防范|预警|取消|终止|作废|更正|缴费通知|教材征订|学籍|学位申请|值班|系统维护|报销|成绩查询|成绩复核|服务中断|四六级|四、六级|研究生课程')
EVENT=re.compile(r'招募|活动|竞赛|比赛|大赛|挑战赛|志愿|实习|宣讲|招聘|赛事|讲座|论坛|讲堂|演出|研讨|文化节|演讲|分享会|训练营|黑客松|公益|工作坊|开放日|展览|报名|招新|报告会|运动会|体验营|交流项目|摄影展|杯')
NO_IMAGE=re.compile(r'logo|sprite|icon|banner[-_]?(?:top|nav)|qrcode|二维码|扫码|微信|群号|报名表|示意流程|流程图|操作步骤|截图|头像|证件|地图|名片|学校标志|校徽|备案|小程序|联系方式|版权|禁止转载|仅供内部|个人照片|肖像|签名|[\/_-]qr[._-]',re.I)
SPEC=('补充可选字段 cover，严格从下列英文标识中选一个与每篇公开材料实质最相近的插画，忽略用户偏好。'
      '先看要提交的作品和活动目的，工具其次。航拍征集影像选 camera，飞行竞速选 flight，读书赛选 read，歌手赛选 music，普通办理和紧急通知选 plain。'
      '只输出标识，不要写链接、颜色或解释。可选项为 plain=纯文字，'+
      '，'.join(k+'='+v[0] for k,v in THEMES.items())+'。')
SCHEMA="""
CREATE TABLE IF NOT EXISTS cover_cards(
 id TEXT PRIMARY KEY, rev TEXT NOT NULL, theme TEXT NOT NULL, picked TEXT NOT NULL,
 variant INTEGER NOT NULL, candidates TEXT NOT NULL DEFAULT '[]', due TEXT NOT NULL DEFAULT '',
 tries INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT '', photo TEXT NOT NULL DEFAULT '',
 origin TEXT NOT NULL DEFAULT '', tint TEXT NOT NULL DEFAULT '', checked TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS covers_pending ON cover_cards(due) WHERE due<>'';
CREATE TABLE IF NOT EXISTS cover_media(
 hash TEXT PRIMARY KEY, tiny BLOB NOT NULL, full BLOB NOT NULL, ts TEXT NOT NULL);
"""
def key_for(title):
    # A date correction must not arbitrarily recolour an existing event.
    clean=re.sub(r'西安交通大学|关于|组织|举办|参加|开展|通知|延期|报名|工作|[「」“”\s，。：、,．]','',title)
    return int(st.key(clean)[:7],16)%3

def visual_work(title,body):
    return bool(re.search(r'征集.{0,10}(?:影像|照片|短片|视频)|(?:以|提交|拍摄).{0,6}(?:照片|短片|微电影).{0,12}(?:形式|提交|作品)',title+' '+body[:480])
                and not re.search('竞速|飞行挑战|飞行技能|飞行器设计',title))

def topic(title,body=''):
    if PRIVATE.search(title) or PLAIN.search(title):return 'plain'
    if visual_work(title,body):return 'camera'
    for key,rx in PATTERNS:
        if rx.search(title):return key
    if re.search('校内|校园|申报|项目|实践|计划|培训|课程|竞[赛技]|招募|招收|活动|选拔|组织|参加',title):
        for key,rx in PATTERNS:
            if rx.search(body[:420]):return key
    return 'plain'

def extract_images(node,origin):
    """Keep source hints only, no bytes, and no untrusted metadata in the public API."""
    import radar_web as web
    if not web.is_official(origin):return []
    found={}
    def add(raw,label,role):
        if not raw or len(found)>=7 or len(raw)>900 or NO_IMAGE.search(raw+' '+label):return
        try:
            url=web._public_url(urljoin(origin,raw.strip()))
            if not web.is_official(url):return
            if role=='image':
                if urlsplit(url).hostname!=urlsplit(origin).hostname:return
                if not re.search(r'\.(png|jpe?g)$',urlsplit(url).path,re.I):return
            elif not re.search('官网|大赛主页|赛事主页|官方网站|活动主页|官方发布|竞赛主页|主办方',label):return
            found[url]={'url':url,'hint':label[:90],'kind':role}
        except (ValueError,TypeError):return
    for im in node.xpath('.//img[@src or @data-src or @data-original]')[:25]:
        try:
            if any(0<int(im.get(k,'0').rstrip('px'))<140 for k in ['height','width']):continue
        except ValueError:pass
        add(im.get('data-src') or im.get('data-original') or im.get('src'),
            ' '.join(im.get(k,'') for k in ['alt','title','class']).strip(),'image')
    for link in node.xpath('.//a[@href]')[:60]:
        url=link.get('href','')
        add(url,' '.join(link.text_content().split())[:90],'image' if re.search(r'\.(?:jpe?g|png)$',url,re.I) else 'page')
    for meta in node.xpath('//meta[@property="og:image"]/@content')[:1]:add(meta,'','image')
    return list(found.values())

def eligible(doc):
    title=doc['title']
    if doc.get('owner') or PRIVATE.search(title) or PLAIN.search(title) or not doc.get('body'):return False
    if not EVENT.search(title) or re.search('已结束|回顾|圆满|名单|结果|获奖|评选公示|报道|成功举办|顺利举行|闭幕|总结|延期|变更|调整|暂停',title):return False
    if re.search(r'未经.{0,10}许可.{0,10}转载|禁止转载|严禁转载|不允许转载|仅限内部',doc['body'][:36000]):return False
    import radar_web as web
    return web.is_official(doc['url']) and doc['url'].startswith('https://')

def register(c,d,*,update=False):
    if d.get('owner'):return
    ident,rev=d['id'],d['rev']
    previous=c.execute('select * from cover_cards where id=?',(ident,)).fetchone()
    if previous and previous['rev']==rev and 'pictures' not in d:return
    theme=topic(d['title'],d.get('body',''))
    safe=eligible(d)
    candidates=st.dump((d.get('pictures') or [])[:7] if safe else [])
    same=previous and previous['rev']==rev
    if same and previous['candidates']==candidates:return
    variant=key_for(d['title'])
    by='automatic'
    if previous and previous['picked']=='manual' and not (PRIVATE.search(d['title']) or PLAIN.search(d['title'])):
        theme,by,variant=previous['theme'],'manual',previous['variant']
    elif same and previous['picked']=='ai':
        theme,by,variant=previous['theme'],'ai',previous['variant']
    if not d.get('body') and not same and previous:variant=previous['variant']
    due=st.now() if safe and by!='manual' else ''
    c.execute('insert or replace into cover_cards(id,rev,theme,picked,variant,candidates,due,status) values (?,?,?,?,?,?,?,?)',
              (ident,rev,theme,by,variant,candidates,due,'queued' if due else 'local'))
    if update:st.set_state(c,'changed',st.now())

def migrate(c):
    # A single indexed backfill also covers upgrades from releases without cover tables.
    for row in c.execute("""select d.id,d.rev,d.title,d.url,d.owner,substr(d.body,1,36000) body
       from docs d left join cover_cards k on d.id=k.id where d.owner='' and (k.id is null or d.rev<>k.rev)""").fetchall():
        register(c,dict(row))

def apply_model(c,doc,choice):
    if doc.get('owner') or not isinstance(choice,str) or choice not in {*THEMES,'plain'}:return False
    title=doc['title']
    if PRIVATE.search(title) or PLAIN.search(title):return False
    # Protect strong domain matches from an unrelated or generically labelled response.
    local=topic(title,doc.get('body',''))
    strong=[k for k,r in PATTERNS if k not in ('campus','prize','talk','graduate','tf','research','art') and r.search(title)]
    if visual_work(title,doc.get('body','')):strong=['camera']
    if strong and choice not in strong:return False
    if choice=='plain' and local!='plain' and EVENT.search(title):return False
    result=c.execute("""update cover_cards set theme=?,picked='ai'
        where id=? and rev=? and picked='automatic'""",(choice,doc['id'],doc['rev']))
    return bool(result.rowcount)

def describe(row,d):
    if d.get('owner') or PRIVATE.search(d['title']) or PLAIN.search(d['title']):return None
    fallback=topic(d['title'],d.get('body','')) if not row else row['theme']
    if fallback not in THEMES:return None
    out=dict(theme=fallback,label=THEMES[fallback][0],variant=row['variant'] if row else key_for(d['title']),
             picked=row['picked'] if row else 'automatic')
    if row and row['photo'] and row['status']=='ready' and not (d.get('archived') or d.get('replacedBy')
            or d.get('validity') in ('expired','stale') or d.get('conflict') or d.get('urgent')):
        out.update(photo=row['photo'],origin=row['origin'],tint=row['tint'])
    return out

def attach(c,docs):
    group={d['id']:d for d in docs}
    ids=list(group)
    lookup={}
    for i in range(0,len(ids),400):
        part=ids[i:i+400]
        sql="select id,rev,theme,picked,variant,status,photo,origin,tint from cover_cards where id in ("+','.join('?'*len(part))+")"
        lookup.update((r['id'],r) for r in c.execute(sql,part))
    for d in group.values():
        row=lookup.get(d['id'])
        if row and d['rev']!=row['rev']:row=None
        data=describe(row,d)
        d.pop('paperVariant',None)
        if row and row['picked']=='manual' and row['theme']=='plain' and not d.get('owner'):
            d['paperVariant']=row['variant']
        if data:d['cover']=data
        else:d.pop('cover',None)

def manual(c,ident,choice,variant=0):
    if os.getenv('CAMPUS_PUBLIC_HOST'):raise ValueError('共享站点禁止更改公共配图')
    row=c.execute("select * from docs where id=? and owner=''",(ident,)).fetchone()
    if not row:raise ValueError('没有找到公开通知')
    d=dict(row)
    if choice=='auto':
        old=c.execute('select candidates from cover_cards where id=?',(ident,)).fetchone()
        if old:d['pictures']=json.loads(old[0])
        c.execute('delete from cover_cards where id=?',(ident,))
        register(c,d)
    else:
        if choice not in {*THEMES,'plain'} or variant not in range(6 if choice=='plain' else 3) or PRIVATE.search(d['title']) or PLAIN.search(d['title']):
            raise ValueError('该通知仅采用文字或所选配图无效')
        c.execute("""update cover_cards set theme=?,variant=?,picked='manual',status='local',
            photo='',tint='',origin='',due='' where id=?""",(choice,variant,ident))
    st.set_state(c,'changed',st.now())
    return dict(ok=True)

def image(c,digest,full=False):
    if not re.fullmatch('[a-f0-9]{64}',digest):return None
    field='full' if full else 'tiny'
    row=c.execute(f"""select m.{field} from cover_media m join cover_cards k on k.photo=m.hash
        join docs d on d.id=k.id and d.rev=k.rev where m.hash=? and d.owner='' and k.status='ready' limit 1""",(digest,)).fetchone()
    return row[0] if row else None

def prune(c):
    c.execute('delete from cover_cards where not exists(select 1 from docs d where d.id=cover_cards.id and d.owner="")')
    c.execute("delete from cover_media where not exists(select 1 from cover_cards k where k.photo=cover_media.hash)")

def room_for_media(samples=2.0):
    """Reserve capacity for queries. Unknown VPS metrics always defer optional image work."""
    if os.getenv('CAMPUS_OFFLINE')=='1' or os.getenv('CAMPUS_COVERS','auto')=='local' or st.REHEARSAL:return False
    try:
        if shutil.disk_usage(st.HOME).free<2*1024**3:return False
        if os.name!='posix' or not Path('/proc/stat').exists():return not os.getenv('CAMPUS_PUBLIC_HOST')
        if os.getloadavg()[0]>max(0.8,(os.cpu_count() or 1)*.75):return False
        info=Path('/proc/meminfo').read_text()
        if int(re.search(r'MemAvailable:\s*(\d+)',info)[1])<768*1024:return False
        def stats():return [int(v) for v in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
        a=stats()
        time.sleep(samples)
        d=[b-v for b,v in zip(stats(),a)]
        total=max(1,sum(d))
        return d[3]>.30*total and d[7]<.15*total and d[4]<.10*total
    except (OSError,ValueError,IndexError,TypeError,AttributeError):return False

def media_loop():
    """One short-lived job at a time, only if the poller and host both have room."""
    import subprocess,sys,threading
    if os.getenv('CAMPUS_OFFLINE')=='1' or st.REHEARSAL:return
    pause=threading.Event()
    root=Path(__file__).resolve().parent
    while not pause.wait(180):
        try:
            with st.db() as c:
                if c.execute("select 1 from jobs limit 1").fetchone():continue
                if int(st.state(c,'cover:usage:'+st.day()) or '0')>=16:continue
                if not c.execute("select 1 from cover_cards where due<>'' and due<=? limit 1",(st.now(),)).fetchone():continue
            if not room_for_media():
                with st.db(True) as c:
                    if st.state(c,'cover:load')!='busy':st.set_state(c,'cover:load','busy')
                continue
            env={k:v for k,v in os.environ.items() if k in
                 ('PATH','SYSTEMROOT','SystemRoot','TEMP','TMP','LANG','LC_ALL','CAMPUS_PUBLIC_HOST','CAMPUS_HOME','CAMPUS_COVERS','PYTHONPATH')}
            env['PYTHONPATH']=os.pathsep.join(filter(None,[str(root/'cover_vendor'),env.get('PYTHONPATH','')]))
            env.update(OMP_THREAD_LIMIT='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
            with st.db(True) as c:st.set_state(c,'cover:load','available')
            subprocess.run([sys.executable,'-B',str(root/'radar_cover_media.py')],cwd=root,env=env,timeout=48,
                           check=True,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except Exception:
            import logging
            logging.warning('Optional cover job deferred',exc_info=True)
