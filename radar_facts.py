"""Field-level provenance for activity cards. Never treat a bare address as a venue."""
from __future__ import annotations
import re
from functools import lru_cache
from urllib.parse import urlsplit

EVENT=re.compile(r'比赛|赛事|竞赛|大赛|联赛|赛项|个人赛|挑战赛|赛道|选拔赛|讲座|讲堂|活动|宣讲会|招聘会|论坛|分享会|研讨会|报告会|考试通知|音乐会|工作坊|展览|运动会|演出|沙龙|培训班|答辩安排|面试安排|黑客松')
ASK_PLACE=re.compile(r'地点|在哪(?:里|儿)?(?:考试|比赛|举办|举行|参加|集合|办|考|比|[？?\s]|$)|哪里(?:举办|比赛|考|举行|参加)|考场|去哪(?:里|儿)?(?:参加|考试|比赛)|赛场|考点|赛点|会场|线下在哪|举办地|比赛地址|活动地址|场地在哪|具体地址|(?<!下载)(?<!联系)(?<!报名)(?<!官网)(?<!办公)(?<!邮寄)(?<!提交)(?<!网址)(?<!网页)(?<!网络)(?<!查询)(?<!工作)(?<!上传)地址(?:呢|是哪里|在哪里|在哪|是什么)?[？?]?$')
CAMPUS=re.compile('兴庆|雁塔|创新港|曲江|苏州')
CONTACT=re.compile(r'联系我们|联系方式|联系(?:人|电话|邮箱|地址)|通讯地址|通信地址|邮政编码|邮编|寄送|邮寄|收件|来信地址|办公地址|单位地址|总部地址|公司地址|主办方地址|联系地址|工作地点|工作地址|实习地点|公司地点|归属地|版权|ICP备|备案号|技术支持|传真|公众号|版权所有|@|电子邮箱|邮箱[：:]|Email[：:]',re.I)
WEB=re.compile(r'(?:网页|网络|链接|入口|平台|系统|网站|下载|报名|提交|投递|邮寄|网盘|上传|联系|通讯|收件|查询|官网|邮箱|注册|公告|附件|资料|通讯录|缴费|网址|网址链接|直播|投稿|回放|邮件|报名系统|单位|工作|公司|寄送|办公|通讯录|快递|报送|投送|提交材料|提交作品|网络报名)(?:的)?(?:网址|地[址点]|链接|页面|入口)|(?:https?://|www\.|\.edu\.cn|\.com/|[a-z0-9-]+\.(?:cn|org|net)\b|二维码|扫码|QQ群|微信群|邮箱|邮件|邮编|网址|下载)',re.I)
FOOT=re.compile(r'(?m)^[ \t]*(?:联系我们|关注我们|友情链接|版权所有|Copyright\b|Copyright ©|网站地图)[ \t：:]*$',re.I)
GENERIC_ADDRESS=re.compile(r'(?:^|[\s，、,：:；;。】])(?:地\s*址|电话|Email|E-mail)\s*[:：]',re.I)
PLACE=re.compile(r'(?P<stage>全国总决赛|全国选拔赛|校内选拔赛|省赛|校赛|初赛|复赛|决赛|笔试|面试|答辩|报到|签到|集合|考试|竞赛|宣讲会?|培训|比赛|赛场|活动|讲座|会议|会场|报告会?|举办|上课|线下|办理|演出|上车|开课|招聘会|分享会|论坛|考核|路演|授课|开幕式|闭幕式)?(?:的)?(?:具体)?(?P<name>地点|地址|场地|考场|考点|赛点|场馆|赛场|会场)(?:[】）)]|[ \t])*?(?P<op>调整为|变更为|改为|移至|改至|设在|安排在|定于|为|在|由(?=.{1,48}(?:调整为|变更为|改至|改为|移至))|[：:]|[ \t]+|$)')
IN_PLACE=re.compile(r'(?:将在|定于|设在|安排在|于|在)(?P<value>[^，,。；;\n]{2,48}?)(?:隆重|正式|线下|现场)?(?:举办|举行|召开|开讲|集合|开赛|开展比赛|进行答辩|进行考试|进行比赛)')
ONLINE=re.compile(r'(?:比赛|竞赛|初赛|决赛|省赛|活动|讲座|会议|宣讲|选拔赛|考试|面试|答辩)(?:采用|采取|形式为|方式为|通过|以|为|在|[：: ]){0,2}(?:全程)?(?:线上|在线|网络)(?:方式|形式|进行|举办|考试|举行|比赛|作答)|(?:全程|仅限)线上(?:进行|举办|举行|比赛|考试)|线上(?:举办|举行|进行|开讲)(?:本次)?(?:讲座|活动|比赛|竞赛|考试)')
UNKNOWN=re.compile(r'待定|待公布|另行|未定|未公布|未确定|后续|另见|暂定|另发|不详|待通知|以.{0,18}为准|准考证|详见|敬请|具体通知|届时|见附件|相关通知|尚未|未明确|暂未|由.{0,16}通知|请关注|见通知|待确认|待安排|另通知|另外通知|须知|查看详情|详情页|详参|见下文|见正文|下方附件|不确定|暂无|未知|尚无|暂空|未填|指定地点|通知为准|省内另定')
VENUE_CUE=re.compile(r'校区|创新港|楼|厅|馆|教室|中心|广场|大厦|会议室|操场|体育场|公园|报告厅|座|室|大礼堂|礼堂|食堂|剧场|剧院|体育馆|广场|校门|大道|园区|书院|学院|教学区|实验室|路\d+|街\d+|大学|中学|校内|会展|线[下上]|腾讯会议|线上|在线|\d{3,4}[A-Za-z]?$')
MATERIALS=re.compile(r'报名信息统计表|报名信息表|报名回执(?:表)?|登记表|报名表|申请表|申请书|推荐表|成绩单|(?:居民)?身份证(?:正反面)?(?:电子)?(?:复印件|扫描件|照片|复印版)|学生证(?:电子)?(?:复印件|扫描件|复印版|照片)?|(?:[12一二两]|小[12一二]|大[12一二])\s*寸(?:免冠|电子|彩色|白底|蓝底|红底|近期|证件){0,4}(?:相片|照片|照)|证件照|获奖证书|个人简历|简历|作品集|项目书|计划书|承诺书|汇总表|实践报告|推荐信|证明材料|演示视频|答辩材料|作品说明书|电子版照片|系统模型|README文件|仿真分析报告|作品汇报PPT|参赛作品说明书|报名材料清单',re.I)
FEE=re.compile(r'(?:科目)?(?:报名费|参赛费|考试费|活动费|费用标准|培训费)(?:用)?(?:为|每人|标准|按|[：:\s（(]){0,4}(?:人民币)?\s*\d+(?:\.\d+)?\s*元(?:\s*[/／每]\s*(?:人|队|科|项|组)(?:次)?)?|(?:免收|不收取|无需缴纳|免)(?:任何)?(?:报名|参赛|考试|活动)费')
UPLOAD=re.compile('电子扫描版|电子扫描件|通过报名系统上传|须上传|需上传|必须上传|打包上传|扫描后上传|提交电子版|纸质版及电子版')
UNIT=re.compile('以(?:学校|院校|高校|所在学校)为单位(?:统一|组织)?报名|学校统一报名|由学校统一组织报名')
MENTOR=re.compile('(?:为每位.{0,9}|必须|应当|需|须)(?:配备|有|指定|聘请|安排)(?:至少|最多)?[一两二12]?(?:名|位)?指导(?:教师|老师)')
PERSONAL=re.compile('以个人为单位(?:进行)?(?:比赛|参赛)|个人独立参赛|个人参赛|单人比赛')
FORBIDDEN=re.compile(r'身份证号|手机号|联系电话|学号|微信号|口令|验证码|@|\d{7,}|https?://',re.I)

