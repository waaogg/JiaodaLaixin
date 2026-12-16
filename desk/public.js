import {blank, Changed, LocalStore} from './local-store.js'
import {detectConflicts, localTime, reconcile, when} from './local-feed.js'
import {draftFor} from './local-search.js'
import {detail, isId, serverNow, sync, validIndex} from './public-sync.js'
import * as ui from './public-views.js'

const $ = selector => document.querySelector(selector)
const main = $('#main'), dialog = $('#dialog')
const blankIndex = () => ({items: [], sources: {}, epoch: '', through: 0, complete: false, offline: false, at: ''})
const now = () => localTime(serverNow())
let index = blankIndex(), ready = false, loading = false, cycle = 0, readCycle = 0
let poll, request, detailRequest, opened = null, detailError = '', failed = '', retryAction = null
let timer, undo = null, pendingConsent = null, submitDialog = null, busy = false
const firstId = location.pathname.match(/^\/n\/([0-9a-f]{20})$/)?.[1]
let page = firstId ? {name: 'notice', id: firstId} : {name: 'today'}
let stack = [page], cursor = 0
const store = new LocalStore(reset => {
  if (reset) resetUI()
  else render()
})
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
const clone = value => value === undefined ? undefined : JSON.parse(JSON.stringify(value))
const hasProfile = p => !!(p.degree || p.grade || p.campus || p.major || p.interests.length || p.mute || !p.personal)
const getItem = id => opened?.id === id ? opened : index.items.find(i => i.id === id)

function context() {
  return {page, state: store.state, temporary: store.temporary, index, loading, at: now(), detail: opened,
    detailError, byId: new Map(index.items.map(i => [i.id, i])), personal: hasProfile(store.state.profile)}
}

function render() {
  if (!ready) return
  const input = $('#question')
  const value = input?.value
  const writing = input && input === document.activeElement
  const pos = writing ? [input.selectionStart, input.selectionEnd] : []
  const filters = $('.filters')?.scrollLeft
  const c = context()
  const {nav, tools} = ui.header(c)
  $('#nav').innerHTML = nav
  $('#tools').innerHTML = tools
  const notes = []
  if (store.reason) notes.push(ui.esc(store.reason))
  else if (store.temporary) notes.push('仅本次使用 · 个人修改在关闭或刷新页面后丢失')
  if (failed) notes.push(ui.esc(failed) + ' ' + ui.button('retry', '重试') + ' ' +
    (!store.temporary ? ui.button('temporary', '仅本次使用') : ''))
  if (index.offline) notes.push('无法完成更新，资料可能过期。' + (index.at ? '上次检查 ' +
    ui.esc(index.at.slice(0, 16).replace('T', ' ')) + '。' : '') + ui.button('refresh', '重试'))
  else if (index.missing) notes.push('已核对当前状态，部分历史变化可能缺失。')
  else if (index.items.length && !index.complete) notes.push('已加载部分通知，正在补全公开索引。')
  $('#banner').innerHTML = notes.map(t => '<p>' + t + '</p>').join('')
  main.innerHTML = ui.page(c)
  $('#foot').innerHTML = ui.footer(c)
  if ($('#question') && value !== undefined) {
    $('#question').value = value
    if (writing) {
      $('#question').focus({preventScroll: true})
      $('#question').setSelectionRange(...pos)
    }
  }
  if (filters && $('.filters')) $('.filters').scrollLeft = filters
  document.title = (page.name === 'notice' && getItem(page.id)?.title ? getItem(page.id).title : '校园通知') + ' · 交大来信'
}

function message(text, rollback = null) {
  clearTimeout(timer)
  undo = rollback
  const elem = $('#toast')
  elem.innerHTML = '<span>' + ui.esc(text) + '</span>' + (undo ? ui.button('undo', '撤销') : '')
  elem.hidden = false
  timer = setTimeout(hideToast, rollback ? 8500 : 5300)
}

function hideToast() {
  clearTimeout(timer)
  $('#toast').hidden = true
  undo = null
}

function show(markup, submit = null) {
  hideToast()
  if (dialog.open) dismiss()
  dialog.innerHTML = markup
  submitDialog = submit
  if (dialog.showModal) dialog.showModal()
  else dialog.setAttribute('open', '')
}

