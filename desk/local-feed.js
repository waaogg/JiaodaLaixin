// All functions in this module are offline and deterministic for a given Beijing time.
export const areas = ['兴庆', '雁塔', '创新港', '曲江', '苏州']
export const subjects = ['教务', '竞赛', '志愿', '讲座', '科研', '生活', '文体', '就业', '升学', '交流', '奖助']
export const isoDay = date => new Date(date).toISOString().slice(0, 10)
export const shift = (day, days) => isoDay(Date.parse(day + 'T00:00:00Z') + days * 86400000)
export const distance = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 86400000)
export const weekday = day => new Date(day + 'T00:00:00Z').getUTCDay() || 7
export const localTime = (value = Date.now()) => new Date(Number(value) + 8 * 3600000).toISOString().slice(0, 19)
export const dayText = (day, full = false) => day ?
  (full ? day.slice(0, 4) + '年' : '') + Number(day.slice(5, 7)) + '月' + Number(day.slice(8, 10)) + '日' : ''
export const stampText = value => value ? dayText(value.slice(0, 10)) + ' ' + value.slice(11, 16) : '尚未核实'
export const when = slot => dayText(slot.date, true) + (slot.clock ? ' ' + slot.clock : '（原文未写时刻）')
export const plain = text => String(text || '').replace(/[\s，。、“”【】《》·：:（）()-]/g, '').toLowerCase()
export const textOf = item => [item.title, item.brief, item.audience, item.place, item.eventProof,
  ...item.slots.map(s => s.proof), item.source].filter(Boolean).join('\n')

const watchText = new WeakMap()
function searchable(item) {
  if (!watchText.has(item)) watchText.set(item, plain(textOf(item)))
  return watchText.get(item)
}

export function expired(slot, at) {
  return slot.date < at.slice(0, 10) || (slot.date === at.slice(0, 10) &&
    (slot.clock ? slot.clock <= at.slice(11, 16) : slot.before))
}

export function delayed(src, at) {
  return !src?.ok || src.fails >= 2 || src.state === 'restricted' ||
    Date.parse(at.slice(0, 19) + '+08:00') - Date.parse(src.ok) > src.minutes * 120000
}

export function evidenceCurrent(item, snapshot, at) {
  return Boolean(item.checked) && !snapshot.offline && !delayed(snapshot.sources[item.site], at) &&
    Date.parse(at.slice(0, 19) + '+08:00') - Date.parse(item.checked) <= 48 * 3600000
}

export function eligibility(item, profile) {
  const scope = item.audience || (item.title + '\n' + item.brief).split('\n').find(l =>
    /限于|仅限|仅允许|只接受|面向|报名对象|参赛资格|年级要求|只面向/.test(l)) || ''
  const reasons = [], exclude = []
  const degree = profile.degree || ''
  const bachelor = /本科|大[一二三四五]/.test(scope)
  const grad = /研究生|硕士|博士|研[一二三]/.test(scope)
  if (degree && bachelor !== grad && !/不限|含但不限|优先/.test(scope)) {
    if (degree === '本科生' ? grad : bachelor) exclude.push('培养层次不同')
    else reasons.push(degree)
  }
  const grades = scope.match(/大[一二三四五]|研[一二三]|20\d{2}级/g) || []
  if (profile.grade && grades.length && !/不限|优先/.test(scope)) {
    if (grades.includes(profile.grade)) reasons.push(profile.grade)
    else if (/^(?:大|研)/.test(profile.grade) && grades.some(g => g[0] === profile.grade[0])) {
      const above = /及以上|及高年级/.test(scope)
      const below = /及以下/.test(scope)
      const order = '一二三四五'
      const n = order.indexOf(profile.grade[1]), first = order.indexOf(grades[0][1])
      if (above && n >= first || below && n <= first) reasons.push(profile.grade)
      else exclude.push('年级不在范围内')
    }
  }
  if (profile.campus && item.areas.includes(profile.campus)) reasons.push(profile.campus + '校区')
  if (profile.major && textOf(item).includes(profile.major)) reasons.push(profile.major)
  for (const tag of (profile.interests || [])) {
    if (item.tags.includes(tag)) reasons.push('关注' + tag)
  }
  return {scope, reasons, exclude}
}

