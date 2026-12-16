"""Grounded actions and user ranking. Unknown dates are not treated as open registration."""
from __future__ import annotations
import json
import re
import radar_facts as facts
from datetime import date,timedelta
from functools import lru_cache

import radar_match as fit
import radar_dates as dates_util

GOALS={'竞赛':'竞赛|大赛|比赛|腾飞杯|蓝桥杯|挑战杯|报名参赛|黑客松|数模|创新创业|联赛|参赛|寻访赛|创意赛',
       '保研':'推免|推荐免试|免试攻读|保研|科研训练|创新训练|大创|夏令营|科研实习',
       '考研':'研究生招生|考研|统考|硕士研究生|研究生考试|研招|硕士招生|复试|研究生网报|调剂',
       '实习':'实习|岗位|招聘|就业|校招|宣讲会|实训|招才引智|双选会|求职'}
TAGS={'教务':'教学|课程|期末|考试|选课|成绩|校历|调课|补考|停课|学籍|学位',
      '生活':'校园网|停水|停电|断网|停气|食堂|餐厅|宿舍|公寓|校园卡|供暖|热水|生活服务|假期|放假',
      '场馆':'场馆|图书馆|体育馆|运动场|开馆|闭馆|班车|校车|场地预约|交通调整|接驳车',
      '文体':'文体|艺术节|文艺|汇演|演出|音乐会|展览|影展|社团|文化节|校园开放|市集|游园|球赛|羽毛球|篮球|体育活动',
      '志愿':'志愿者|志愿服务|支教|公益活动|社会实践',
      '科研':'科研|实验室开放|学术会议|研究项目|科研训练|创新训练|课题组',
      '奖助':'资助|奖学金|助学金|勤工|评优|表彰|助学贷款',
      '讲座':'讲座|学术报告|论坛|讲堂|研讨会|报告会|讲坛',
      '交流':'交换|海外|留学|访学|研学|冬令营|国际交流'}
DATE=re.compile(r'(?<!\d)(20\d\d)\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})(?!\d)日?(?:\s*(\d{1,2})[:：时](\d{1,2})?)?')
SKIP=re.compile(r'院级选推|各院成立|学院上报|各(?:书院|学院|单位|院系|单位负责人)|工作组|院系推荐|注册的|学籍|公示期|立项时间|教师报名|项目负责人所在单位|院级审核|教学秘书|报送至')
NOTICE=re.compile('答辩结果|拟推荐|公示|名单|获奖|回顾|讲座人|成功举办|顺利|圆满|组织召开|工作总结|新闻|喜报|转发高校|试卷|命题|监考|院级工作组|启动仪式|教师|管理人员|人事代理|采购|干部|招标|工作会议|会议纪要|院长|教职工|职称')
ALIASES={'数模':'数学建模','挑战杯':'挑战杯','蓝桥':'蓝桥杯','腾飞':'腾飞杯','大创':'创新训练','美赛':'美国大学生数学建模','黑客松':'黑客松','四六级':'四六级','推免':'推免','三维数字化':'三维数字化','数学建模':'数学建模','奖学金':'奖学金','攀登计划':'攀登计划'}
SPLIT=r'[,，、/；; \n]+'
PAST=re.compile('回顾|回望|回眸|精彩瞬间|纪实|报道|成功举办|圆满|顺利举办|顺利举行|圆满结束|圆满落幕|讲座人|公示|名单|评选结果|答辩结果|访谈|喜报|工作总结|会议纪要|表彰大会|开幕式致辞')
CAMPUS=re.compile('兴庆|雁塔|创新港|曲江|苏州')
ACTIVITY=re.compile('活动|讲座|研讨会|论坛|报告会|讲堂|招募|音乐会|展览|社团|培训|工作坊|沙龙|讲坛|演出|体验课|体验营|训练营|体验日|校友会|游园会|艺术节|文化节|开放日|分享会|读书会|义卖|市集')
TOPICS={**GOALS, **TAGS}
UPDATES=re.compile('延期|改期|推迟|取消|更正|更改|变更|提前|补报|临时调整|时间调整|地点调整')
def plain(s): return re.sub(r'[\s“”《》【】·，。、:：\-]+','',s).lower()
def check_date(m):
    yy,mm,dd,h,minute=m.groups()
    try:
        dt=date(int(yy),int(mm),int(dd))
        if h is not None and (int(h)>24 or int(minute or 0)>59 or int(h)==24 and int(minute or 0)>0): return None
        clock=(h.zfill(2)+':'+(minute or '00').zfill(2)) if h is not None else ''
        return dt.isoformat(),clock
    except ValueError: return None

