import {detectConflicts} from './local-feed.js'

const base = '/api/public/'
let offset = 0
export const serverNow = () => Date.now() + offset
export const isId = value => /^[a-f0-9]{20}$/.test(value)
const check = test => { if (!test) throw new Error('公开数据校验未通过') }

export function validItem(row) {
  return row && isId(row.id) && Number.isSafeInteger(row.rev) && Number.isSafeInteger(row.seq) &&
    typeof row.title === 'string' && typeof row.source === 'string' && typeof row.brief === 'string' &&
    typeof row.url === 'string' && /^https:\/\/[a-z0-9.-]+\.xjtu\.edu\.cn\//i.test(row.url) &&
    typeof row.published === 'string' && typeof row.status === 'string' && Array.isArray(row.tags) &&
    Array.isArray(row.areas) && Array.isArray(row.slots)
}

export function validIndex(data) {
  return data && data.format === 1 && isId(data.epoch) && data.complete && data.sources &&
    Number.isSafeInteger(data.through) && Array.isArray(data.items) && data.count === data.items.length &&
    data.items.every(validItem) && new Set(data.items.map(r => r.id)).size === data.items.length
}

async function read(path, signal) {
  const controller = new AbortController()
  const abort = () => controller.abort()
  signal?.addEventListener('abort', abort, {once: true})
  if (signal?.aborted) abort()
  const timeout = setTimeout(abort, 15000)
  try {
    const response = await fetch(base + path, {
      signal: controller.signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer'
    })
    if (!response.ok) throw new Error(response.status === 404 ? '未找到这条公开通知' : '公开资料暂时不可用')
    const stamp = response.headers.get('X-Campus-Time')
    if (stamp && Number.isFinite(Date.parse(stamp))) offset = Date.parse(stamp) - Date.now()
    return {data: await response.json(), at: stamp || new Date().toISOString()}
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

export async function detail(id, signal) {
  check(isId(id))
  const {data} = await read('notices/' + id, signal)
  check(validItem(data) && data.id === id && typeof data.excerpt === 'string' && Array.isArray(data.history))
  return data
}

async function full(signal, partial, missing) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const {data, at} = await read('feed', signal)
    check(data.format === 1 && isId(data.epoch) && Number.isSafeInteger(data.through) &&
      Number.isSafeInteger(data.pages) && data.pages >= 0 && data.pages <= 1000 &&
      Array.isArray(data.items) && data.items.every(validItem))
    partial({...data, at, complete: false, offline: false, missing})
    const items = [...data.items]
    let reset = false
    // At most three public pages in flight. Never send a watch, query or list of IDs.
    for (let start = 1; start <= data.pages && !reset; start += 3) {
      const reads = []
      for (let page = start; page <= Math.min(data.pages, start + 2); page++) {
        reads.push(read('feed?epoch=' + data.epoch + '&through=' + data.through + '&page=' + page, signal))
      }
      const pages = await Promise.all(reads)
      for (const [i, result] of pages.entries()) {
        const page = result.data
        if (page.reset) { reset = true; break }
        check(page.epoch === data.epoch && page.through === data.through && page.page === start + i)
        items.push(...page.items)
      }
    }
    if (reset) continue
    const snapshot = {...data, items, at, complete: true, offline: false, missing}
    check(validIndex(snapshot))
    detectConflicts(snapshot.items)
    return snapshot
  }
  throw new Error('公开资料正更新，请稍后重试。')
}

export async function sync(baseIndex, signal, partial, prior = {}) {
  if (!validIndex(baseIndex)) return full(signal, partial, !!prior.epoch)
  const {data, at} = await read('changes?epoch=' + baseIndex.epoch + '&after=' + baseIndex.through, signal)
  if (data.reset || data.epoch !== baseIndex.epoch || data.through < baseIndex.through ||
      data.floor > baseIndex.through || !Array.isArray(data.items)) {
    return full(signal, partial, true)
  }
  const items = new Map(baseIndex.items.map(row => [row.id, row]))
  for (const item of data.items) {
    check(validItem(item) && item.seq > baseIndex.through && item.seq <= data.through)
    items.set(item.id, item)
  }
  const next = {...data, items: [...items.values()], at, complete: true, offline: false, missing: false}
  if (!validIndex(next)) return full(signal, partial, true)
  if (data.items.length) detectConflicts(next.items)
  return next
}
