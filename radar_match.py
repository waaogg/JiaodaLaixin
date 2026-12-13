"""Evidence and time checks shared by discovery, the assistant and saved watches."""
from __future__ import annotations
from datetime import date, timedelta
from functools import lru_cache
import calendar
import re

CONTEST=re.compile('竞赛|大赛|比赛|赛事|赛道|挑战赛|锦标赛|联赛|选拔赛|创新赛|设计赛|参赛|编程赛|数学建模|蓝桥杯|腾飞杯|黑客松|挑战杯|[一-龥A-Za-z0-9]{2,8}杯|算法赛')
PRACTICE=re.compile('社会实践|实践活动|志愿者|志愿服务|志愿时长|志愿活动|支教|三下乡|返家乡|实践团|实践队|公益活动|公益服务|义卖|义教|义诊|无偿献血|集体活动证明|文明引导员')
PROOF=re.compile('集体活动证明|集体证明|活动证明|实践证明|志愿证明|志愿服务证明')
MISSING=re.compile(r'^(?:(?:请|帮我|查一?下|查查|搜一下|找一下|追踪|留意|盯着|关注|这个|那个|这条|那个|上面|刚才|这里|此|该|这|那|的|所有|全部|最新|最?近|发布|更新|有|什么|和|及|我|最近|过|新|吗|呢|一|个|条|帮忙|看看|查询|想|给我|把|想看|能|想要|来|请问|本|一下|通知|消息|信息|公告|动态|渠道|网页|栏目|平台|来源|网站|链接|页面|帮我查|帮我找|提醒|关注下|订阅|[，。！？、,.\s?!]))+$')
CANCEL=re.compile('已取消|取消举办|活动取消|取消本次|取消本场|本次活动取消|暂停举办|停止报名|终止报名|取消原定')
OLD=re.compile('报名已截止|已停止报名|已结束|圆满|成功举办|顺利开展|顺利举行|成功开展|顺利完成|成功举行|顺利举办|获奖喜讯|活动总结|回顾|新闻稿|纪实|结果公布|获奖名单|拟推荐|公示|评选结果|报名已结束|顺利举办|喜报|新闻报道|开幕式|闭幕式')
FIELD_SPECS=(
 ('软件工程','软件工程|计算机(?:科学与技术|类|科学)?|人工智能|大数据|网络空间安全|网络安全|信息安全|物联网|编程|程序设计|算法|软件类|计算机软件|数字媒体技术|机器学习|深度学习|程序开发|软件开发|代码|软件设计|软件赛|软件测试|程序竞赛|ACM|ICPC|AI(?![a-z])','机器人|建模|自动化|数字化|交互设计|大数据|创意设计|数字媒体|硬件|嵌入式|人工智能应用'),
 ('机械工程','机械(?:工程|设计|类)?|智能制造|机电|智能装备|工业工程|车辆工程|制造工程|工程制图|三维数字化|CAD|数控|航空航天|飞行器|机械臂','机器人|自动化|建模|力学|工程训练|新能源|汽车'),
 ('电子信息','电子(?:科学|设计|信息|赛|技术)|通信工程|信息与通信|微电子|集成电路|半导体|电路设计|嵌入式|单片机|芯片|射频|信号处理','机器人|智能|物联网|编程|自动化|光电'),
 ('电气工程','电气(?:工程|类|自动化)?|电力|电网|高电压|电机|电能|电工|电磁','电子设计|新能源|智能车|控制|自动化|能源'),
 ('自动化','自动化|机器人|控制工程|控制科学|智能车|无人机|无人系统|智能控制|测控','电子|机械|软件|人工智能|嵌入式'),
 ('数学','数学|数理|统计学|数据分析|数模|运筹|计算科学|建模竞赛','金融|算法|大数据|程序设计|人工智能'),
 ('能源动力','能动|能源|动力工程|储能|热能|制冷|能源动力|核工程|热力|节能减排','电气|低碳|环境|机械|工程训练'),
 ('建筑学','建筑(?:设计|学|类)?|土木|城乡规划|园林|景观|人居环境|城市规划|结构设计','设计|建模|三维|数字化|环境'),
 ('艺术设计','视觉传达|视觉设计|平面设计|艺术(?:设计|类)?|文创|美术|绘画|交互设计|工业设计|数字媒体|摄影|广告设计|动画设计','数字化|三维|创意|设计|新媒体'),
 ('经济管理','经济|金融|会计|财务|工商管理|管理科学|市场营销|商业分析|商科|企业管理|电子商务|国际贸易|物流','创业|统计|建模|商业|创新创意'),
 ('医学','临床|医学|口腔|护理|预防医学|公共卫生|药学|药理|医工|医疗','生物|健康|生命科学|急救'),
 ('生物','生物|生命科学|基因|生态学','医学|制药|食品|环境'),
 ('化学材料','化学|化工|材料科学|材料工程|高分子|材料类|应用化学|化学工程|纳米材料','能源|环境|储能|物理'),
 ('物理','物理|光学|光电信息','电子|材料|数学'),
 ('法学','法学|法律|模拟法庭|知识产权|法治','辩论|公共政策'),
 ('外语','英语|翻译|日语|法语|外语|俄语|德语|西班牙语|外国语','演讲|写作|辩论'),
 ('人文传播','新闻|传播|中文|汉语言|文学|哲学|历史学|社会学|公共管理|马克思主义','写作|演讲|调研|新媒体|短视频')
)
FIELDS=[(k,re.compile(t,re.I),re.compile(n,re.I)) for k,t,n in FIELD_SPECS]
MAJORS=re.compile('计算机科学与技术|电子信息工程|电气工程及其自动化|能源与动力工程|信息管理与信息系统|数学与应用数学|大数据管理与应用|软件工程|计算机|人工智能|网络空间安全|信息安全|物联网工程|智能制造|机械工程|机械设计|自动化|通信工程|电子科学与技术|电气工程|微电子|程序设计|算法|物理学|能源动力|化学工程|材料科学与工程|土木工程|建筑学|视觉传达设计|工业设计|工商管理|会计学|临床医学|生物医学工程|生物工程|汉语言文学|新闻传播|法学|统计学|应用数学|金融学|英语专业')
SCENES=(
 ('实践与志愿',[('集体活动证明','集体活动证明'),('社会实践','社会实践|实践团|三下乡|返家乡|实践队'),('公益服务','公益|支教|义卖|义教|义诊|献血'),('志愿招募','志愿|引导员')]),
 ('实习与就业',[('实习岗位','实习生|实习岗|暑期实习|寒假实习|实习招聘|实习计划'),('宣讲会','宣讲|双选会|招聘会'),('校园招聘','招聘|校招|就业|招才引智|岗位|实习|求职')]),
 ('竞赛与科研',[('学科竞赛',CONTEST.pattern),('创新创业','创新创业|大创|创新训练'),('科研项目','科研|实验室开放|课题组|研究项目')]),
 ('奖助与评优',[('奖学金','奖学金|奖励金'),('困难资助','资助|助学|勤工'),('评优评先','评优|表彰|优秀学生|先进集体')]),
 ('教务与升学',[('考试与成绩','考试|补考|缓考|成绩|四六级|期末'),('选课与教学','选课|教学|课程|上课|停课|调课|校历'),('升学推免','推免|招生|保研|考研|研招|硕士|博士'),('国际交流','交换|海外|出国|访学|留学|国际交流|研学'),('学籍学位','学籍|毕业|学位|辅修|转专业')]),
 ('讲座与文体',[('讲座论坛','讲座|讲堂|论坛|报告会|研讨会|学术报告'),('运动健身','体育|篮球|足球|羽毛球|运动会|跑步'),('社团文化','音乐|社团|文艺|展览|艺术节|演出|文化节|文体|开放日|市集|招新|活动预告')]),
 ('校园生活',[('水电网络','停电|停水|停气|供暖|校园网|断网|热水|网络维护'),('宿舍餐饮','宿舍|公寓|餐厅|食堂|餐饮'),('图书馆与场馆','场馆|图书馆|闭馆|开馆|体育馆|预约'),('交通出行','班车|校车|通勤|交通调整|接驳'),('校园卡','校园卡|一卡通'),('办事与服务','办事|办理|服务|指南|缴费|医保|体检|报销|接待'),('安全与后勤','消防|安全提醒|防范|后勤|物业|防诈|治安')])
)
DUST=re.compile(MISSING.pattern[len('^(?:'):-3])
def valid_topic(q):
    # Single pass over a bounded string, including strings made of repeated pronouns.
    return len(q.strip())>=2 and bool(DUST.sub('',q.strip()))