export function participation(item) {
  const text = textOf(item)
  const team = /须.{0,5}组队|必须.{0,6}团队|仅限团队|不接受个人|不(?:可|能)个人|不得个人|[二三四五六七八九2-9]人(?:一组|组队|成队)|至少[二三四五六七八九2-9]人/.test(text)
  const solo = /(?:可|允许|接受|招募|支持|鼓励|面向)(?:学生)?(?:个人|单人|独立)|个人(?:参赛|报名|参加|组)|单人(?:参赛|报名|参加)|无需组队|不需组队/.test(text)
  const beginner = /零基础|新手友好|无需(?:相关)?经验|无(?:需|须)(?:相关)?基础|不限经验|无经验也可/.test(text)
  const skilled = /需具备|须具备|必须具备|有经验者方可|不接受零基础|不适合新手/.test(text)
  return {solo: team ? false : solo || null, beginner: skilled ? false : beginner || null}
}

export function opportunity(item, at) {
  if (item.status !== 'active' || item.conflict || !item.checked) return false
  if (item.date && (item.date < at.slice(0, 10) || item.date === at.slice(0, 10) &&
      item.endClock && item.endClock <= at.slice(11, 16))) return false
  if (item.slots.length && item.slots.every(s => expired(s, at))) return false
  return !/活动回顾|活动总结|精彩回顾|圆满落幕|已结束|招募结束|已截止|招募已满|不再接受.{0,6}报名/.test(item.title + item.brief)
}

export function watchMatch(watch, item, at) {
  if (watch.paused || watch.until && watch.until < at.slice(0, 10)) return false
  if (watch.target) return watch.target === item.id
  if (!opportunity(item, at)) return false
  if (watch.topic && !item.tags.includes(watch.topic) && !searchable(item).includes(plain(watch.topic))) return false
  if (watch.campus && !item.areas.includes(watch.campus)) return false
  if ((watch.weekend || watch.since || watch.until) && !item.date) return false
  if (watch.weekend && weekday(item.date) < 6) return false
  if (watch.since && item.date < watch.since || watch.until && item.date > watch.until) return false
  if (watch.solo || watch.beginner) {
    const part = participation(item)
    if (watch.solo && !part.solo || watch.beginner && !part.beginner) return false
  }
  return true
}

export function detectConflicts(items) {
  const groups = new Map()
  for (const item of items) {
    delete item.conflict
    if (item.status !== 'active') continue
    for (const s of item.slots) {
      const title = plain(item.title).replace(/^关于|的通知$/g, '')
      const key = [title, item.audience, s.kind, s.label, s.track, item.areas.join(','), item.date].join('|')
      if (!groups.has(key)) groups.set(key, [])
      groups.get(key).push([item, s.date + ' ' + s.clock])
    }
  }
  for (const rows of groups.values()) {
    if (new Set(rows.map(r => r[1])).size > 1) {
      for (const [item] of rows) item.conflict = true
    }
  }
  return items
}

export function unique(items) {
  const seen = new Set()
  return items.filter(item => {
    // Consolidate exact reposts only. Different text, publisher scope or status stays separate.
    const slug = item.checked ?
      [plain(item.title), item.status, item.published, plain(item.brief), item.areas.join(''),
        item.slots.map(s => [s.date, s.clock, s.track].join('/')).join('|')].join('|') : item.id
    if (seen.has(slug)) return false
    seen.add(slug)
    return true
  })
}

export function rank(items, state, at, personal = true) {
  const profile = state.profile
  const custom = personal && profile.personal
  const muted = (profile.mute || '').split(/[\s,，、]+/).filter(Boolean)
  const pinned = new Set(state.inbox.filter(n => !n.read && n.kind === 'change').map(n => n.id))
  const watched = new Set(Object.values(state.watches).filter(w => w.target && !w.paused).map(w => w.target))
  const data = []
  for (const item of items) {
    if (['withdrawn', 'archived'].includes(item.status) && !pinned.has(item.id)) continue
    const {reasons, exclude} = custom ? eligibility(item, profile) : {reasons: [], exclude: []}
    const urgent = pinned.has(item.id)
    if (custom && !urgent && (exclude.length || state.marks[item.id]?.done ||
        muted.some(w => item.title.includes(w) || item.tags.includes(w)))) continue
    const active = opportunity(item, at)
    const due = active && item.slots.some(s => !expired(s, at) && distance(at.slice(0, 10), s.date) <= 3)
    let score = 0
    if (personal) {
      score = (urgent ? 10000 : 0) + (due ? 140 : 0) + (watched.has(item.id) ? 90 : 0)
        + (active ? 38 : item.status === 'past' ? -35 : 0)
        + Math.min(4, reasons.length) * 20 - Math.min(110, item.published ? Math.max(0, distance(item.published, at.slice(0, 10))) * 3 : 110)
      if (item.status === 'link') score -= 18
      if (/教师|督导|干部|职称|人事代理|教职工|采购|博士后/.test(item.title)) score -= 45
    }
    const why = urgent ? '追踪有变' : due ? '临近截止' : watched.has(item.id) ? '正在追踪' : reasons[0] || ''
    data.push({item, score, why})
  }
  data.sort((a, b) => b.score - a.score || b.item.published.localeCompare(a.item.published) ||
    Number(!!b.item.checked) - Number(!!a.item.checked) || a.item.id.localeCompare(b.item.id))
  return data
}

