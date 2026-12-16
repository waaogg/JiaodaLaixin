// Personal records live in one transaction. Public index eviction can never erase them.
const DATABASE = 'jiaoda-laixin'
const SCHEMA = 1
const TEMP = 'laixin-temporary'
const CHANNEL = 'laixin-local-updates-v1'
const clone = value => JSON.parse(JSON.stringify(value))
const token = () => globalThis.crypto?.randomUUID?.() || Date.now().toString(36) + Math.random().toString(36).slice(2)

export function blank(generation = 'initial') {
  return {
    schema: SCHEMA, generation, revision: 0, remember: false,
    profile: {degree: '', grade: '', major: '', campus: '', interests: [], mute: '', personal: true},
    watches: {}, marks: {}, inbox: [], seen: {},
    sync: {epoch: '', through: 0, at: '', known: {}}
  }
}

export class Changed extends Error {}
export class Incompatible extends Error {}

function stateOf(raw) {
  if (raw === undefined) return blank()
  if (!raw || raw.schema !== SCHEMA || !raw.profile || !raw.sync || !raw.watches ||
      !raw.marks || !raw.seen || !Array.isArray(raw.inbox) || !Number.isInteger(raw.revision) ||
      typeof raw.generation !== 'string' || !Array.isArray(raw.profile.interests)) {
    throw new Incompatible('本机记录格式不同，已保留原数据。请刷新或更新页面。')
  }
  return raw
}

function openDatabase() {
  return new Promise((resolve, reject) => {
    let ended = false
    const request = indexedDB.open(DATABASE, SCHEMA)
    const timer = setTimeout(() => {
      ended = true
      reject(new Error('存储未响应'))
    }, 4000)
    request.onupgradeneeded = event => {
      // Do not touch other databases or import the shared demo's localStorage keys.
      const database = request.result
      if (event.oldVersion === 0) {
        database.createObjectStore('personal')
        database.createObjectStore('public')
      }
    }
    request.onsuccess = () => {
      clearTimeout(timer)
      if (ended) request.result.close()
      else resolve(request.result)
    }
    request.onerror = () => {
      clearTimeout(timer)
      reject(request.error)
    }
    request.onblocked = () => {
      ended = true
      clearTimeout(timer)
      reject(new Incompatible('请先关闭旧版页面，再刷新。'))
    }
  })
}

function transaction(database, tables, mode, apply) {
  return new Promise((resolve, reject) => {
    const tx = database.transaction(tables, mode)
    let result, failure
    tx.oncomplete = () => resolve(result)
    tx.onabort = () => reject(failure || tx.error || new Error('操作被中断'))
    const get = (store, key, callback) => {
      const req = tx.objectStore(store).get(key)
      req.onsuccess = () => {
        try { callback(req.result) }
        catch (err) { failure = err; tx.abort() }
      }
    }
    try { apply(tx, get, value => { result = value }) }
    catch (err) { failure = err; tx.abort() }
  })
}

function removeDemoKeys() {
  for (const name of ['localStorage', 'sessionStorage']) {
    try {
      const storage = window[name]
      for (const key of Object.keys(storage)) {
        if (/^(?:radarUser|campusOnline|campusPrivacy|campus-welcome-seen-v1|campus-(?:conversations-v3|query-v2)-(?:me|lin|yu)(?:-demo)?|laixin-temporary)$/.test(key)) {
          storage.removeItem(key)
        }
      }
    } catch { /* The browser may deny access to a legacy storage area. */ }
  }
}

export class LocalStore {
  constructor(onExternal) {
    this.onExternal = onExternal
    this.state = blank()
    this.temporary = false
    this.reason = ''
    this.db = null
    this.pending = Promise.resolve()
    this.mode = 0
    this.closed = false
  }