def drop_layout(page):
    # Several sites use divs rather than a semantic <footer>.
    for el in list(page.xpath('//footer | //*[@role="contentinfo"] | //div[@id or @class] | //section[@id or @class]')):
        tokens=(el.get('class','')+' '+el.get('id','')).lower()
        if el.tag=='footer' or el.get('role')=='contentinfo' or re.search(r'(?:^|[\s_-])(?:footer|foot|pagefooter|bottomcopyright|copyright|sitefoot)(?:$|[\s_-]|\d+\b)',tokens):
            if el.getparent() is not None:el.drop_tree()

def core(text):
    """Project a saved page for analysis. Original revisions remain intact in the DB."""
    for m in FOOT.finditer(text):
        tail=text[m.start():]
        if len(tail)<1300 and re.search('ICP备|版权所有|版权|网站地图|关注我们|[Ee][- ]?[Mm]ail|邮编|公众号|传真|©',tail):
            if not re.search(r'(?:活动|报名|考试|比赛|参赛|征集|办理|讲座)(?:时间|地点|方式|材料|截止|条件)',tail):
                return text[:m.start()].rstrip()
    return text

# Only cache public feeds. A model import or a manually added notice stays request-local.
public_core=lru_cache(maxsize=768)(core)

def noise(line):
    return bool(CONTACT.search(line) or WEB.search(line) or GENERIC_ADDRESS.search(line))

