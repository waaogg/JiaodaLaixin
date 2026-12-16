"""Single public writer, short read transactions, no user tables or demo database."""
from __future__ import annotations

import json
import os
import secrets
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

import radar_changes
import radar_sources as sources
from public_facts import key, signature, summary

ZONE = timezone(timedelta(hours=8))
NAME = 'notices-public.sqlite'
FORMAT = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS edition(
    id INTEGER PRIMARY KEY CHECK (id=1), format INTEGER NOT NULL,
    epoch TEXT NOT NULL, seq INTEGER NOT NULL, floor INTEGER NOT NULL, heartbeat TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notices(
    id TEXT PRIMARY KEY, site TEXT NOT NULL, url TEXT UNIQUE NOT NULL,
    date TEXT NOT NULL, rev INTEGER NOT NULL, seq INTEGER NOT NULL, digest TEXT NOT NULL,
    checked TEXT NOT NULL, inspected TEXT NOT NULL, missing INTEGER NOT NULL, document TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS by_site ON notices(site, inspected);
CREATE INDEX IF NOT EXISTS by_date ON notices(date DESC, id);
CREATE INDEX IF NOT EXISTS by_seq ON notices(seq);
CREATE TABLE IF NOT EXISTS aliases(url TEXT PRIMARY KEY, id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS changes(
    seq INTEGER PRIMARY KEY, id TEXT NOT NULL, rev INTEGER NOT NULL, time TEXT NOT NULL,
    action TEXT NOT NULL, delta TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS by_notice ON changes(id,seq);
CREATE INDEX IF NOT EXISTS by_time ON changes(time);
CREATE TABLE IF NOT EXISTS sources(
    site TEXT PRIMARY KEY, minutes INTEGER NOT NULL, last_ok TEXT NOT NULL DEFAULT '',
    last_try TEXT NOT NULL DEFAULT '', fails INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT '',
    due TEXT NOT NULL DEFAULT '', discovered INTEGER NOT NULL DEFAULT 0,
    read_count INTEGER NOT NULL DEFAULT 0, reused INTEGER NOT NULL DEFAULT 0, backlog INTEGER NOT NULL DEFAULT 0
);
"""


def now():
    return datetime.now(ZONE).isoformat(timespec='seconds')


def later(iso, minutes):
    return (datetime.fromisoformat(iso) + timedelta(minutes=minutes)).isoformat(timespec='seconds')


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def directory():
    return Path(os.environ.get('CAMPUS_PUBLIC_DATA', Path(__file__).parent / '.public-data')).resolve()


def connect(home, *, write=False):
    path = Path(home) / NAME
    if write:
        path.parent.mkdir(exist_ok=True, parents=True)
        db = sqlite3.connect(path, timeout=12)
    else:
        db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=4)
        db.execute('PRAGMA query_only=ON')
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA trusted_schema=OFF')
    return db


def initialize(db):
    existing = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if existing - {'edition', 'notices', 'sources', 'aliases', 'changes'}:
        raise ValueError('Unexpected database, refusing to open for writing')
    if db.execute('PRAGMA journal_mode=DELETE').fetchone()[0] != 'delete':
        raise ValueError('Expected a rollback journal')
    db.execute('PRAGMA synchronous=FULL')
    db.executescript(SCHEMA)
    with db:
        db.execute("INSERT OR IGNORE INTO edition VALUES(1,?,?,0,0,'')", (FORMAT, secrets.token_hex(10)))
        if db.execute('SELECT format FROM edition').fetchone()[0] != FORMAT:
            raise ValueError('Unexpected public database format')


def find(db, url):
    return db.execute('SELECT n.* FROM aliases a JOIN notices n ON n.id=a.id WHERE a.url=?',
                      (sources.canonical(url),)).fetchone()


def predecessor(db, item):
    """Narrow amendments to one unambiguous earlier row from the same column and edition."""
    if not item['published'] or not item['excerpt'] or not radar_changes._AMEND.search(item['title']):
        return None
    if any(word in item['title'] + item['brief'] for word in ('其中一场', '场次待定', '场次待核实')):
        return None

    def record(doc):
        return dict(title=doc['title'], date=doc['published'], refs=[dict(site=doc['site'])],
                    url=doc['url'], body=doc['excerpt'])

    matches = []
    for row in db.execute('SELECT * FROM notices WHERE site=? AND date<?', (item['site'], item['published'])):
        previous = json.loads(row['document'])
        if previous['status'] == 'withdrawn' or not radar_changes.same_scope(record(previous), record(item)):
            continue
        if previous['areas'] and item['areas'] and set(previous['areas']).isdisjoint(item['areas']):
            continue
        if previous['audience'] and item['audience'] and previous['audience'] != item['audience']:
            continue
        matches.append(row)
    if len(matches) > 1:
        item.update(status='uncertain', slots=[])
    return matches[0] if len(matches) == 1 else None


def timing(item):
    return [(s['kind'], s['date'], s['clock'], s['track']) for s in item['slots']], item['date']


def describe(previous, item):
    if item['status'] == 'withdrawn':
        return '原文失效'
    if item['status'] == 'cancelled':
        return '已取消'
    if not previous:
        return '新发布'
    if previous['status'] == 'cancelled' and item['status'] == 'active':
        return '重新开放' if '恢复' in item['title'] or '重新' in item['title'] else '状态变更'
    if previous['status'] in ('withdrawn', 'link') and item['checked']:
        return '已核实正文'
    if timing(previous) != timing(item):
        return '时间调整'
    if previous['place'] != item['place']:
        return '地点调整'
    return '原文更新'


def changeset(item):
    return dict(title=item['title'], url=item['url'], published=item['published'],
                date=item['date'], slots=[{k: s[k] for k in ('label', 'date', 'clock', 'track')}
                                         for s in item['slots']], status=item['status'])


def save(db, item, stamp, *, origin=''):
    """Called inside the same transaction as source stats. Only the final URL is active."""
    url = sources.canonical(item['url'])
    origin = sources.canonical(origin or url)
    row = find(db, origin) or find(db, url)
    if row and row['url'] not in (url, origin):
        return False  # Superseded URL seen again in the source listing.
    if row and row['site'] != item['site']:
        return False
    if row and origin != url:
        existing = find(db, url)
        if existing and existing['id'] != row['id']:
            return False
    row = row or predecessor(db, item)
    ident = row['id'] if row else key(origin)
    previous = json.loads(row['document']) if row else None
    if previous and item['status'] == 'link' and previous['status'] != 'link':
        return False  # A partial scan cannot downgrade a verified notice or resurrect a withdrawal.
    digest = signature(item)
    updated = previous is None or row['digest'] != digest
    rev = (row['rev'] if row else 0) + int(updated)
    action = describe(previous, item) if updated else previous['action']
    # A recheck refreshes evidence age but never creates another notification.
    if not updated and previous['checked'] == item['checked']:
        db.execute('UPDATE notices SET inspected=?,missing=0 WHERE id=?', (stamp, ident))
        return False
    seq = db.execute('UPDATE edition SET seq=seq+1 RETURNING seq').fetchone()[0]
    doc = dict(item, id=ident, born=previous['born'] if previous else seq, seq=seq, rev=rev, action=action)
    doc = dict(summary(doc), excerpt=doc['excerpt'])
    db.execute('INSERT OR REPLACE INTO notices VALUES(?,?,?,?,?,?,?,?,?,0,?)',
               (ident, doc['site'], url, doc['published'], rev, seq, digest, doc['checked'], stamp, encode(doc)))
    db.executemany('INSERT OR IGNORE INTO aliases VALUES (?,?)', [(u, ident) for u in {origin, url}])
    if updated:
        db.execute('INSERT INTO changes VALUES (?,?,?,?,?,?)',
                   (seq, ident, rev, stamp, action, encode(changeset(doc))))
    return updated


def inspect_failure(db, row, stamp, *, gone=False, restricted=False):
    from public_facts import tombstone
    if not row:
        return
    if restricted or gone and row['missing'] >= 1:
        doc = json.loads(row['document'])
        if doc['status'] != 'withdrawn':
            save(db, tombstone(doc, stamp), stamp)
    else:
        db.execute('UPDATE notices SET inspected=?,missing=? WHERE id=?',
                   (stamp, row['missing'] + 1 if gone else 0, row['id']))


def history(db, ident):
    result = []
    for rev in db.execute("SELECT * FROM changes WHERE id=? ORDER BY seq DESC LIMIT 15", (ident,)):
        result.append(dict(json.loads(rev['delta']), seq=rev['seq'], rev=rev['rev'],
                           time=rev['time'], action=rev['action']))
    return result


def maintain(db, stamp):
    """A cursor below the floor requires a complete current snapshot after compaction."""
    limit = later(stamp, -30 * 1440)
    old = later(stamp, -150 * 1440)[:10]
    for row in db.execute("SELECT document FROM notices WHERE date<>'' AND date<?", (old,)).fetchall():
        doc = json.loads(row[0])
        if doc['status'] != 'withdrawn' and doc['date'] < stamp[:10] and not any(s['date'] >= stamp[:10] for s in doc['slots']):
            # Retire old excerpts without claiming the publisher cancelled the event.
            from public_facts import tombstone
            if doc['status'] != 'archived':
                save(db, dict(tombstone(doc, stamp), status='archived'), stamp)
    floor = db.execute('SELECT max(seq) FROM changes WHERE time<?', (limit,)).fetchone()[0]
    if floor:
        db.execute('UPDATE edition SET floor=max(floor,?)', (floor,))
        db.execute('DELETE FROM changes WHERE seq<=?', (floor,))


def backup(db, home, stamp):
    folder = Path(home) / 'backups'
    folder.mkdir(mode=0o700, exist_ok=True)
    dest = folder / (stamp[:13].replace('-', '') + '.sqlite')
    if dest.exists():
        return dest
    if shutil.disk_usage(folder).free < 512 * 1024 * 1024 + 2 * (Path(home) / NAME).stat().st_size:
        raise OSError('Insufficient free space for public backup')
    temp = dest.with_suffix('.partial')
    with closing(sqlite3.connect(temp)) as copy:
        db.backup(copy)
        if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Backup failed integrity check')
    temp.replace(dest)
    for old in sorted(folder.glob('????????T??.sqlite'))[:-8]:
        old.unlink()
    return dest


def restore(snapshot, home):
    """Restore to a *fresh* directory. Never overwrite a service database in place."""
    target = Path(home) / NAME
    if target.exists():
        raise FileExistsError(target)
    with closing(sqlite3.connect(Path(snapshot).resolve().as_uri() + '?mode=ro', uri=True)) as original:
        if original.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Damaged snapshot')
        if original.execute('SELECT format FROM edition').fetchone()[0] != FORMAT:
            raise ValueError('Unsupported database format')
        with closing(connect(home, write=True)) as db:
            original.backup(db)
            initialize(db)
            with db:
                db.execute("UPDATE edition SET epoch=?,heartbeat=''", (secrets.token_hex(10),))