  async start() {
    try {
      if (sessionStorage.getItem(TEMP) === '1') return this.temporaryMode()
    } catch {}
    try {
      this.db = await openDatabase()
      this.db.onversionchange = () => {
        this.db.close()
        this.closed = true
        this.reason = '存储版本已更新，请刷新页面再保存。'
        this.onExternal(true)
      }
      await this.reload()
      if ('BroadcastChannel' in window) {
        this.channel = new BroadcastChannel(CHANNEL)
        this.channel.onmessage = () => this.reload(true).catch(() => {
          this.reason = '无法同步标签页，请刷新后重试。'
          this.onExternal(false)
        })
      }
    } catch (err) {
      this.temporaryMode(err.name === 'VersionError' || err instanceof Incompatible
        ? '本机记录由其他版本保存，原数据已保留。当前为临时使用，请更新页面。'
        : '浏览器存储不可用，当前仅临时使用。关闭页面后修改会丢失。')
    }
  }

  temporaryMode(reason = '') {
    this.mode++
    this.temporary = true
    this.reason = reason
    this.state = blank(token())
    this.channel?.close()
    this.db?.close()
    this.db = null
    if (!reason) {
      try { sessionStorage.setItem(TEMP, '1') } catch {}
    }
  }

  async normalMode() {
    try { sessionStorage.removeItem(TEMP) } catch {}
    this.mode++
    this.temporary = false
    this.reason = ''
    this.state = blank()
    await this.start()
  }

  async reload(notify = false) {
    if (this.temporary || this.closed || !this.db) return
    const mode = this.mode
    const value = await transaction(this.db, ['personal'], 'readonly', (_, get, done) => {
      get('personal', 'state', raw => done(stateOf(raw)))
    })
    if (mode !== this.mode) return
    const changed = value.generation !== this.state.generation
    if (changed || value.revision > this.state.revision) {
      this.state = value
      if (notify) this.onExternal(changed)
    }
  }

  async cached() {
    if (!this.db || this.closed || this.temporary) return null
    return transaction(this.db, ['public'], 'readonly', (_, get, done) => {
      get('public', 'index', done)
    })
  }

  async evict() {
    if (this.db && !this.closed) {
      await transaction(this.db, ['public'], 'readwrite', tx => tx.objectStore('public').clear())
    }
  }

  // Capture generation before enqueueing, so an old tab cannot revive a cleared record.
  change(edit, {cache, expected = this.state.generation, silent = false, reset = false} = {}) {
    const mode = this.mode
    const run = async () => {
      if (this.closed || mode !== this.mode) throw new Changed('页面状态已更新，请重新确认。')
      const mutate = previous => {
        if (previous.generation !== expected || mode !== this.mode) {
          throw new Changed('本机记录已清除，请重新确认。')
        }
        if (reset) return blank(token())
        const next = clone(previous)
        if (edit(next) === false) return previous
        next.revision = previous.revision + 1
        return next
      }
      if (this.temporary) {
        this.state = mutate(this.state)
        return this.state
      }
      const commit = includeCache => transaction(this.db, includeCache || reset ? ['personal', 'public'] : ['personal'],
        'readwrite', (tx, get, done) => {
          get('personal', 'state', raw => {
            const previous = stateOf(raw)
            const next = mutate(previous)
            if (next !== previous) tx.objectStore('personal').put(next, 'state')
            if (reset) tx.objectStore('public').clear()
            else if (includeCache) tx.objectStore('public').put(cache, 'index')
            done(next)
          })
        })
      let saved
      try {
        saved = await commit(!!cache)
      } catch (err) {
        if (err.name !== 'QuotaExceededError') throw err
        await this.evict()
        saved = await commit(false)
      }
      if (mode !== this.mode) throw new Changed('当前页面模式已更改。')
      if (reset) removeDemoKeys()
      this.state = saved
      if (!silent || reset) this.channel?.postMessage('refresh')
      return saved
    }
    const result = this.pending.then(run)
    this.pending = result.catch(() => {})
    return result
  }

  clear() {
    return this.change(null, {reset: true})
  }
}
