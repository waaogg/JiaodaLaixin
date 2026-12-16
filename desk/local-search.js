import {areas, plain, shift, weekday, dayText, textOf, when, expired, participation, eligibility,
  opportunity, delayed, unique} from './local-feed.js'

const numbers = '零一二三四五六七八九十'
const number = s => Number(s) || numbers.indexOf(s)
const course = /停课|课程|调课|补课|教学安排|课表|照常上课|补至|调至|节次|课时/
const net = /断网|停网|网络中断|校园网|上网|网络服务|网络维护/
const exam = /考试|考场|考务|开考|四六级|四、六级/
const volunteer = /志愿者|志愿服务|志愿活动|志愿招募|公益活动|义工|支教/
const activity = /志愿|招募|活动|公益|讲座|召集|实践|展览|讲堂|比赛|分享会|演出|招新/
const personal = /个人|独自|单人|一个人|不组队|无需组队/
const newbie = /新手|零基础|没经验|没有经验|无经验|入门/
const apply = /报名|申请|截止|提交|什么时候交|来得及|交作品|哪天交|交材料|参赛|还[能可].{0,4}报/
const timeQuestion = /几点|何时|什么时候|截止|哪天|日期|来得及|现在还能|到几号|时间|哪一天|几月|什么时候交/
const activeEnd = /不再接受.{0,6}报名|停止报名|名额已满|报名已满|已截止|招募结束|报名结束/
const alias = {'调课': course, '停课': course, '四六级': exam, '志愿': volunteer, '竞赛': /竞赛|大赛|比赛|挑战赛/,
  '数模': /数学建模|数模/, '大创': /大学生创新|创新训练|大创/, '实习': /实习|招聘|宣讲会/,
  '奖助': /奖学金|资助|助学金/, '停电': /停电|供电/, '断网': net}
const lines = item => Array.from(new Set([item.title, item.audience, item.place, item.eventProof,
  ...item.slots.map(s => s.proof), ...(item.excerpt || item.brief).split(/[。\n；]/)].filter(Boolean)))
const scopeCampus = /兴庆|雁塔|创新港|曲江|苏州/
const read = item => [textOf(item), item.excerpt].filter(Boolean).join('\n')

function range(q, today) {
  const week = shift(today, 1 - weekday(today) + (/下周|下星期/.test(q) ? 7 : 0))
  if (q.includes('周末')) return [shift(week, 5), shift(week, 6)]
  const m = /(?:周|星期)([一二三四五六日天])/.exec(q)
  if (m) {
    const offset = '一二三四五六日'.indexOf(m[1] === '天' ? '日' : m[1])
    const d = shift(week, offset)
    return [d, d]
  }
  for (const [s, delta] of [['今天', 0], ['明天', 1], ['后天', 2]]) {
    if (q.includes(s)) return [shift(today, delta), shift(today, delta)]
  }
  if (/下周|本周|这周/.test(q)) return [week, shift(week, 6)]
  const explicit = /(?:(20\d\d)年)?(\d{1,2})月(\d{1,2})日/.exec(q)
  if (explicit) {
    const d = [explicit[1] || today.slice(0, 4), explicit[2].padStart(2, '0'), explicit[3].padStart(2, '0')].join('-')
    if (!isNaN(Date.parse(d))) return [d, d]
  }
  return ['', '']
}

function names(q) {
  const cleaned = plain(q).replace(/我的|我是|想问|请问|关于|帮我|看看|能不能|有没有|有什么|哪些|还有|推荐|适合|能参加|什么时候|哪一天|在哪|怎么|如何|什么|可以|是否|今年|今天|明天|本周|下周|周末|最新|校园|通知|告诉我|查一下|查查|的|我|吗|了|呢|啊|？|\?/g, '')
  const keywords = cleaned.match(/[a-z0-9]{2,}|[一-龥]{2,}/g) || []
  const grams = new Set()
  for (const word of keywords) {
    for (let i = 1; i < word.length; i++) grams.add(word.slice(i - 1, i + 1))
  }
  return {cleaned, grams: [...grams], patterns: Object.keys(alias).filter(k => q.includes(k)).map(k => alias[k])}
}

function lexical(item, request) {
  const title = plain(item.title + item.source + item.tags.join(' '))
  const all = plain(read(item))
  let value = 0
  if (request.cleaned && title.includes(request.cleaned)) value += 100
  else if (request.cleaned && all.includes(request.cleaned)) value += 50
  for (const re of request.patterns) if (re.test(all)) value += 16
  for (const pair of request.grams) value += title.includes(pair) ? 6 : all.includes(pair) ? 2 : 0
  return value
}

