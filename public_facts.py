"""Field allowlist for the public edition. No credentials, attachments or personal state."""
from __future__ import annotations

import hashlib
import re
from datetime import date
from urllib.parse import urlsplit

import radar_facts as facts
import radar_match as fit
import radar_rules as rules
import radar_sources as sources


def key(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()[:20]


def public_url(url):
    url = sources.safe(url)
    parts = urlsplit(url)
    if len(url) > 900 or re.search(r'(?i)(?:token|key|ticket|session|pass|auth|email|tel|user|secret|sign)=', parts.query):
        raise ValueError('private or invalid URL')
    return url


def day(value):
    try:
        return date.fromisoformat(value).isoformat() if value else ''
    except (TypeError, ValueError):
        return ''


# Keep list notices discoverable at their source without redistributing personal records.
RESTRICTED = re.compile(r'名单|公示|入选结果|评选结果|录取结果|答辩结果|获奖人员|人员信息|违纪|处分决定|讣告|信息更正|成绩单|家庭经济困难学生认定|遗失声明|学位申请人')
PRIVATE = re.compile(r'学号|工号|身份证|证件号|考生号|姓名|手机号|联系电话|名单如下|银行卡|准考证|联系方式|联系人|联系老师|微信号|加群|QQ群|手机号|二维码|电子邮箱|[\w.-]+@[\w.-]+|(?:\d[ \-]*){7,}|[一-龥]{2,4}同学[的，、：: ]')
SENSITIVE_TITLE = re.compile(r'[一-龥]{2,4}(?:等\d+名)?同学|(?:关于|为)[一-龥]{2,4}(?:等\d+人|同志|同学|补办|申请)|[一-龥]{2,4}(?:硕士|博士)学位论文答辩|学号|身份证|准考证')
FOOT = re.compile(r'邮编|邮政编码|版权|通讯地址|ICP备|网站地图|上一篇|下一篇|上一条|下一条|浏览次数|访问量|来源[:：]|编辑[:：]|撰稿[:：]|作者[:：]|供稿[:：]|审核[:：]|打印本页|校对[:：]|签名[:：]|署名[:：]|责任编辑|点击量|校址[:：]|地址[:：].{0,24}(?:西路|东路|南路|北路|街道)')
CANCEL = re.compile(r'(?<!将)取消(?:举办|原定|本次|本届|此次|该场|活动|比赛|考试|讲座|培训)(?!资格|成绩|资格证)|(?:活动|项目|比赛|讲座|考试|报名|竞赛|赛事|培训)(?:现已|决定|正式|已|予以)?取消|停止举办|活动终止')
PAST = re.compile(r'圆满|活动回顾|成功举办|顺利举行|活动总结|顺利开展|顺利举办|顺利完成|活动纪实|结项报道|获奖喜报')
SIGNAL = re.compile(r'时间|地点|申请|活动|对象|资格|名额|面向|条件|截止|调整|取消|变更|延期|赛道|个人|组队|零基础|招募|要求|限于|停课|调课|补课|照常|开课|补至|比赛|考试|安排|校区|停水|断网|停电|工作日|[月日周]|材料|费用|报名|年级|大[一二三四五]|本科|研究生|附件')
LABELS = {
    '教务': '教务', '志愿': '志愿', '竞赛': '竞赛', '讲座': '讲座', '奖助': '奖助',
    '实习': '就业', '考研': '升学', '保研': '升学', '科研': '科研', '文体': '文体',
    '交流': '交流', '生活': '生活', '场馆': '生活'
}


def extract_text(doc, title):
    if RESTRICTED.search(title):
        return ''
    clean = facts.core(doc.get('body', '')[:36000])
    result = []
    for paragraph in clean.splitlines():
        if FOOT.search(paragraph) and len(paragraph) <= 140:
            continue
        for line in re.split(r'(?<=[。！？；])', paragraph):
            line = re.sub(r'\s+', ' ', line).strip()
            if (not line or line == title or PRIVATE.search(line) or FOOT.search(line)
                    or re.search(r'https?://|www\.|<[/!a-zA-Z]|^附件\d*[:：]|(?:\.pdf|\.xls[x]?|\.doc[x]?)$', line, re.I)):
                continue
            if len(line) > 420:
                continue
            if line not in result:
                result.append(line)
            if len(result) >= 130:
                break
        if len(result) >= 130:
            break
    return '\n'.join(result)


def excerpts(body, limit):
    """Keep complete sentences, prioritising time, scope and location over introductions."""
    parts = body.splitlines()
    chosen, size = set(), 0
    for i in sorted(range(len(parts)), key=lambda j: (not SIGNAL.search(parts[j]), j)):
        if size + len(parts[i]) + 1 <= limit:
            chosen.add(i)
            size += len(parts[i]) + 1
    return '\n'.join(parts[i] for i in sorted(chosen))


def categories(title, source):
    tags = list(dict.fromkeys(LABELS[k] for k, pattern in rules.TOPICS.items() if re.search(pattern, title)))
    for token, label in [('志愿', '志愿'), ('停课', '教务'), ('补课', '教务'), ('教学', '教务'),
                         ('招募', '活动'), ('断网', '生活'), ('招考', '升学')]:
        if token in title and label not in tags:
            tags.append(label)
    if not tags:
        label = next((k for k in LABELS.values() if k in source['group']), '校园')
        tags.append(label)
    return tags[:4]


def deadlines(body, title, published):
    found = rules.extract(body, title, published)
    result = []
    for item in found:
        line = item['evidence']
        if (len(line) > 280 or re.search('原截止|原报名|原定.{0,24}截止|已经截止|截止时间另行|公示|报送|汇总|审核把关|凡完成报名|凡参加.{0,16}报名|完成.{0,10}测试', line)
                and not re.search('改为|调整为|提前至|延期至|更正为|延长至', line)):
            continue
        scope = re.search(r'本科生?(?:组|赛道)?|研究生(?:组|赛道)?|本院|院级|校级|本校|[一-龥]{2,8}学院', line)
        track = item['track'] or (scope[0] if scope else '')
        result.append(dict(kind=item['kind'], label=item['label'], date=item['date'],
                           clock=item['clock'], before=bool(item['before']), start=item['start'],
                           startClock=item['startClock'], track=track, proof=line))
    return result[:8]


def project(source, doc, checked):
    """Only public, reproducible facts may cross this boundary, even with unexpected input keys."""
    url = public_url(doc['url'])
    title = re.sub(r'\s+', ' ', doc['title']).strip()[:200]
    if (len(title) < 4 or SENSITIVE_TITLE.search(title) or PRIVATE.search(title)
            or re.search('安全验证|访问过于频繁|无权访问|登录后|系统错误|页面不存在|错误提示|无法访问', title)):
        raise ValueError('excluded notice')
    published = day(doc.get('date'))
    body = extract_text(doc, title)
    brief = excerpts(body, 860)
    quote = excerpts(body, 3100)
    slots = deadlines(quote, title, published) if body else []
    event, end_clock, event_quote, areas = rules.event_info(title, quote, published, day(doc.get('event')))
    status = 'active'
    if CANCEL.search(title) or any(CANCEL.search(line) and not re.search('资格|一经|否则|如若|如遇|若有|将被|违规|违纪', line) for line in quote[:380].splitlines()):
        status = 'cancelled'
    elif rules.PAST.search(title) or PAST.search(quote[:260]):
        status = 'past'
    elif not body:
        status = 'link'
    if re.search('其中一场|具体场次另行|待确认|另行通知', title + quote[:120]) and status != 'cancelled':
        status = 'uncertain'
    if status != 'active':
        slots = []
    place = next((proof for _, _, proof in facts.places(quote)
                  if len(proof) <= 170 and not PRIVATE.search(proof)), '')
    audience = fit.audience(quote)
    if not isinstance(audience, str):
        audience = ''
    return dict(title=title, url=url, published=published, source=source['name'][:90], site=source['id'],
                status=status, tags=categories(title, source), areas=list(areas),
                date=day(event), eventProof=event_quote, endClock=end_clock, place=place,
                audience=audience[:150], slots=slots, brief=brief, excerpt=quote,
                hasFiles=bool(doc.get('files') or doc.get('pictures') or '附件' in quote),
                checked=checked if body else '', listed=checked)


SUMMARY_KEYS = ('id', 'rev', 'born', 'seq', 'title', 'published', 'url', 'source', 'site', 'status',
                'tags', 'areas', 'date', 'eventProof', 'endClock', 'place', 'audience', 'slots',
                'brief', 'hasFiles', 'checked', 'listed', 'action', 'conflict')


def summary(item):
    return {k: item[k] for k in SUMMARY_KEYS if k in item}


def signature(item):
    """Ignore typography, scrape time and CMS bylines, retain wording and exact times."""
    fields = [item[k] for k in ('title', 'url', 'published', 'status', 'excerpt', 'date', 'hasFiles')]
    return key(re.sub(r'\s+', '', '\n'.join(map(str, fields))))


def tombstone(item, checked):
    return dict(item, status='withdrawn', excerpt='', brief='', slots=[], audience='', place='',
                checked='', listed=checked, date='', eventProof='', endClock='', areas=[], hasFiles=False)