def field(text):
    return next((x for x in FIELDS if x[1].search(text)),None)

def major_in(text):
    names=MAJORS.findall(text)
    if names:return names[-1]
    x=re.search('(?:我是|我学的?是?|我的专业是?|专业为)([一-龥]{2,14}?)专业',text)
    return x[1] if x else ''

def area_match(major,title,body,track=''):
    if not major:return ''
    spec=field(major)
    key=re.sub('工程$|专业$','',major)
    text=title+' '+track
    if '蓝桥杯' in title and '数字科技创新' in title:
        text=re.sub('蓝桥杯全国大学生软件和信息技术大赛|蓝桥杯大赛','',text)
    detail=' '.join(s[:160] for s in body.splitlines() if re.search('赛项|赛道|组别|参赛内容|比赛内容|竞赛内容|竞赛主题|比赛主题|开放赛|赛题|作品要求|竞赛科目',s))[:1200]
    if key and len(key)>1 and key in text+detail:return 'direct'
    if not spec:return 'unknown'
    # Avoid confusing e.g. 数控编程 with 软件编程.
    content=re.sub('数控编程','数控',text+' '+detail)
    if spec[0]=='软件工程' and '数字科技创新' in title and not re.search('软件赛|程序设计|人工智能赛',text):
        return 'near' if re.search('建模|算法|数字化|编程|智能|交互',content) else 'none'
    if spec[1].search(content):return 'direct'
    if spec[2].search(content):return 'near'
    return 'none'

