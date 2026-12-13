"""Recognize narrowly scoped, official follow-up notices published under new URLs."""
import re
from datetime import date
from urllib.parse import urlsplit
from functools import lru_cache

_AMEND=re.compile(r'更正|延期|延长|提前|补报|补充报名|截止时间调整|调整报名时间|时间变更|取消(?:举办|原定|活动|本次)|活动取消|改期|推迟|重新开放|恢复报名|重新报名|变更(?:时间|地点)|地点调整')
_EDITION=re.compile(r'20\d{2}|第[一二三四五六七八九十百零〇0-9]+(?:届|期|批)|春季|秋季|上半年|下半年|寒假|暑假|春学期|秋学期|本科生组|研究生组|个人赛|团体赛')
_STRIP=re.compile(_AMEND.pattern+r'|西安交通大学|关于|报名|发布|最新|通知|通告|举办|组织|开展|参加|工作|公告|现将|更新|参赛|安排|截止|时间|补充|更改|调整|变动|说明|原定|更为|举行|的|[^\w\u4e00-\u9fff]')
@lru_cache(4000)
def key(title):
    editions=tuple(_EDITION.findall(title))
    stem=_STRIP.sub('',_EDITION.sub('',title)).lower()
    return stem,editions
def same_scope(a,b):
    if a.get('owner') or b.get('owner') or not a.get('date') or not b.get('date'):return False
    if a['date']>=b['date'] or not _AMEND.search(b['title']):return False
    if {r['site'] for r in a['refs']}.isdisjoint(r['site'] for r in b['refs']) and urlsplit(a['url']).hostname!=urlsplit(b['url']).hostname:return False
    try:
        age=(date.fromisoformat(b['date'])-date.fromisoformat(a['date'])).days
    except ValueError:return False
    one,year=key(a['title']);two,year2=key(b['title'])
    if age>150 or year!=year2 or len(one)<4 or len(two)<4 or not b.get('body'):return False
    if a['date'][:4]!=b['date'][:4] and not year:return False
    if one==two and (len(one)>=6 or year or one in ('蓝桥杯','腾飞杯','数学建模竞赛','大学生英语竞赛')):return True
    return bool(len(one)>=7 and one in two and len(two)-len(one)<=4 and re.search('补报|延期|更正|调整',b['title']))

def link(rows):
    """Return independent original rows with predecessor IDs, never a new version of an unrelated event."""
    bydate=sorted((x for x in rows if x.get('date') and not x.get('owner')),key=lambda x:x['date'])
    groups={}
    for x in bydate:
        name,edition=key(x['title'])
        if _AMEND.search(x['title']) and x.get('body'):
            matches=[v for v in groups.get(edition,[]) if not v.get('replacedBy') and same_scope(v,x)]
            if len(matches)==1:
                prev=matches[0]
                x['predecessors']=list(dict.fromkeys(prev['copies']+prev.get('predecessors',[])))
                x['priorUrl']=prev['url']
                x['priorTitle']=prev['title']
                prev['replacedBy']=x['id']
                x['amendment']=_AMEND.search(x['title'])[0]
        groups.setdefault(edition,[]).append(x)
    return rows