function dismiss() {
  if (pendingConsent) {
    pendingConsent(false)
    pendingConsent = null
  }
  if (dialog.open && dialog.close) dialog.close()
  dialog.removeAttribute('open')
  submitDialog = null
  dialog.innerHTML = ''
}

function resetUI() {
  cycle++
  request?.abort()
  detailRequest?.abort()
  clearTimeout(poll)
  loading = false
  failed = ''
  retryAction = null
  hideToast()
  dismiss()
  page = {name: 'today'}
  stack = [page]
  cursor = 0
  history.replaceState({i: 0}, '', '/')
  main.replaceChildren()
  opened = null
  detailError = ''
  render()
  window.scrollTo(0, 0)
  refresh()
}

function display(next) {
  detailError = ''
  if (next.name !== 'search' || next.focus !== opened?.id) opened = null
  detailRequest?.abort()
  page = next
  main.replaceChildren()
  render()
  main.focus({preventScroll: true})
  window.scrollTo(0, next.y || 0)
  if (page.name === 'notice') openDetail(page.id)
}

function go(name, fields = {}) {
  if (dialog.open) dismiss()
  page.y = window.scrollY
  if (name === page.name && ['today', 'follow', 'mine'].includes(name)) {
    window.scrollTo(0, 0)
    return
  }
  const next = {name, ...fields}
  stack = stack.slice(0, cursor + 1)
  stack.push(next)
  cursor++
  history.pushState({i: cursor}, '', name === 'notice' ? '/n/' + fields.id : '/')
  display(next)
}

function historyBack() {
  if (cursor > 0) history.back()
  else go('today')
}

window.addEventListener('popstate', event => {
  dismiss()
  page.y = window.scrollY
  cursor = Number.isInteger(event.state?.i) && stack[event.state.i] ? event.state.i : 0
  display(stack[cursor])
})

async function openDetail(id) {
  const turn = ++readCycle
  detailRequest?.abort()
  detailRequest = new AbortController()
  try {
    const item = await detail(id, detailRequest.signal)
    if (turn !== readCycle || page.name !== 'notice' || page.id !== id) return
    const previous = index.items.find(i => i.id === id)
    opened = previous && previous.seq > item.seq ? previous : {...item, conflict: previous?.conflict}
    detailError = ''
    if (previous && previous.seq < item.seq && !loading) refresh()
    if (store.state.remember || store.temporary) {
      await store.change(state => {
        const mark = state.marks[id] || {}
        if (mark.read === item.rev) return false
        state.marks[id] = {...mark, read: item.rev, at: now()}
      }).catch(() => { failed = '本次阅读状态尚未保存。' })
    }
  } catch {
    if (turn !== readCycle || page.name !== 'notice' || page.id !== id) return
    detailError = '未取得最新原文，当前仅供参考。'
  }
  render()
}

function storageFailure(err, retry) {
  if (err instanceof Changed) {
    store.reload(true).catch(() => {})
    message(err.message)
    return
  }
  failed = '本次修改尚未保存，关闭页面会丢失。'
  retryAction = retry
  render()
}

async function updateLocal(snapshot, saveCache, generation) {
  const time = now()
  await store.change(s => {
    if (!s.remember && !store.temporary) return false
    if (!reconcile(s, snapshot, time)) throw new Changed('已有较新的公开资料，请重新检查。')
  }, {expected: generation, cache: saveCache ? snapshot : null, silent: true})
}

async function refresh() {
  if (!ready || loading || document.hidden) return
  clearTimeout(poll)
  const number = ++cycle
  const generation = store.state.generation
  loading = true
  request = new AbortController()
  const prior = index
  const activeId = page.name === 'notice' ? page.id : null
  try {
    const next = await sync(prior, request.signal, first => {
      if (number === cycle && !prior.complete) { index = first; render() }
    }, store.state.sync)
    if (number !== cycle || generation !== store.state.generation) return
    const changed = !prior.complete || prior.through !== next.through || prior.epoch !== next.epoch
    index = next
    if (opened && (prior.epoch && prior.epoch !== next.epoch ||
        index.items.some(row => row.id === opened.id && row.seq > opened.seq))) opened = null
    try {
      await updateLocal(next, changed, generation)
    } catch (err) {
      if (number !== cycle) return
      if (err instanceof Changed) {
        await store.reload(true)
        return
      }
      storageFailure(err, () => updateLocal(index, true, generation))
    }
    if (activeId && activeId === page.id && (!opened || detailError)) openDetail(activeId)
  } catch {
    if (number !== cycle) return
    index = {...(prior.complete ? prior : index), offline: true}
  } finally {
    if (number === cycle) {
      loading = false
      render()
      if (!document.hidden) poll = setTimeout(refresh, 54000 + Math.random() * 12000)
    }
  }
}