def extract(body,title,stamp=''):
    items=[]
    if re.search('申报国家重点|科研项目申报|学位授权|实践基地建设|优秀师生团队|项目指南|基金项目申报|项目申报指南|教改项目',title):
        return []
    # Keep the exact published text as evidence. Resolve a missing year only from
    # a dated notice, never by substituting today's year for an archival notice.
    for orig in dates_util.clauses(body):
        line=re.sub(r'20(\d)\s+(\d)年',r'20\1\2年',orig.strip())
        line=dates_util.normalize(line,stamp)
        line=re.sub(r'(?<=\d)点(?=\d{1,2}分|整|前|[，。；\s]|$)','时',line)
        if len(line)>360 or SKIP.search(line) or re.search('学校于|各申报单位|审核通过|校赛评审|按学院|请各系',line): continue
        line=re.sub(r'(\d+日)\s*(?:[（(](?:周|星期).{1,2}[）)])?\s*(?:下午|晚上|傍晚)([1-9]|1[01])(?=[:：点时])',lambda m:m[1]+str(int(m[2])+12),line)
        line=re.sub(r'(\d日)\s*(?:[（(](?:周|星期).{1,2}[）)])?\s*(?:上午|中午|早上|晚)?\s*(\d{1,2})(?=[:：点时])',r'\1\2',line).replace('点整','时').replace('点前','时前')
        if stamp and re.fullmatch(r'20\d\d-\d\d-\d\d',stamp) and not re.search(r'20\d\d[年./-]',line):
            year=int(stamp[:4]);month=int(stamp[5:7])
            line=re.sub(r'(?<![年\d])(\d\d?)月(\d\d?)日',lambda m:str(year+int(month>=11 and int(m[1])<=2))+'年'+m[0],line)
        partial=re.search(r'报名截止(?:时间)?(?:为|至|到|[：:])?\s*(\d{1,2})月(\d{1,2})日',line)
        if partial:
            earlier=DATE.search(line[:partial.start()])
            if not earlier or int(earlier[2])!=int(partial[1]): continue
            line=line[:partial.start(1)]+earlier[1]+'年'+line[partial.start(1):]
            line=line[partial.start():]
        signup=re.search(r'报名|报考|在线注册|参赛登记|补报|参赛注册',line)
        submit=re.search(r'申报作品|投递截止|征集截止|投稿截止|作品申报|提交作品|作品提交|提交初赛作品|提交材料|申报材料|材料提交|申请截止|投递简历|提交申请|网上申请|申请时间|选课|退课|缴费|补办|预约截止|申请办理|填报截止',line)
        if not (signup or submit): continue
        dates=list(DATE.finditer(line))
        if not dates: continue
        end=dates[-1]
        # Avoid transforming post, eligibility, or event dates into closing dates.
        if not (re.search(r'截止|截至|[日时分]前|:\d\d前|：\d\d前|至20\d\d|—20\d\d|延长至|顺延至|即日起至|即日起到',line)
                or len(dates)>1 and re.search('至|到|—|–|~|～|－|-',line[dates[0].end():end.start()])): continue
        if len(dates)>1 and not re.search('至|—|–|~|～|－|-|到|延长|改为|延期',line[dates[-2].end():end.start()]): continue
        out=check_date(end)
        if not out: continue
        day,clock=out
        first=check_date(dates[0]) if len(dates)>1 and not re.search('延期|延长|调整|改为',line) else None
        track=''
        if '蓝桥杯' in title:
            if '主视觉' in line: track='赛事 IP 文创设计'
            elif '视觉艺术设计赛' in line: track='视觉艺术设计赛 / 数字科技创新赛'
            elif '软件赛' in line or '主办方' in title: track='软件赛 / 电子赛 / 人工智能赛 / 鸿蒙'
            elif '数字科技' in title: track='数字科技创新赛'
        kind='signup' if signup else 'submit'
        if any((x['date'],x['clock'],x['kind'],x['track'])==(day,clock,kind,track) for x in items): continue
        label='报名并交作品' if signup and submit else ('报名' if signup else ('作品申报' if '作品' in line else '材料提交'))
        if not signup:
            action=re.search('选课|退课|缴费|补办|预约|申请|填报',line)
            if action and '作品' not in line: label=action[0]
        items.append(dict(date=day,clock=clock,before='日前' in line or '时前' in line,kind=kind,label=label,track=track,
            evidence=orig,start=first[0] if first else '',startClock=first[1] if first else ''))
    return items[:15]

