"""Topic continuity, source diversity, and bounded evidence for overview questions."""
from __future__ import annotations

import re
from urllib.parse import urlsplit
import radar_rules as rules
import radar_store as st
import radar_sources as src
import radar_cards as cards

# Only bare pagination inherits the complete earlier filter. A named new
# topic or an instruction to take an action is deliberately not pagination.
MORE_START=re.compile(r'^(?:(?:那|请|能不能|能否|可以|麻烦|帮我|给我|你|就|除了这些|除了上面这些|除此之外)){0,6}(?:还有没有|还有|还|有没有|有其他|有别的|再来|再给我|给我更多|有无|再|继续|更多|其他|其它|别的|换一批|换几条|换几个|补充|多|能再)')
MORE_WORDS=re.compile('其他|其它|别的|更多|同类|相关|类似|不同|新的|还有|有没有|没有|有无|有哪些|什么|哪些|需要注意|公开|可参考|消息|通知|结果|资料|案例|安排|信息|补充|来源|渠道|内容|推荐|情况|搜索|可以|给我|帮我|看看|一下|一批|几个|几条|几份|一些|一点|一点儿|两条|[多再有找搜查翻看些点个别的新啥能了吗嘛呢没吧么呀啊]')
def more(q):
    s=re.sub(r'[\s，,。？！?!.、…～~]+','',q)
    if not 2<=len(s)<=44 or s in ('有没有','有无','多吗','还有事','继续追踪'):return False
    m=MORE_START.match(s)
    return bool(m and not MORE_WORDS.sub('',s[m.end():]))