function containsDay(text, day, item) {
  if (!day) return true
  const m = Number(day.slice(5, 7)), d = Number(day.slice(8, 10))
  const matches = [...text.matchAll(/(?:(20\d{2})[年./-])?(\d{1,2})[月./-](\d{1,2})(?:日|号|\b)/g)]
  return item.date === day || matches.some(t => (!t[1] || t[1] === day.slice(0, 4)) &&
    Number(t[2]) === m && Number(t[3]) === d && (t[1] || item.published.slice(0, 4) === day.slice(0, 4)))
}

function segment(proof, degree, campus, period) {
  const clauses = proof.split(/[，,。；\n]/).map(s => s.trim()).filter(Boolean)
  let subset = clauses
  for (const scope of [degree, campus]) {
    if (!scope) continue
    const narrowed = subset.filter(s => s.includes(scope))
    if (narrowed.length) subset = narrowed
  }
  if (period) {
    const scoped = subset.filter(s => {
      const m = /第?\s*([一二三四五六七八九十0-9]+)\s*[至到—–~-]\s*([一二三四五六七八九十0-9]+)\s*节/.exec(s)
      return m ? number(m[1]) <= period && number(m[2]) >= period : s.includes('第' + period + '节') || s.includes('第' + numbers[period] + '节')
    })
    if (scoped.length) subset = scoped
    else if (subset.some(s => /第?.{1,4}节/.test(s))) return ''
  }
  return subset.join('，').slice(0, 260)
}

export function draftFor(q, at) {
  const [since, until] = range(q, at.slice(0, 10))
  const list = ['志愿', '讲座', '调课', '考试', '校园网', '停电', '停水', '竞赛', '奖学金', '实习', '交流', '大创', '四六级', '蓝桥杯', '数学建模']
  let topic = list.find(s => q.includes(s))
  if (!topic) topic = /课调|上课|停课|补课/.test(q) ? '调课' : /周末|活动|招募/.test(q) ? '活动' : names(q).cleaned.slice(0, 36)
  return {topic, campus: areas.find(k => q.includes(k)) || '', since, until,
    weekend: q.includes('周末'), solo: personal.test(q), beginner: newbie.test(q), lead: ''}
}