async function allowSave() {
  if (store.state.remember || store.temporary) return true
  return new Promise(resolve => {
    show(ui.modal('保存到这个浏览器？', '<p>' + ui.privacy + '</p>' +
      ui.button('chooseTemp', '仅本次使用'), '保存在此浏览器'), () => {
      pendingConsent = null
      dismiss()
      resolve(true)
    })
    pendingConsent = resolve
  })
}

async function saveChange(edit, success, rollback = null, generation = store.state.generation) {
  if (busy) return
  busy = true
  try {
    if (!await allowSave()) return
    if (store.temporary && generation === 'initial') generation = store.state.generation
    const perform = async () => {
      await store.change(s => {
        s.remember = true
        edit(s)
        if (s.sync.epoch === index.epoch && s.sync.through > index.through) {
          throw new Changed('另一页的通知已更新，请刷新后重试。')
        }
        reconcile(s, index, now())
      }, {expected: generation})
      failed = ''
      retryAction = null
      render()
      const text = store.temporary ? '仅本次使用 · ' + success.replace('已在此浏览器追踪', '已临时追踪') : success
      message(text, rollback ? () => saveChange(rollback, '已撤销', null, generation) : null)
    }
    try { await perform() }
    catch (err) { storageFailure(err, perform) }
  } finally { busy = false }
}

function updateRecord(table, id, value, success, original = clone(store.state[table][id])) {
  function set(from, to) {
    return state => {
      const current = state[table][id]
      if (same(current, to)) return
      if (!same(current, from)) throw new Changed('该记录已在另一页更改，请重新确认。')
      if (to === undefined) delete state[table][id]
      else state[table][id] = clone(to)
    }
  }
  return saveChange(set(original, value), success, set(value, original))
}

function updateMark(id, values, success) {
  const previous = store.state.marks[id] || {}
  const prior = Object.fromEntries(Object.keys(values).map(k => [k, previous[k]]))
  const apply = (expected, next) => state => {
    const mark = state.marks[id] || {}
    for (const key of Object.keys(next)) {
      if (mark[key] !== expected[key] && mark[key] !== next[key]) throw new Changed('清单已在另一页更改，请重新确认。')
    }
    state.marks[id] = {...mark, ...next, at: now()}
  }
  return saveChange(apply(prior, values), success, apply(values, prior))
}

function profile() {
  const prior = clone(store.state.profile)
  show(ui.profileForm(prior), data => {
    const p = Object.fromEntries(['degree', 'grade', 'campus', 'major', 'mute'].map(k => [k, data.get(k).trim()]))
    p.interests = data.getAll('interests')
    p.personal = data.has('personal')
    if (/[\d]{7,}|@/.test(p.major + p.mute)) throw new Error('请勿填写学号或联系方式。')
    dismiss()
    return saveChange(state => {
      if (!same(state.profile, prior) && !same(state.profile, p)) throw new Changed('档案刚在另一页更改，请重新确认。')
      state.profile = p
    }, '已更新个人日报')
  })
}

function watch(key, initial) {
  const old = clone(store.state.watches[key])
  const draft = old || initial || {}
  show(ui.watchForm(draft, getItem(draft.target)?.title), data => {
    const w = {lead: data.get('lead'), paused: !!draft.paused, epoch: index.epoch, after: index.through}
    if (draft.target) w.target = draft.target
    else {
      for (const k of ['topic', 'campus', 'since', 'until']) w[k] = data.get(k).trim()
      for (const k of ['weekend', 'solo', 'beginner']) w[k] = data.has(k)
      if (!w.topic) throw new Error('请填写一个主题。')
      if (w.until && (w.until < now().slice(0, 10) || w.until < w.since)) throw new Error('请核对活动结束日。')
    }
    const id = key || 't-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 7)
    dismiss()
    return updateRecord('watches', id, w, old ? '已更新追踪条件' :
      '已在此浏览器追踪。打开页面时检查变化，关闭后不会主动通知。', old)
  })
}

