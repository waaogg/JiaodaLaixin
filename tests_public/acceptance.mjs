// Run from the repository root. No source websites or model services are contacted.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {blank} from '../desk/local-store.js'
import {detectConflicts, reconcile, eligibility, watchMatch, shift, localTime} from '../desk/local-feed.js'
import {search} from '../desk/local-search.js'

const book = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-B', '-X', 'utf8', '-m', 'tests_public.scenarios']))
const at = '2026-12-16T10:00:00'
const epoch = '12345678901234567890'
const state = {ok: at + '+08:00', failures: 0, minutes: 30}
const sources = Object.fromEntries(['1', '2', '3', '4', '6'].map(site => [site, state]))
const snapshot = items => ({items: detectConflicts(items), sources, complete: true, at: at + '+08:00', epoch,
  through: Math.max(...items.map(i => i.seq))})
const tests = new Map()
const test = (id, fn) => tests.set(id, fn)
const requireText = (text, ...patterns) => {
  for (const re of patterns) assert.match(text, re)
}
function answer(id, q, patterns, {not, profile = {}, focused = false, count, stale = false, first} = {}) {
  test(id, () => {
    const items = book[id]
    const index = snapshot(items)
    if (stale) index.sources = {...sources, 2: {...state, fails: 2, state: 'unavailable'}}
    const a = search(items, q, profile, at, {snapshot: index, focused})
    if (count !== undefined) assert.equal(a.results.length, count)
    const combined = [...a.notes, ...a.results.flatMap(r => [...r.proof, ...r.flags])].join('\n')
    requireText(combined, ...patterns)
    if (first) assert.match(a.results[0].proof[0], first)
    if (not) assert.doesNotMatch(combined, not)
    for (const r of a.results) {
      assert.ok(r.item.url && r.item.source && r.item.published && r.item.id)
      assert.ok(r.item.checked || r.flags.length)
    }
    if (!a.results.length) assert.ok(a.notes.length && a.draft.topic)
    if (id === '赛07') assert.ok(a.results.every(r => r.item.conflict))
    if (id === '志07') assert.deepEqual(items[0].areas, [])
    if (id === '赛09') assert.equal(items[0].excerpt, '')
  })
}

answer('教01', '本科生本周五的课调到哪天了', [/12月20日同节次/])
answer('教02', '周五研究生第三节上吗', [/研究生照常/], {not: /本科一至四节停课/})
answer('教03', '本科第三节上吗，教学区能上网吗', [/第三节停课/, /08:00–12:00断网/], {count: 2})
answer('教04', '周五第二节呢', [/第1–4节照常/], {not: /第5–8节停课/})
answer('教05', '创新港周五怎么安排', [/创新港校区照常/], {not: /兴庆校区停课/})
answer('教06', '考试何时开始', [/12月20日09:00/, /修订记录/], {not: /12月19日/})
answer('教07', '周五的课调到哪天了？', [/停课/, /补课日期尚未查到/])
answer('教08', '我的课也停吗', [/本科生还是研究生/])
answer('教09', '考试中午会断网吗', [/未查到相应网络安排/])
answer('教10', '我的高数换到哪间教室', [/附件或海报内容未核实/])
answer('志01', '周末兴庆能个人参加什么', [/12月19日/, /报名截止 · 2026年12月18日/, /允许个人参加/])
answer('志02', '兴庆周末有哪些', [/兴庆校区/], {count: 1, not: /创新港/})
answer('志03', '周日能不能独自参加，没经验', [/允许个人参加/, /明确接受零基础/])
answer('志04', '周末有哪些活动', [/活动日 · 2026年12月20日/, /报名截止 · 2026年12月18日/])
answer('志05', '这周末能报名什么', [/12月19日/], {count: 1, not: /12月12日/})
answer('志06', '可以个人报名吗', [/要求组队，不能个人报名/, /三人组队/])
answer('志07', '在兴庆吗', [/地点待核实/], {focused: true, not: /通讯地址/})
answer('志08', '下周还能参加吗', [/没有找到足够依据/], {count: 0})
answer('志09', '我一个人可以吗', [/个人参加待核实/], {not: /允许个人参加/})
answer('志10', '零基础能报吗', [/零基础待核实/, /海报/])
answer('赛01', '我什么时候交', [/12月18日/, /12月21日汇总/], {first: /本院.*12月18日/})
answer('赛02', '研究生赛道何时截止', [/研究生赛道.*12月22日/], {not: /12月18日/})
answer('赛03', '什么时候交作品', [/12月25日/, /12月18日/], {first: /作品申报.*12月25日/})
answer('赛04', '跨年项目什么时候结束', [/2027年1月3日结束/])
answer('赛05', '截止是哪一天', [/12月18日/, /原文未写时刻/], {not: /23:59/})
answer('赛06', '我符合年级要求吗', [/不符合此次范围/, /大三大四本科生/], {profile: {grade: '大二', degree: '本科生'}, focused: true})
answer('赛07', '到底哪天截止', [/截止依据冲突/, /较早日期前/, /12月18日/, /12月19日/], {count: 2})
answer('赛08', '明年的报名截止日', [/不能沿用上一届/], {count: 0, not: /2025年/})
answer('赛09', '我入选了吗', [/无法核实个人结果|无法确认个人结果/], {not: /123456789/})
answer('赛10', '现在还来得及吗', [/未写截止时刻/], {not: /仍开放|仍可报名|23:59/})