TABLE_TIME=re.compile(r'(?:授课|上课|培训|活动|比赛|具体|考试|讲座|开课|报告)?(?:时间|日期|日期和时间|日期及时间|时段)')
TABLE_PLACE=re.compile(r'(?:授课|上课|培训|活动|比赛|考试|讲座|开课|报告)?(?:地点|场地|教室|会场|考场)')
TABLE_HEAD=re.compile(r'(?:授课|任课|培训|主讲|指导|负责|上课|讲课|讲座|报告|课程|考试|教学)?(?:教师|老师|人|人姓名|专家|嘉宾|内容|题目|主题|名称|课程|对象|班级|单位|安排|学时|学科|科目|备注|时间|日期|序号|人数|类别|负责人|方式|场次|专业|分组|主讲|校区|主办方|承办方|联系电话|联系方式|参与人员|承办单位|参加人员|参会人员|培训内容)')
TIME_CELL=re.compile(r'(?=.{1,52}$)(?=.*(?:\d{1,2}月\d{1,2}日?|\d{1,2}[:：]\d{2}|星期[一二三四五六日天]|周[一二三四五六日天]))[0-9年月日号周星期一二三四五六七八九十天上午中下午晚时分点第节至早至到\s：:.~～—/\-（()）]+')
ROUND=re.compile(r'全国总决赛|全国选拔赛|校内选拔赛|总决赛|初赛|复赛|决赛|省赛|校赛|笔试|面试|启动仪式|颁奖典礼|开幕式|闭幕式')
BAD_PLACE=re.compile(r'无需|无须|不需要|不设|无场地|另定|暂不|不限|不涉及|待选|见表|随时|各校区|各学院|另行|选定|暂缺|请于|拟定|咨询|负责|报名|报送|任选|任选其一|领取|递交|获奖|参赛要求|届时|授课教师|授课老师|参加人员|通知如下|时间|为准|以实际|签到处另|如[下图]|[表图]格|按需|^[一二三四五六七八九十\d.、]+[、.．]$|^校区$|^教室$|^考场$|^(?:讲座人|主讲人|主办单位|主讲|校区|主办方|承办方|主题|内容|电话|日期|场地|地点|地址)[：:]|20\d\d年|\d+月\d+日|(?:^|\s)\d{1,2}[:：]\d\d|[|\t]')