def phase(slot,instant):
    if slot.get('start') and (slot['start'],slot.get('startClock','')) > (instant[:10],instant[11:16]): return '即将开始'
    final=slot.get('endDate') or slot['date']
    if final<instant[:10]: return '已截止'
    if final==instant[:10]:
        if not slot['clock']: return '今天核实'
        if instant[11:16]>=slot['clock']: return '已截止'
    return '可关注' if slot['kind']=='event' else ('报名中' if slot['kind']=='signup' else '待提交')

def short(title):
    title=re.sub('^关于(?:组织开展|组织参加|开展|组织|举办|做好|启动|公布|转发)?|^西安交通大学|的通知$','',title)
    return re.sub('^西安交通大学','',title).strip()

def topic(title):
    for x in ['蓝桥杯','腾飞杯','三维数字化','攀登计划','数学建模','华灿奖','四六级','挑战杯','创新训练','校园招聘','推免','考研','奖学金']:
        if x in title: return x
    return short(title)[:34]

def parse_query(s):
    v=plain(s)
    q=next((t for t in ['蓝桥杯','腾飞杯','攀登计划','华为ICT','挑战杯','大创','华灿奖','美赛','三维数字化','数学建模','四六级','助学金','奖学金','AI竞赛','保研','考研','实习','竞赛'] if t.lower() in v),'')
    if q in ('竞赛','实习','考研','保研',''):
        named=re.search(r'([\u4e00-\u9fa5A-Za-z0-9·]{2,25}(?:竞赛|大赛|比赛|奖学金|杯|实习))',s)
        if named:
            name=re.sub(r'^.*(?:我想参加|想要|想参加|我想|我对|希望|帮我|追踪|关注|盯住|盯着|看看|查一下|关于|查询|有无|有|有哪些|报名|找|看|参加|推荐|有没有|问一下|通知我|适合我的)','',named[1])
            if len(name)>2 and name not in ('暑期实习','寒假实习','暑假实习','哪些竞赛','什么竞赛'): q=name
    if not q:
        q=next((t for a,t in ALIASES.items() if a.lower() in v),'')
    if not q:
        q=next((term for term in ('校园卡','图书馆','场馆','班车','校车','停课','停电','停水','断网','校园网',
             '选课','缓考','讲座','志愿','社团','活动','考试周','放假','期末','科研','文体') if term in v),'')
    if not q:
        q=re.sub('.*(?:想参加|帮我盯着|帮我盯住|帮我看看|我想了解|我想关注|我想追踪|追踪|提醒我|帮我查|关注)|(?:的)?(?:什么时候|何时|怎么|截止|报名|可以报|有哪些|有没有|我能|适合我|能不能).*|[？?！!]','',s).strip()
    n=re.search(r'([一二三四五六七八九两]|\d{1,2})(?:个)?人',v)
    team=0
    if n:
        num=n[1].replace('两','二')
        team=int(num) if num.isdigit() else '零一二三四五六七八九'.index(num)
    mentor='' if '有没有' in v else ('缺少' if re.search('(?:没|缺|无|找不到|还要找).{0,5}(?:导师|老师|指导)',v) else '已有' if re.search('有.{0,4}(?:指导老师|导师|老师)',v) else '')
    track='视觉' if re.search('视觉|美术|平面设计',s) else '软件' if re.search('编程|软件|代码|程序设计|算法',s) else ''
    return {'q':(q or s).strip()[:48],'team':team,'mentor':mentor,'track':track,
        'next':bool(re.search('下届|下一届|明年|下次',s)),'grade':next((g for g in ['大一','大二','大三','大四','研一','研二','研三'] if g in s),'')}