def annotate_intent(w,text,p=None):
    f=w.setdefault('filters',{})
    contest=bool(CONTEST.search(text) or re.search('专业对口的赛|个人赛',text))
    practice=bool(PRACTICE.search(text))
    if contest:
        w['kind']='竞赛'
        specific=re.search('蓝桥杯|挑战杯|腾飞杯|攀登计划|华为ICT|三维数字化|数学建模|华灿奖|美赛|大学生英语竞赛|信息安全竞赛|大学生电子设计竞赛',text)
        named=re.search(r'((?:全国|国际|陕西省|中国|西安交通大学|第.{1,4}届)[一-龥A-Za-z0-9]{1,20}(?:竞赛|比赛|大赛|挑战赛|杯))',text)
        cup=re.search(r'([一-龥A-Za-z0-9]{2,20}杯)(?:大赛|比赛|竞赛|报名|通知|的|有|什么时候|进展|[，。！？\s]|$)',text)
        cupname=re.sub('^.*(?:正在|报名|参加|想找|关注|追踪|订阅|找找|帮我找|找一下|查一下|盯着|盯住|留意|看看|查查|听说|查|搜|关于|查询|有没有|最新|我想|帮我|找|看|请|继续|上次的|本届)','',cup[1]) if cup else ''
        if cupname and len(cupname)>=3 and not specific:w['q']=cupname
        elif named:w['q']=named[1]
        elif specific:w['q']=specific[0]
        elif not re.search(r'^[一-龥A-Za-z0-9·]{2,14}杯$',w.get('q','')):w['q']='竞赛'
        explicit=major_in(text)
        if not explicit:
            m=re.search(r'(软件|机械|电气|数学|计算机|人工智能|电子信息|编程|算法|机器人|经济|生物|医学|设计|法学|物理|材料|英语|建筑)(?:类|方向|相关|专业|的|类的|对口|相关的|方面的|专业的){0,3}(?:竞赛|比赛|大赛|赛事|个人赛)',text)
            if m:explicit=m[1]
        if not explicit and re.search('软件类|算法类|编程类|计算机类',text):explicit='软件工程'
        f['major']=explicit or (p or {}).get('major','')
        if '不限专业' in text:f['major']=''
        f['needMajor']=bool(not f['major'] and '不限专业' not in text and  re.search('专业相关|专业对口|专业竞赛|专业比赛|专业赛事|我的专业|适合我专业|所学专业|学科方向',text))
        if not (specific or named or cupname) and not f['major']:
            # Preserve a named niche event when it isn't a generic request.
            term=re.search(r'(?:找|盯着|追踪|关注|查一下|参加|推荐|^)([一-龥A-Za-z0-9]{2,12})(竞赛|比赛|大赛|挑战赛)',text)
            if term and not re.search('哪些|合适|什么|专业|适合|可以|个人|学校|校内|免费|现在|还能|报名|最近|一下|最新|本周|近期|学科|新手|相关|的|帮|我|能参加|推荐|有|找|看看|活动',term[1]):
                w['q']=term[1]+term[2]
    elif practice:
        w['kind']='实践'
        if '社会实践' in text:w['q']='社会实践'
        elif PROOF.search(text) or re.search('志愿(?:服务)?时长',text):w['q']='志愿'
        elif '公益活动' in text:w['q']='公益活动'
        elif '志愿' in text:w['q']='志愿'
        elif '实践活动' in text:w['q']='社会实践'
        if '暑期' in text or '暑假' in text:f['season']='暑期'
        if '寒假' in text or '寒期' in text:f['season']='寒假'
        f['proof']='集体活动证明' if re.search('集体活动证明|集体证明',text) else ('活动证明' if PROOF.search(text) else '')
        f['hours']=bool(re.search('志愿时长|志愿服务时长|志愿工时',text))
    elif re.search('实习|校招|招聘|宣讲会',text):
        w['kind']='实习'
        f['intern']=bool('实习' in text)
        if f['intern']:w['q']='实习'
        tier=re.search(r'1\.5\s*线?(?:实习)?厂?|中大厂|大厂|初创企业|国企央企|科研院所',text)
        if tier:f['companyGroup']='1.5 线' if tier[0].startswith('1.5') else tier[0]
    if re.search('一个人|自己报名|个人报|个人参加|单人|独自|独立参赛|个人赛|不用组队|无需组队',text):f['solo']=True
    if re.search('(?:也|可以|接受|可)?(?:两|二|2)人(?:的|组队|一队|参赛)?(?:也行|也可|也接受|可以)|(?:也接受|改成|接受|允许)(?:两|二|2)人',text):
        f['maxTeam']=2;f['solo']=False;w['team']=0
        w['conditions']=re.sub('个人可参加|个人参加|单人','',w.get('conditions','')).strip('、')
    if re.search('组队也可以|不限制人数|不限人数',text):f.update(solo=False,maxTeam=0)
    if re.search('收费也行|费用不限|不用免费|取消免费|付费也可以',text):f['free']=False
    if re.search('只看符合|只看完全|只看绿色|仅看符合|只要完全|仅完全|只要符合|只看对口|只要对口|只看直接',text):f['strict']=True
    if not w.get('until') and re.search('本月|这个月|这月',text):
        import radar_store as st
        d=date.fromisoformat(st.day())
        w['when']='本月'
        w['until']=f['until']=d.replace(day=calendar.monthrange(d.year,d.month)[1]).isoformat()
        f['since']=d.isoformat()
    if '下个月' in text or '下月' in text:
        import radar_store as st
        d=(date.fromisoformat(st.day()).replace(day=28)+timedelta(days=5)).replace(day=1)
        w['when']='下月'; f['since']=d.isoformat()
        w['until']=f['until']=d.replace(day=calendar.monthrange(d.year,d.month)[1]).isoformat()
    times=re.findall('今晚|明晚|晚上|晚间|下午|上午|早上',text)
    if times:f['period']=times[-1]
    by=re.search(r'([一二三四五六七八九十]|[0-2]?\d)(?:点|时|:00)前(?:结束|完成)',text)
    if by:
        n=int(by[1]) if by[1].isdigit() else '零一二三四五六七八九十'.index(by[1])
        if n<12 and times and times[-1] in ('今晚','明晚','晚上','晚间','下午'):n+=12
        if n<24:f['endBy']=f'{n:02}:00'
    if re.search('我有空|我空闲|我没课|有空的时间|按我的空闲',text) and p and p.get('freeTime'):
        f['freeTime']=p['freeTime']
    if w.get('kind')=='竞赛' and f.get('major') and not w.get('track'):
        a=field(f['major'])
        if a and a[0]=='软件工程':w['track']='软件'
    return w