def plausible(value):
    if not 2<=len(value)<=72 or noise(value) or FORBIDDEN.search(value) or UNKNOWN.search(value):return False
    if TABLE_HEAD.fullmatch(value) or TABLE_PLACE.fullmatch(value) or BAD_PLACE.search(value) or PLACE.search(value):return False
    return bool(VENUE_CUE.search(value) or re.search(r'宪梓堂|巨构|基地|田径场|球场|[东南西北]门|礼堂|运动场|会堂|校门|车站|书店|广场|餐厅|校史馆|体育场|校园|校本部|园地|大剧院|门口|[路街巷]\s*\d+',value)
                or re.fullmatch(r'[a-zA-Z]{1,4}-?\d{2,4}|[a-zA-Z0-9]{1,4}-[a-zA-Z0-9]{2,6}',value))

def table_places(clean):
    """Read aligned time/venue columns, including tables flattened to one cell per line."""
    if not ('时间' in clean or '日期' in clean or '时段' in clean):return
    cells=[m for m in re.finditer(r'[^\r\n]+',clean) if m[0].strip()]
    lines=[m[0].strip() for m in cells]
    for i,head in enumerate(lines):
        if len(head)>160:continue
        if TABLE_TIME.fullmatch(head) and i+2<len(lines) and TABLE_PLACE.fullmatch(lines[i+1]) and TABLE_HEAD.fullmatch(lines[i+2]):
            # Never treat the next column label or a lecturer's name as a classroom.
            for j in range(i+3,min(len(lines)-1,i+45)):
                if len(lines[j])>65 or TABLE_TIME.fullmatch(lines[j]) or noise(lines[j]):break
                if not TIME_CELL.fullmatch(lines[j]) or not plausible(lines[j+1]):continue
                yield ('',lines[j+1],clean[cells[j].start():cells[j+1].end()].strip())
        elif re.search(r'[|｜\t]',head):
            columns=[s.strip() for s in re.split(r'[|｜\t]',head.strip('|｜'))]
            times=[k for k,s in enumerate(columns) if TABLE_TIME.fullmatch(s)]
            venues=[k for k,s in enumerate(columns) if TABLE_PLACE.fullmatch(s)]
            if len(times)!=1 or len(venues)!=1 or abs(times[0]-venues[0])!=1:continue
            for row in lines[i+1:i+51]:
                if len(row)>400 or not re.search(r'[|｜\t]',row):break
                if re.fullmatch(r'[-|｜\t: ]+',row):continue
                values=[s.strip() for s in re.split(r'[|｜\t]',row.strip('|｜'))]
                if len(values)!=len(columns) or not TIME_CELL.fullmatch(values[times[0]]):break
                value=values[venues[0]]
                if not plausible(value):continue
                a,b=sorted([venues[0],times[0]])
                q=re.search(re.escape(values[a])+r'\s*[|｜\t]\s*'+re.escape(values[b]),row)
                if q:yield ('',value,q[0])

def round_in(line):
    roles=set(ROUND.findall(line))
    return next(iter(roles)) if len(roles)==1 else ''

