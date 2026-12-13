"""Student-flow regression tests, using only a temporary database and local evidence."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import demo
import radar_ai as ai
import radar_jobs as jobs
import radar_rules as rules
import radar_run as runs
import radar_store as st
from test_demo import AT, frozen_clock


class Personal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=st.src.ROOT, prefix='.radar-personal-')
        self.addCleanup(temp.cleanup)
        for stub in (patch.object(st, 'HOME', Path(temp.name)), frozen_clock(),
                     patch.dict(os.environ, {'CAMPUS_OFFLINE': '1'}),
                     patch.object(runs, 'RUNS', {}),
                     patch.object(ai, 'complete', side_effect=AssertionError('Offline test'))):
            stub.start()
            self.addCleanup(stub.stop)
        st.init()

    def call(self, op, uid='me', **body):
        return demo.dispatch(op, uid, body)

    def onboard(self, **fields):
        self.call('profile', identity='本科生', grade='大二', campus='兴庆校区',
                  topics=['教务', '讲座'], **fields)

    def ask(self, q, **kwargs):
        key = self.call('agent', q=q, online=False, **kwargs)['run']
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            info = self.call('progress', run=key)
            if info['done']:
                self.assertFalse(info['error'])
                self.assertEqual(info['events'][-1]['step'], 'finish')
                self.assertEqual(info['result']['modelCalls'], 0)
                with self.assertRaises(ValueError):
                    self.call('progress', 'yu', run=key)
                return info['result']
            time.sleep(.01)
        self.fail('Agent did not finish the offline check')

    def test_blank_profile_and_draft_need_confirmation(self):
        jobs.notify()
        before = self.call('dashboard')
        p = before['profile']
        self.assertFalse(p['configured'])
        for field in ('identity', 'grade', 'campus', 'goals', 'topics', 'firstVisit', 'watches'):
            self.assertFalse(p[field])
        self.assertFalse(before['messages'])
        draft = self.call('interpret', text='我喜欢摄影，最近两周备考，想参加周末讲座', online=False)
        self.assertIn('摄影', draft['interests'])
        self.assertIn('讲座', draft['topics'])
        self.assertEqual((draft['label'], draft['until']), ('备考', '2026-12-25'))
        self.assertEqual(self.call('dashboard')['profile'], p)
        self.onboard(interests=draft['interests'], background=False,
                     temporary={'label': draft['label'], 'until': draft['until']})
        after = self.call('dashboard')
        self.assertTrue(after['profile']['configured'])
        self.assertFalse(after['profile']['background'])
        self.assertEqual(after['profile']['firstVisit'], AT)
        self.assertEqual(after['profile']['goals'], [])
        self.assertEqual(after['daily']['temporary']['label'], '备考')
        self.assertTrue(any(m['kind'] == '日报' for m in after['messages']))
        self.assertFalse(after['watches'])
        self.assertFalse(self.call('dashboard', 'lin')['profile']['temporary'])

    def test_temporary_expires_without_overwriting_interests(self):
        self.onboard(interests='摄影', temporary={'label': '离校', 'until': st.day()})
        self.assertEqual(self.call('dashboard')['profile']['temporary']['label'], '离校')
        with patch.object(st, 'day', return_value='2026-12-13'), \
             patch.object(st, 'now', return_value='2026-12-13T00:01:00+08:00'):
            after = self.call('dashboard')
            self.assertFalse(after['daily']['temporary'])
            self.assertFalse(after['profile']['temporary'])
            self.assertEqual(after['profile']['topics'], ['教务', '讲座'])
            self.assertEqual(after['profile']['interests'], '摄影')
            with self.assertRaises(ValueError):
                self.call('profile', interests='不应生效', temporary={'label': '离校', 'until': '2026-12-12'})
            self.assertEqual(self.call('dashboard')['profile']['interests'], '摄影')

    def test_dismiss_distinct_stories_then_undo_and_reset(self):
        self.onboard()
        with st.db(True) as c:
            ids = [st.record(c, '2', dict(
                url=f'https://jwc.xjtu.edu.cn/post/sample{i}.htm',
                title=f'人文讲座第{i}场', date=st.day(),
                body='活动时间为2026年12月13日，欢迎大家参加。'), AT) for i in range(4)]

        def unaffected_score():
            with st.db() as c:
                return next(a['feedScore'] for a in rules.feed(c, 'me') if a['id'] == ids[3])

        baseline = unaffected_score()
        for i in (0, 0, 1):
            self.assertFalse(self.call('dismiss', id=ids[i])['muted'])
            self.assertEqual(unaffected_score(), baseline)
        self.assertIn('讲座', self.call('dismiss', id=ids[2])['muted'])
        self.assertLess(unaffected_score(), baseline)
        self.assertFalse(self.call('dashboard', 'lin')['profile']['dismissed'])
        self.assertFalse(self.call('undoDismiss', id=ids[2])['muted'])
        self.assertEqual(unaffected_score(), baseline)
        self.call('less', category='讲座')
        self.assertNotIn(ids[3], self.call('dashboard')['daily']['ids'])
        self.call('learnReset')
        after = self.call('dashboard')
        self.assertFalse(after['profile']['dismissed'])
        self.assertFalse(after['profile']['less'])
        self.assertIn(ids[3], after['daily']['ids'])

    def test_find_only_requires_confirmation_and_keeps_edit(self):
        self.onboard()
        result = self.ask('帮我找本周末兴庆校区不用组队的零基础活动')
        self.assertFalse(result.get('saved'))
        self.assertFalse(result['intent']['auto'])
        self.assertFalse(self.call('dashboard')['watches'])
        draft = dict(result['intent'], campus='雁塔')
        self.call('watch', **draft)
        current, = self.call('dashboard')['watches']
        self.assertEqual(current['filters']['campus'], '雁塔')
        self.assertTrue(current['filters']['solo'])
        self.assertTrue(current['filters']['beginner'])
        with self.assertRaises(ValueError):
            self.call('watch', **draft)
        self.assertEqual(len(self.call('dashboard')['watches']), 1)

    def test_different_tracking_details_are_not_duplicates(self):
        self.onboard()
        for since,extra in [('2026-12-13',['校友']),('2026-12-14',['校友']),('2026-12-14',['财经'])]:
            self.call('watch',q='讲座',filters=dict(since=since,extra=extra))
        self.assertEqual(len(self.call('dashboard')['watches']),3)
        with self.assertRaises(ValueError):
            self.call('watch',q='讲座',filters=dict(since='2026-12-14',extra=['财经']))
        target=self.ask('帮我盯着全国大学生英语竞赛，三个人，没有指导老师')['intent']
        self.assertEqual((target['team'],target['mentor']),(3,'缺少'))

    def test_auto_watch_is_scoped_deduplicated_and_reversible(self):
        self.onboard()
        q = '帮我盯着本周末兴庆校区不用组队的零基础活动'
        key = self.ask(q)['saved']
        self.assertEqual(self.ask(q)['existing'], key)
        self.assertFalse(self.ask('不要帮我追踪，只查周末讲座').get('saved'))
        self.assertFalse(self.ask('雁塔呢？', context=q).get('saved'))
        current, = self.call('dashboard')['watches']
        self.assertEqual(current['id'], key)
        self.assertEqual(current['filters']['since'], '2026-12-12')
        self.assertEqual(current['until'], '2026-12-13')
        self.assertFalse(self.call('dashboard', 'yu')['watches'])
        self.call('cancel', 'yu', id=key)
        self.assertEqual(self.call('dashboard')['watches'][0]['id'], key)
        self.call('cancel', id=key)
        self.assertFalse(self.call('dashboard')['watches'])


if __name__ == '__main__':
    unittest.main()