def fits(keyword,a):
    s=plain(a['title'])
    word=plain(keyword)
    if not word: return False
    if word in s: return True
    if word.endswith(('赛','奖','杯')) and len(word)>3:
        key=re.sub('^(全国|中国|大学生)+','',word)
        if len(key)>2 and key in s: return True
    if word=='竞赛':return bool(fit.CONTEST.search(a['title']) and not PAST.search(a['title']))
    if word in ('社会实践','志愿'):return bool(fit.PRACTICE.search(a['title']) or fit.PROOF.search(a.get('body','')))
    if word in TOPICS: return word in a['tags']
    if word in ('公益活动','志愿活动','志愿服务'): return bool(re.search('公益|志愿|义卖|支教|无偿献血|义教',s))
    if word in ('活动','校园活动','周末活动','新手活动','线下活动','兴趣活动','校园讲座'): return bool(ACTIVITY.search(s))
    if '图书馆' in word and '图书馆' in s and re.search('开馆|闭馆|开放|调整|开闭|开门|关门',word):
        return bool(re.search('开馆|闭馆|开放|调整|开闭|开门|关门',s))
    if word in ('班车','校车'): return bool(re.search('班车|校车|接驳车|摆渡车',s))
    if word=='四六级':return bool(re.search('四级|六级|cet[- ]?[46]',s,re.I))
    if word=='断网': return bool(re.search('校园网|断网|网络中断',s))
    if word=='ai竞赛': return '竞赛' in a['tags'] and bool(re.search('智能|AI|人工智能',a['title']+a['body']))
    return bool(ALIASES.get(keyword) and plain(ALIASES[keyword]) in s)

@lru_cache(2048)
def inspect(title,body,event,group,stamp=''):
    tags=[tag for tag,regex in TOPICS.items() if re.search(regex,title)]
    if group=='讲座': tags=['讲座']
    if group=='就业': tags=['实习']
    if '宣讲会' in title and '项目宣讲会' in title and '招聘' not in title: tags=['交流']
    if not tags: tags=['校园']
    if PAST.search(title): return tags,[],[],''
    slots=extract(body,title,stamp)
    if event:
        day,end,phrase,_=event_info(title,body,stamp,event)
        slots.append(dict(kind='event',date=event,endDate=dates_util.last_event_day(day,phrase,stamp),clock=end,track='',before=False,label='宣讲' if group=='就业' else '讲座',evidence=phrase or next((s for s in body.splitlines() if '时间' in s),event)))
    lines=[p for p in body.splitlines() if 10<len(p)<400]
    qualifications=[l for l in lines if re.search('学籍|在籍|团队人数|指导教师|每队|报名对象|参加对象|申请条件|开放赛项|适用对象|面向全校|全日制',l)][:4]
    how=next((l for l in lines if re.search('系统报名|选择院校报名|报名链接|校内报名|报名方式|登录.+报名|登陆大赛官网|报名信息统计表|办理流程|申请方式|办理地点|办理入口|预约入口|请.{0,8}登录',l) and '工作组' not in l),'')
    return tags,slots,qualifications,how

def combined(raw):
    import radar_store as store
    # Same date and full title, different publishers. Preserve independent links and versions.
    groups={}
    for a in raw:
        norm=plain(a['title'])
        group=(norm,a['date']) if a['date'] and len(norm)>=12 and not a['owner'] else a['id']
        groups.setdefault(group,[]).append(a)
    for variants in groups.values():
        variants.sort(key=lambda a:(not bool(a['body']),'jwc.xjtu.edu.cn' not in a['url'],a['id']))
        row=variants[0].copy()
        row['refs']=[r for a in variants for r in a['refs']]
        row['copies']=[a['id'] for a in variants]
        row['seen']=max(a['seen'] for a in variants)
        row['revKey']=store.key('|'.join(sorted(set(a['rev'] for a in variants))))
        row['variants']=variants
        yield row

def campuses(text):
    return set(CAMPUS.findall(text or ''))