def places(text):
    """Return (role, value, exact quote) triples, never inferred postal addresses."""
    clean=core(text)
    found=list(table_places(clean))
    lines=[s.strip() for s in re.split(r'[\n。；;]',clean) if s.strip()]
    section=''
    for i,line in enumerate(lines):
        if len(line)>1000:continue
        if re.match(r'^(?:[一二三四五六七八九十\d]+[、.．)）])?(?:联系我们|办公室|联系方式|联系信息|咨询方式|公司简介|用人单位简介|公司总部|邮寄信息|通讯地址|报名材料寄送|工作地点|工作地址)[：:]?$',line):
            section='contact';continue
        if re.match(r'^(?:[一二三四五六七八九十\d]+[、.．)）])?(?:时间地点|活动安排|具体安排|活动时间|考试时间|比赛安排|会议时间|活动信息|上课时间|宣讲时间|讲座时间)',line):section=''
        for fragment in re.split(r'[，,](?=(?:[^\s，,]{0,7}(?:时间|地点|电话|地址|费用|邮箱|联系人|咨询|报名))[:：])',line):
            if noise(fragment) or re.search('原定|原地点|原考点|取消|原比赛地点|曾在|往届|去年|请勿|不在|并非|不是|改为线上报名|^原[：:]',fragment) and not re.search('调整为|变更为|改至|改为|移至',fragment):continue
            matched=False
            for m in PLACE.finditer(fragment):
                role=m['stage'] or ''
                if not role and m['name']=='地址':continue
                prefix=fragment[:m.start()].strip()
                if not role and (section or (prefix and not re.search(r'(?:^|[，,、.【\s）)】\d：:])(?:[一二三四五六七八九十\d]{1,3}[、.．])?$',prefix))):continue
                if re.search('提交|交件|寄送|快递|发票|领取材料|网[上络]|报名|下载|工作|咨询|联络|联系|公司|实习|收件|投递|上交|报送|办公|提交材料',prefix[-8:]):continue
                value=fragment[m.end():].strip(' \t:：】')
                quote=fragment
                if not value and i+1<len(lines):
                    value=lines[i+1]
                    if PLACE.search(value) or TABLE_HEAD.fullmatch(value):continue
                    full=re.search(re.escape(line)+r'\s+'+re.escape(value),clean)
                    if not full:continue
                    quote=full[0]
                value=re.split(r'(?:调整为|变更为|改至|改为|移至)',value)[-1].strip(' \t:：')
                value=re.split(r'[，,](?=请|届时|欢迎|需|须|时间|费用|联系|注意|报名|参加)|\s+(?=\S{1,8}[：:])',value)[0].strip()
                if not plausible(value):continue
                matched=True
                found.append((role or ('考试' if m['name'] in ('考点','考场') else ''),value,quote.strip()))
            if matched or section:continue
            for at in IN_PLACE.finditer(fragment):
                value=re.sub(r'(?:(?:成功|顺利|圆满|隆重|正式|如期|现场|专门|集中|线下))+$','',at['value'].strip()).strip()
                if not plausible(value) or re.search(r'日期|\d+月|\d+日|\d+时|通知|报名|时间|计划|培训会后|暂拟|待定|部分教室',value):continue
                found.append((round_in(fragment),value,fragment.strip()))
            online=ONLINE.search(fragment)
            if online and not re.search('线下|或|未确定|计划|暂定|往届|去年|不采用|取消',fragment):
                found.append((round_in(fragment),'线上',fragment.strip()))
    revised=[p for p in found if re.search('调整为|变更为|改为|移至|改至',p[2])]
    if revised:found=[p for p in found if p in revised or all(p[0]!=n[0] for n in revised)]
    return list(dict.fromkeys(found))

def place_pending(text):
    if re.search(r'(?:地点|考点|考场|考位|赛点|赛场).{0,24}准考证|准考证.{0,14}(?:地点|考场|考点)',text):
        return '具体地点请核对准考证'
    if re.search(r'(?:比赛|活动|考试|讲座|具体|日期和|时间和)?地点.{0,24}(?:另行|后续|另发|另见|待定|待公布|待通知|为准)',text):
        return '待后续通知确认'
    return '尚未查到明确地点'

def safe_areas(title,body):
    result=set()
    for line in (title+'\n'+core(body)).splitlines():
        if not CAMPUS.search(line) or noise(line) or re.search('寄送|交材料|递交|材料提交|送交|办公地点|报名地点|收件地点|工作城市|公司办公地|宣讲对象|面向|仅限|提交至|上交|咨询地点',line):continue
        if line==title or re.search('地点|场地|范围|校区|教学区|学生区|分馆|创新港|改至|改为|举行|举办|集合',line):
            if '停课' in title and re.search('教室|考场',line) and '停课' not in line and '范围' not in line:continue
            result.update(CAMPUS.findall(line))
    return sorted(result)