@lru_cache(3000)
def proof(text):
    for line in re.split('[。！；\n]',text):
        if PROOF.search(line):
            if re.search('不予|不能|不提供|不开具|不发放|无法|不可|不出具|不具备|没有',line):return '不提供证明'
            if re.search('出具|提供|发放|开具|颁发|可获|可申领|可申请',line):
                name='集体活动证明' if '集体' in line else '活动证明'
                if re.search('完成|满\\s*\\d|达标|考核|签到|符合|全程|后可|申请|参加.*可',line):return '有条件提供'+name
                return '可提供'+name
    if re.search('志愿(?:服务)?(?:时长|工时)|志愿小时',text):return '仅说明志愿时长'
    return '证明未说明'

@lru_cache(5000)
def category(title,tags,source_hint=''):
    if re.search('关闭校园网|校园网.{0,8}(?:中断|暂停|停用)|校园网络维护|断网|停水|停电|停气|停暖',title):return ('校园生活','水电网络')
    if '停课' in title:return ('教务与升学','选课与教学')
    # Student intent wins over the issuing unit.
    if PRACTICE.search(title) and not re.search('奖学金|评优|表彰|大赛|竞赛',title):
        return ('实践与志愿',next((s for s,r in SCENES[0][1] if re.search(r,title)),'社会实践'))
    if re.search('职业规划大赛|创新创业大赛|设计大赛|竞赛|黑客松|挑战杯|腾飞杯|蓝桥杯',title):return ('竞赛与科研','学科竞赛')
    for section,options in SCENES[1:]:
        for sub,pattern in options:
            if re.search(pattern,title):return section,sub
    if source_hint=='125':return '实习与就业','宣讲会'
    if source_hint=='8':return '讲座与文体','讲座论坛'
    fallback={'教务':('教务与升学','教学事务'),'科研':('竞赛与科研','科研项目'),'讲座':('讲座与文体','讲座论坛'),'场馆':('校园生活','图书馆与场馆'),'文体':('讲座与文体','文体活动'),'生活':('校园生活','办事与服务')}
    return next((fallback[t] for t in tags if t in fallback),('校园生活','其他校务'))

def grouping(a,p):
    tags=tuple(a.get('tags') or [])
    hint=next((r['site'] for r in a.get('refs',[]) if r.get('site') in ('8','125')),'')
    a['section'],a['subsection']=category(a['title'],tags,hint)
    a['proof']='';a['companyGroup']=''
    if a['section']=='实践与志愿':
        a['proof']=proof(a['body'])
    if a['section']=='实习与就业':
        a['companyGroup']='未分组'
        for name,words in (p.get('companies') or {}).items():
            if any(w and len(w)>=2 and w in a['title'] for w in words):
                a['companyGroup']=name
                break