# Match each explicit academic or campus subject on its own terms. This also
# handles different spellings used by the exam office and by students.
ALIASES=(
    ('四六级',r'四[、/和及与或\s]*六级|四级(?:和|及|、|/)?六级|四级|六级|(?<![a-z])cet(?:[-\s]?[46](?:[/、][46])?)?(?![a-z])',('23','1','2','161')),
    ('期末',r'期末(?:考试|教学|安排|考)?|考试周',('2','23','11')),
    ('停课',r'停课|调停课|暂停授课|停调课',('2','22','1')),
    ('选课',r'选课|退课|选修课报名|补选课程|调整课程选修',('22','2','11')),
    ('缓考',r'缓考|延期考试',('23','2','11')),
    ('转专业',r'转专业|专业准入|专业分流',('26','2','29')),
    ('奖学金',r'奖学金|奖助学金|奖助金',('97','10','284')),
    ('助学金',r'助学金|助困金|困难补助',('97','10','12')),
    ('推免',r'保研|推免|推荐免试|免试攻读',('24','90','86')),
    ('考研',r'考研|研考|硕士(?:研究生)?(?:招生|考试|复试|调剂)|研招(?:考试|网报)|研究生招生考试',('88','86','1')),
    ('图书馆',r'图书馆|自习室|钱学森馆|图书资料中心|馆舍开放|借书处|阅览室',('0','1','14')),
    ('校园卡',r'校园卡|一卡通|补卡|学生卡',('1','14','0')),
    ('校车',r'校车|班车|接驳车|通勤车|校区摆渡车',('14','15','1')),
    ('校园网',r'校园网|校园无线网|断网|网络中断|网络暂停|网络维护|暂停网络|网络服务调整',('1','0','15')),
    ('停水',r'停水|供水中断|暂停供水|供水暂停',('14','15','1')),
    ('停电',r'停电|供电中断|暂停供电|供电暂停',('14','15','1')),
    ('宿舍',r'宿舍|学生公寓|寝室|宿管',('14','15','10')),
    ('食堂',r'食堂|餐厅|供餐|餐饮服务',('14','15','1')),
    ('放假',r'放假|假期安排|寒暑假安排|调休|行课校历',('1','0','2')),
    ('讲座',r'讲座|学术报告|论坛|讲堂|研讨会|报告会|讲坛',('8','61','7')),
    ('演出',r'演出|音乐会|演唱会|文艺晚会|话剧|汇演',('7','6','0')),
    ('展览',r'展览|画展|摄影展|展览会|展览预告',('7','6','0')),
    ('社团',r'社团|百团大战',('6','7','10')),
    ('交换生',r'交换生|交流交换|交换项目|交换学习',('112','9','13')),
    ('留学',r'留学|海外学习|出国研修|访学项目',('9','112','13')),
    ('毕业',r'毕业典礼|毕业手续|离校手续|毕业证书|毕业审核',('27','1','2')),
)
PATTERNS={k:re.compile(pattern,re.I) for k,pattern,_ in ALIASES}
SITES={k:ids for k,_,ids in ALIASES}
KIND_SITES={'竞赛':('3','4','46','48'),'实践':('6','7','286','289'),'实习':('125','0','1')}
BROAD=re.compile('有哪些|有什么|有啥|新闻|汇总|汇总一下|整理一下|总结一下|综合|通知|消息|资料|公告|查一查|多查|多找|最近|近期|安排|情况|最新|新动态|有关信息|看看|找找|一览|相关|查查|列出')
DETAIL=re.compile('怎么|如何|哪里|几点|哪天|哪儿|什么时候|需要什么|流程|哪一节|上课吗|停课吗|断网吗|多久|多少钱|能否|能不能|办理|补卡|补办|入口|在哪里|是否|可不可以|什么时候|截止到|提交什么|需要哪些|怎样|地址|网址|链接|抵达')
GENERIC=re.compile('^(?:学校|校内|交大|消息|最新|消息通知|安排|通知|信息|公告|查一下|刚才|上面|什么|近期|其他|要求|资料|结果|报名|今天|现在|最近|有哪些|这个|有关|新闻|情况|大学|学生|关于|需要|说明|更多|我要查|官网|还有|已经|大学生|时间|查询|本周末|本周|报名时间|有没有|查找|通知公告|最新通知|看看|查询一下|找一下)$')
def topics(text):
    found=[]
    for k,pat in PATTERNS.items():
        m=pat.search(text)
        if m:found.append((m.start(),k))
    names=[k for _,k in sorted(found)]
    if '上课' in text and '停课' not in names and '四六级' not in names:names.append('停课')
    if '四六级' in names:
        # Auxiliary effects narrow an exam query, they are not a request for
        # unrelated maintenance bulletins on the same campus.
        names=[k for k in names if k not in ('停课','校园网')]
    return names

def plain_subject(q):
    """Open topics, e.g. 西迁纪念活动有什么通知, keep their literal subject."""
    if len(q)>70:return ''
    s=q.strip()
    prefix=re.compile('你|请问|请|帮我|给我|我想|想|查一下|查查|查询|找一下|找找|搜索|了解一下|看看|看下|查|找|看|最近|近期|学校|校内|交大|西安交大|西安交通大学|关于|有没有|有哪些|有什么|有啥|最新|的')
    tail=re.compile(r'(最近|现在|近期|最新|相关|有无|有没有|有哪些|有什么|什么|有|啥|的|吗|呢|通知|信息|消息|公告|资料|安排|情况|新闻|动态|[？?！!。])$')
    while m:=prefix.match(s):s=s[m.end():]
    while m:=tail.search(s):s=s[:m.start()]
    if re.fullmatch(r'[\u4e00-\u9fffA-Za-z0-9·]{2,16}',s) and not GENERIC.match(s) and not re.search('怎么|如何|哪|什么|这里|这个|能否|查查|找到|能不能|讲一下|参加|有没有|帮我|报名|专业|个人|相关|时候|我的|适合|现在|不用|周末|校区|什么|我要|起来|找找|想要|提醒|看看|跟踪|追踪|盯着|活动$|多少|学校的|大[一二三四]',s):
        return s
    return ''