def material_list(text):
    values=[]
    for line in core(text).splitlines():
        if re.search(r'(?:无需|不必|不要求|不需要|免交|不用|不再收取|不收取).{0,8}(?:提交|携带|提供|准备|上传|交纳|报名表|学生证|身份证|照片)',line):continue
        for m in MATERIALS.finditer(line):
            if m[0]!='报名材料清单' and m[0] not in values:values.append(m[0])
    return values[:16]

def _source(d,label,quote):
    return dict(field=label,quote=quote[:400],url=d.get('url',''),source=d.get('publisher') or urlsplit(d.get('url','')).hostname or '通知原文')

def fields(d,attachments=(),*,ask=False):
    """Show missing evidence explicitly and keep attachment evidence tied to its revision."""
    body=core(d.get('body') or '')
    event=bool(EVENT.search(d.get('title','')) and not d.get('guide'))
    contest=bool(re.search('比赛|赛事|竞赛|大赛|联赛|赛项|个人赛|挑战赛|赛道|选拔赛|黑客松',d.get('title','')))
    proof=[];notes=[];found={};pending=''
    materials=material_list(body)
    sources=[(d,body)]
    available={f.get('url') for f in d.get('files') or [] if isinstance(f,dict)}
    read=set()
    for a in attachments:
        if a.get('url') not in available or not a.get('txt') or a.get('url') in read:continue
        read.add(a['url'])
        sources.append((dict(url=a['url'],publisher='附件 · '+a.get('name','通知附件')),core(a['txt'])))
    left=len(available-read)
    if left:notes.append(f'另有 {left} 份附件未核对，请查看原件')
    fee='';upload='';signup=[];hasMentor=False;stages={}
    for src,text in sources:
        if not text:continue
        if event or ask or re.search('地点|赛点|考场|会场',text):
            for role,value,q in places(text):
                if FORBIDDEN.search(q) or len(q)>400:continue
                if contest and role in ('办理','上课','宣讲','宣讲会','培训','讲座','会议','报告','报告会','开幕式','闭幕式','启动仪式','颁奖典礼','招聘会','分享会') and role not in d.get('title',''):continue
                if role in ('报到','签到','集合','上车','办理','答辩') or ROUND.fullmatch(role):
                    display=role+' · '+value
                else:display=value
                if display not in found:
                    found[display]=role
                    proof.append(_source(src,'地点',q))
            if not pending or pending=='尚未查到明确地点':pending=place_pending(text)
        if (s:=d.get('nextSlot') or {}).get('evidence') and s['evidence'] in text and not FORBIDDEN.search(s['evidence']):
            proof.append(_source(src,'时间',s['evidence']))
        for raw in text.splitlines():
            line=raw.strip()
            if not line:continue
            if not fee and (m:=FEE.search(line)) and not re.search('报销|往届|退费|非免费|未定|另行|暂定',line):
                fee=m[0]
                proof.append(_source(src,'费用',m[0]))
            if not upload and UPLOAD.search(line) and not FORBIDDEN.search(line) and len(line)<100:
                upload=line
                proof.append(_source(src,'提交方式',line))
            if UNIT.search(line) and not any('报名' in x for x in signup):
                signup.append(UNIT.search(line)[0])
                proof.append(_source(src,'报名方式',UNIT.search(line)[0]))
            if MENTOR.search(line) and not hasMentor and not re.search('可以|可配备|可不|无需|不要求|不需要',line):
                hasMentor=True;signup.append('需指导教师')
                proof.append(_source(src,'指导教师',line if len(line)<240 and not FORBIDDEN.search(line) else MENTOR.search(line)[0]))
            if MATERIALS.search(line):
                stage=re.search(r'(全国总决赛|全国选拔赛|校内选拔赛|总决赛|初赛|复赛|决赛|省赛|校赛)(?:阶段|[：:]|.{0,6}提交材料)',line)
                for name in material_list(line):
                    if stage:
                        items=stages.setdefault(stage[1],[])
                        if name not in items:items.append(name)
                    if name not in materials:materials.append(name)
                    exact=line if len(line)<=200 and not FORBIDDEN.search(line) and not WEB.search(line) else name
                    item=_source(src,'材料',exact)
                    if item not in proof:proof.append(item)
    if not body:notes.insert(0,'未取得完整正文，需查看原文')
    if d.get('conflict'):notes.insert(0,'来源时间有出入，需核对执行单位')
    # Conflicting venues are not a list of alternative destinations.
    groups={}
    for display,role in found.items():
        stage=role if ' · ' in display else ''
        groups.setdefault(stage,[]).append(display)
    conflict=any(len(group)>1 for group in groups.values())
    if conflict:notes.insert(0,'查到不同地点，请按场次或最新通知核实')
    official=bool(found) and not conflict
    where='；'.join(found) if official else ''
    state='confirmed' if official else 'conflict' if conflict else 'pending' if event or ask else ''
    if state=='pending':
        pending=pending or '尚未查到明确地点'
        if not body:pending='未读到正文，地点待核实'
    elif state=='conflict':pending='地点不一致，待核实'
    else:pending=''
    if len(materials)>16:notes.append('材料较多，请核对完整清单')
    groups=[dict(stage=k,items=v) for k,v in stages.items()]
    ungrouped=[item for item in materials[:16] if not any(item in group['items'] for group in groups)]
    if groups and ungrouped:groups.append(dict(stage='另见原文',items=ungrouped))
    return dict(where=where,placeState=state,materialGroups=groups,placeNote=pending,fieldProof=proof[:32],fieldNotes=notes,
                materials=materials[:16],upload=upload,fee=fee,signup=' · '.join(signup),
                unreadFiles=left,readFiles=len(read))

