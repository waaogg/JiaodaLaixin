"""Critical local smoke. Set CAMPUS_QA_URL to run exactly the same user flow on a release."""
from __future__ import annotations

import os
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
import public_db as db
from tests_public.browser import local_service, new_page, browser_for
from tests_public.scenarios import notice


@contextmanager
def target():
    url = os.environ.get('CAMPUS_QA_URL')
    if url:
        yield url.rstrip('/')
        return
    with tempfile.TemporaryDirectory() as home:
        with closing(db.connect(Path(home), write=True)) as conn:
            db.initialize(conn)
            with conn:
                db.save(conn, notice('本周校园志愿活动测试通知', '欢迎同学们报名参加周末校园活动。'), db.now())
        with local_service(Path(home)) as (url, _):
            yield url


def verify(browser, url):
    ctx, page = new_page(browser)
    requests, errors = [], []
    marker = '本地核验青橙'
    ctx.on('request', lambda r: requests.append((r.method, r.url, r.post_data)))
    ctx.on('weberror', lambda error: errors.append(str(error.error)[:140]))
    page.set_default_timeout(6000)
    page.goto(url, wait_until='networkidle')
    page.locator('.notice [data-action="save"]').first.click()
    expect(page.locator('#dialog-title')).to_contain_text('保存到这个浏览器')
    page.locator('#dialog button[type=submit]').click()
    expect(page.locator('.notice [data-action="save"]').first).to_have_attribute('aria-pressed', 'true')
    page.locator('.notice [data-action="track"]').first.click()
    page.locator('#dialog button[type=submit]').click()
    expect(page.locator('.notice [data-action="editWatch"]').first).to_be_visible()
    page.locator('[data-action="profile"]').first.click()
    page.locator('[name="degree"]').select_option('本科生')
    page.locator('[name="grade"]').select_option('大二')
    page.locator('[name="campus"]').select_option('兴庆')
    page.locator('[name="major"]').fill(marker)
    page.locator('#dialog button[type=submit]').click()
    expect(page.locator('#toast')).to_contain_text('已更新个人日报')
    page.close()
    page = ctx.new_page()
    page.set_default_timeout(6000)
    page.goto(url, wait_until='networkidle')
    page.locator('.nav[data-action="mine"]').click()
    expect(page.locator('.my-profile')).to_contain_text(marker)
    expect(page.locator('.notice')).to_have_count(1)
    page.locator('.nav[data-action="follow"]').click()
    expect(page.locator('.watch')).to_have_count(1)
    print('Profile / saved / watch reopen passed', flush=True)
    second, fresh = new_page(browser, 360)
    fresh.goto(url, wait_until='networkidle')
    fresh.locator('.nav[data-action="mine"]').click()
    expect(fresh.locator('.my-profile')).not_to_contain_text(marker)
    expect(fresh.locator('.notice')).to_have_count(0)
    second.close()
    print('Separate browser passed', flush=True)
    page.locator('.nav[data-action="mine"]').click()
    peer = ctx.new_page()
    peer.goto(url, wait_until='networkidle')
    peer.locator('.nav[data-action="mine"]').click()
    expect(peer.locator('.my-profile')).to_contain_text(marker)
    page.locator('[data-action="clear"]').click()
    page.locator('#dialog button[type=submit]').click()
    expect(page.locator('#toast')).to_contain_text('已清除')
    expect(peer.locator('.letter')).to_be_visible()
    page.reload(wait_until='networkidle')
    page.locator('.nav[data-action="mine"]').click()
    expect(page.locator('.my-profile')).not_to_contain_text(marker)
    expect(page.locator('.notice')).to_have_count(0)
    assert not errors, errors
    assert all(m == 'GET' and not body and marker not in address for m, address, body in requests)
    assert all(address.startswith(url + '/') for _, address, _ in requests)
    print('Cross-tab clear, no private writes passed;', len(requests), 'GET, no page errors')
    ctx.close()


if __name__ == '__main__':
    with target() as url, sync_playwright() as p:
        browser = browser_for(p, os.environ.get('CAMPUS_QA_ENGINE', 'chrome'))
        try:
            verify(browser, url)
        finally:
            browser.close()