def titled(names,d):
    if not names:return True
    title=d['title']
    for k in names:
        if PATTERNS[k].search(title):return True
        if k=='讲座' and ('讲座' in d.get('tags',[]) or any(r.get('site') in ('8','61') for r in d.get('refs',[]))):return True
        if k=='图书馆' and d.get('browserSnapshot'):return True
        # Secondary mentions are not primary evidence. Allow a useful source
        # with a generic heading only when the lead explicitly concerns the topic.
        if re.search('提示|安排|临时|调整|中断|变动|变更|通知|公告|说明',title) and not re.search('招生|答辩|招聘|实践|志愿|竞赛|大赛|招募|招新|推免|资格考核',title):
            lead=(d.get('body') or '')[:150]
            if PATTERNS[k].search(lead) and re.search('期间|考试|时间|临时关闭|临时调整|开放|选课|报名|申请|安排',lead):return True
    return False

def fingerprint(d):
    # Exclude a reprint by title/date, and the same page under another title.
    name=rules.plain(rules.short(d.get('title','')))
    keys=[st.key('uri:'+src.canonical(d['url']))] if d.get('url') else []
    if name and len(name)>=6:
        keys.append(st.key('item:'+name+'|'+(d.get('date') or '')))
    return keys

def valid_keys(values):
    if not isinstance(values,list):return []
    return list(dict.fromkeys(k for k in values[:100] if isinstance(k,str) and re.fullmatch(r'[0-9a-f]{20}',k)))[:96]

def publisher(d):
    return (d.get('publisher') or d.get('source') or next((r.get('name') for r in d.get('refs',[]) if r.get('name')),'') or urlsplit(d['url']).hostname or '公开原文').split(' · 指南摘要')[0]

def routes(names,kind,options,sites,skip=()):
    """Round robin by subject with separate sources for news and administration."""
    groups=[SITES[k] for k in names] or [KIND_SITES.get(kind,())]
    priorities=[group[i] for i in range(max(map(len,groups))) for group in groups if i<len(group)]
    candidates=[k for k in dict.fromkeys([*priorities,*options]) if k in sites and not sites[k].get('verifiedPage')]
    if not candidates:return []
    candidates.sort(key=lambda k:(k in skip,k not in priorities))
    out=[];hosts=set()
    for sid in candidates:
        site=sites[sid]
        host=urlsplit(site['url']).hostname
        if host in hosts and len(out)<2:continue
        out.append(sid);hosts.add(host)
        if len(out)>=3:break
    return list(dict.fromkeys(out+candidates))[:3]

def diverse(docs,limit):
    """Prefer different official channels, preserving the top-ranked candidate."""
    used=set();seen=set();top=[];extras=[]
    for d in docs:
        ids=fingerprint(d)
        if any(k in seen for k in ids):continue
        seen.update(ids)
        who=publisher(d)
        (extras if who in used else top).append(d)
        used.add(who)
    return (top+extras)[:limit]

def kind_label(d):
    for label,pattern in [('课程调整','停课|调课|补课'),('网络服务','校园网|网络|断网'),('考试安排','考试|考场|准考证|期末教学'),('出行安排','班车|校车|交通|接驳车'),('开放安排','开放时间|开馆|闭馆|开放安排'),('报名事项','报名|招募|选课'),('办事说明','指南|办理|流程'),('活动预告','讲座|报告会|论坛|演出')]:
        if re.search(pattern,d['title']):return label
    return '通知要点'