function replay(id, check, two = false) {
  test(id, () => {
    const [old, latest] = book[id]
    assert.equal(latest.length, 1)
    const state = blank()
    const direct = {target: old[0].id, lead: '', paused: false}
    state.watches = two ? {a: {topic: '创新'}, b: {topic: '挑战赛'}} : {a: direct}
    reconcile(state, snapshot(old), at)
    const before = JSON.stringify(state.inbox)
    for (let i = 0; i < 3; i++) reconcile(state, snapshot(latest), at)
    check(state, latest[0], before)
    assert.equal(reconcile(state, snapshot(old), at), old[0].seq === latest[0].seq)
    const newBrowser = blank()
    reconcile(newBrowser, snapshot(latest), at)
    assert.deepEqual(newBrowser.inbox, [])
    assert.deepEqual(newBrowser.watches, {})
  })
}
function changed(user, item) {
  assert.deepEqual(user.inbox.map(n => n.kind), ['change'])
  assert.equal(user.inbox[0].rev, item.rev)
  assert.equal(user.inbox[0].id, item.id)
}
replay('变01', (s, item) => { changed(s, item); assert.equal(item.slots[0].date, '2026-12-17') })
replay('变02', (s, item) => {
  changed(s, item)
  assert.equal(item.status, 'cancelled')
  assert.equal(item.history.length, 3)
  assert.equal(item.history[1].slots[0].date, '2026-12-17')
  assert.equal(item.slots.length, 0)
  assert.equal(s.inbox[0].message, '已取消')
})
answer('变03', '看甲学院的地点', [/甲院东楼/], {count: 1, not: /乙院北楼/})
replay('变04', (s, item, previous) => { assert.equal(item.rev, 1); assert.equal(JSON.stringify(s.inbox), previous) })
replay('变05', changed, true)
replay('变06', (s, item) => {
  changed(s, item)
  assert.deepEqual(item.history.map(v => v.slots[0].date), ['2026-12-18', '2026-12-19', '2026-12-18'])
})
answer('变07', '哪一场变了', [/场次或实际安排待核实/], {focused: true})
answer('变08', '是不是取消了', [/原文已失效，无法据此确认取消/], {focused: true, not: /主办方已取消/})
answer('变09', '附件里的截止还是原来的吗', [/附件或海报内容未核实/], {focused: true})
answer('变10', '现在确定没有变化吗', [/来源更新延迟，不能确认最新变化/], {focused: true, stale: true})

assert.deepEqual([...tests.keys()].sort(), Object.keys(book).sort())
let positive = 0, boundary = 0
for (const [id, fn] of tests) {
  try {
    fn()
    if (+id.slice(-2) <= 6) positive++
    else boundary++
  } catch (err) {
    console.error(id + ': ' + err.message.slice(0, 300))
    process.exitCode = 1
  }
}
console.log('Grounded cases ' + positive + '/24; uncertainty ' + boundary + '/16')
assert.equal(shift('2026-12-31', 1), '2027-01-01')
assert.equal(localTime(Date.parse('2026-12-16T16:00:01Z')), '2026-12-17T00:00:01')
assert.ok(eligibility(book['赛06'][0], {grade: '大二'}).exclude.length)
assert.equal(watchMatch({topic: '志愿', weekend: true, solo: true}, book['志09'][0], at), false)