function calendar(item, slot) {
  if (!slot) return
  const version = item.rev
  show(ui.modal('添加到日历', '<p>' + ui.esc(item.title) + '</p><p>' +
    ui.esc(slot.label + '截止 · ' + when(slot)) + '</p><p class="fine">按北京时间生成一次性日历副本，改期后需重新导出。</p>', '下载日历'), () => {
    if (getItem(item.id)?.rev !== version || index.offline) throw new Error('通知已变化，请重新核对。')
    const date = slot.date.replaceAll('-', '')
    const instant = slot.clock ? 'DTSTART;TZID=Asia/Shanghai:' + date + 'T' + slot.clock.replace(':', '') + '00' :
      'DTSTART;VALUE=DATE:' + date
    const clean = item.title.replace(/[\r\n]+/g, ' ').replace(/[\\;,]/g, ch => '\\' + ch)
    const ics = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Jiaoda Laixin//Campus notices//ZH', 'BEGIN:VEVENT',
      'UID:' + item.id + '-' + slot.kind + '-' + date + '@jiaoda-laixin',
      'DTSTAMP:' + new Date().toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z', instant,
      'SUMMARY:' + slot.label + '截止 · ' + clean, 'URL:' + item.url, 'END:VEVENT', 'END:VCALENDAR', ''].join('\r\n')
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([ics], {type: 'text/calendar;charset=utf-8'}))
    link.download = '交大来信-' + date + '.ics'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 30000)
    dismiss()
  })
}

async function share(id) {
  const url = location.origin + '/n/' + id
  if (navigator.share) {
    try { await navigator.share({title: '交大来信', url}); return }
    catch (err) { if (err.name === 'AbortError') return }
  }
  try {
    await navigator.clipboard.writeText(url)
    message('已复制公开通知链接')
  } catch {
    show(ui.modal('分享公开通知', '<p>长按复制此链接</p><p class="quote">' + ui.esc(url) + '</p>', ''))
  }
}

async function act(action, id, value) {
  if (!ready) return
  switch (action) {
    case 'today': case 'follow': case 'mine': case 'inbox': return go(action)
    case 'back': return historyBack()
    case 'dismiss': return dismiss()
    case 'notice': if (isId(id)) go('notice', {id}); break
    case 'ask': return go('search', {q: id})
    case 'raw': page.raw = !page.raw; return render()
    case 'filter': page.tag = id; page.limit = 8; return render()
    case 'tab': page.tab = id; return render()
    case 'order': page.all = !page.all; return render()
    case 'more': page.limit = (page.limit || (page.name === 'search' ? 10 : 8)) + 12; return render()
    case 'profile': return profile()
    case 'save': return updateMark(id, {saved: value}, value ? '已收藏' : '已取消收藏')
    case 'done': return updateMark(id, {done: value}, value ? '已办结，停止提醒' : '已恢复为未办')
    case 'checklist':
      return show(ui.checklistForm(store.state.marks[id] || {}), data => {
        dismiss()
        return updateMark(id, {verified: data.has('verified'), prepared: data.has('prepared'), done: data.has('done')}, '清单已保存')
      })
    case 'share': return share(id)
    case 'calendar': {
      const item = getItem(page.id)
      if (item) calendar(item, item.slots[Number(id)])
      break
    }
    case 'track': return watch('n-' + id, {target: id})
    case 'topic': return watch('', draftFor(id || page.q || '', now()))
    case 'editWatch': return watch(id)
    case 'pause': return updateRecord('watches', id, {...store.state.watches[id], paused: value}, value ? '已暂停追踪' : '已恢复追踪')
    case 'removeWatch': return updateRecord('watches', id, undefined, '已取消追踪')
    case 'message': {
      const entry = store.state.inbox.find(n => n.key === id)
      if (!entry) return
      await saveChange(s => { for (const n of s.inbox) if (n.key === id) n.read = true }, '已读')
      go('notice', {id: entry.id})
      break
    }
    case 'readAll': return saveChange(s => { for (const n of s.inbox) n.read = true }, '消息已全部标为已读')
    case 'undo': {
      const restore = undo
      hideToast()
      return restore?.()
    }
    case 'temporary':
      return show(ui.modal('仅本次使用', '<p>本页将停止读取原有档案。临时操作在关闭或刷新页面后丢失，不影响已有记录。</p>', '切换到临时使用'), () => {
        store.temporaryMode()
        resetUI()
      })
    case 'chooseTemp': {
      const consent = pendingConsent
      pendingConsent = null
      dismiss()
      store.temporaryMode()
      render()
      consent?.(true)
      break
    }
    case 'normal': await store.normalMode(); return resetUI()
    case 'clear':
      return show(ui.modal('清除本机数据？', '<p>将清除此浏览器中的交大来信档案、偏好、收藏、追踪、消息、已读、已办、草稿和旧演示记录。</p>' +
        '<p class="warn">清除后无法恢复。公开通知仍可查看。</p>', '确认清除'), async () => {
        await store.clear()
        resetUI()
        message('本机记录已清除')
      })
    case 'refresh': dismiss(); return refresh()
    case 'retry': {
      try {
        if (retryAction) await retryAction()
        else await refresh()
        failed = ''
        retryAction = null
        render()
      } catch (err) { storageFailure(err, retryAction) }
      break
    }
    case 'coverage': return show(ui.coverage(context()))
    case 'about':
      return show(ui.modal('使用说明与纠错', '<p>交大来信由学生团队维护。通知摘录和时间提取可能不完整，办理前请核对校方原文。</p>' +
        '<p>问题在本页检索。服务器仅提供公开资料，不接收学生档案、查询、收藏、追踪或清单。访问公开链接会产生正常的网站访问记录。</p>' +
        '<p>如有错误，可在项目反馈页提供公开通知链接和需更正的字段。请勿发送个人信息。</p>' +
        '<a href="https://github.com/waaogg/JiaodaLaixin/issues" target="_blank" rel="noreferrer noopener">前往项目反馈页 ↗</a>', ''))
  }
}