def best_quote(facts,query,profile):
    if not facts:return None
    # Distinct practical consequences of one event need distinct evidence.
    heading=facts[0]['title']
    def score(f):
        phrase=f['quote']
        n=0
        if re.search('网络|断网|校园网|供电|停电|停水|供水',heading) and re.search('断网时间|停电时间|停水时间|网络中断时间|暂停供[水电]时间',phrase):n+=45
        if '停课' in heading and '停课' in phrase:
            n+=15
            graduate=bool(re.search('研究生|研一|研二|研三|硕士|博士',query) or '本科' not in query and re.search('研|硕|博',profile.get('identity','')))
            if ('研究生' if graduate else '本科生') in phrase:n+=35
        if re.search('截止|截至|时间|办理|申领|地点|开放|暂停|提醒|请注意|不得|必须|请于',phrase):n+=4
        if re.search(r'\d{1,2}(?:月|日|[:：]\d{2}|时|节)',phrase):n+=6
        if len(phrase)>140:n-=4
        if re.search(r'[:：]$',phrase):n-=20
        return n
    return max(facts,key=score)

def concise(quote):
    text=re.sub(r'^\s*(?:[一二三四五六七八九十]+[、.]|\d{1,2}[、.](?!\d))\s*','',quote)
    # Prefer the complete clause over cutting a date or time in half.
    take=72
    if len(text)>take:
        border=re.search(r'[。；！？\n]',text)
        if border and 26<=border.start()<=102:return cards.clip(text[:border.start()],102)
        stops=list(re.finditer(r'[，,。；！？\n]',text[:take]))
        if stops and stops[-1].start()>=28:return cards.clip(text[:stops[-1].start()],take)+'…'
        if re.match(r'.*?(?:\d|第|[年月日])$',text[:take]):take=92
    return cards.clip(text,take)

SYNTHESIS="""将本轮同一主题的公开材料合并为一句自然的结论，优先回答学生最关心的变化或下一步。只返回 {"answer":"一句话，最多65字","cite":[原文段落编号]}。每个事实都必须有对应的段落编号，禁止标题代替证据。多份材料分别说明不同影响时，结论应覆盖至少两份，不能把多个渠道的重复转载当成独立通知。按学生身份区分本科生课程与研究生课程、校区、日期、时段，不给出原文没有的限制或特权。保留“原则上”“部分”等限定。禁止链接、操作回执、空泛套话、引用编号出现在正文。单一来源如实概括，不能声称已交叉印证。没有充分依据就返回空字符串和空数组。"""

def safe_summary(s,refs,q,p):
    if not 4<=len(s)<=82 or re.search(r'[\n<>#*]|已帮你|已为你|已报名|已提醒|已收藏|已添加|已追踪|已订阅|已办理|已成功|我会|保证报名|无需核实|全部通知|全部来源|所有通知|全网|参考资料|原文编号|证据编号|\[\d',s):
        return False
    source='\n'.join(f['title']+'\n'+f['quote'] for f in refs)
    if re.search('全部|全校所有|一律|均停课|全部停课',s) and not re.search('全部|所有|一律',source):return False
    if '停课' in s:
        if re.search('本科.{0,12}(?:不停课|照常上课|正常上课)',s) and not re.search('本科.{0,22}(?:不停课|照常上课|正常上课)',source):return False
        if re.search('研究生(?:课程|的课)?(?:也|均|全部)?停课',s) and not re.search('研究生(?:课程|的课)?(?:也|均|全部)?停课',source):return False
        if '研究生' in s and '原则上不停课' in source and '原则上' not in s:return False
    for term in ('本科生','研究生','临时关闭','截止','创新港','雁塔','兴庆','曲江','免费','延期','提前','取消','暂停报名','仅限','全校','新生','准考证'):
        if term in s and term not in source:return False
    return True