@lru_cache(4096)
def event_info(title,body,stamp,event):
    """Best evidenced occurrence, independent of the publication and sign-up dates."""
    venues=facts.safe_areas(title,body)
    for evidence in dates_util.event_lines(body):
        line=dates_util.normalize(evidence,stamp)
        if re.search('报名|申请截止|发布日期|提交|更新日期|发稿|投稿|报道时间',line): continue
        if not re.search('时间|日期|开课|停课|举行|开馆|举办|召开|出席|实施|生效|停止|恢复|讲座|闭馆|停电|停水|断网|开放|停运|校区|改至|调整为|安排在|举办于|定于|月\\d{1,2}日(?:周|星期|（星期|（周)',line): continue
        m=re.search(r'(?:(20\d\d)年)?(\d{1,2})月(\d{1,2})日',line)
        if not m: continue
        try:
            ref=date.fromisoformat(stamp) if stamp else None
            if not m[1] and not ref: continue
            y=int(m[1]) if m[1] else ref.year+(ref.month>=11 and int(m[2])<=2)
            day=date(y,int(m[2]),int(m[3])).isoformat()
        except ValueError:
            continue
        times=re.findall(r'(?<!\d)([01]?\d|2[0-3])[:：]([0-5]\d)',line[m.end():])
        end=(times[-1][0].zfill(2)+':'+times[-1][1]) if len(times)>1 else ''
        return event or day,end,evidence[:250],tuple(sorted(set(venues)))
    return event,'','',tuple(sorted(set(venues)))

def size_limits(body,label):
    clause=re.search('(?:'+label+r')[^。；\n]{0,40}',body)
    if not clause: return None
    text=clause[0].split('，')[0]
    explicit=re.search(r'(\d{1,2})\s*[~–—\-至]\s*(\d{1,2})\s*人',text)
    bottom=re.search(r'(?:至少|不少于|不低于)\s*(\d{1,2})\s*人',text)
    top=re.search(r'(?:至多|不超过|不多于)\s*(\d{1,2})\s*人',text)
    if explicit: return int(explicit[1]),int(explicit[2])
    if bottom and top and int(bottom[1])<=int(top[1]): return int(bottom[1]),int(top[1])
    return None

def filters(w):
    opts=w.get('filters') or {}
    values={k:w.get(k) or opts.get(k,'') for k in ('campus','since','until','when')}
    raw=str(w.get('conditions') or '')+' '+values['when']+' '+w.get('q','')
    for k,pattern in [('weekend','周末|周六|周日|星期六|星期天'),('beginner','零基础|新手|入门'),('solo','单人|个人参加|不用组队|无需组队|不要组队|不组队'),('free','免费|不收费')]:
        values[k]=bool(opts.get(k) or w.get(k) or re.search(pattern,raw))
    values['extra']=opts.get('extra') if isinstance(opts.get('extra'),list) else []
    return values

@lru_cache(4096)
def readable(title,body):
    # Image-only notices sometimes return only a heading followed by CMS navigation.
    return any(s.strip() and plain(s)!=plain(title)
               and not re.search(r'^(?:发布时间|发布日期|新闻来源|点击|浏览|稿件来源|版权所有)|点击量|上一条：|下一条：',s.strip())
               for s in body.splitlines())