export function search(items, question, profile, at, {snapshot, focused = false} = {}) {
  const q = question.trim().slice(0, 140), today = at.slice(0, 10)
  const [since, until] = range(q, today)
  const campus = areas.find(k => q.includes(k)) || ''
  const degree = q.match(/本科|研究生|硕士|博士/)?.[0] || ''
  const period = number(q.match(/第([一二三四五六七八九十0-9]+)节/)?.[1] || '零')
  const askCourse = /课|教学安排|第.{1,3}节|周[一二三四五].{0,3}怎么安排/.test(q)
  const askNet = net.test(q)
  const askExam = exam.test(q)
  const askVol = /志愿|公益|义工/.test(q)
  const askSolo = personal.test(q), askNew = newbie.test(q)
  const askActivity = askVol || askSolo || askNew || /活动|招募|周末|下周还能参加/.test(q)
  const askApplication = apply.test(q)
  const results = [], notes = new Set(), request = names(q)
  const hint = message => notes.add(message)
  let foundNet = false, foundCourse = false
  const dates = since ? dayText(since, true) + (until !== since ? '至' + dayText(until) : '') : ''
  const intended = q.match(/[一-龥]{1,6}学院/)?.[0]?.replace(/^.*(?:看|问|查|找)/, '')
  const special = askCourse || askNet || askExam || askActivity || askApplication
  const named = q.match(/(?:蓝桥杯|腾飞杯|挑战杯|码蹄杯|四六级|数学建模|奖学金|高数|高等数学|计算机设计|英语竞赛|创新训练)/)?.[0]
  const includePast = /上周|上次|往年|上一届|上届|回顾|历史|过期|总结/.test(q)
  for (const item of items) {
    const text = read(item), quotes = lines(item)
    if (intended && !text.includes(intended)) continue
    if (named && !text.includes(named) && !(named === '高数' && /高等数学/.test(text)) &&
        !(named === '四六级' && /四、六级/.test(text))) continue
    if (degree === '本科' && /研究生/.test(item.title) && !text.includes('本科') ||
        degree === '研究生' && /本科/.test(item.title) && !text.includes('研究生')) continue
    if (campus && item.areas.length && !item.areas.includes(campus)) continue
    const isNet = askNet && net.test(text)
    const isCourse = askCourse && course.test(text)
    const isExam = askExam && exam.test(text)
    const isVol = volunteer.test(text)
    let score = lexical(item, request)
    if (!focused) {
      if ((askCourse || askNet || askExam) && !(isNet || isCourse || isExam)) continue
      if (askVol && !isVol) continue
      if (askActivity && !activity.test(text) && !isVol && !askApplication) continue
      if (askApplication && !askActivity && !askCourse && !askExam && !apply.test(text) && !item.slots.length) continue
      if (!special && score < (request.grams.length > 5 ? 5 : 1) &&
          !(timeQuestion.test(q) && item.slots.length) && !(campus && item.areas.includes(campus))) continue
    }
    if (item.status === 'archived') continue
    if (item.status === 'past' && !includePast && !focused && !/入选|公示|名单|结果/.test(q)) continue
    if (q.includes('明年') && !text.includes(String(Number(today.slice(0, 4)) + 1) + '年') &&
        !item.slots.some(s => s.date.slice(0, 4) === String(Number(today.slice(0, 4)) + 1))) continue
    const content = [], flags = []
    const add = (line) => { if (line && !content.includes(line)) content.push(line) }
    const uncertain = label => { if (!flags.includes(label)) flags.push(label) }
    if (item.status === 'withdrawn') {
      uncertain('原文已失效，无法据此确认取消')
    } else if (item.status === 'cancelled') {
      add('主办方已取消本次安排')
      add(quotes.find(l => /取消|终止/.test(l)))
      score += 50
    } else if (item.status === 'link' || !item.checked || /入选了吗|我.{0,4}名单|有没有我/.test(q)) {
      if (askActivity && !focused) continue
      uncertain(/名单|公示|入选/.test(q + item.title) ? '无法核实个人结果，请查看发布单位原文' :
        '仅核对到标题，正文或附件尚未核实')
    } else {
      if (item.conflict) uncertain('同一事项的截止依据冲突，请在较早日期前向发布单位核实')
      if (item.status === 'uncertain') uncertain('场次或实际安排待核实')
      if (/附件|海报/.test(q) || (item.hasFiles && /课表|教室|条件|资格/.test(q))) {
        uncertain('附件或海报内容未核实，请打开原文')
      }
      if (snapshot && delayed(snapshot.sources[item.site], at)) {
        uncertain('来源更新延迟，不能确认最新变化')
      }
      if (isCourse || isExam || isNet) {
        if (since && !containsDay(text, since, item) && !focused) continue
        if (isNet) {
          foundNet = true
          add(quotes.find(l => net.test(l) && /\d/.test(l)) || quotes.find(l => net.test(l)))
        }
        if (isCourse) {
          foundCourse = true
          const proof = quotes.filter(l => /停课|照常|调至|补课|补至|上课|调课|节次|改至|课调|调整为/.test(l) && l !== item.title).join('。')
          const answer = segment(proof, degree, campus, period)
          if (!degree && /本科/.test(proof + item.title) !== /研究生/.test(proof + item.title) &&
              !/全校|所有学生|全体学生/.test(proof)) uncertain('请明确是本科生还是研究生')
          if (/我的|我也/.test(q)) uncertain('个人课表请与任课教师核对')
          if (!answer && period) uncertain('未查到对应节次的明确安排')
          else add(answer)
          if (/哪天|何时|什么时候|调到|补课/.test(q) && /停课/.test(text) &&
              !/(?:补至|补课|调至|改至|调整为|调到).{0,16}\d/.test(proof)) {
            uncertain('已见停课通知，补课日期尚未查到')
          }
          if (campus && !item.areas.includes(campus) && !text.includes('全校')) uncertain('校区范围待核实')
        }
        if (isExam) {
          add(item.eventProof || quotes.find(l => /考试|开考|考场|更正/.test(l) && /\d/.test(l)))
          if (item.history?.length > 1) add('已按最近更正核对，可展开修订记录')
        }
        score += 18
      }
      if (askActivity || askNew || askSolo) {
        if (since && item.date && (item.date < since || item.date > until)) continue
        if (since && !item.date) uncertain('活动日期待核实')
        if (campus && !item.areas.includes(campus)) uncertain('活动地点待核实')
        if (item.status === 'past' || activeEnd.test(text) || !opportunity(item, at) && !item.conflict) {
          if (focused) uncertain('没有新的有效招募依据')
          else continue
        }
        if (askVol && !/招募|招收|报名|招集|征集|召集|招志愿者/.test(text)) {
          if (focused) uncertain('未见公开招募依据')
          else continue
        }
        if (item.date) add('活动日 · ' + dayText(item.date, true))
        add(item.eventProof)
        add(item.place)
        const part = participation(item)
        if (askSolo) {
          if (part.solo === null) uncertain('能否个人参加待核实')
          else add(part.solo ? '原文允许个人参加' : '要求组队，不能个人报名')
          add(quotes.find(l => /个人|单人|组队|团队/.test(l)))
        }
        if (askNew) {
          if (part.beginner === null) uncertain('是否接受零基础待核实' + (item.hasFiles ? '，请核对海报或附件' : ''))
          else add(part.beginner ? '原文明确接受零基础' : '原文有经验要求')
          add(quotes.find(l => /零基础|新手|经验|需具备/.test(l)))
        }
        score += 10
      } else if (campus && !item.areas.includes(campus) && !isCourse && !isNet) {
        uncertain('地点待核实，页脚地址不能作为活动地点')
      }
      if (askApplication || timeQuestion.test(q) || askActivity) {
        const submit = /交作品|提交|交材料|什么时候交/.test(q)
        const slots = item.slots.filter(s => !degree || !s.track || s.track.includes(degree) || !/本科|研究生/.test(s.track))
          .sort((a, b) => Number(a.kind !== (submit ? 'submit' : 'signup')) - Number(b.kind !== (submit ? 'submit' : 'signup')))
        for (const slot of slots) {
          add((slot.track ? slot.track + ' · ' : '') + slot.label + '截止 · ' + when(slot) +
            (slot.before && !slot.clock ? '，请在该日前办理' : '') + (expired(slot, at) ? ' · 已截止' : ''))
          add(slot.proof)
          if (!slot.clock && slot.date === today && /现在|来得及|能报/.test(q)) uncertain('未写截止时刻，请立即向办理单位核实')
        }
        if (/汇总/.test(text)) add(quotes.find(l => l.includes('汇总')))
        if (!slots.length && !isCourse && !isNet && !isExam) {
          const dateProof = quotes.find(l => /结束|截止|提交|改变|更正|延至/.test(l) && /\d/.test(l))
          add(dateProof)
          if (!dateProof && (askApplication || /截止/.test(q))) uncertain('未核实具体截止日期')
        }
        if (slots.length) score += 8
      }
      if (/年级|我符合|我能申请/.test(q)) {
        const fit = eligibility(item, profile)
        add(fit.scope)
        if (fit.exclude.length) add('当前档案不符合此次范围 · ' + fit.exclude.join('、'))
        else uncertain('仅凭已选资料无法确认全部资格')
      }
      if (/地点|哪里|在哪|哪间/.test(q)) {
        add(item.place || quotes.find(l => /地点|场地|教室/.test(l)))
        if (!item.place && !item.areas.length) uncertain('实际地点待核实')
      }
      if (activeEnd.test(text)) add(quotes.find(l => activeEnd.test(l)))
      if (!content.length && !isCourse) {
        const ranked = quotes.filter(l => l !== item.title)
          .sort((a, b) => request.grams.filter(g => b.includes(g)).length - request.grams.filter(g => a.includes(g)).length)
        add(ranked[0])
      }
    }
    if (item.status === 'past') uncertain('仅供往期参考')
    const proof = content.slice(0, 9)
    results.push({item, proof, flags, score: score + (flags.length ? -12 : 8)})
  }
  if (askNet && !foundNet) hint('未查到相应网络安排，不能根据考试或停课通知推断断网。')
  if (askCourse && !foundCourse) hint('尚未核实相应日期与节次的教学安排，请补充周次、校区或培养层次。')
  if (q.includes('明年') && !results.length) hint('没有下一届的明确日期，不能沿用上一届截止时间。')
  if (/入选了吗|我.{0,4}名单/.test(q)) hint('无法确认个人结果，请到发布单位核对。')
  if (!results.length && !notes.size) hint('当前公开资料中没有找到足够依据。可以换个关键词，或追踪后续通知。')
  if (snapshot?.offline) hint('当前显示的是上次保存的公开资料，恢复联网后再核实。')
  if (snapshot && !snapshot.complete) hint('公开索引仍在加载，当前只查到部分资料。')
  results.sort((a, b) => Number(!!a.flags.length) - Number(!!b.flags.length) ||
    b.score - a.score || b.item.published.localeCompare(a.item.published))
  const keep = new Set(unique(results.map(r => r.item)).map(r => r.id))
  return {dates, notes: [...notes], results: results.filter(r => keep.has(r.item.id)), draft: draftFor(q, at)}
}