# Where an answer requires a particular kind of evidence, a notice on the
# parent topic alone cannot stand in for that evidence.
FACETS={
 '口试':('口语|口试|cet[- ]?set','口语|口试|cet[- ]?set'),
 '准考证':('准考证','准考证'),
 '查分':('成绩查询|查询成绩|查分|出分|成绩单|查成绩','成绩查询|查询成绩|查分|成绩公布|考生成绩|成绩报告单|成绩单|查询.*?成绩'),
 '报名':('报名|报考|补报|报上名|能报','报名|报考|补报'),
 '缴费':('缴费|交费|付费|收费标准|报名费','缴费|交费|费用|支付|收费|报名费|免费'),
 '考场安排':('考场|考点|考室|座位号|哪里考|在哪考','考场安排|考点安排|考点地址|考场分布|考室|座位号|准考证.{0,15}(?:地点|考场)|考场.{0,10}(?:地点|位置|查询|分布|编号)|考试地点|入场须知'),
 '课程调整':('停课|上不上课|上课|课程|调课|要上吗','停课|正常上课|课程调整|调课|暂停授课'),
 '网络':('校园网|断网|网络|连网|上网','校园网|断网|网络中断|网络服务|无线网|有线网'),
 '申请材料':('申请材料|哪些材料|什么材料|交什么|提交什么','申请材料|申报材料|需要提交|需提供|申请表|所需材料|材料清单|证明材料|提交材料'),
 '申请资格':('资格|条件|哪些人|能申请吗|能不能申请','资格|申请条件|评选条件|对象|须为|限于|面向|可申请|方可申请|不得申请'),
 '末班车':('末班|最后一班','末班|最后一班|时刻表|运行时间|班次|发车时间'),
 '站点':('站点|乘车地点|上车|在哪坐','站点|乘车地点|候车|乘车点|上车点|停靠|发车地点'),
}
BY_NAME={'四六级':('口试','准考证','查分','报名','缴费','考场安排','课程调整','网络'),
         '期末':('考场安排','课程调整'),'考研':('准考证','报名','缴费','考场安排','查分'),
         '奖学金':('申请材料','申请资格'),'助学金':('申请材料','申请资格'),
         '转专业':('申请资格','申请材料'),'校车':('末班车','站点')}
def facets(names,q):
    if len(names)!=1:return []
    labels=BY_NAME.get(names[0],())
    return [label for label in labels if re.search(FACETS[label][0],q,re.I)]
def on_facet(labels,d):
    if not labels:return True
    body=d.get('body') or ''
    t=d['title']+'\n'+body[:15000]
    def matches(label):
        if label=='报名':
            # “已经报名的考生” is not evidence of an open registration window.
            return bool(re.search('报名|报考|补报',d['title']) or re.search('报名时间|报名方式|报名须知|报名入口|报名截止|开放报名|开始报名|报名条件|报考条件|报名安排|报名系统.{0,12}报名|报考时间|补报|报考网址|报名网址|报名流程',body))
        return label in FACETS and bool(re.search(FACETS[label][1],t,re.I))
    if '口试' in labels and not matches('口试'):return False
    remaining=[x for x in labels if x!='口试']
    return not remaining or any(matches(label) for label in remaining)
def explicit_more(q,topic):
    if not topic or not re.search('还有|再来|再找|再搜|更多|其他的?|另外|别的',q):return False
    text=PATTERNS[topic].sub('',q) if topic in PATTERNS else q.replace(topic,'')
    return text!=q and more(text)
def deepen(q):
    """A request to compare sources revisits earlier evidence instead of paginating."""
    s=re.sub(r'[\s，。？！?.,!]+','',q)
    if not 2<=len(s)<=55 or not re.search('综合|交叉|对比|进一步|多(?:查|搜|看|参考)|多(?:个|几|一些|找|点)(?:.*?)(?:参考|来源|信息|资料|渠道|原文)',s):return False
    return not re.sub('请|能不能|能否|可以|帮我|给我|你|再|去|多|一些|下|点|个|几|篇|条|家|份|其他|更多|相关|参考|不同|多个|一下|后|查查|查询|搜寻|搜索|搜|看|找|查|阅读|比较|比对|对比|综合|进一步|交叉|核实|核对|确认|一下|来源|信息|通知|资料|渠道|原文|网页|一起|再|来|说说|总结|回答|分析|整理|的|吗|吧|呀|呢','',s)