def evaluate_watch(w,a,today,seen_before,*,discovery=False):
    """Reject contradictions; keep unknowns separate, including previously followed changes."""
    sid=w.get('sourceId')
    if sid and sid not in [x['site'] for x in a.get('refs',[])]:return False
    specific=w.get('target')
    ident=w['id']
    if specific:
        return specific in a['copies'] or specific in a.get('predecessors',[])
    if w.get('next') and not seen_before:
        if not a['date'] or a['date']<w['created'][:10]: return False
        if a['date']==w['created'][:10] and a.get('updated','')<=w['created']: return False
    if not seen_before and not w.get('sourceOnly') and not fits(w['q'],a): return False
    facets=(w.get('filters') or {}).get('facets')
    if facets and not seen_before:
        import radar_research as research
        if not research.on_facet(facets,a):return False
    cond=filters(w)
    if cond['until'] and cond['until']<today: return False
    day=a['occurs']
    if day and a.get('eventEnd') and day<today<=a['eventEnd']:day=today
    if w.get('kind')=='竞赛':
        current=[s for s in a.get('slots',[]) if s['kind']=='signup' and s['date']>=today]
        if current:day=min(s['date'] for s in current)
    places=campuses(cond['campus'])
    text=a['title']+'\n'+a['body']
    missing=[] if readable(a['title'],a['body']) else ['原文正文']
    mismatch=[]
    if places:
        if not a['areas']: missing.append('活动校区')
        elif not places.intersection(a['areas']): mismatch.append('地点')
    if w.get('kind')=='竞赛' and not cond['weekend'] and not w.get('when','').endswith('末'):
        # A later closing date still permits registering during this month.
        if (cond['since'] or cond['until']) and not day:missing.append('报名日期')
        elif day and cond['since'] and day<cond['since']:mismatch.append('报名日期')
        elif current and cond['until'] and all(s.get('start','')>cond['until'] for s in current):mismatch.append('报名开始时间')
    elif cond['weekend'] or cond['since'] or cond['until']:
        if not day: missing.append('活动日期')
        elif ((cond['since'] and day<cond['since']) or (cond['until'] and day>cond['until'])
              or (cond['weekend'] and date.fromisoformat(day).weekday()<5)):
            mismatch.append('日期')
    for k,yes,no,label in (
        ('beginner','零基础|无基础|不限基础|新手|无需.{0,5}基础|入门|无门槛|不需要.{0,4}基础','不适合新手|不招新手|(?<!无)需具备.{0,6}基础|仅限有经验','参与门槛'),
        ('solo','个人报名|个人参加|单人|独立参加|独立参赛|个人参赛|个人赛|个人或团队|无需组队|不用组队|单独报名|个人可参加|可个人参加|个人形式|个人为单位|以个人','必须组队|须组队|仅限团队|只接受团队|不接受个人|禁止个人|不允许个人|至少[2-9二三四五]人|[2-9]至[2-9]人(?:组成|组队)','是否可个人参加'),
        ('free','免费|不收费|无需缴费|无需付费|不收取.{0,6}费用|免收报名费|免报名费|不收取报名费','(?:报名费|参赛费|费用).{0,6}[1-9]\\d*元|(?<!无)需付费','费用')):
        if not cond[k]: continue
        if re.search(no,text): mismatch.append(label)
        elif not re.search(yes,text): missing.append(label)
    fit.more_conditions(w,a,missing,mismatch)
    if not discovery and w.get('kind')=='竞赛':
        # Adjacent fields are useful in search. A general professional watch only
        # sends alerts on confirmed matches. Explicit item watches returned above.
        major=(w.get('filters') or {}).get('major')
        if major and fit.area_match(major,a['title'],a['body'])=='near':return False
        if not any(s['kind']=='signup' for s in a.get('slots',[])):missing.append('报名截止时间')
        if not fit.has_audience(a.get('body','')):missing.append('参赛对象')
    for extra in cond['extra']:
        if extra and str(extra) not in text: missing.append(str(extra)[:40])
    if (PAST.search(a['title']) or (ACTIVITY.search(a['title']) and day and day<today)) and not seen_before:
        return False
    if seen_before and (missing or mismatch):
        a['watchWarning']='原追踪事项的'+ '、'.join(mismatch+missing)+'已变化或待确认，请对照新版原文。'
        return True
    if mismatch: return False
    if missing: a['pendingConditions'][ident]=missing
    return not missing

