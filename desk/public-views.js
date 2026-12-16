import {
  areas, subjects, dayText, stampText, when, expired, delayed, evidenceCurrent,
  rank, opportunity, unique, watchMatch, eligibility, weekday
} from './local-feed.js'
import {search} from './local-search.js'

export const esc = value => String(value ?? '').replace(/[&<>"']/g, m => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[m])
const drawings = {
  home: 'M3 11 12 3l9 8v9H15v-6H9v6H3Z',
  eye: 'M2 12S6 5 12 5s10 7 10 7-4 7-10 7S2 12 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  target: 'M20 12a8 8 0 1 1-8-8m0 4a4 4 0 1 0 4 4m-4 0 6-6m-1 1V4l3-2v3h3l-3 3h-3',
  user: 'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 7 0 0 1 16 0',
  mail: 'M3 5h18v14H3Zm0 1 9 7 9-7',
  save: 'M6 4q0-1 1-1h10q1 0 1 1v17l-6-4-6 4Z',
  search: 'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0Zm-2 6 5 5',
  plane: 'M2 10 22 2l-8 20-3-9-9-3Zm9 3L22 2',
  right: 'M9 5l7 7-7 7', back: 'M20 12H4l7-7m-7 7 7 7', close: 'M5 5l14 14M19 5 5 19',
  plus: 'M4 12h16M12 4v16', tick: 'M4 12l5 5L20 6',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2',
  cal: 'M3 6h18v15H3Zm0 5h18M7 3v5m10-5v5M7 15h2m3 0h2m3 0h1',
  edit: 'M4 16 17 3l4 4L8 20l-5 1 1-5Zm10-10 4 4',
  tune: 'M3 7h5m4 0h9M3 17h9m4 0h5M12 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm4 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  external: 'M10 5H4v15h15v-6M13 3h8v8M21 3 10 14',
  share: 'M6 10H4v11h16V10h-2M12 15V2m-5 5 5-5 5 5',
  book: 'M12 6C10 4 6 4 2 4v15c4 0 8 0 10 2 2-2 6-2 10-2V4c-4 0-8 0-10 2Zm0 0v15',
  cup: 'M6 3h12v5a6 6 0 0 1-12 0ZM6 5H2q0 6 5 6m11-6h4q0 6-5 6m-5 3v6m-5 1h10',
  leaf: 'M20 3C16 6 6 2 4 11a7 7 0 0 0 9 9c7-2 7-11 7-17ZM3 22l12-12',
  flag: 'M5 22V3q4-2 8 0t7 0v11q-3 2-7 0t-8 0',
  retry: 'M20 10a8 8 0 1 0 0 5m0-5V4m0 6h-6'
}

export const icon = (name, fill = false) => '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false" fill="' +
  (fill ? 'currentColor' : 'none') + '" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="' + drawings[name] + '"/></svg>'
export const button = (action, body, id = '', css = 'link', extra = '') =>
  '<button type="button" class="' + css + '" data-action="' + action + '" data-id="' + esc(id) + '" ' +
  extra + '>' + body + '</button>'
const label = (name, caption) => icon(name) + '<span>' + esc(caption) + '</span>'
const simple = (action, text, id = '', css = 'link') => button(action, esc(text), id, css)
const back = () => button('back', label('back', '返回'), '', 'link back')
const itemIcon = tag => icon(({竞赛: 'cup', 志愿: 'leaf', 教务: 'book', 生活: 'flag', 讲座: 'cal'})[tag] || 'mail')
const question1 = '周五的课调到哪天了？'
const question2 = '兴庆校区周末有哪些志愿活动？'
export const privacy = '只保存在当前浏览器。换设备、换浏览器或从微信切到系统浏览器，记录可能不互通。清除网站数据会丢失记录。共用设备建议选“仅本次使用”。'
const states = {cancelled: '已取消', past: '往期信息', link: '仅见标题', withdrawn: '原文失效', archived: '已归档', uncertain: '待核实'}
const status = item => item.conflict ? '时间冲突' : states[item.status] || ''
const badge = text => text ? '<span class="badge">' + esc(text) + '</span>' : ''
const eventTitle = n => n.message + (n.kind === 'due' ? ' · ' + when(n.slot) : '')
const marked = (c, id) => c.state.marks[id] || {}
const tracked = (c, id) => c.state.watches['n-' + id]
const readDates = item => item.published ? dayText(item.published) : '发布日期待核实'
const empty = (title, tip, extra = '') => '<div class="empty">' + icon('mail') + '<h3>' + esc(title) +
  '</h3><p>' + esc(tip) + '</p>' + extra + '</div>'

export function header(c) {
  const unread = c.state.inbox.filter(n => !n.read).length
  const nav = [['today', 'home', '今天'], ['follow', 'target', '追踪'], ['mine', 'user', '我的']].map(([a, i, text]) =>
    button(a, label(i, text), '', 'nav', c.page.name === a ? 'aria-current="page"' : '')).join('')
  const tools = (c.temporary ? simple('normal', '仅本次使用', '', 'temp') : '') +
    button('inbox', icon('mail') + '<span>站内消息</span>' + (unread ? '<b>' + Math.min(unread, 99) + '</b>' : ''),
      '', 'mail', 'aria-label="站内消息，' + unread + ' 条未读"')
  return {nav, tools}
}

function form(query = '', focused = false) {
  const tip = focused ? '问这条通知，例如何时截止？' : '查通知，或问一句校园里的事'
  return '<form class="ask" id="ask" role="search" autocomplete="off">' + icon('search') +
    '<input type="search" id="question" maxlength="140" enterkeyhint="search" required value="' + esc(query) +
    '" aria-label="' + tip + '" placeholder="' + tip + '"><button class="primary" aria-label="查原文">' +
    icon('plane') + '<span>查原文</span></button></form>'
}

function hero(c) {
  const hour = Number(c.at.slice(11, 13))
  const greeting = hour < 6 ? '夜深了' : hour < 11 ? '早上好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : '晚上好'
  const day = c.at.slice(0, 10)
  return '<section class="hero"><div class="shell landscape"><div class="letter"><div class="date">' +
    dayText(day) + '<i></i>星期' + '日一二三四五六日'[weekday(day)] + '</div><h1>' + greeting +
    '，同学</h1>' + form() + '<div class="prompts">' +
    button('ask', label('book', question1), question1) +
    button('ask', label('leaf', question2), question2) + '</div></div></div></section>'
}

function saveButton(c, item, full = false) {
  const saved = !!marked(c, item.id).saved
  const name = saved ? '取消收藏' : '收藏'
  return button('save', icon('save', saved) + (full ? (saved ? '已收藏' : name) : ''), item.id,
    full ? 'link' : 'save', 'aria-label="' + name + '" aria-pressed="' + saved + '" data-value="' + Number(!saved) + '"')
}

function trackButton(c, item, full = false) {
  const watch = tracked(c, item.id)
  if (watch) return button('editWatch', label(watch.paused ? 'clock' : 'tick', watch.paused ? '已暂停' : '已追踪'),
    'n-' + item.id, full ? 'soft' : 'link')
  if (['cancelled', 'withdrawn', 'archived'].includes(item.status)) return ''
  return button('track', label('plus', full ? '追踪这条' : '追踪'), item.id, full ? 'soft' : 'link')
}

function origin(item, css = 'link') {
  return '<a class="' + css + '" href="' + esc(item.url) +
    '" target="_blank" rel="noreferrer noopener">看原文' + icon('external') + '</a>'
}

function preview(item, c) {
  const first = item.slots.find(s => !expired(s, c.at))
  if (item.status === 'withdrawn') return '发布页面无法访问，尚不能据此认定活动取消。'
  if (item.status === 'archived') return '此条已归档，请查看发布单位原文。'
  if (item.conflict) return '不同通知中的时间不一致，请优先向主办方核实。'
  if (item.status === 'cancelled') return '请查看发布单位的取消说明。'
  if (first && opportunity(item, c.at)) return first.label + '截止 · ' + when(first)
  if (item.eventProof) return item.eventProof
  const bits = item.brief.split('\n').map(x => x.trim()).filter(t =>
    t.length >= 13 && !item.title.includes(t) && !/[:：]$|^各.{0,35}单位|^各位|^亲爱的/.test(t))
  const fact = bits.find(line => /开启报名|面向|不再接受|请.{0,14}提交|报名时间|申请时间|活动时间|比赛时间/.test(line))
  if (fact) return fact
  return bits[0] || item.brief.slice(0, 88) || '公开列表尚无可核实的正文，请点开原文查看。'
}

function card(c, item, {why = '', proof = [], flags = [], raw = false, searchResult = false} = {}) {
  const tag = item.tags[0] || '校园'
  const body = raw ? '<p class="quote">' + esc(item.brief || '仅核对到公开标题。') + '</p>' :
    proof.length ? '<div class="answer">' + proof.map(line => '<p>' + esc(line) + '</p>').join('') + '</div>' :
      '<p class="summary">' + esc(preview(item, c).slice(0, 140)) + '</p>'
  return '<article class="notice" data-notice="' + item.id + '"><div class="kicker"><span class="tag t-' + esc(tag) + '">' +
    itemIcon(tag) + esc(tag) + '</span><span class="publisher">' + esc(item.source) +
    '</span><time>' + readDates(item) + '</time>' + saveButton(c, item) + '</div><h3>' +
    button('notice', esc(item.title), item.id, 'title') + '</h3>' +
    (why || status(item) || marked(c, item.id).done ? '<div class="reasons">' +
      badge(status(item)) + badge(why) + badge(marked(c, item.id).done ? '已办' : '') + '</div>' : '') +
    body + (raw ? '' : flags.map(t => '<p class="warn">' + esc(t) + '</p>').join('')) +
    (searchResult ? '<p class="fine">正文核实 · ' + stampText(item.checked) + '</p>' : '') +
    '<div class="actions">' + button('notice', '查看依据' + icon('right'), item.id) +
    trackButton(c, item) + (searchResult ? origin(item) : '') + '</div></article>'
}

function timeline(c) {
  const tag = c.page.tag || ''
  const ordered = rank(c.index.items, c.state, c.at, !c.page.all && c.state.profile.personal)
  const why = new Map(ordered.map(row => [row.item.id, row.why]))
  const rows = unique(ordered.filter(row => !tag || row.item.tags.includes(tag)).map(row => row.item))
  const limit = c.page.limit || 8
  const filters = ['', ...subjects.filter(t => ordered.some(({item}) => item.tags.includes(t)))].map(t =>
    button('filter', esc(t || '全部'), t, 'pill', 'aria-pressed="' + (tag === t) + '"')).join('')
  const name = c.page.all || !c.state.profile.personal ? '全校时间线' : c.personal ? '我的日报' : '校园日报'
  const title = '<div class="section-title"><h2>' + name + '</h2>' +
    (c.personal && c.state.profile.personal ? simple('order', c.page.all ? '看我的日报' : '按时间查看') :
      button('profile', label('tune', '定制日报'))) + '</div>'
  return title + '<div class="filters" aria-label="按主题筛选">' + filters + '</div>' +
    (rows.length ? rows.slice(0, limit).map(item => card(c, item, {why: why.get(item.id)})).join('') :
      empty(c.loading ? '正在核对校园通知' : '这里暂时没有通知',
        c.loading ? '正在连接学校公开资料索引。' : '可以切换栏目或稍后刷新。',
        c.loading ? '' : simple('refresh', '重新获取', '', 'soft'))) +
    (rows.length > limit ? simple('more', '再看一些通知', '', 'more') : '')
}

function profileIntro(c) {
  const p = c.state.profile
  const description = [p.degree, p.grade, p.major, p.campus ? p.campus + '校区' : ''].filter(Boolean).join(' · ')
  return '<section class="aside-section"><div class="section-title"><h3>我的日报</h3>' +
    button('profile', label('edit', c.personal ? '修改' : '定制')) + '</div><p>' +
    esc(description || (c.personal ? p.interests.join('、') : '选择年级、专业和校区，优先看与你有关的通知。')) +
    '</p><p class="fine">' + (c.temporary ? '本次使用，关页不保留。' : '选择只保存在当前浏览器。') + '</p></section>'
}

function agenda(c) {
  const entries = []
  for (const item of unique(c.index.items)) {
    if (!opportunity(item, c.at) || marked(c, item.id).done || !evidenceCurrent(item, c.index, c.at)) continue
    for (const slot of item.slots) {
      if (!expired(slot, c.at)) entries.push({item, day: slot.date, text: slot.label + '截止' + (slot.clock ? ' ' + slot.clock : '，时刻待核实')})
    }
    if (item.date && item.eventProof && item.date >= c.at.slice(0, 10) && !item.slots.length) {
      entries.push({item, day: item.date, text: '活动安排'})
    }
  }
  const top = entries.sort((a, b) => a.day.localeCompare(b.day)).slice(0, 4)
  if (!top.length) return ''
  return '<section class="aside-section agenda"><h3>' + label('cal', '近期日程') + '</h3>' + top.map(({item, day, text}) =>
    button('notice', '<span class="day">' + dayText(day) + '</span><span><b>' + esc(item.title) +
      '</b><small>' + esc(text) + '</small></span>', item.id, 'agenda-row')).join('') + '</section>'
}

function statusLine(c) {
  const total = Object.values(c.index.sources)
  const late = total.filter(src => delayed(src, c.at)).length
  const date = c.index.at ? '上次检查 ' + stampText(c.index.at) : '尚未完成检查'
  const last = c.index.complete ? date + ' · ' + total.length + ' 个栏目' +
    (late ? '，' + late + ' 个延迟' : '') : '正在核对公开资料'
  return button('coverage', esc(last) + icon('right'), '', 'status')
}

function updates(c) {
  const unread = c.state.inbox.filter(n => !n.read)
  const item = unread.length && c.byId.get(unread[0].id)
  if (!item || c.index.offline || !c.index.complete) return ''
  return button('inbox', icon('mail') + '<span><b>有 ' + unread.length + ' 条未读提醒</b><small>' +
    esc(eventTitle(unread[0]) + ' · ' + item.title) + '</small></span>' + icon('right'), '', 'latest')
}

export function today(c) {
  return hero(c) + '<div class="shell columns"><section>' + updates(c) + '<div class="mobile-status">' +
    statusLine(c) + '</div>' + timeline(c) + '</section><aside class="side">' +
    profileIntro(c) + agenda(c) + '<section class="aside-section"><h3>' + label('clock', '更新情况') +
    '</h3>' + statusLine(c) + '<p class="fine">仅展示校园公开信息，重要安排请以发布单位原文为准。</p></section></aside></div>'
}

function panel(title, content, action = '') {
  return '<section class="sheet"><div class="section-title"><h1>' + esc(title) + '</h1>' + action + '</div>' + content + '</section>'
}

function searchPage(c) {
  const page = c.page
  const focused = page.focus && c.byId.get(page.focus)
  const items = focused ? [c.detail?.id === page.focus ? c.detail : focused] : c.index.items
  const {results, dates, notes} = search(items, page.q, c.state.profile, c.at, {snapshot: c.index, focused: !!focused})
  const limit = page.limit || 10
  return '<section class="sheet search-page">' + back() + '<h1>' + (focused ? '问这条原文' : '查校园通知') + '</h1>' +
    (focused ? '<p>' + esc(focused.title) + '</p>' : '') + form(page.q, !!focused) +
    '<div class="section-title"><h2>' + (page.raw ? '原文摘录' : '原文核对') + '</h2>' +
    button('raw', esc(page.raw ? '看核对结果' : '只看原文'), '', 'soft', 'aria-pressed="' + !!page.raw + '"') + '</div>' +
    '<p class="fine">' + (dates ? esc(dates) + ' · ' : '') + results.length + ' 条相关资料 · 在本机检索</p>' +
    notes.map(note => '<p class="warn">' + esc(note) + '</p>').join('') +
    (results.length ? '' : empty('暂无可确认的结果', '换一个关键词，或保存条件，等新通知出现。')) +
    button('topic', label('plus', '追踪这个主题'), '', 'soft') +
    results.slice(0, limit).map(r => card(c, r.item, {...r, raw: page.raw, searchResult: true})).join('') +
    (results.length > limit ? simple('more', '更多相关通知', '', 'more') : '') + '</section>'
}

function timelineHistory(item) {
  if (!item.history || item.history.length < 2) return ''
  return '<details class="block"><summary>修订记录 · ' + item.history.length + ' 版</summary>' +
    item.history.map(rev => '<div class="revision"><b>' + esc(rev.action) + ' · 第 ' + rev.rev + ' 版</b>' +
      '<p>' + esc(rev.title) + '</p>' + rev.slots.map(s => '<p>' + esc(s.track + ' ' + s.label + ' · ' + when(s)) + '</p>').join('') +
      (rev.date ? '<p>安排日期 · ' + dayText(rev.date, true) + '</p>' : '') +
      '<p class="fine">' + stampText(rev.time) + ' 核对</p></div>').join('') + '</details>'
}

function noticePage(c) {
  const id = c.page.id
  const current = c.byId.get(id)
  const item = c.detail?.id === id && (!current || current.seq <= c.detail.seq) ?
    {...c.detail, conflict: current?.conflict} : current
  if (!item) return panel('通知详情', back() + empty(c.detailError || '正打开公开通知',
    '通知下架或暂时无法访问时，请到发布单位核对。', simple('refresh', '重新获取', '', 'soft')))
  const hidden = ['withdrawn', 'archived'].includes(item.status)
  const mark = marked(c, item.id)
  const {scope, reasons, exclude} = eligibility(item, c.state.profile)
  const delayedItem = delayed(c.index.sources[item.site], c.at)
  const rightNow = !c.index.offline && !delayedItem && evidenceCurrent(item, c.index, c.at)
  const flags = [status(item), delayedItem && '来源更新延迟，请核对原文',
    item.conflict && '同一事项的时间不一致，请在较早日期前核实',
    !rightNow && item.checked && '无法确认当前状态',
    item.hasFiles && '附件与海报未核实', c.detailError].filter(Boolean)
  const proof = item.slots.map((s, i) => '<div class="slot"><b>' + esc((s.track ? s.track + ' · ' : '') +
    s.label + '截止 · ' + when(s) + (s.before && !s.clock ? '，请提前办理' : '') +
    (expired(s, c.at) ? ' · 已截止' : '')) + '</b><p>' + esc(s.proof) + '</p>' +
    (rightNow && !expired(s, c.at) && opportunity(item, c.at) && !s.before && s.clock !== '24:00' ?
      button('calendar', label('cal', '添加到日历'), String(i)) : '') + '</div>').join('')
  const done = mark.done ? '已办结' : '标为已办'
  const clipboard = button('share', label('share', '分享'), id)
  const body = item.excerpt || item.brief
  const read = hidden ? empty('正文已停止展示', item.status === 'withdrawn' ?
    '原文已失效，尚不能认定活动取消。' : '此条已归档，请到发布单位查阅。') :
    '<section class="block"><h2>问这条原文</h2>' + form('', true) + '</section>' +
    (scope || reasons.length || exclude.length ? '<section class="block"><h2>与我有关吗</h2>' +
      (scope ? '<p>' + esc(scope) + '</p>' : '') +
      '<p class="fine">' + esc(exclude.join(' · ') || reasons.join(' · ') || '尚未设置个人条件') + '。具体资格以原文为准。</p></section>' : '') +
    (item.eventProof || item.place || proof ? '<section class="block"><h2>时间与地点</h2>' +
      (item.eventProof ? '<p>' + esc(item.eventProof) + '</p>' : '') +
      (item.place && !item.eventProof.includes(item.place) ? '<p>' + esc(item.place) + '</p>' : '') + proof + '</section>' : '') +
    '<section class="block"><h2>原文摘录</h2>' +
    (body ? '<blockquote>' + esc(body) + '</blockquote>' : '<p>只读到公开标题，无法确认正文中的要求。</p>') +
    origin(item) + '</section>' + timelineHistory(item)
  return '<article class="sheet detail"><div class="row">' + back() + clipboard + '</div>' +
    '<p class="eyebrow">' + esc(item.source) + '</p><h1>' + esc(item.title) + '</h1>' +
    '<p class="fine">' + (item.published ? dayText(item.published, true) + ' 发布' : '发布日期待核实') +
    ' · 正文核实 ' + stampText(item.checked) + ' · 第 ' + item.rev + ' 版</p>' +
    '<div class="cta">' + origin(item, 'primary') + trackButton(c, item, true) + '</div>' +
    '<div class="actions">' + saveButton(c, item, true) +
    button('done', label('tick', done), id, 'link', 'aria-pressed="' + !!mark.done + '" data-value="' + Number(!mark.done) + '"') +
    button('checklist', label('book', '办理清单'), id) + '</div>' +
    flags.map(f => '<p class="warn">' + esc(f) + '</p>').join('') + read + '</article>'
}

export function condition(w) {
  return [w.campus ? w.campus + '校区' : '', w.since && dayText(w.since, true) + '起',
    w.until && '至' + dayText(w.until, true), w.weekend && '限周末',
    w.solo && '个人参加', w.beginner && '零基础', w.lead ? '提前 ' + w.lead + ' 天' : '提前 7、3、1 天'].filter(Boolean).join(' · ')
}

function watchRow(c, key, w) {
  const item = c.byId.get(w.target)
  const matches = !w.target && !w.paused ? c.index.items.filter(row => watchMatch(w, row, c.at)) : []
  const title = item?.title || w.topic || '等待原文更新'
  const ended = w.until && w.until < c.at.slice(0, 10)
  const paused = ended ? '已到期' : w.paused ? '已暂停' : marked(c, w.target).done ? '已办结' : ''
  const results = matches.length ? '<details><summary>符合条件的通知 · ' + matches.length + '</summary>' +
    unique(matches).map(row => button('notice', esc(row.title) + icon('right'), row.id, 'match')).join('') + '</details>' : ''
  return '<article class="watch"><div class="kicker">' + icon(item ? 'save' : 'target') +
    (w.target ? '单条追踪' : '主题追踪') + badge(paused || (item && status(item))) + '</div><h3>' +
    (item ? button('notice', esc(title), item.id, 'title') : esc(title)) +
    '</h3><p class="fine">' + esc(condition(w)) + '</p>' + results +
    '<div class="actions">' + simple('editWatch', '编辑条件', key) +
    (ended ? '' : button('pause', w.paused ? '恢复' : '暂停', key, 'link', 'data-value="' + Number(!w.paused) + '"')) +
    simple('removeWatch', '取消追踪', key) + '</div></article>'
}

function follow(c) {
  const watches = Object.entries(c.state.watches)
  return panel('我的追踪', '<p class="hint">打开页面时检查变化，关闭后不会主动通知。重要截止请同时记入日历。</p>' +
    statusLine(c) + updates(c) +
    (watches.length ? watches.map(([key, w]) => watchRow(c, key, w)).join('') :
      empty('还没有追踪', '从通知详情追踪一条，或设置你感兴趣的主题。',
        button('topic', label('plus', '追踪周末志愿活动'), question2, 'soft'))),
    button('topic', label('plus', '新建追踪'), '', 'primary'))
}

function inbox(c) {
  const messages = c.state.inbox.filter(n => c.byId.has(n.id))
  return panel('站内消息', back() + statusLine(c) +
    (messages.length ? messages.map(n => {
      const row = c.byId.get(n.id)
      const stale = c.index.offline || !c.index.complete || n.rev !== row.rev
      return button('message', '<span class="msg-state">' + (n.read ? '已读' : '未读') + '</span><span><b>' +
        esc(stale ? '等待联网核实' : eventTitle(n)) + '</b><span>' + esc(row.title) +
        '</span><small>' + stampText(n.time) + '</small></span>' + icon('right'), n.key, 'message' + (n.read ? ' read' : ''))
    }).join('') : empty('暂时没有新消息', '已追踪的事项有变化时，会在这里显示。',
      simple('follow', '查看追踪', '', 'soft'))),
    messages.some(n => !n.read) ? simple('readAll', '全部已读') : '')
}

function mine(c) {
  const p = c.state.profile
  const identity = [p.degree, p.grade, p.major, p.campus && p.campus + '校区'].filter(Boolean).join(' · ')
  const tab = c.page.tab || 'saved'
  const list = Object.entries(c.state.marks).filter(([, m]) => m[tab])
    .sort((a, b) => (b[1].at || '').localeCompare(a[1].at || '')).map(([id]) => c.byId.get(id)).filter(Boolean)
  const links = [['saved', '收藏'], ['done', '已办'], ['read', '最近查看']].map(([value, name]) =>
    button('tab', name, value, 'pill', 'aria-pressed="' + (value === tab) + '"')).join('')
  return panel('我的', '<section class="my-profile"><div class="section-title"><h2>学生档案</h2>' +
    button('profile', label('edit', '编辑档案')) + '</div><p>' + esc(identity || '还没有填写个人资料') +
    '</p><p class="fine">' + esc(p.personal ? p.interests.join('、') || '未选择兴趣' : '已关闭个性化排序') +
    '</p>' + (p.mute ? '<p class="fine">已静音 · ' + esc(p.mute) + '</p>' : '') + '</section>' +
    '<section class="block storage"><h2>' + (c.temporary ? '仅本次使用' : '当前浏览器保存') +
    '</h2><p class="fine">' + (c.temporary ? '个人修改仅在本页内存中生效。原有档案不会被读取或覆盖。' :
      privacy + ' 共用浏览器的人可能看到已有记录。') + '</p><div class="actions">' +
    (c.temporary ? simple('normal', '恢复普通使用') : simple('temporary', '仅本次使用') +
      simple('clear', '清除本机数据', '', 'link danger')) + '</div></section>' +
    '<div class="filters">' + links + '</div>' +
    (list.length ? list.map(row => card(c, row)).join('') :
      empty('这里还是空的', '在通知详情收藏、核对或标为已办，之后就能在这里找到。')),
    button('inbox', label('mail', '站内消息')))
}

export function page(c) {
  return ({today, follow, mine, inbox, notice: noticePage, search: searchPage})[c.page.name](c)
}

export function footer(c) {
  return '<span>交大来信 · 学生团队维护，非校方发布</span><div>' +
    simple('coverage', '来源与更新') + simple('about', '使用说明与纠错') + '</div>'
}

export function modal(title, body, action = '确认', id = 'confirm') {
  return '<form id="' + id + '" autocomplete="off"><div class="section-title"><h2 id="dialog-title">' +
    esc(title) + '</h2>' + button('dismiss', icon('close'), '', 'save', 'aria-label="关闭"') + '</div>' +
    '<div class="fields">' + body + '</div><p id="dialog-error" role="alert"></p>' +
    '<div class="dialog-buttons">' + (action ? simple('dismiss', '取消', '', 'soft') +
      '<button class="primary" type="submit">' + esc(action) + '</button>' :
      simple('dismiss', '知道了', '', 'primary')) + '</div></form>'
}

const field = (name, value, type = 'text', extra = '') => '<input type="' + type + '" name="' + name +
  '" value="' + esc(value) + '" ' + extra + '>'
const select = (name, value, options, emptyLabel = '暂不选择') => '<select name="' + name + '">' +
  ['', ...options].map(v => '<option value="' + esc(v) + '"' + (v === value ? ' selected' : '') + '>' +
    esc(v || emptyLabel) + '</option>').join('') + '</select>'
const check = (name, value, text, option = 'yes') => '<label class="check">' +
  field(name, option, 'checkbox', value ? 'checked' : '') + esc(text) + '</label>'

export function profileForm(p) {
  return modal('定制我的日报', '<p class="fine">所有项均可选。请勿填写姓名、学号等身份信息。</p>' +
    '<div class="pair"><label>培养层次' + select('degree', p.degree, ['本科生', '研究生', '硕士生', '博士生']) +
    '</label><label>年级' + select('grade', p.grade, ['大一', '大二', '大三', '大四', '大五', '研一', '研二', '研三']) +
    '</label></div><div class="pair"><label>专业' + field('major', p.major, 'text', 'maxlength="36" placeholder="如计算机"') +
    '</label><label>校区' + select('campus', p.campus, areas) + '</label></div>' +
    '<fieldset><legend>感兴趣的主题</legend><div class="tags">' +
    subjects.map(t => check('interests', p.interests.includes(t), t, t)).join('') + '</div></fieldset>' +
    '<label>静音关键词' + field('mute', p.mute, 'text', 'maxlength="80" placeholder="多个词用空格分开"') +
    '</label>' + check('personal', p.personal, '开启个性化排序') + '<p class="fine">' + privacy + '</p>',
    '保存档案', 'profile')
}

export function watchForm(w, title) {
  const fields = w.target ? '<h3>' + esc(title) + '</h3>' : '<label>追踪主题' +
    field('topic', w.topic || '', 'text', 'required maxlength="36" placeholder="如志愿、蓝桥杯、停电"') +
    '</label><label>校区' + select('campus', w.campus || '', areas, '不限校区') + '</label>' +
    '<div class="pair"><label>活动开始日' + field('since', w.since || '', 'date') + '</label>' +
    '<label>活动结束日' + field('until', w.until || '', 'date') + '</label></div><div class="tags">' +
    check('weekend', w.weekend, '限周末') + check('solo', w.solo, '个人参加') + check('beginner', w.beginner, '零基础') + '</div>'
  return modal(w.target ? '追踪这条通知' : '追踪条件', fields + '<label>自选提前天数' +
    field('lead', w.lead || '', 'number', 'min="1" max="30" step="1" inputmode="numeric" placeholder="留空按 7、3、1 天提醒"') +
    '</label><p class="fine">只在当前浏览器追踪。打开页面时检查变化，关闭后不会主动通知。活动结束日过后自动停止。</p>',
    '确认追踪', 'watch')
}

export function checklistForm(mark) {
  return modal('办理清单', check('verified', mark.verified, '核对时间、地点和适用范围') +
    check('prepared', mark.prepared, '备好材料') + check('done', mark.done, '已办结，停止提醒'),
    '保存清单', 'checklist')
}

export function coverage(c) {
  const data = Object.values(c.index.sources)
  const count = c.index.items.filter(i => i.checked).length
  const late = data.filter(s => delayed(s, c.at)).length
  const n = data.filter(s => s.ok).length
  return modal('来源与更新', '<p>上次检查 · ' + stampText(c.index.at) + '（北京时间）</p><p>已检查 ' +
    data.length + ' 个栏目，其中 ' + n + ' 个曾读到公开列表，' + late + ' 个更新延迟或暂时受限。</p><p>已加载 ' +
    c.index.items.length + ' 条记录，' + count + ' 条有公开正文摘录。不同栏目可能转载同一份通知。</p>' +
    '<p>覆盖范围包括教务、研究生培养、团委、书院及部分学院等公开栏目。个别栏目需校内访问，附件与海报不在核对范围。检索结果不代表全校全部通知。</p>' +
    '<p>采集心跳 · ' + stampText(c.index.heartbeat) + '</p>' + button('refresh', label('retry', '立即检查')), '')
}