@lru_cache(6000)
def audience(text):
    clean=re.sub(r'(?:(?:[一二三四五六七八九十\d]{1,3})[.、． ]*)?(参赛对象|参赛资格|参赛人员|参赛范围|报名对象|参加对象|参与对象|申请对象|面向人群|招募对象|适用对象|活动对象)(?:及要求|及条件|和要求)?[：:\s]*',r'\1：',text)
    for segment in re.split(r'[。\n；]',clean):
        line=re.sub(r'^[(（]?[一二三四五六七八九十\d]+[、.．）)]','',segment.strip())
        if re.search(r'微信|电话|@|\d{7}|同学们：|委托|推荐单位|负责上报|审核.*信息|为准的',line):continue
        m=re.search(r'(?:面向(?:高等院校)?|参赛对象：|参赛资格：|参赛人员：|参赛范围：|报名对象：|参加对象：|参与对象：|申请对象：|面向人群：|招募对象：|适用对象：|活动对象：|仅限|只限|申请人须为|参赛者须为)(.+)',line)
        part=m[1] if m else line
        if not (re.search(r'本科|硕士|博士|在校|学生|研究生|全校|各年级|同学|本研|大学生|全日制|师生|高职|大[一二三四]|不限专业|团队成员须',part) and (m or re.search(r'在校.{0,12}生|全日制|全校同学|全体学生|所有同学',part))):continue
        if not m and len(part)>90:continue
        part=re.split(r'[，,](?:鼓励|具体|要求|原则|参赛|每|可|注意|均|请|但|报名|在|通过|需|须|不得|其中)',part)[0]
        if 2<=len(part)<=110:return part.strip('，、 ：')
    return ''

def has_audience(body):
    return bool(audience(body) or re.search(r'不限专业|所有同学|面向全校|本校学生|全体同学|全校学生|参赛对象|在校学生|全日制|本研学生|在校大学生|大学生均可',body))

def role_issue(a,p):
    if not (p.get('identity') or p.get('grade') or p.get('major')):return ''
    text=a['title']+'。'+a['body'][:4500]
    grad=bool(re.search('研|硕|博',p.get('identity','')+p.get('grade','')))
    bachelor=bool(re.search('本科|大[一二三四五]',p.get('identity','')+p.get('grade','')))
    for m in re.finditer(r'(?:只面向|仅面向|面向|限于|仅限|参加对象|适用对象|招募对象|参赛对象|参赛资格|报名对象|申请对象|申请人须为|参赛者须为|仅招收|只招收|限)([^。\n；]{1,95})',text):
        part=m[1]
        if re.search('不限|限制|时间|报名费',part[:4]):continue
        if bachelor and re.search('研究生|硕士|博士',part) and not re.search('本(科|硕)|大专|本科生',part):return '面向研究生'
        if grad and '本科生' in part and not re.search('本硕|研究生|硕士|博士|本科生及以上',part):return '面向本科生'
        if '硕' in p.get('identity','') and '博士生' in part and not re.search('硕士|研究生',part):return '限博士生'
        if p.get('grade'):
            grades=re.findall('[大研博][一二三四五]',part)
            if grades and p['grade'] not in grades and not re.search('及以上|以上|以下|至|到|[~—-]|、[一二三四五]',part):return '年级不符'
            g=re.search(r'([大研博])([一二三四五])(?:年级)?(?:及)?以上',part)
            if g and p['grade'].startswith(g[1]) and len(p['grade'])>=2:
                chars='一二三四五'
                if 0<=chars.find(p['grade'][1])<chars.index(g[2]):return '年级不符'
        if re.search('专业(?:在校|全日制|学生|同学|本科|研究生|$)',part) and not re.search('不限专业|专业不限|跨专业|不限于',part):
            target=field(part)
            if target and p.get('major') and not target[1].search(p['major']):return '限定其他专业'
    return ''

def state(a,instant):
    """Eligibility for this action and the last known date of the whole item are separate."""
    title=a['title']; body=a.get('body') or ''
    today=instant[:10];stamp=a.get('date') or ''
    slots=a.get('slots') or []
    signup=[s for s in slots if s['kind']=='signup']
    selected=a.get('nextSlot') or {}
    day=a.get('eventEnd') or a.get('occurs','') or a.get('event','')
    last=max([s['date'] for s in slots]+[day or ''])
    deadline=selected.get('date','')
    past=a.get('status') in ('报名已截止','已截止','活动已结束','已结束','已取消','往期参考') or bool(a.get('expiredBefore'))
    if a.get('expiredBefore'):last=max(last,a['expiredBefore'])
    if signup and not a.get('done') and all(x.get('status')=='已截止' for x in signup):past=True
    if day and not selected and (day<today or (day==today and a.get('ends') and a['ends']<=instant[11:16])):past=True
    if OLD.search(title) or CANCEL.search(title+body[:250]) or a.get('replacedBy'):
        past=True
        if not last or CANCEL.search(title):last=stamp
    if a.get('conflict') and not (OLD.search(title) or CANCEL.search(title+body[:250]) or a.get('replacedBy')):return 'pending',''
    if past:return 'expired',last
    # Recording participation suppresses reminders. It must not erase the
    # source's live registration window or make the user's mark irreversible.
    if not selected and (a.get('done') or a.get('handled')):
        pending=[s for s in (slots if a.get('handled') else signup) if s.get('status')!='已截止' and
                 (s['date']>today or s['date']==today and (s.get('clock') or '23:59')>instant[11:16])]
        if pending:
            slot=min(pending,key=lambda s:(s['date'],s.get('clock') or '23:59'))
            if slot.get('start') and slot['start']+'T'+(slot.get('startClock') or '00:00')>instant[:16]:return 'future',last
            if slot['date']==today and not slot.get('clock') and slot.get('kind')!='event':return 'pending',last
            return 'active',last
    if selected:
        if selected.get('start') and selected['start']+'T'+(selected.get('startClock') or '00:00')>instant[:16]:return 'future',last
        if deadline==today and not selected.get('clock') and selected.get('kind')!='event':return 'pending',last
        return 'active',last
    if a.get('guide') or re.search('办事指南|办理流程|办事流程|申请流程|管理办法|实施办法|管理规定|办事指引',title):
        return 'guide',''
    if day and day>=today:return 'active',last
    if stamp:
        try:
            age=(date.fromisoformat(today)-date.fromisoformat(stamp)).days
            if age>90:return 'expired',''
            if age<0:return 'pending',''
        except ValueError:return 'pending',''
    if not body:return 'pending',''
    # Undated running stories must not look actionable. Preserve them for direct
    # consultation. A dated, ongoing event or an evergreen guide returned above.
    if not stamp and not re.search('长期有效|长期招募|常年招募|持续招募|长期开放|滚动报名',body):
        return 'stale',''
    if CONTEST.search(title) or PRACTICE.search(title) or re.search('报名|申请|招募|实习|招聘|征集',title):
        # A long-open opportunity needs supporting evidence. Do not promote an
        # old undated sign-up announcement just because its page is still up.
        if stamp and age>30 and not re.search('长期有效|长期招募|常年招募|持续招募|长期开放|滚动报名',body):return 'stale',''
        return 'pending',last
    return ('current' if stamp or a.get('must') else 'pending'),last