def enrich(a,p,instant,seen=None):
    title,body=a['title'],a['body']
    if not a.get('owner'):body=a['body']=facts.public_core(body)
    sources=[x['site'] for x in a['refs']]
    group='就业' if '125' in sources else '讲座' if '8' in sources or '203' in sources else ''
    tags,slots,conditions,how=inspect(title,body,a['event'],group,a['date'])
    a.update(tags=tags,category=tags[0],conditions=conditions,how=how,topic=topic(title),short=short(title))
    day,end,occurrence,areas=event_info(title,body,a['date'],a['event'])
    a.update(occurs=day,eventEnd=dates_util.last_event_day(day,occurrence,a['date']),ends=end,occurrence=occurrence,areas=sorted(areas),pendingConditions={},watchWarning='',risk='')
    seen_slots={(d['track'],d['kind']):d['date']+d['clock'] for d in slots}
    a['conflict']=False
    for v in a['variants'][1:]:
        other=inspect(v['title'],v['body'],v['event'],group,v['date'])[1]
        if any(seen_slots.get((d['track'],d['kind']),d['date']+d['clock'])!=d['date']+d['clock'] for d in other):
            a['conflict']=True
    a['slots']=slots
    if p.get('companies'):fit.grouping(a,p)
    matched=[w for w in p['watches'] if evaluate_watch(w,a,instant[:10],
            any((w['id'],copy) in (seen or ()) for copy in a['copies']))]
    a['watches']=[w['id'] for w in matched]
    active=next((w for w in matched if not w.get('paused')),{})
    a['active']=bool(active)
    a['done']=any(x in p['done'] for x in a['copies']+a.get('predecessors',[]))
    a['fav']=any(x in p['star'] for x in a['copies'])
    a['hidden']=any(x in p['hidden'] for x in a['copies'])
    pref=active.get('track') or p['interests']
    focus='视觉' if re.search('视觉|设计|美术|文创',pref) else '软件' if re.search('程序|软件|算法|编程|人工智能|代码|AI',pref,re.I) else ''
    if '主办方' in title and focus=='视觉' and '蓝桥杯' in title and '视觉艺术设计赛' not in body:
        slots=[]
    a['slots']=[dict(d,status=phase(d,instant)) for d in slots]
    filtered=[d for d in a['slots'] if d['status']!='已截止' and not (a['done'] and d['kind']=='signup')]
    if a['done']:
        for d in a['slots']:
            if d['kind']=='signup':
                d['status']='已报名'
                if d['label']=='报名并交作品' and d['date']>=instant[:10] and (not focus or focus in d['track']):
                    extra=dict(d,kind='submit',label='提交作品',status='待提交')
                    if phase(extra,instant)!='已截止': filtered.append(extra)
    if focus and any(focus in d['track'] for d in slots):
        filtered=[d for d in filtered if not d['track'] or focus in d['track']]
    filtered.sort(key=lambda d:(d['date'],d['clock']))
    item=filtered[0] if filtered and not a['conflict'] else {}
    a['nextSlot']=item
    status=item.get('status','')
    age=(date.fromisoformat(instant[:10])-date.fromisoformat(a['date'])).days if a['date'] else 9999
    if not status:
        status='待核实' if body else '仅标题'
        if age>90 and a['date']: status='往期参考'
        if slots and not filtered: status='已截止'
        if a['done']: status='已报名'
    if a['conflict']: status='时间待核'
    if a['done'] and item.get('kind')=='submit': status='已报名，待提交'
    if a['eventEnd'] and a['eventEnd']<instant[:10] and not item and re.search('活动时间|活动日期|活动期限',occurrence):
        status='活动已结束'
    if slots and any(d['kind']=='signup' for d in slots) and not a['done'] and item.get('kind')=='submit':
        status='报名已截止'
    if a.get('replacedBy'):status='已有新通知'
    a['status']=status
    a['deadline']=item.get('date','')
    if item.get('kind')=='event' and a['deadline']<instant[:10]<=a['eventEnd']:a['deadline']=a['eventEnd']
    a['remain']=(date.fromisoformat(a['deadline'])-date.fromisoformat(instant[:10])).days if a['deadline'] else None
    a['track']=item.get('track','')
    gaps=[]
    sizes=size_limits(body,'团队人数|队伍人数|团队成员人数')
    mentors=size_limits(body,'指导教师|指导老师')
    if sizes:
        n=active.get('team',0)
        bounds=f'{sizes[0]}–{sizes[1]} 人'
        if n: gaps.append(f'目前 {n} 人，'+(f'符合原文人数范围（{bounds}）' if sizes[0]<=n<=sizes[1] else f'请核对团队人数，原文为 {bounds}'))
        else: gaps.append('请确认队伍人数，原文为 '+bounds)
    if mentors:
        hint={'缺少':'先联系指导老师','已有':'已有指导老师，请确认人数'}.get(active.get('mentor'),'请确认指导教师人数')
        gaps.append(f'{hint}，原文为 {mentors[0]}–{mentors[1]} 人')
    if re.search('院赛|院级选推',body):
        unit=(p.get('college') or '学院') if '研' in p['grade'] else (p.get('house') or '所在书院')
        gaps.append(f'院赛另有安排，请留意{unit}的通知')
    if re.search('QQ群|微信群|交流群|工作群|竞赛群|请.{0,8}加群',body): gaps.append('校内安排另见原文群指引，未读取群内消息')
    a['gaps']=gaps
    a['must']=bool(not NOTICE.search(title) and age<=14 and re.search('停课|停水|停电|临时关闭|选课安排|期末教学安排',title) and
            not any(x in title and x not in p['campus'] for x in ['兴庆','雁塔','创新港']) and not ('研究生' in title and '大' in p['grade']))
    interests=set(p.get('topics') or p['goals'])
    t=p.get('temporary') or {}
    if t.get('until','')>=instant[:10]:
        interests.update(g for g in TOPICS if g in t.get('label',''))
    reasons=[f'关注{g}' for g in tags if g in interests]
    score=30*len(reasons)
    for i in re.split(SPLIT,p['interests']):
        if not i: continue
        if i in title+body[:1800] or (focus and focus in a['track']) or ('编程' in i and '程序设计' in body and '竞赛' in tags):
            reasons.append('匹配'+(i if i in title+body[:1800] or not a['track'] else (focus+'方向')))
            score+=22
            break
    if p.get('college') and p['college'] in title: score+=15;reasons.append('本院通知')
    if group=='就业' and '实习' in interests and '实习' not in title: reasons=['就业宣讲，实习岗位需另核']
    if '实习' in tags and '实习' not in interests: reasons=[]
    if '编程' in p['interests'] and '数控编程' in body: reasons=[x for x in reasons if x!='匹配编程'];score-=22
    if a['must']: reasons.insert(0,'近期校园安排')
    if active: reasons.insert(0,'你追踪的主题')
    days=a['remain']
    if days is not None: score+=max(10,28-min(days,24))+12
    if item and a['track'] and focus in a['track']: score+=14
    if not body: score-=25
    a['score']=score+max(0,14-age)
    a['reasons']=reasons
    a['eligible']=bool(reasons and not a['active'] and not a['done'] and not a['hidden'] and not a['must'] and body and not a['owner']
                     and not NOTICE.search(title) and not a['conflict'] and status not in ('已截止','活动已结束','往期参考','报名已截止') and
                     (item or age<=21) and not(isinstance(days,int) and days<0) and '285' not in sources
                     and not re.search('实践基地建设|优秀师生团队|科研项目申报|学位授权|学术年会|课程建设|教学改革|申报国家重点|招标|申报指南|管理辅助工作人员',title)
                     and not ('研究生' in title and '大' in p['grade'] and '招生' not in title and '考研' not in tags and '推免' not in title))
    return a

