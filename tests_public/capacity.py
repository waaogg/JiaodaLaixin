"""Local-only load check. Run as python -m tests_public.capacity --tier 100 or --tier 500."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import random
import socket
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

import aiohttp
import psutil

import public_db as db
from server import FIRST, PAGE
from tests_public.scenarios import notice


def populate(home, count):
    sample = notice('虚构测试材料 · 校园志愿服务及科技竞赛活动报名通知',
                    '活动时间：2026年12月19日。活动地点：兴庆校区。报名截止：12月18日17:00。'
                    '可个人报名，零基础也可参加。活动报名后请留意主办方的通知。')
    stamp = db.now()
    data = random.Random(8831)
    ids = []
    with closing(db.connect(home, write=True)) as writer:
        db.initialize(writer)
        with writer:
            for i in range(count):
                url = sample['url'] + '?public=' + str(i)
                ids.append(db.key(url))
                body = ''.join(chr(data.randrange(0x4e00, 0x5400)) for _ in range(260))
                doc = dict(sample, url=url, title=f'{i:05d} · ' + sample['title'], brief=sample['brief'] + body,
                           excerpt=sample['excerpt'] + body * 3, checked=stamp, listed=stamp)
                db.save(writer, doc, stamp)
            writer.execute('UPDATE edition SET heartbeat=?', (stamp,))
            writer.execute("INSERT INTO sources(site,minutes,last_ok,state) VALUES('2',30,?,'ok')", (stamp,))
        epoch = writer.execute('SELECT epoch FROM edition').fetchone()[0]
    return epoch, ids


def update(home, ident):
    with closing(db.connect(home, write=True)) as writer:
        row = writer.execute("SELECT document FROM notices WHERE id=?", (ident,)).fetchone()
        item = json.loads(row[0])
        item['excerpt'] = item['excerpt'] + '变更核对'
        stamp = db.now()
        start = time.perf_counter()
        with writer:
            db.save(writer, item, stamp)
        return round((time.perf_counter() - start) * 1000, 2)


def stats(values):
    if not values:
        return {}
    values = sorted(values)
    return {k: round(values[math.ceil(len(values) * p) - 1], 2)
            for k, p in [('p50', .5), ('p95', .95), ('p99', .99), ('max', 1)]}


class Probe:
    def __init__(self, tier, home, count, seconds):
        self.home, self.rows, self.tier = home, count, tier
        self.peak, self.rate = (30, 10) if tier == 100 else (100, 30)
        self.seconds = seconds
        self.services = []
        self.codes, self.sizes = Counter(), Counter()
        self.timings, self.locks = {}, []
        self.procs = []
        self.rss = self.cpu = self.concurrent = self.high = 0
        self.epoch, self.ids = populate(home, count)
        self.version = count
        self.front_tag = None
        self.base = ''
        self.burst = []

    async def launch(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        env = {**os.environ, 'CAMPUS_PUBLIC_DATA': str(self.home)}
        host = '127.0.0.1:' + str(port)
        p = subprocess.Popen([sys.executable, '-B', 'server.py', '--port', str(port), '--host', host],
                             env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.services.append(p)
        proc = psutil.Process(p.pid)
        self.procs.append(proc)
        proc.cpu_percent()
        base = 'http://' + host
        for _ in range(180):
            if p.poll() is not None:
                raise RuntimeError('Test service did not start')
            try:
                async with self.session.get(base + '/healthz') as r:
                    if r.status == 200:
                        await r.read()
                        self.base = base
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(.1)
        raise TimeoutError('Local startup timed out')

    async def get(self, group, path, etag=None):
        begin = time.perf_counter()
        try:
            async with self.session.get(self.base + path, headers={'If-None-Match': etag} if etag else {},
                                        allow_redirects=False) as r:
                data = await r.read()
                self.codes[r.status] += 1
                self.sizes[group] += len(data)
                if group in ('burst-first', 'feed') and r.status == 200:
                    self.front_tag = r.headers.get('ETag')
                if r.status not in (200, 304):
                    self.codes['failed'] += 1
        except (asyncio.TimeoutError, aiohttp.ClientError):
            self.codes['failed'] += 1
        self.timings.setdefault(group, []).append((time.perf_counter() - begin) * 1000)

    async def open_page(self, index, start):
        await asyncio.sleep(max(0, start - time.monotonic()))
        async with self.slots:
            tick = time.monotonic()
            self.concurrent += 1
            self.high = max(self.high, self.concurrent)
            try:
                await self.get('burst-html', '/')
                await self.get('burst-first', '/api/public/feed')
                pages = math.ceil((self.rows - FIRST) / PAGE)
                for i in range(1, pages + 1):
                    await self.get('burst-pages', f'/api/public/feed?epoch={self.epoch}&through={self.version}&page={i}')
                self.burst.append((time.monotonic() - tick) * 1000)
            finally:
                self.concurrent -= 1

    async def steady(self, n, start):
        await asyncio.sleep(max(0, start - time.monotonic()))
        kind = n % 20
        if kind < 9:
            if kind < 4:
                await self.get('feed', '/api/public/feed')
            elif kind == 4:
                await self.get('cached', '/api/public/feed', self.front_tag)
            else:
                i = 1 + n % math.ceil((self.rows - FIRST) / PAGE)
                await self.get('page', f'/api/public/feed?epoch={self.epoch}&through={self.version}&page={i}')
        elif kind < 14:
            await self.get('detail', '/api/public/notices/' + self.ids[n % self.rows])
        else:
            cursor = self.version if kind < 19 else self.version - 3
            await self.get('changes', f'/api/public/changes?epoch={self.epoch}&after={cursor}')

    async def observe(self):
        while True:
            for proc in self.procs:
                try:
                    self.cpu = max(self.cpu, proc.cpu_percent())
                    self.rss = max(self.rss, proc.memory_info().rss)
                except psutil.NoSuchProcess:
                    pass
            await asyncio.sleep(1)

    async def mutate(self, start):
        if self.tier != 500:
            return
        step = min(60, max(3, self.seconds // 4))
        replaced = False
        for sec in range(step, self.seconds, step):
            await asyncio.sleep(max(0, start + sec - time.monotonic()))
            self.locks.append(await asyncio.to_thread(update, self.home, self.ids[sec % len(self.ids)]))
            self.version += 1
            if sec >= self.seconds / 2 and not replaced:
                replaced = True
                old = self.services[-1]
                await self.launch()
                await asyncio.sleep(2)
                old.terminate()
                await asyncio.to_thread(old.wait, 5)

    def report(self):
        return dict(tier=self.tier, rows=self.rows, peak=self.high, opens=len(self.burst),
                    seconds=self.seconds, rps=self.rate, versions=self.version - self.rows,
                    instances=len(self.services), codes=dict(self.codes), cpuPeakOneCorePercent=self.cpu,
                    rssMiB=round(self.rss / 1048576, 2), databaseBytes=(self.home / db.NAME).stat().st_size,
                    writeMs=stats(self.locks), fullIndexMs=stats(self.burst), bytes=self.sizes,
                    requests={k: len(v) for k, v in self.timings.items()},
                    timingsMs={k: stats(v) for k, v in self.timings.items()})

    async def run(self, brief):
        self.slots = asyncio.Semaphore(self.peak)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15),
                                         connector=aiohttp.TCPConnector(limit=160), auto_decompress=False) as session:
            self.session = session
            try:
                await self.launch()
                watcher = asyncio.create_task(self.observe())
                begin = time.monotonic()
                print('Launching local scan burst', self.tier, flush=True)
                await asyncio.gather(*(self.open_page(i, begin + (0 if i < self.peak else
                    (i - self.peak + 1) / (self.tier - self.peak) * (3 if brief else 59))) for i in range(self.tier)))
                print('Burst complete', self.high, stats(self.burst), dict(self.codes), flush=True)
                start = time.monotonic()
                writer = asyncio.create_task(self.mutate(start))
                for sec in range(0, self.seconds, 15):
                    await asyncio.gather(*(self.steady(i, start + i / self.rate)
                        for i in range(sec * self.rate, min(self.seconds, sec + 15) * self.rate)))
                    if sec % 180 == 0:
                        print('Steady', sec, 's', dict(self.codes), flush=True)
                await writer
                watcher.cancel()
                return self.report()
            finally:
                for p in self.services:
                    if p.poll() is None:
                        p.terminate()
                        p.wait(10)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--tier', type=int, choices=[100, 500], required=True)
    parser.add_argument('--brief', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    count, duration = (1000, 900) if args.tier == 100 else (5000, 1800)
    with tempfile.TemporaryDirectory() as temp:
        probe = Probe(args.tier, Path(temp), count, 14 if args.brief else duration)
        results = asyncio.run(probe.run(args.brief))
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(json.dumps(results, indent=2), 'utf-8')
        print('Results', results['timingsMs']['feed'], dict(probe.codes))
        assert probe.high == probe.peak and not probe.codes['failed']
        assert results['timingsMs']['feed']['p95'] <= 800
