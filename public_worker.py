"""Independent, rate-limited public collector. No browser actions can trigger a fetch."""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from urllib.robotparser import RobotFileParser

import radar_sources as src
import public_db as db
from public_facts import RESTRICTED, SENSITIVE_TITLE, day, project, public_url

PRIORITY = ('2', '22', '23', '11', '6', '7', '14', '0', '1', '286', '287', '3', '4', '284')
CATALOGUE = tuple(k for k in dict.fromkeys(PRIORITY + src.FIRST)
                  if src.BASE[k]['can'] and src.BASE[k]['mode'] != '访问待核'
                  and urlsplit(src.BASE[k]['url']).hostname.endswith('.xjtu.edu.cn')
                  and src.BASE[k]['template'] == '公开列表')
AGENT = 'CampusNotices/1.0'
stopping = False


def interval(site):
    if site in ('2', '22', '23', '14', '0', '1'):
        return 30
    if site in ('6', '7', '11', '3', '4', '284'):
        return 60
    if site in ('286', '287'):
        return 120
    return 360 if site in src.EXPANDED else 240


class Policy:
    """Do not bypass refusals. Cache crawler directives for one day per host."""
    def __init__(self):
        self.rules = {}
        self.cooldown = {}

    def block(self, url, seconds=3600):
        self.cooldown[urlsplit(url).hostname] = time.monotonic() + seconds

    def allowed(self, url):
        host = urlsplit(public_url(url)).hostname
        if (not host.endswith('.xjtu.edu.cn')
                or self.cooldown.get(host, 0) > time.monotonic()):
            return False
        if host not in self.rules or self.rules[host][0] < time.monotonic():
            target = 'https://' + host + '/robots.txt'
            parser = RobotFileParser(target)
            try:
                request = Request(target, headers={'User-Agent': AGENT})
                with build_opener(src.PublicRedirect()).open(request, timeout=7) as response:
                    lines = response.read(512000).decode('utf-8-sig', 'replace').splitlines()
                    parser.parse(lines)
            except HTTPError as exc:
                if exc.code not in (404, 410):
                    self.block(url)
                    return False
                parser.allow_all = True
            except (OSError, ValueError):
                self.block(url, 600)
                return False
            self.rules[host] = time.monotonic() + 86400, parser
            src.LAST[host] = time.monotonic()
        rules = self.rules[host][1]
        if not rules.can_fetch(AGENT, url):
            return False
        delay = max(1.0, rules.crawl_delay(AGENT) or 0)
        rate = rules.request_rate(AGENT)
        if rate and rate.requests:
            delay = max(delay, rate.seconds / rate.requests)
        if delay > 30:
            return False
        time.sleep(max(0.0, src.LAST[host] + delay - time.monotonic()))
        return True


def discover(conn, source, stamp):
    """Most recent candidates first. Rotate a previously seen item even after it leaves page one."""
    docs, _, _ = src.scan(source, stamp[:10], preview=True)
    candidates = {}
    oldest = db.later(stamp, -150 * 1440)[:10]
    for doc in docs:
        try:
            url = src.canonical(public_url(doc['url']))
        except ValueError:
            continue
        if SENSITIVE_TITLE.search(doc['title']) or urlsplit(url).hostname != urlsplit(source['url']).hostname:
            continue
        if day(doc.get('date')) and not oldest <= doc['date'] <= stamp[:10]:
            continue
        row = db.find(conn, url)
        if row and (row['url'] != url or row['site'] != source['id'] or row['missing'] < 0):
            continue
        candidates[url] = (doc, row)
    for row in conn.execute("SELECT * FROM notices WHERE site=? AND date>=? AND inspected<? ORDER BY inspected LIMIT 8",
                            (source['id'], oldest, db.later(stamp, -1440))):
        item = json.loads(row['document'])
        if row['missing'] >= 0 and item['status'] not in ('withdrawn', 'archived'):
            candidates.setdefault(row['url'], (dict(url=item['url'], title=item['title'], date=item['published']), row))

    def priority(pair):
        doc, row = pair
        if not row:
            return 0, -(int(day(doc.get('date')).replace('-', '') or '0'))
        return (1 if not row['checked'] else 2), row['inspected']

    return sorted(candidates.values(), key=priority)


def failure(exc):
    if isinstance(exc, src.PublicAccessError):
        return 'restricted'
    if isinstance(exc, HTTPError):
        if exc.code in (401, 403, 429, 451):
            return 'restricted'
        if exc.code in (404, 410):
            return 'missing'
    return 'unavailable'