def feed(c,uid,p=None,instant=None,archive=False):
    import radar_store as store
    p=p or store.profile(c,uid)
    instant=instant or store.now()
    seen=set()
    if p['watches']:
        for (code,) in c.execute("select code from inbox where uid=? and code like 'follow:%'",(uid,)):
            bits=code.split(':')
            if len(bits)>=4: seen.add((bits[1],bits[2]))
    import radar_changes
    rows=[enrich(a,p,instant,seen) for a in radar_changes.link(list(combined(store.docs(c,uid))))]
    if archive:
        from radar_library import archived
        rows.extend(enrich(a,p,instant,seen) for a in combined(archived(c,uid)))
    import radar_feed
    radar_feed.decorate(c,uid,p,rows,instant)
    if archive:
        for a in rows:
            if a.get('archived'):a.update(eligible=False,active=False,priority=99,status='历史收藏',validity='expired',nextSlot={},urgent=False,deadline='',must=False)
    rows.sort(key=lambda a:(a['date'] or a['event'],a['id']), reverse=True)
    return rows

def picks(rows):
    result=[]
    for a in sorted((a for a in rows if a['eligible']),key=lambda a:-a['score']):
        if any(b['topic']==a['topic'] for b in result): continue
        result.append(a)
        if len(result)>=3: break
    return result

def results(q,rows):
    term=parse_query(q)['q']
    opts=[]
    for a in rows:
        words=plain(term)
        f=plain(a['title'])
        score=0
        if fits(term,a): score=55
        if words and words in f: score+=35
        if words and words in plain(a['body']): score+=10
        if term=='保研' and re.search('推免|免试攻读',f): score+=45
        if term=='考研' and '硕士研究生' in f: score+=40
        if term=='实习' and '实习' in f: score+=40
        if '编程' in q and '竞赛' in q and ('程序设计' in a['body'] or '软件' in a.get('track','')): score+=60
        if not score and len(words)>=3:
            words2=set(words[i:i+2] for i in range(len(words)-1))
            score=20*sum(x in f for x in words2)/len(words2)
            if score<3: continue
        if score:
            opts.append((score+bool(a['body'])*6+bool(a['nextSlot'])*10+min(5,len(a['slots']))-('启动' in f)*6,a))
    return [x for _,x in sorted(opts,key=lambda t:-t[0])]

def public(a):
    return {k:v for k,v in a.items() if k not in ('body','files','variants','rev','revKey','copies','conditions','how','slots','gaps','pendingConditions','occurrence','material','changeSignature','priority')}