def cached_files(c,doc):
    if doc.get('owner') or not doc.get('files') or not doc.get('rev') or not doc.get('id'):return []
    return [dict(r) for r in c.execute('select url,name,txt from attachments where id=? and rev=?',(doc['id'],doc['rev']))]
def active_track(d,question):
    """A named track may share an umbrella title and dates with another track."""
    text=d.get('title','')
    body=core(d.get('body',''))
    if not EVENT.search(text):return True
    if '个人赛' in question and re.search(r'团队赛|团体赛|比赛以团队形式|以团队为单位|单独报名等待组队',text+body) and not re.search('个人赛|个人为单位',text+body):
        return False
    if re.search('团队赛|团体赛',question) and '个人赛' in text and not re.search('团队赛|团体赛',body):return False
    if '蓝桥杯' in question and '蓝桥杯' in text:
        if re.search('数字科技创新赛|视觉艺术设计赛|智能装备数字化建模',question) and '个人赛' in text:return False
        if re.search('个人赛|软件赛|电子赛|鸿蒙应用',question) and re.search('数字科技创新赛|视觉艺术设计赛|智能装备数字化建模',text):return False
    return True

def cross_scope(d,other):
    if d.get('owner') or other.get('owner') or not d.get('body') or not other.get('body'):return False
    if d.get('url')==other.get('url'):return False
    title,other_title=d['title'],other['title']
    if not EVENT.search(title) or not EVENT.search(other_title):return False
    if not active_track(d,other_title) or not active_track(other,title):return False
    editions=lambda t:set(re.findall(r'第[一二三四五六七八九十百零〇0-9]+届|20\d\d|上半年|下半年|春季|秋季',t))
    if editions(title) and editions(other_title) and editions(title)!=editions(other_title):return False
    def appointments(x):
        return {(s.get('date'),s.get('clock'),s.get('kind')) for s in x.get('slots',[]) if s.get('date') and s.get('status')!='已截止'}
    def key(t):
        return re.sub(r'关于|西安交通大学|组织|参加|开展|报名|通知|工作|主办方|办法|细则|报名须知|安排|的|[“”\s·]','',t)
    a,b=key(title),key(other_title)
    if a==b and len(a)>=6 and (editions(title) or d.get('date') and d['date']==other.get('date')):return True
    if not appointments(d).intersection(appointments(other)):return False
    short,long=sorted((a,b),key=len)
    if len(short)>=7 and short in long:return True
    # An undated event landing page is a companion only with the same published deadline.
    return bool('蓝桥杯' in a and '蓝桥杯' in b and ('个人赛' in a or '个人赛' in b)
                and not re.search('视觉艺术|数字科技|团队赛|团体赛',title+other_title))

