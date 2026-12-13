"""Conservative expansion of date ranges from campus prose and flattened tables."""
import re
from datetime import date
from functools import lru_cache

# Keep the original evidence. Only normalize a working copy used for date parsing.
# Endpoints must stay inside one range: dates in another row belong to another phase.
FULL=re.compile(r'(?<!\d)(20\d\d)年(\d{1,2})月(\d{1,2})日')
RANGE=re.compile(r'(?P<start>(?<!\d)(?P<year>20\d\d)年(?P<month>\d\d?)月(?P<day>\d\d?)日(?:\s*[（(](?:周|星期).{1,2}[）)])?(?:\s*(?:上午|下午|晚上|晚|中午)?\d{1,2}(?:[:：]\d\d(?:[:：]\d\d)?|[点时](?:\d{1,2}分)?))?)\s*(?P<sep>—{1,2}|–|到|至|~|～|-{1,2}|－)\s*(?:(?P<m>\d\d?)月)?(?P<d>\d\d?)日')
ROW=re.compile(r'^(?:(?:[（(]?[一二三四五六七八九十\d]+[)）.、])?\s*)?(?:网上|在线|校内|个人|参赛|选手|学生|团队|补充)?(?:报名|补报|报名及作品提交|报名及提交作品|提交作品|作品提交|提交材料|选课|申请)(?:阶段|截止时间|截止日期|时间安排|时间|截止|日期|期限|时段|及缴费)?\s*[：:]?$')
ONLY_DATE=re.compile(r'^(?:截至|截止到?|自|即日起至|从)?\s*(?:20\d\d[年./-]\s*)?\d\d?[月./-]\s*\d\d?日?(?:[\d:：前分时秒日月年点整至到\-—~～－（()）周星期上午中午下午晚上\s]+)?$')
ACTION_CLAUSE=re.compile(r'[，,](?=\s*(?:[（(]?\d[.)、）]?)?\s*(?:初赛|复赛|校赛|决赛|竞赛决赛|比赛|开赛|资格赛|现场赛|作品提交|提交作品|材料提交|提交材料|答辩|选拔|获奖公布|入围公示|评审|颁奖)(?:日期|时间|截止|期限|定于|将于|在|于|[：:]))')
def normalize(line,stamp=''):
    if not re.search(r'\d\s*月',line):return line
    line=re.sub(r'(?<=\d)\s+(?=[年月日])|(?<=[年月])\s+(?=\d)','',line)
    # A range such as “11月21至22日” omits the first 日. Require an explicit
    # trailing day so that clock ranges and year-month values stay untouched.
    line=re.sub(r'(\d{1,2}月\d{1,2})(?=\s*(?:至|到|—|–|~|～|－|-)\s*(?:\d{1,2}月)?\d{1,2}日)',r'\1日',line)
    def expand(m):
        y,mo,d=int(m['year']),int(m['month']),int(m['day'])
        m2,d2=int(m['m'] or mo),int(m['d'])
        if mo>=10 and m2<=3:y+=1
        try:
            if date(y,m2,d2)<date(int(m['year']),mo,d):return m[0]
        except ValueError:return m[0]
        return m['start']+'至'+str(y)+'年'+str(m2)+'月'+str(d2)+'日'
    if stamp and not re.search(r'20\d\d[年./-]',line) and re.fullmatch(r'20\d\d-\d\d-\d\d',stamp):
        # Only a dated source may supply a missing start year.
        m=re.search(r'(?<![\d年])(\d\d?)月\d\d?日',line)
        if m:
            n=int(stamp[:4])+int(int(stamp[5:7])>=11 and int(m[1])<=2)
            line=line[:m.start()]+str(n)+'年'+line[m.start():]
    return RANGE.sub(expand,line)

def clauses(body):
    """Pair a label and adjacent table cell without copying a date across other rows."""
    lines=body.splitlines()
    for i,raw in enumerate(lines):
        s=raw.strip()
        if not s:continue
        if len(s)<110 and ONLY_DATE.fullmatch(s):
            left=lines[i-1].strip() if i else ''
            right=lines[i+1].strip() if i+1<len(lines) else ''
            # Horizontal tables may place the date before the action label.
            if left and ROW.fullmatch(left):yield lines[i-1]+'\n'+raw
            elif right and ROW.fullmatch(right) and re.match('截至|截止',s):yield raw+'\n'+lines[i+1]
        for part in re.split(r'(?<=[。；;])(?=[^。；;\n]{0,50}(?:报名|提交|缴费|截止|申请))',raw):
            if len(part)<500 and re.search(r'报名|截止|提交',part) and len(re.findall(r'\d\s*月',part))>1:
                yield from ACTION_CLAUSE.split(part)
            else:yield part

def event_lines(body):
    lines=body.splitlines()
    for n,s in enumerate(lines):
        if '月' not in s:continue
        if n and len(s)<100 and re.fullmatch(r'\s*[0-9一二三四五六七八九十.、（）() ]*(?:(?:活动|讲座|报告|竞赛|比赛|培训|讲座举办|宣讲|举办|会议)?时间(?:安排)?|活动日期)[：:\s]*',lines[n-1]):
            yield lines[n-1]+'\n'+s
        else:yield s

@lru_cache(2048)
def late_horizon(body,stamp=''):
    """Dates after the last sign-up prevent premature removal of a later phase."""
    def expanded():
        for s in body.splitlines():
            if not re.search(r'月|20\d\d[-./]',s):continue
            line=normalize(s,stamp)
            for m in FULL.finditer(line):
                try:yield date(*map(int,m.groups()))
                except ValueError:pass
    return max(expanded(),default=None)
@lru_cache(4096)
def last_event_day(begin,line,stamp):
    """Only the close of the stated event window, never another unrelated date."""
    if not line or not begin:return begin
    text=normalize(line,stamp)
    span=FULL.findall(text)
    if len(span)>=2 and re.search(r'日(?:[^\n。；]{0,16})?(?:至|到|—|–|~|－|-)\s*20\d\d年',text):
        try:
            if date(*map(int,span[0])).isoformat()==begin:
                return max(begin,date(*map(int,span[1])).isoformat())
        except ValueError:pass
    return begin

def has_later_month(body,latest):
    return any((int(year),int(month))>(latest.year,latest.month) and 1<=int(month)<=12
               for year,month in re.findall(r'(20\d\d)\s*年\s*(\d{1,2})月(?!\s*\d{1,2}日)',body))
