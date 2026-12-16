"""Public read-only edition. WSGI runs on loopback behind the site's HTTPS proxy."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import logging
import os
import re
import sqlite3
import threading
import time
from collections import Counter
from contextlib import closing
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs

from waitress import serve

import public_db as db
from public_facts import summary

VERSION = 'campus-3.0.0'
ROOT = Path(__file__).resolve().parent
DESK = ROOT / 'desk'
ASSETS = ('public.css', 'public.js', 'public-views.js', 'local-store.js', 'local-feed.js', 'local-search.js',
          'public-sync.js', 'logo.svg', 'autumn-1080.webp', 'autumn-1920.webp')
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.css': 'text/css; charset=utf-8', '.webp': 'image/webp', '.svg': 'image/svg+xml'}
FIRST, PAGE = 12, 150
JSON = 'application/json; charset=utf-8'
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
       "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'")
HEADERS = [('Content-Security-Policy', CSP), ('X-Content-Type-Options', 'nosniff'),
           ('Referrer-Policy', 'no-referrer'), ('X-Frame-Options', 'DENY'),
           ('Permissions-Policy', 'camera=(), microphone=(), geolocation=()'),
           ('Cross-Origin-Resource-Policy', 'same-origin')]


class Response:
    def __init__(self, content, mime=JSON, status=200, cache='no-cache'):
        self.mime, self.status, self.cache = mime, status, cache
        self.body = content if isinstance(content, bytes) else db.encode(content).encode()
        self.packed = gzip.compress(self.body, compresslevel=4, mtime=0) if len(self.body) > 720 and mime != 'image/webp' else None
        self.tag = 'W/"' + hashlib.sha256(self.body).hexdigest()[:24] + '"'

    def send(self, env, start):
        status = self.status
        payload = self.body
        headers = HEADERS + [('Content-Type', self.mime), ('Cache-Control', self.cache),
                             ('X-Campus-Time', db.now()), ('Vary', 'Accept-Encoding')]
        if status == 200:
            headers.append(('ETag', self.tag))
            if self.tag in env.get('HTTP_IF_NONE_MATCH', '').split(', '):
                status = 304
        if status != 304:
            accepts = env.get('HTTP_ACCEPT_ENCODING', '').lower()
            if self.packed and any(t.strip() == 'gzip' for t in accepts.split(',')):
                payload = self.packed
                headers.append(('Content-Encoding', 'gzip'))
            headers.append(('Content-Length', str(len(payload))))
        if status == 405:
            headers.append(('Allow', 'GET, HEAD'))
        start(f'{status} {HTTPStatus(status).phrase}', headers)
        return [] if status == 304 or env.get('REQUEST_METHOD') == 'HEAD' else [payload]


def error(code):
    return Response(dict(error=HTTPStatus(code).phrase), status=code, cache='no-store')


def publication_state(conn):
    row = conn.execute('SELECT * FROM edition').fetchone()
    if not row or row['format'] != db.FORMAT:
        raise ValueError('unsupported format')
    last = conn.execute('SELECT max(last_try) FROM sources').fetchone()[0]
    return row['epoch'], row['seq'], row['floor'], row['heartbeat'], last


class Snapshot:
    """One transaction captures a complete batch. Compress outside the reader transaction."""
    def __init__(self, conn):
        self.state = publication_state(conn)
        epoch, seq, floor, heartbeat, _ = self.state
        raw = conn.execute("SELECT document FROM notices ORDER BY date DESC,checked DESC,id").fetchall()
        sources = {r['site']: dict(ok=r['last_ok'], state=r['state'], fails=r['fails'], minutes=r['minutes'],
                                   read=r['read_count'], backlog=r['backlog'])
                   for r in conn.execute('SELECT * FROM sources')}
        conn.commit()
        self.docs = [summary(json.loads(row[0])) for row in raw]
        self.meta = dict(format=1, epoch=epoch, through=seq, floor=floor,
                         heartbeat=heartbeat, sources=sources, count=len(self.docs))
        self.pages = []
        for offset in range(FIRST, len(self.docs), PAGE):
            data = dict(epoch=epoch, through=seq, page=len(self.pages) + 1,
                        items=self.docs[offset:offset + PAGE])
            self.pages.append(Response(data))
        self.first = Response(dict(self.meta, pages=len(self.pages), items=self.docs[:FIRST]))
        self.current = Response(dict(self.meta, items=[], reset=False))
        self.reset = Response(dict(epoch=epoch, through=seq, reset=True))

    def feed(self, params):
        if not params:
            return self.first
        if set(params) != {'page', 'epoch', 'through'} or not re.fullmatch('[1-9][0-9]{0,5}', params['page']):
            return error(400)
        if (params['epoch'], params['through']) != (self.meta['epoch'], str(self.meta['through'])):
            return self.reset
        page = int(params['page'])
        return self.pages[page - 1] if page <= len(self.pages) else error(404)

    def changes(self, params):
        if set(params) != {'after', 'epoch'} or not re.fullmatch('[0-9]{1,16}', params['after']):
            return error(400)
        after = int(params['after'])
        if params['epoch'] != self.meta['epoch'] or not self.meta['floor'] <= after <= self.meta['through']:
            return self.reset
        if after == self.meta['through']:
            return self.current
        # Send only the latest state per notice, never a series of obsolete reminders.
        items = [doc for doc in self.docs if doc['seq'] > after]
        if len(items) > PAGE:
            return self.reset
        return Response(dict(self.meta, items=items, reset=False))


class PublicApp:
    def __init__(self, home, host, *, fallback=None):
        self.home, self.host = home, host.lower()
        self.files = {}
        self.lock = threading.Lock()
        self.snapshot = None
        self.error_since = None
        self.fallback = fallback is not None
        self.counters = Counter()
        self.latencies = []
        self.metrics_lock = threading.Lock()
        if self.fallback:
            self.files['/'] = Response(Path(fallback).read_bytes(), TYPES['.html'])
        else:
            self.files['/'] = Response((DESK / 'public.html').read_bytes(), TYPES['.html'])
            for file in ASSETS:
                path = DESK / file
                policy = 'public, max-age=86400' if file.endswith(('.webp', '.svg')) else 'no-cache'
                self.files['/desk/' + file] = Response(path.read_bytes(), TYPES[path.suffix], cache=policy)
            self.refresh()

    def refresh(self):
        if self.fallback or not self.lock.acquire(blocking=False):
            return
        try:
            with closing(db.connect(self.home)) as conn:
                conn.execute('BEGIN')
                if not self.snapshot or self.snapshot.state != publication_state(conn):
                    self.snapshot = Snapshot(conn)
            self.error_since = None
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            if not self.error_since:
                self.error_since = db.now()
                logging.error('Public snapshot unavailable')
        finally:
            self.lock.release()

    def serve_detail(self, ident):
        with closing(db.connect(self.home)) as conn:
            conn.execute('BEGIN')
            row = conn.execute('SELECT document FROM notices WHERE id=?', (ident,)).fetchone()
            if not row:
                return error(404)
            item = json.loads(row[0])
            withdrawn = item['status'] in ('withdrawn', 'archived')
            history = [] if withdrawn else db.history(conn, ident)
            content = dict(summary(item), excerpt='' if withdrawn else item['excerpt'], history=history)
            return Response(content, cache='no-store')

    def route(self, env):
        if env.get('HTTP_HOST', '').lower() != self.host:
            return error(400)
        if env.get('REQUEST_METHOD') not in ('GET', 'HEAD'):
            return error(405)
        path = env.get('PATH_INFO', '')
        query = env.get('QUERY_STRING', '')
        if len(query) > 250:
            return error(400)
        if path == '/healthz':
            ok = self.fallback or self.snapshot is not None and not self.error_since
            return Response(dict(status='ok' if ok else 'degraded', version=VERSION,
                                 mode='static' if self.fallback else 'public'),
                            status=200 if ok else 503, cache='no-store')
        if path in self.files:
            return self.files[path]
        if re.fullmatch('/n/[0-9a-f]{20}', path):
            return self.files['/']
        if self.fallback or not path.startswith('/api/public/'):
            return error(404)
        if not self.snapshot or self.error_since:
            return error(503)
        try:
            pairs = parse_qs(query, strict_parsing=True, keep_blank_values=True, max_num_fields=3)
        except ValueError:
            return error(400)
        if any(len(v) != 1 for v in pairs.values()):
            return error(400)
        params = {k: v[0] for k, v in pairs.items()}
        if path == '/api/public/feed':
            return self.snapshot.feed(params)
        if path == '/api/public/changes':
            return self.snapshot.changes(params)
        if re.fullmatch('/api/public/notices/[0-9a-f]{20}', path) and not params:
            return self.serve_detail(path.rsplit('/', 1)[1])
        return error(404)

    def __call__(self, env, start):
        started = time.perf_counter()
        try:
            output = self.route(env)
        except Exception:
            # Do not log paths, incoming query strings, header values or payloads.
            output = error(503)
        path = env.get('PATH_INFO')
        bucket = {'/': 'home', '/api/public/feed': 'index', '/api/public/changes': 'changes'}.get(path, 'other')
        if path.startswith('/api/public/notices/'):
            bucket = 'detail'
        with self.metrics_lock:
            self.counters[bucket] += 1
            self.counters[str(output.status // 100) + 'xx'] += 1
            if bucket == 'index' and len(self.latencies) < 10000:
                self.latencies.append((time.perf_counter() - started) * 1000)
        return output.send(env, start)

    def update(self):
        next_report = time.monotonic() + 60
        while True:
            time.sleep(3)
            self.refresh()
            if time.monotonic() >= next_report:
                with self.metrics_lock:
                    info = dict(self.counters)
                    if self.latencies:
                        info['indexP95ms'] = round(sorted(self.latencies)[int(.95 * len(self.latencies))], 2)
                    self.counters.clear()
                    self.latencies.clear()
                print(db.encode(dict(time=db.now(), totals=info)), flush=True)
                next_report = time.monotonic() + 60


def export_static(home, destination):
    with closing(db.connect(home)) as conn:
        conn.execute('BEGIN')
        content = Snapshot(conn)
    links = ''.join('<li><p><a rel="noreferrer" href="{}">{}</a><br>{} · {}</p></li>'.format(
        html.escape(item['url'], quote=True), html.escape(item['title']), html.escape(item['source']),
        html.escape(item['published'])) for item in content.docs[:100] if item['status'] == 'active')
    page = ('<!doctype html><html lang="zh-CN"><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>交大来信 · 校园通知</title><main><h1>交大来信</h1>'
            f'<p>临时静态版 · {db.now()[:16].replace("T", " ")}（北京时间）</p>'
            '<p>暂时无法检查新消息。下列内容可能有变化，请点开学校原文核对。本机记录会保留。</p>'
            f'<ol>{links}</ol></main></html>')
    Path(destination).write_text(page, 'utf-8')


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--port', type=int, default=int(os.environ.get('CAMPUS_PORT', '18789')))
    cli.add_argument('--host', default=os.environ.get('CAMPUS_PUBLIC_HOST'))
    cli.add_argument('--export-static', type=Path)
    cli.add_argument('--static', type=Path)
    args = cli.parse_args()
    home = db.directory()
    if args.export_static:
        export_static(home, args.export_static)
        return
    app = PublicApp(home, args.host or f'127.0.0.1:{args.port}', fallback=args.static)
    threading.Thread(target=app.update, daemon=True).start()
    serve(app, host='127.0.0.1', port=args.port, threads=6, connection_limit=256,
          channel_timeout=30, max_request_header_size=16384, max_request_body_size=16384,
          expose_tracebacks=False, ident='')


if __name__ == '__main__':
    main()
