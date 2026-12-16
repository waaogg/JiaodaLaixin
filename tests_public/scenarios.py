"""Fictional, independent notices for the 40 acceptance checks. Never imported by the collector."""
from __future__ import annotations

import json
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import public_db as db
import public_facts as facts
import radar_sources as src

STAMP = '2026-12-16T10:00:00+08:00'
DAY = '2026-12-16'
ENTRY = 'https://jwc.xjtu.edu.cn/fictional-test/'


def notice(title, body, *, sid='2', url='1', date='2026-12-15', files=False):
    active = dict(src.BASE[sid])
    active['name'] = {'2': '校教务处', '1': '网络信息中心', '6': '校团委', '3': '甲学院', '4': '乙学院'}[sid]
    raw = dict(title=title, body=body, url=ENTRY + url + '.htm', date=date, files=['unread'] if files else [])
    return facts.project(active, raw, STAMP)


def write(conn, *notices):
    with conn:
        for doc in notices:
            db.save(conn, doc, STAMP)
    result = []
    for row in conn.execute('SELECT document FROM notices ORDER BY seq DESC'):
        doc = json.loads(row[0])
        doc['history'] = db.history(conn, doc['id']) if doc['status'] != 'withdrawn' else []
        result.append(doc)
    return result


def sample(*docs):
    with tempfile.TemporaryDirectory() as tmp, closing(db.connect(Path(tmp), write=True)) as conn:
        db.initialize(conn)
        return write(conn, *docs)


def casebook():
    def edu(text, **kwargs):
        return notice('本周教学与课程调整通知', text, **kwargs)

    def volunteer(text, **kwargs):
        return notice('冬季志愿活动招募', text, sid='6', **kwargs)

    def contest(text, **kwargs):
        return notice('关于2026年校园创新挑战赛报名的通知', text, **kwargs)

    call = '活动时间：2026年12月19日。活动地点：兴庆校区。'
    alt = '活动时间：2026年12月20日。活动地点：兴庆校区。'
    original = contest('学生报名截止时间：12月18日17:00。')
    advanced = contest('学生报名截止时间：12月17日12:00。')
    postponed = contest('学生报名截止时间：12月19日17:00。')
    cancelled = notice('关于取消举办2026年校园创新挑战赛的通知', '本次比赛取消，不再接受报名。', date=DAY, url='2')
    return {
        '教01': sample(edu('12月18日本科课程补至12月20日同节次。')),
        '教02': sample(edu('12月18日本科一至四节停课，研究生照常。')),
        '教03': sample(edu('12月18日本科第三节停课。'),
                       notice('兴庆教学区临时断网通知', '12月18日兴庆教学区08:00–12:00断网。', sid='1', url='net')),
        '教04': sample(edu('12月18日第5–8节停课，第1–4节照常。')),
        '教05': sample(edu('12月18日兴庆校区停课，创新港校区照常。')),
        '教06': sample(notice('期末考试安排', '考试时间：12月19日09:00。'),
                       notice('期末考试安排更正', '考试时间更正为12月20日09:00。', date=DAY)),
        '教07': sample(edu('全校12月18日停课。')),
        '教08': sample(edu('本科生12月18日停课。')),
        '教09': sample(notice('期末考试安排通知', '考试时间：12月19日中午。')),
        '教10': sample(notice('高数课程调整表', '教室调整请核对校内附件。', files=True)),
        '志01': sample(volunteer(call + '招募个人参加。报名截止：12月18日。')),
        '志02': sample(volunteer(call + '欢迎报名。'),
                       volunteer(call.replace('兴庆', '创新港') + '欢迎报名。', url='2')),
        '志03': sample(volunteer(alt + '清洁行动可个人报名，零基础也可参加。')),
        '志04': sample(volunteer('报名截止：12月18日。' + alt)),
        '志05': sample(notice('冬季志愿活动总结', '12月12日活动圆满结束。', date='2026-12-12', url='old'),
                       volunteer(call + '报名截止：12月18日。')),
        '志06': sample(volunteer(call + '报名须三人组队。')),
        '志07': sample(volunteer('活动时间：12月19日。欢迎报名。\n通讯地址：兴庆校区，邮编 710000。')),
        '志08': sample(notice('周末志愿活动', '活动回顾，公益活动已圆满结束。')),
        '志09': sample(volunteer(call + '现已开始招募。')),
        '志10': sample(volunteer(call + '招募要求详见海报。', files=True)),
        '赛01': sample(contest('本院学生提交材料截止时间为12月18日。学校12月21日汇总。', sid='3')),
        '赛02': sample(contest('本科赛道报名截止时间为12月18日。\n研究生赛道报名截止时间为12月22日。')),
        '赛03': sample(contest('报名截止时间为12月18日。作品提交截止时间为12月25日。')),
        '赛04': sample(notice('跨年项目时间安排', '项目2026年12月28日启动，2027年1月3日结束。')),
        '赛05': sample(contest('报名截止：12月18日。')),
        '赛06': sample(contest('仅允许大三大四本科生申请。')),
        '赛07': sample(contest('报名截止时间为12月18日。'), contest('报名截止时间为12月19日。', url='2')),
        '赛08': sample(notice('2025届校园挑战赛', '报名截止时间为2025年12月18日。', date='2025-12-01')),
        '赛09': sample(notice('学生资助入选名单', '名单详见附件，学号123456789。', files=True)),
        '赛10': sample(contest('报名截止：12月16日。')),
        '变01': [sample(original), sample(original, advanced)],
        '变02': [sample(original), sample(original, advanced, cancelled)],
        '变03': sample(notice('本院本周活动通知', '活动地点：甲院东楼。仅面向甲学院。', sid='3'),
                       notice('本院本周活动通知', '活动地点：乙院北楼。仅面向乙学院。', sid='4', url='2')),
        '变04': [sample(original), sample(original, contest('学生报名截止时间：12月18日17:00。  \n署名：测试组'))],
        '变05': [sample(original), sample(original, postponed)],
        '变06': [sample(original), sample(original, postponed, original)],
        '变07': sample(notice('同名活动安排调整通知', '其中一场改期，具体场次另行通知。')),
        '变08': sample(original, facts.tombstone(original, STAMP)),
        '变09': sample(contest('报名截止详见附件。', files=True)),
        '变10': sample(original)
    }


if __name__ == '__main__':
    sys.stdout.buffer.write(db.encode(casebook()).encode('utf-8'))