def requirement(a):
    lines=[audience(a['body']) or '']
    t=a['body']
    if re.search('个人赛|个人参赛|个人报名|个人参加|单人|独立参赛',t) and not re.search('禁止个人|不接受个人|不允许个人',t):lines.append('可个人参加')
    elif re.search('只接受团队|组队参赛|团队赛|必须组队|须组队',t):lines.append('需组队')
    if re.search('免报名费|免费参加|不收取.{0,6}费用|不收取报名费|免收报名费',t):lines.append('免报名费')
    if a.get('proof'):lines.append(a['proof'])
    return ' · '.join(x.strip('，。：: ') for x in lines if x)[:96]

def attach(a,p,instant,excluded=False):
    grouping(a,p)
    a['validity'],a['lastDate']=state(a,instant)
    stale=a['validity'] in ('expired','stale')
    a['unavailable']=bool(excluded)
    a['specialty']=''
    a['requirements']=''
    major=p.get('major','')
    if a['section']=='竞赛与科研' and major and CONTEST.search(a['title']):
        a['specialty']=area_match(major,a['title'],a['body'],a.get('track',''))
    if role_issue(a,p) and (a['section'] in ('竞赛与科研','实践与志愿','实习与就业') and not a.get('must')):excluded=True;a['unavailable']=True
    if a['validity']=='stale':a['status']='有效期待核'
    if stale or excluded:
        a['eligible']=False
        a['priority']=99
        a['urgent']=False
    if a['eligible'] and a['specialty']=='direct':a['feedScore']+=35
    if a['eligible'] and a['specialty']=='none' and not a['active']:
        a['eligible']=False;a['priority']=99
    if a['validity']=='future':a['status']='即将开放'
    if a['validity']=='pending' and a.get('nextSlot') and not a['conflict']:a['status']='今天核实'
    if not stale and a.get('body') and (a['eligible'] or a['active'] or a['priority']<99):
        a['requirements']=requirement(a)
    if stale or excluded or a['specialty']=='none' or a.get('priority',99)>=99 and not a.get('eligible'):
        label='low'
    elif a['validity']=='pending' or a['conflict']:label='pending'
    elif a['specialty'] in ('near','unknown'):label='near'
    else:label='direct'
    if not stale and not excluded and a['validity']=='pending' and a['active']:label='pending'
    a['level']=label

def personal_time(w,a,missing,wrong):
    opts=w.get('filters') or {}
    text=a.get('occurrence','')
    times=[f'{int(h):02}:{m or "00"}' for h,m in re.findall(r'(?<!\d)([01]?\d|2[0-3])(?:[:：时点])([0-5]\d)?',text)]
    if '下午' in text or '晚上' in text or '晚间' in text:
        times=[str(int(t[:2])+12)+t[2:] if int(t[:2])<12 else t for t in times]
    part=opts.get('period')
    if part or opts.get('freeTime'):
        if not times:missing.append('具体时段')
        else:
            n=int(times[0][:2])
            if part in ('今晚','明晚','晚上','晚间') and n<18:wrong.append('非晚间')
            if part in ('上午','早上') and n>=12:wrong.append('非上午')
            if part=='下午' and not 12<=n<18:wrong.append('非下午')
            if opts.get('freeTime'):
                bounds=re.findall(r'\d\d:\d\d',opts['freeTime'])
                if len(bounds)==2:
                    if times[0]<bounds[0] or times[0]>bounds[1] or len(times)>1 and times[-1]>bounds[1]:wrong.append('空闲时段不合')
                    elif len(times)<2:missing.append('活动结束时间')
    if opts.get('endBy'):
        if len(times)<2:missing.append('活动结束时间')
        elif times[-1]>opts['endBy']:wrong.append('结束太晚')