def collect(conn, site, policy, *, max_reads=None):
    """Perform all network work outside the database transaction."""
    source = src.BASE[site]
    minutes = interval(site)
    stamp = db.now()
    state = 'ok'
    try:
        if not policy.allowed(source['url']):
            raise src.PublicAccessError('column unavailable')
        candidates = discover(conn, source, stamp)
    except Exception as exc:
        state = failure(exc)
        if state == 'restricted':
            policy.block(source['url'])
        candidates = []
    listed = state == 'ok'
    limit = max_reads if max_reads is not None else (6 if site in PRIORITY else 4)
    inspected = reads = reused = backlog = 0
    updates, failed, blocked = [], [], set()
    for doc, row in candidates:
        if stopping:
            return
        if row and RESTRICTED.search(doc['title']):
            continue
        if row and row['inspected'] > db.later(stamp, -max(minutes - 2, 25)):
            reused += int(bool(row['checked']))
            backlog += int(not row['checked'] and not RESTRICTED.search(doc['title']))
            continue
        if row and row['checked'] and row['inspected'] > db.later(stamp, -max(115, minutes - 2)):
            reused += 1
            continue
        brief = dict(doc)
        if inspected < limit and state != 'restricted' and not RESTRICTED.search(doc['title']):
            inspected += 1
            try:
                if not policy.allowed(doc['url']):
                    raise src.PublicAccessError('detail unavailable')
                brief = src.fetch_detail(dict(doc), images=False)
            except Exception as exc:
                issue = failure(exc)
                restricted = issue == 'restricted'
                if restricted and isinstance(exc, HTTPError) and exc.code in (403, 429, 451):
                    state = issue
                    policy.block(doc['url'])
                # A rate limit is not a withdrawal. Never publish cached text after a real access refusal.
                redact = restricted and (not isinstance(exc, HTTPError) or exc.code != 429)
                if redact:
                    blocked.add(src.canonical(doc['url']))
                failed.append((row, issue == 'missing', redact))
                brief = dict(doc)
        try:
            item = project(source, brief, db.now())
        except (ValueError, TypeError, IndexError, KeyError):
            if row:
                failed.append((row, False, True))
            continue
        if item['checked']:
            reads += 1
        elif row:
            backlog += int(not RESTRICTED.search(doc['title']))
            if not any(f[0] is row for f in failed):
                failed.append((row, False, False))
            continue
        else:
            backlog += int(not RESTRICTED.search(doc['title']))
        updates.append((item, doc['url']))
    if stopping:
        return
    stamp = db.now()
    with conn:
        for item, origin in sorted(updates, key=lambda u: u[0]['published']):
            db.save(conn, item, stamp, origin=origin)
            if not item['checked']:
                conn.execute("UPDATE notices SET inspected='' WHERE url=? AND checked='' AND rev=1",
                             (src.canonical(origin),))
        for row, gone, redact in failed:
            db.inspect_failure(conn, row, stamp, gone=gone, restricted=redact)
        for url in blocked:
            conn.execute('UPDATE notices SET missing=-1 WHERE url=?', (url,))
        status = conn.execute('SELECT fails,last_ok FROM sources WHERE site=?', (site,)).fetchone()
        count = 0 if state == 'ok' else (status[0] if status else 0) + 1
        last_ok = stamp if listed else (status[1] if status else '')
        delay = minutes if not count else min(1440, max(60, minutes) * 2 ** min(4, count - 1))
        conn.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     (site, minutes, last_ok, stamp, count, state, db.later(stamp, delay),
                      len(candidates), reads, reused, backlog))
        conn.execute('UPDATE edition SET heartbeat=?', (stamp,))
    print(db.encode(dict(site=site, state=state, found=len(candidates), read=reads, reused=reused,
                         backlog=backlog, time=stamp)), flush=True)


@contextmanager
def writer_lock(home):
    home.mkdir(parents=True, exist_ok=True)
    with (home / 'public-writer.lock').open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def stop(*_):
    global stopping
    stopping = True


def run(args):
    home = db.directory()
    policy = Policy()
    selected = args.sites or CATALOGUE
    with writer_lock(home), closing(db.connect(home, write=True)) as conn:
        db.initialize(conn)
        if args.init_only:
            return
        last_maintenance = 0
        while not stopping:
            for site in selected:
                if stopping:
                    return
                current = db.now()
                due = conn.execute('SELECT due FROM sources WHERE site=?', (site,)).fetchone()
                if not due or due[0] <= current:
                    collect(conn, site, policy)
                if time.monotonic() > last_maintenance:
                    stamp = db.now()
                    with conn:
                        db.maintain(conn, stamp)
                        conn.execute('UPDATE edition SET heartbeat=?', (stamp,))
                    try:
                        db.backup(conn, home, stamp)
                    except (OSError, ValueError) as exc:
                        print('backup failed:', type(exc).__name__, file=sys.stderr, flush=True)
                    last_maintenance = time.monotonic() + 60
            if args.once:
                break
            for _ in range(25):
                if stopping:
                    break
                time.sleep(1)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--once', action='store_true', help='Check due public listings once and exit')
    cli.add_argument('--init-only', action='store_true', help='Create the empty public schema only')
    cli.add_argument('--sites', nargs='+', choices=CATALOGUE)
    cli.add_argument('--restore', type=Path, help='Restore a validated backup into a new directory')
    args = cli.parse_args()
    if args.restore:
        db.restore(args.restore, db.directory())
    else:
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        run(args)
