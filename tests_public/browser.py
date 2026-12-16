"""Browser checks on an isolated local instance. No personal writes target the live site."""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import threading
from contextlib import closing, contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright
from waitress import create_server

import public_db as db
from server import PublicApp
from tests_public.scenarios import notice

OUT = Path(os.environ.get('CAMPUS_QA_OUT', '.venv-public/qa'))


@contextmanager
def local_service(home):
    service = PublicApp(home, '127.0.0.1')
    instance = create_server(service, host='127.0.0.1', port=0, threads=5)
    service.host = '127.0.0.1:' + str(instance.effective_port)
    thread = threading.Thread(target=instance.run, daemon=True)
    thread.start()
    try:
        yield 'http://' + service.host, service
    finally:
        instance.close()
        thread.join(3)


def browser_for(p, engine):
    if engine == 'chrome':
        return p.chromium.launch(channel='chrome', headless=True)
    return getattr(p, engine).launch(headless=True)


def new_page(browser, width=390, height=844, *, dpr=1):
    context = browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=dpr,
                                  locale='zh-CN', timezone_id='Asia/Shanghai', has_touch=width < 800)
    return context, context.new_page()


def inspect(page, url, prefix):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)[:180]))
    page.on('console', lambda m: errors.append(m.text[:170]) if m.type == 'error' else None)
    def capture(name):
        assert not errors, errors[:3]
        page.screenshot(path=OUT / (prefix + '-' + name + '.png'), caret='initial')
        # WebKit rejects the screenshot helper's injected capture stylesheet. The
        # page itself must still have zero errors before and after the capture.
        if prefix.startswith('webkit-') and errors:
            assert all(e.startswith('Refused to apply a stylesheet') for e in errors), errors
            errors.clear()

    page.goto(url, wait_until='networkidle')
    print(prefix, page.title(), 'errors', errors[:3], 'body', page.locator('body').inner_text()[:140], flush=True)
    capture('home')
    assert not errors, errors[:3]
    assert page.locator('.notice').count()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.locator('.notice .title').first.click()
    page.wait_for_load_state('networkidle')
    capture('detail')
    assert page.locator('.detail').count() == 1
    page.locator('.detail [data-action="back"]').click()
    page.wait_for_selector('.letter')
    page.locator('[data-action="profile"]').first.click()
    page.locator('dialog').evaluate("e => Promise.all(e.getAnimations().map(a=>a.finished))")
    capture('profile')
    assert not errors, errors[:3]


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--engine', default='chrome')
    cli.add_argument('--inspect', type=Path)
    cli.add_argument('--widths', nargs='+', type=int, default=[390, 1440])
    args = cli.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as p:
        browser = browser_for(p, args.engine)
        try:
            if args.inspect:
                with local_service(args.inspect) as (url, _):
                    for width in args.widths:
                        context, page = new_page(browser, width, 844 if width < 800 else 950)
                        inspect(page, url, f'{args.engine}-{width}')
                        context.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