def more_conditions(w,a,missing,wrong):
    f=w.get('filters') or {}
    if f.get('grade') or f.get('identity'):
        reason=role_issue(a,f)
        if reason:wrong.append(reason)
    if f.get('season') and not re.search('暑假|暑期' if f['season']=='暑期' else '寒假|寒期',a['title']+a['body'][:120]):wrong.append('实践时段')
    if f.get('proof'):
        pr=a.get('proof') or proof(a['body'])
        if pr=='不提供证明':wrong.append('不提供证明')
        elif f['proof'] not in pr:missing.append(f['proof'])
    if f.get('hours') and not re.search('志愿(?:服务)?(?:时长|工时)|志愿小时',a['body']):missing.append('志愿时长')
    if f.get('intern') and not re.search('实习(?:岗位|生|招聘|计划|工作|机会|项目|职位|面试)|暑期实习|寒假实习|日常实习',a['title']+a['body'][:1600]):
        wrong.append('未明确招聘实习')
    if f.get('companyGroup') and a.get('companyGroup')!=f['companyGroup']:wrong.append('企业分组')
    if f.get('period') or f.get('endBy') or f.get('freeTime'):personal_time(w,a,missing,wrong)
    if f.get('maxTeam')==2:
        t=a['body']
        allows_solo=bool(re.search('单人|个人参赛|个人报名|个人赛|独立参赛|个人参加|个人或团队|无需组队|以个人',t) and not re.search('不接受个人|必须组队|不允许个人',t))
        if not allows_solo:
            if re.search(r'(?:每队|团队|队伍)(?:须|必须|应|至少|限|由|需|为|人数为){0,3}[三四五六七八九3-9](?:[-~至—][4-9])?人|(?:至少|不少于|最低)[三四五3-9]人',t):wrong.append('团队人数')
            elif not re.search('(?:2人|两人|1-2|2[-~—至])',t):missing.append('团队人数')
    if f.get('major') and w.get('kind')=='竞赛':
        level=area_match(f['major'],a['title'],a['body'],a.get('track',''))
        if level=='none' or (level=='near' and f.get('strict')):wrong.append('专业方向')
        elif level=='unknown':missing.append('专业方向')
    if w.get('kind')=='竞赛' and (not CONTEST.search(a['title']) or re.search('启动仪式|宣讲会|赛前培训|解读会|动员大会|经验分享|颁奖典礼|培训讲座',a['title'])):wrong.append('非竞赛报名')
    if w.get('kind')=='实践' and not (PRACTICE.search(a['title']) or PROOF.search(a['body'])):wrong.append('非实践活动')

def level_for(a,p):
    """An unknown date or a hard exclusion cannot be upgraded by a model."""
    if a.get('validity') in ('expired','stale') or a.get('unavailable') or a.get('specialty')=='none':return 'low'
    if a.get('conflict') or not a.get('hasBody',bool(a.get('body'))) or a.get('validity')=='pending':return 'pending'
    if a.get('specialty')=='near':return 'near'
    if a.get('must') or a.get('active') or a.get('specialty')=='direct' or a.get('eligible') or a.get('fav'):return 'direct'
    if not p.get('configured'):return 'pending'
    return 'near' if a.get('category') in (p.get('topics') or []) else 'low'