def related(d,others,sites=None):
    refs=[];seen={d.get('url')}
    for other in others:
        if len(refs)>=3:break
        if other.get('url') in seen or other.get('validity') in ('expired','stale') or other.get('replacedBy') or other.get('archived'):continue
        if not cross_scope(d,other):continue
        seen.add(other['url'])
        name=other.get('publisher') or next(((sites or {}).get(r.get('site'),{}).get('name') for r in other.get('refs',[]) if (sites or {}).get(r.get('site'))),None)
        if not name:name=urlsplit(other['url']).hostname or '相关通知'
        chosen=[]
        for line in core(other['body']).splitlines():
            if noise(line) or FORBIDDEN.search(line):continue
            if (UNIT.search(line) or MENTOR.search(line) or '选择院校报名' in line or '院校组织报名' in line or
                ('报名时间' in line and re.search(r'20\d\d年',line)) or '校内报名' in line):
                chosen.append(line.strip()[:170])
        refs.append(dict(title=other['title'],source=name,url=other['url'],quotes=chosen[:3],
                         mode=other.get('mode','local'),date=other.get('date','')))
    return refs

def answer_place(result):
    if result.get('question') or result.get('expired') or not result.get('cards'):return
    choices=result['cards']
    checked=[x for x in choices if x.get('where') and x.get('placeState')=='confirmed']
    have=list(dict.fromkeys(x['where'] for x in checked))
    if not have:
        answer='已查到相关通知，具体地点仍待核实。'
        if any('准考证' in x.get('placeNote','') for x in choices):answer='未查到具体考场，请按通知核对准考证。'
        elif any('后续' in x.get('placeNote','') for x in choices):answer='具体地点待后续通知确认。'
    elif len(have)==1 and len(checked)==len(choices):
        answer='通知明确的地点为'+have[0]+'。'
    elif len(have)==1:
        answer=f'其中 {len(checked)} 份通知提到{have[0]}，其余通知的地点仍需核实。'
    else:
        answer='各份通知的地点信息不同，请按对应场次核对。'
    result.update(placeQuery=True,headline=answer,answer=answer)
    proofs=[dict(id=x.get('id',''),title=x['title'],date=x.get('date',''),mode=x.get('mode','local'),**p)
        for x in choices for p in x.get('fieldProof',[]) if p['field']=='地点']
    if proofs:
        unique={}
        for item in [*proofs,*result.get('evidence',[])]:
            unique.setdefault((item['url'],item['quote']),item)
        result['evidence']=list(unique.values())[:8]

def backed_location(answer,quotes):
    if not answer:return True
    if not re.search(r'地址|场地|地点|考场|赛点|考点|会场|前往|赶往|(?:设在|定于|在|到).{1,24}(?:校区|楼|大厅|教室|报告厅|校门|会议室|操场|馆)|[一-龥]{2,8}(?:省|市|区|路|街).{1,16}\d',answer):return True
    if re.search('官网地址|下载地址|报名地址|办公地址|联系地址|通讯地址|邮寄地址',answer):return False
    if re.search('未(?:确认|查到|公布|说明|明确)|待核实|待确认|另行通知|核对地点|核实地点|以准考证为准',answer) and not re.search(r'\d|[市区路街楼馆厅]',answer):return True
    matches=[v for q in quotes for _,v,_ in places(q) if v in answer]
    if not matches:return False
    rest=answer
    for v in matches:rest=rest.replace(v,'')
    return not re.search(r'校区|[市区路街楼馆厅].{0,6}\d|[一-龥]{2,6}市|教学楼|体育馆|[ABCD]-?\d{2,}',rest)