function activeWatches(state, at) {
  return Object.entries(state.watches).filter(([, w]) => !w.paused && (!w.until || w.until >= at.slice(0, 10)))
}

function windowFor(days, matches) {
  if (days < 0) return undefined
  const windows = matches.flatMap(([, w]) => w.lead ? [Number(w.lead)] : [1, 3, 7])
  return windows.sort((a, b) => a - b).find(n => n >= days)
}

export function reconcile(state, snapshot, at) {
  if (snapshot.offline || !snapshot.complete) return false
  const previous = state.sync
  if (previous.epoch === snapshot.epoch && previous.through > snapshot.through ||
      previous.at && previous.at > snapshot.at) return false
  const same = previous.epoch === snapshot.epoch
  const known = {}, active = activeWatches(state, at)
  const current = new Map(snapshot.items.map(item => [item.id, item]))
  const notices = [], retained = new Set()
  const syncDay = at.slice(0, 10)
  const cutoff = shift(syncDay, -30)
  // Previously matched subjects survive a cancellation or reschedule, never a paused watch.
  const activeKeys = new Set(active.map(([k]) => k))
  for (const item of snapshot.items) {
    if (!active.length || state.marks[item.id]?.done) continue
    const old = previous.known[item.id]
    const matches = active.filter(([k, w]) => watchMatch(w, item, at) || old?.watches.includes(k))
    if (!matches.length) continue
    const watches = matches.map(([k]) => k)
    const before = old?.watches.some(k => activeKeys.has(k))
    known[item.id] = {rev: item.rev, watches, status: item.status}
    const changed = same && before && old.rev !== item.rev
    const fresh = same && !before && item.born > previous.through &&
      matches.some(([, w]) => !w.target && w.epoch === snapshot.epoch && item.born > w.after)
    const push = (kind, key, message, extra = {}) => {
      retained.add(key)
      if (state.seen[key]) return
      state.seen[key] = syncDay
      notices.push({id: item.id, kind, key, message, rev: item.rev, time: at, read: false, ...extra})
    }
    if (changed) {
      push('change', [snapshot.epoch, item.id, 'change', item.rev].join('/'), item.action)
    } else if (fresh && opportunity(item, at) && evidenceCurrent(item, snapshot, at)) {
      push('new', [snapshot.epoch, item.id, 'new', item.rev].join('/'), '新机会')
    }
    if (!opportunity(item, at) || !evidenceCurrent(item, snapshot, at)) continue
    // One current window per action. Never backfill a countdown for superseded revisions.
    const due = item.slots.filter(s => !expired(s, at) && (!s.start || s.start <= syncDay) &&
      (s.date !== syncDay || s.clock)).sort((a, b) => (a.date + a.clock).localeCompare(b.date + b.clock))
    for (const slot of due) {
      const lead = windowFor(distance(syncDay, slot.date), matches)
      if (lead === undefined) continue
      const key = [snapshot.epoch, item.id, slot.kind, item.rev, slot.date, slot.clock, slot.track, lead].join('/')
      if (changed || fresh) {
        state.seen[key] = syncDay
        retained.add(key)
      } else {
        push('due', key, (slot.track ? slot.track + ' · ' : '') + slot.label + '截止', {slot})
      }
      break
    }
  }

  const kept = state.inbox.filter(n => {
    const item = current.get(n.id)
    return same && item && known[n.id] && n.rev === item.rev && !(n.read && n.time.slice(0, 10) < cutoff) &&
      (n.kind !== 'due' || retained.has(n.key)) && (n.kind !== 'new' || opportunity(item, at))
  })
  const priority = {change: 0, due: 1, new: 2}
  state.inbox = notices.concat(kept).sort((a, b) => Number(a.read) - Number(b.read) ||
    priority[a.kind] - priority[b.kind] || b.time.localeCompare(a.time))
  for (const [k, day] of Object.entries(state.seen)) {
    if (day < cutoff && !retained.has(k)) delete state.seen[k]
  }
  state.sync = {epoch: snapshot.epoch, through: snapshot.through, known, at: snapshot.at}
  return true
}