document.addEventListener('click', e => {
  const node = e.target.closest('[data-action]')
  if (!node) return
  e.preventDefault()
  act(node.dataset.action, node.dataset.id || '', node.dataset.value === '1')
    .catch(() => message('未能完成操作，请刷新后重试。'))
})

dialog.addEventListener('cancel', event => { event.preventDefault(); dismiss() })
dialog.addEventListener('click', event => { if (event.target === dialog) dismiss() })
document.addEventListener('submit', async e => {
  e.preventDefault()
  if (e.target.id === 'ask') {
    const q = $('#question').value.trim().slice(0, 140)
    if (!q) return
    const focus = page.name === 'notice' ? page.id : page.focus
    go('search', {q, focus})
    return
  }
  const fn = submitDialog
  if (!fn) return
  const button = e.target.querySelector('button[type="submit"]')
  if (button) button.disabled = true
  try {
    await fn(new FormData(e.target))
  } catch (err) {
    const text = $('#dialog-error')
    if (text) text.textContent = err.name === 'Error' ? err.message : '未保存，请重试。'
  } finally {
    if (button) button.disabled = false
  }
})

async function resume() {
  if (!ready || document.hidden) return
  try { await store.reload(true) }
  catch { failed = '无法读取本机更新，请重试。' }
  await refresh()
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) clearTimeout(poll)
  else resume()
})
window.addEventListener('online', resume)
window.addEventListener('offline', () => { index = {...index, offline: true}; render() })
window.addEventListener('pageshow', e => { if (e.persisted) resume() })

async function start() {
  history.scrollRestoration = 'manual'
  history.replaceState({i: 0}, '', firstId ? '/n/' + firstId : '/')
  await store.start()
  try {
    const cached = await store.cached()
    if (validIndex(cached)) index = {...cached, items: detectConflicts(cached.items), offline: true}
  } catch { /* Public data can be rebuilt without touching personal records. */ }
  ready = true
  if (firstId) openDetail(firstId)
  const synced = refresh()
  render()
  await synced
}

start().catch(() => {
  main.innerHTML = '<section class="sheet"><h1>未能加载交大来信</h1><p>本机资料会保留，请刷新后重试。</p><a href="/">重新打开</a></section>'
})