def relation(a,p):
    """A ranking signal or an active watch alone never proves a mandatory task."""
    def mark(label,why,kind):
        return dict(label=label,reason=why.strip('。；， ：')[:94],tone=kind)
    if a.get('owner'):return {}
    title=a.get('title','');body=a.get('body','')
    if a.get('validity') in ('expired','stale') or a.get('archived'):
        return mark('已结束' if a.get('validity')=='expired' else '有效期待核','保留原文供核对','low')
    if not body:return mark('条件待核实','当前只读到标题','pending')
    if a.get('conflict'):return mark('时间待核实','不同来源给出的安排有出入','pending')
    issue=role_issue(a,p)
    if issue:return mark('不适用',issue,'low')
    if a.get('done'):return mark('已报名','请核对下一阶段的安排','direct')
    identity=p.get('identity','') or ''
    grade=p.get('grade','') or ''
    undergrad=bool(re.search('本科|大[一二三四五]',identity+grade))
    graduate=bool(re.search('研|硕|博',identity+grade))
    if '停课' in title and re.search('本科生课程|研究生课程',body):
        target='本科生课程' if undergrad else '研究生课程' if graduate else ''
        clauses=[s for s in re.split(r'[。\n；]',body) if target in s and '停课' in s and not re.search('教师|负责|办理',s)] if target else []
        if clauses:return mark('课表提醒',clauses[0],'near' if '不停课' in clauses[0] else 'direct')
        return mark('课表提醒','本科和研究生课程安排可能不同，请按课表核对','pending')
    if a.get('urgent') or re.search('停[课电水气网运暖]|断网|临时关闭|停用|网络维护',title):
        return mark('留意影响','、'.join(a.get('areas',[])) or a.get('risk') or '按所在校区和实际安排核对','near')
    if a.get('validity')=='future':return mark('尚未开放','可以先准备材料，等开放后再提交','pending')
    if a.get('validity')=='pending':return mark('条件待核实','截止时刻或有效时间还需核实','pending')
    # A narrow quantifier must match the profile in the SAME clause as the obligation.
    for s in re.split(r'[。\n；！？]',body[:7000]):
        if not re.search('必须|务必|均须|均需|应当|必须于|须在|须于|须完成|需完成',s):continue
        if len(s)>145 or re.search('无需|不必|不要求|非必须|原则|建议|自愿|鼓励|如有|符合条件|有意|报名的|参赛|申请人|获奖|入围|已经|院系|学院|教师|负责人|未通过|未完成|专业|班级|除外|部分|新生|毕业|选修|校区|级学生|级本科|届|可选|若|如需|拟参加|有需要|获得|候选|课程组',s):continue
        m=re.match(r'^(?:请|要求)?(全校(?:全体)?(?:学生|师生|本科生|研究生)|(?:所有|全体)(?:在校)?(?:同学|学生|本科生|研究生|师生)|(?:全体|所有)?[大研博][一二三四五](?:全体)?(?:学生|同学|本科生|研究生)?)(?:均|都)?(?:必须|务必|须|需|应当|[，,]请务必)',s.strip())
        if not m:continue
        who=m[1]
        if ('本科' in who and not undergrad) or ('研究生' in who and not graduate):continue
        g=re.search('[大研博][一二三四五]',who)
        if g and (not grade or grade!=g[0]):continue
        if not g and not (undergrad or graduate or identity in ('学生','本科生','研究生')):continue
        if not re.search(r'提交|填写|登记|报到|完成|确认|办理|参加|选课|注册|签署|缴纳|填报',s):continue
        return mark('必须办理',s,'required')
    if a.get('specialty') in ('near','none') and not a.get('must'):
        return mark('间接相关','与所填专业有交叉，先核对赛题方向' if a['specialty']=='near' else '和所填专业方向不同，请核对赛题','near')
    audience_line=audience(body)
    if not audience_line:
        m=re.search('全校(?:师生|学生|同学)|所有在校生|所有同学|全体学生|全体同学|在校大学生均可|不限年级',body)
        if m:audience_line=m[0]
    event=bool(CONTEST.search(title) or PRACTICE.search(title) or re.search('活动|报名|招募|讲座|论坛|报告会|分享会|演出|宣讲会|社团|体验营|工作坊|读书会',title))
    if event:
        if not audience_line:return mark('条件待核实','原文未明确参加对象，请先核对资格','pending')
        grade_set=re.findall('[大研博][一二三四五]',audience_line)
        if grade_set and grade not in grade_set:
            return mark('条件待核实','核对年级 · '+audience_line,'pending')
        if re.search('20\\d\\d级|届毕业生|专业排名|成绩排名|学分|绩点|推荐资格|符合.{0,8}要求|资格审查|经推荐|限额|相应资格|必须组队|有意向|已报名|名单',audience_line):
            return mark('条件待核实',audience_line,'pending')
        if re.search('专业|学院',audience_line) and not re.search('不限专业|专业不限|所有专业|各学院均|各专业均',audience_line):
            if ('学院' in audience_line and (not p.get('college') or p['college'] not in audience_line)) or ('专业' in audience_line and (not p.get('major') or p['major'] not in audience_line)):
                return mark('条件待核实',audience_line,'pending')
        broad=bool(re.search('全校师生|全校学生|全校同学|所有在校生|所有同学|全体学生|全体同学|在校大学生|本研学生|在校生',audience_line))
        matched=(undergrad and ('本科' in audience_line or '本硕' in audience_line)) or (graduate and ('研究生' in audience_line or '硕士' in audience_line and '硕' in identity or '博士' in audience_line and '博' in identity))
        if not (broad or matched or grade and grade in grade_set):return mark('条件待核实',audience_line,'pending')
        if CONTEST.search(title) and not a.get('nextSlot'):return mark('报名待核实','缺少明确的报名时间','pending')
        if re.search('仅限|必须|须具备|且须|需通过|不得|只允许|限于',body[:2000]) and re.search('仅限.{0,12}学院|须具备|且须|需通过|限定专业|仅限.{0,12}专业|成绩要求|资格审查|有.+经历|持有.+证书',body[:2000]):
            return mark('条件待核实',audience_line+' · 另有资格要求','pending')
        return mark('可以参加',a.get('requirements') or audience_line,'direct')
    if a.get('must'):return mark('全校安排',a.get('risk') or '留意通知中的适用范围','direct')
    if a.get('active'):return mark('追踪中','这条通知有变化时会提醒你','direct')
    if audience_line:return mark('适用范围',audience_line,'near')
    if re.search(r'必须|务必|均须|均需|应当|须在|须于|须完成|需完成',body[:1200]):
        return mark('范围待核实','尚未确认你属于必办人群，请核对适用对象','pending')
    return {}
