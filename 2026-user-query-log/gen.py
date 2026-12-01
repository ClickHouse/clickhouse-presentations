#!/usr/bin/env python3
"""Builds the HTML slide deck "A long path to system.user_query_log" (click-ui dark style).

Usage: gen.py OUT.html [--site] [--only N] [--preview]

  --site      the build for presentations.clickhouse.com (index.html of this directory): fonts from fonts/,
              Open Graph tags, and "#N" deep links to slides, which the search on the main page relies on.
              Without it the page is standalone: fonts from Google Fonts, and location.hash is never touched
              (a paste service keeps its decryption key there).
  --only N    hides every slide but N, for screenshots.
  --preview   only the title slide, filling the viewport: screenshot it at 1200x630 for pictures/preview.jpg.

All counts and durations are computed from data/prs.json (see tools/extract.py); the review findings
and quotations are transcribed from the pull requests and carry their dates.
"""
import datetime
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'data', 'prs.json')) as f:
    DATA = json.load(f)
PRS = DATA['prs']
ISSUE = DATA['issue']

# click-ui dark tokens (src/theme/styles/tokens-dark.css, tokens/themes/primitives.json)
BLUE = '#437EEF'      # info.400
ORANGE = '#F55A00'    # warning.500
SLATE = '#808691'     # slate.500: context / de-emphasis
CARD = '#282828'

GH = 'https://github.com/ClickHouse/ClickHouse/'
LOGO = ('<svg class="logo" viewBox="0 0 9 8" aria-hidden="true"><path d="M0,0h1v8h-1z M2,0h1v8h-1z M4,0h1v8h-1z '
        'M6,0h1v8h-1z M8,3.25h1v1.5h-1z"/></svg>')


# ---------------------------------------------------------------- helpers

def esc(s):
    return html.escape(str(s), quote=True)


def md(s):
    """Tiny inline markup: `code`, **bold**, [[text|url]]. Everything else is escaped."""
    s = esc(s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'\[\[([^|\]]+)\|([^\]]+)\]\]', r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def pr_link(num, text=None):
    return '<a href="%spull/%d" target="_blank" rel="noopener">%s</a>' % (GH, num, text or ('#%d' % num))


def issue_link(num, text=None):
    return '<a href="%sissues/%d" target="_blank" rel="noopener">%s</a>' % (GH, num, text or ('#%d' % num))


def dt(s):
    return datetime.datetime.strptime(s[:19], '%Y-%m-%dT%H:%M:%S')


def day(s):
    return dt(s).date()


def days_between(a, b):
    return (day(b) - day(a)).days


def n(x):
    return '{:,}'.format(x)


def code(text, cls=''):
    """A code block. Lines are escaped; `-- comment` tails are dimmed; ⟦x⟧ is highlighted."""
    out = []
    for ln in text.strip('\n').split('\n'):
        ln = esc(ln)
        ln = re.sub(r'(--.*)$', r'<span class="cm">\1</span>', ln)
        ln = ln.replace('⟦', '<mark>').replace('⟧', '</mark>')
        out.append(ln)
    return '<pre class="code %s"><span class="cin">%s</span></pre>' % (cls, '\n'.join(out))


def quote(text, who, when, where='', kind='human', cls=''):
    """kind: human (a reviewer), bot (the automated review), author (the author of the code)."""
    tag = {'human': 'Review', 'bot': 'AI review', 'author': 'Author'}[kind]
    paras = ''.join('<p>%s</p>' % md(p) for p in text.split('\n\n'))
    meta = '<span class="tag %s">%s</span><b>%s</b><span>%s</span>' % (kind, tag, esc(who), esc(when))
    if where:
        meta += '<span class="wh">%s</span>' % md(where)
    return '<div class="q %s %s">%s<div class="by">%s</div></div>' % (kind, cls, paras, meta)


def card(title, body, legend='', note='', cls='', tbl=None):
    h = '<div class="card-h"><div class="card-t">%s</div>%s%s</div>' % (
        md(title), legend,
        '<button class="tbl-btn" type="button" aria-pressed="false">Table</button>' if tbl else '') if title else ''
    b = '<div class="card-b">%s%s</div>' % (body, ('<div class="tbl">%s</div>' % tbl) if tbl else '')
    nt = '<div class="card-n">%s</div>' % md(note) if note else ''
    return '<div class="card %s">%s%s%s</div>' % (cls, h, b, nt)


def tile(k, v, d, cls=''):
    return '<div class="tile %s"><div class="k">%s</div><div class="v">%s</div><div class="d">%s</div></div>' % (cls, md(k), v, md(d))


def table(headers, rows, num_from=99):
    out = ['<table><thead><tr>']
    for i, h in enumerate(headers):
        out.append('<th%s>%s</th>' % (' class="num"' if i >= num_from else '', esc(h)))
    out.append('</tr></thead><tbody>')
    for r in rows:
        out.append('<tr>')
        for i, c in enumerate(r):
            out.append('<td%s>%s</td>' % (' class="num"' if i >= num_from else '', md(c)))
        out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


def tip(title, rows):
    return esc(json.dumps({'t': title, 'r': rows}))


def T(x, y, s, cls='ax', anchor=None, extra=''):
    a = ' text-anchor="%s"' % anchor if anchor else ''
    return '<text x="%.1f" y="%.1f" class="%s"%s%s>%s</text>' % (x, y, cls, a, extra, esc(s))


def line(x1, y1, x2, y2, cls='grid', extra=''):
    return '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="%s"%s/>' % (x1, y1, x2, y2, cls, extra)


def svg(w, h, body, label):
    return '<svg viewBox="0 0 %d %d" role="img" aria-label="%s" preserveAspectRatio="xMidYMid meet">%s</svg>' % (w, h, esc(label), body)


def lg(color, text, shape='sw'):
    return '<span class="lg"><i class="%s" style="background:%s"></i>%s</span>' % (shape, color, md(text))


# ---------------------------------------------------------------- derived numbers

P = {int(k): v for k, v in PRS.items()}
MERGE = P[110156]['merged_at']
DAYS_TO_MERGE = days_between(ISSUE['created_at'], MERGE)
QUIET_DAYS = days_between(ISSUE['created_at'], P[98863]['created_at'])
AUTHORS = sorted({p['author'] for p in P.values()})
N_MERGED = sum(1 for p in P.values() if p['merged_at'])
N_CLOSED = len(P) - N_MERGED


def pr_days(num):
    p = P[num]
    return days_between(p['created_at'], p['merged_at'] or p['closed_at'])


def code_stats(num):
    return P[num]['by_kind']['code']


# ---------------------------------------------------------------- chart: the timeline

TIMELINE_ROWS = [
    # (group, number or None for the issue, label)
    ('The feature', None, 'Issue: a new system table'),
    ('The feature', 98863, 'Attempt 1: a view inside a system log'),
    ('The feature', 104462, 'Attempt 2: a view with a security barrier'),
    ('The feature', 110156, 'Attempt 3: a table engine'),
    ('Every SQL SECURITY view', 112847, 'A barrier flag on plan steps'),
    ('Every SQL SECURITY view', 122330, 'A sealed plan step'),
    ('Which rows are mine', 126334, 'A marker column in the query log'),
    ('Which rows are mine', 130654, 'Child rows in the query log'),
]
VERSION = {110156: '26.8', 122330: '26.10', 130654: '26.11'}


def chart_timeline():
    W, H = 1000, 400
    x0, x1 = 300, 815
    t0, t1 = datetime.date(2025, 6, 1), datetime.date(2026, 12, 1)
    span = (t1 - t0).days

    def X(d):
        return x0 + (x1 - x0) * (d - t0).days / span

    o = []
    top, pitch, gap = 52, 33, 30
    ys, heads, y, prev = [], [], top, None
    for g, num, label in TIMELINE_ROWS:
        if g != prev:
            if prev is not None:
                y += gap
            heads.append((g, y - 24))
        ys.append(y)
        y += pitch
        prev = g
    bottom = y - 10
    # month grid
    d = datetime.date(2025, 7, 1)
    while d < t1:
        major = d.month in (1, 4, 7, 10)
        o.append(line(X(d), 14, X(d), bottom, 'grid' if major else 'gridm'))
        if major:
            o.append(T(X(d), bottom + 18, d.strftime('%Y-%m'), 'ax', 'middle'))
        d = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    o.append(line(x0 - 6, bottom, x1 + 6, bottom, 'base'))
    for g, yy in heads:
        o.append('<rect x="0" y="%.1f" width="%d" height="14" fill="%s"/>' % (yy - 10, x0 - 10, CARD))
        o.append(T(0, yy, g.upper(), 'grp'))
    rows = []
    for (g, num, label), yy in zip(TIMELINE_ROWS, ys):
        if num is None:
            a, b = day(ISSUE['created_at']), day(ISSUE['closed_at'])
            state, color, ident, who, verb = 'closed by the merge', SLATE, '#%d' % ISSUE['number'], ISSUE['author'], 'closed'
        else:
            p = P[num]
            a, b = day(p['created_at']), day(p['merged_at'] or p['closed_at'])
            state = ('merged, %s' % VERSION[num]) if p['merged_at'] else 'closed, not merged'
            color, ident, who = (BLUE if p['merged_at'] else SLATE), '#%d' % num, p['author']
            verb = 'merged' if p['merged_at'] else 'closed'
        dd = (b - a).days
        xa, xb = X(a), X(b)
        tp = tip('%s · %s' % (ident, label), [['opened', a.isoformat(), ''], [verb, b.isoformat(), ''], ['days', str(dd), color], ['author', who, '']])
        o.append('<g class="row" tabindex="0" data-tip="%s">' % tp)
        o.append('<rect class="rowbg" x="0" y="%.1f" width="%d" height="26" rx="4"/>' % (yy - 13, W))
        o.append(T(0, yy + 4.5, ident, 'monos'))
        o.append(T(62, yy + 4.5, label, 'lb'))
        if num is None:
            o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="4" rx="2" fill="%s"/>' % (xa, yy - 2, xb - xa, color))
            o.append('<circle cx="%.1f" cy="%.1f" r="5" fill="%s" stroke="%s" stroke-width="2"/>' % (xa, yy, color, CARD))
            o.append('<circle cx="%.1f" cy="%.1f" r="5" fill="%s" stroke="%s" stroke-width="2"/>' % (xb, yy, color, CARD))
        else:
            o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="14" rx="4" fill="%s"/>' % (xa, yy - 7, max(xb - xa, 5), color))
        o.append('<text x="%.1f" y="%.1f" class="vl">%d days<tspan class="lbs" dx="7">%s</tspan></text>' % (xb + 10, yy + 4.5, dd, esc(state)))
        o.append('</g>')
        rows.append([ident, label, who, a.isoformat(), b.isoformat(), state, str(dd)])
    # the quiet period, above the issue line
    qa, qb = X(day(ISSUE['created_at'])), X(day(P[98863]['created_at']))
    yq = ys[0] - 12
    o.append('<path d="M%.1f %.1f v-5 H%.1f v5" fill="none" stroke="#7a7a7a" stroke-width="1"/>' % (qa, yq + 3, qb))
    o.append('<text x="%.1f" y="%.1f" class="lbd" text-anchor="middle">%d days: one assignee, one volunteer, no pull request</text>' % ((qa + qb) / 2, yq - 8, QUIET_DAYS))
    tbl = table(['', 'What', 'Author', 'Opened', 'Closed', 'Outcome', 'Days'], rows, 6)
    return svg(W, H, ''.join(o), 'Timeline of the issue and seven pull requests, June 2025 to November 2026'), tbl


# ---------------------------------------------------------------- chart: review findings on #104462

LANES = [
    ('name', 'The name', 'who may own `system.user_query_log`'),
    ('source', 'The source table', 'which table, and when it exists'),
    ('ident', 'Identity', 'whose rights, whose rows'),
    ('side', 'Side channels', 'expressions that see hidden rows'),
    ('usab', 'Usability', 'what stops working'),
    ('docs', 'Stale docs', 'left behind by the previous fix'),
]
# (timestamp, lane, finding, what was done, direct label or None, label side)
FINDINGS = [
    ('2026-05-09T15:32:34', 'source', 'The view hardcodes `system.`: a custom `query_log` database is ignored', 'Source built from the configured table', None, ''),
    ('2026-05-09T17:36:48', 'name', 'With `query_log.table = user_query_log` and the feature off, the raw log is readable by every user', 'Name reserved for the feature', 'raw log readable by everyone', 'ra'),
    ('2026-05-10T14:05:02', 'docs', '`currentUser` written without parentheses', 'Docs fixed', None, ''),
    ('2026-05-10T15:19:58', 'source', 'Eager `prepareTable` can break startup when the log is in another database', 'Eager table creation removed', 'eager table creation removed', 'ra'),
    ('2026-05-13T01:53:00', 'name', 'A pre-existing `system.user_query_log` is silently kept and becomes world-readable', 'Existing object validated, startup fails otherwise', None, ''),
    ('2026-05-13T14:41:26', 'name', 'The validation is skipped when `query_log` is not configured', 'Validated before the early return', None, ''),
    ('2026-05-13T15:15:16', 'docs', 'Docs still say “a view over `system.query_log`”', 'Docs updated', None, ''),
    ('2026-06-15T02:35:07', 'name', 'The name is still free for DDL when the feature is disabled', '`CREATE` and `RENAME` to the name rejected', 'still free when disabled', 'la'),
    ('2026-06-15T02:35:14', 'usab', '`SHOW CREATE TABLE system.user_query_log` throws', 'View marked as system storage; `CREATE VIEW` rebuilt from memory', '`SHOW CREATE` throws', 'la'),
    ('2026-06-15T10:34:09', 'name', 'Asynchronous metadata loading can attach a legacy object after the check', 'Rejected in the common `attachTable` path', None, ''),
    ('2026-06-17T13:29:57', 'ident', '`DEFINER = default` breaks if `default` is removed or locked down', '`SQL SECURITY NONE`', '`default` can be dropped', 'la'),
    ('2026-06-19T14:16:35', 'docs', 'Docs still describe `DEFINER = default`', 'Docs updated', None, ''),
    ('2026-06-20T03:08:38', 'ident', 'On a shard, rows are logged as `user = default`: the caller cannot see them, and `default` sees everyone\'s', 'Filter by the initiating user', 'shard rows', 'ra'),
    ('2026-06-20T05:00:51', 'usab', '`PREWHERE` fails on an `ENGINE = Null` query log', '`WHERE`', '`PREWHERE` on `Null`', 'ra'),
    ('2026-06-20T05:01:07', 'source', 'The table comment names `system.query_log` even for a custom table', 'Comment built from the configured name', None, ''),
    ('2026-06-20T07:31:32', 'docs', 'Docs still say `PREWHERE`', 'Sentence removed', None, ''),
    ('2026-06-21T08:57:12', 'side', '`additional_table_filters` keyed on `system.query_log` injects `throwIf` inside the barrier', 'Setting rejected for barrier views', '`additional_table_filters`', 'la'),
    ('2026-06-22T05:12:59', 'side', '`additional_result_filter` does the same', 'Rejected too, including in `Planner.cpp`', '`additional_result_filter`', 'rb'),
    ('2026-07-03T00:37:21', 'side', 'The guard rejects every `additional_table_filters`, even for unrelated tables', 'Setting stripped from the inner context instead (2026-07-10)', 'guard too broad', 'la'),
    ('2026-07-03T00:37:22', 'docs', 'The setting description is stale again', 'Docs updated', None, ''),
    ('2026-07-10T06:44:39', 'name', 'The reserved name is an upgrade dead end: a legacy table can be neither read nor renamed', 'Documented; behaviour unchanged', 'upgrade dead end', 'la'),
    ('2026-07-12T00:53:37', 'source', 'The first `SELECT` on a fresh server fails with `UNKNOWN_TABLE`: the log table is created lazily', '`prepareTable` again, guarded (2026-07-27)', '`UNKNOWN_TABLE` before the first flush', 'la'),
    ('2026-07-19T19:08:26', 'docs', 'The comment in `config.xml` is stale', 'Comment updated', None, ''),
    ('2026-07-27T12:55:39', 'source', '`query_log.database` is not honoured at all: `SystemLog` forces the `system` database', 'Still open when the pull request was closed', 'a custom database is not honoured anyway', 'lb'),
]
N_FINDINGS = len(FINDINGS)
N_DOCS = sum(1 for f in FINDINGS if f[1] == 'docs')


def plain(s):
    return s.replace('`', '')


def chart_findings():
    W, H = 1000, 372
    x0, x1 = 196, 968
    t0, t1 = datetime.datetime(2026, 5, 6), datetime.datetime(2026, 7, 31)
    span = (t1 - t0).total_seconds()

    def X(ts):
        return x0 + (x1 - x0) * (dt(ts) - t0).total_seconds() / span

    o = []
    top, pitch = 62, 49
    lane_y = {k: top + i * pitch for i, (k, _, _) in enumerate(LANES)}
    bottom = top + len(LANES) * pitch - 20
    for k, name, sub in LANES:
        yy = lane_y[k]
        o.append(line(x0 - 8, yy, x1 + 8, yy, 'grid'))
        o.append(T(0, yy - 2, name, 'gh'))
        o.append(T(0, yy + 13, plain(sub), 'lbs'))
    for d, lab in (('2026-05-09T00:00:00', '2026-05-09'), ('2026-06-01T00:00:00', '2026-06-01'), ('2026-07-01T00:00:00', '2026-07-01'), ('2026-07-27T00:00:00', '2026-07-27')):
        o.append(line(X(d), bottom + 1, X(d), bottom + 6, 'base'))
        o.append(T(X(d), bottom + 20, lab, 'ax', 'middle'))
    o.append(line(x0 - 8, bottom, x1 + 8, bottom, 'base'))
    # the human review
    xr = X('2026-07-12T01:50:00')
    o.append(line(xr, 26, xr, bottom, 'rule'))
    o.append(T(xr - 8, 17, '2026-07-12 · six comments from Alexey Milovidov', 'ann', 'end'))
    placed = {}
    rows = []
    labels = []
    for ts, lane, finding, fix, label, side in FINDINGS:
        x, yy = X(ts), lane_y[lane]
        prev = placed.get(lane)
        off = 0
        if prev is not None and x - prev[0] < 11 and prev[1] == 0:
            off = 11
        placed[lane] = (x, off)
        cy = yy + off
        tp = tip(ts[:10], [[plain(finding), '', BLUE], ['→ ' + plain(fix), '', '']])
        o.append('<g class="pt" tabindex="0" data-tip="%s">' % tp)
        o.append('<circle cx="%.1f" cy="%.1f" r="12" fill="transparent"/>' % (x, cy))
        o.append('<circle class="pm" cx="%.1f" cy="%.1f" r="5" fill="%s" stroke="%s" stroke-width="2"/>' % (x, cy, BLUE, CARD))
        o.append('</g>')
        if label:
            ly = yy - 12 if side[1] == 'a' else yy + 21
            if side[0] == 'r':
                labels.append(T(x + (4 if side[1] == 'a' else 9), ly, plain(label), 'lbd'))
            else:
                labels.append(T(x - (4 if side[1] == 'a' else 9), ly, plain(label), 'lbd', 'end'))
        rows.append([ts[:10], dict((k, v) for k, v, _ in LANES)[lane], finding, fix])
    o.extend(labels)
    tbl = table(['Date', 'Theme', 'Finding of the automated review', 'What was done'], rows)
    return svg(W, H, ''.join(o), 'Findings of the automated review on pull request 104462 by date and theme'), tbl


# ---------------------------------------------------------------- chart: where the code went

def chart_where():
    W, H = 1000, 268
    x0, x1 = 250, 930
    mx = 560.0

    def X(v):
        return x0 + (x1 - x0) * v / mx

    segs = [('own', 'the table\'s own storage class', BLUE), ('wiring', 'wiring: attach, access control, config', SLATE),
            ('shared', 'shared engine code', ORANGE)]
    o = []
    for v in (0, 100, 200, 300, 400, 500):
        o.append(line(X(v), 20, X(v), 226, 'grid'))
        o.append(T(X(v), 246, str(v), 'ax', 'middle'))
    o.append(T(x1 + 8, 246, 'lines added', 'lbs'))
    rows = []
    for i, (num, title, sub) in enumerate(((104462, 'Attempt 2 · #104462', 'a view with a security barrier'), (110156, 'Attempt 3 · #110156', 'a table engine'))):
        yy = 62 + i * 104
        bw = P[num]['by_where']
        total = code_stats(num)['add']
        o.append(T(0, yy - 3, title, 'gh'))
        o.append(T(0, yy + 13, sub, 'lbs'))
        x = 0.0
        tr = []
        for k, name, color in segs:
            v = bw.get(k, {}).get('add', 0)
            fl = bw.get(k, {}).get('files', 0)
            if not v:
                continue
            xa, xb = X(x), X(x + v)
            o.append('<g class="row" tabindex="0" data-tip="%s">' % tip('#%d · %s' % (num, name), [['lines added', str(v), color], ['files', str(fl), '']]))
            o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="22" rx="4" fill="%s"/>' % (xa + (1 if x else 0), yy - 11, xb - xa - (2 if x else 1), color))
            o.append('<text x="%.1f" y="%.1f" class="vl">%d<tspan class="lbs" dx="6">in %d file%s</tspan></text>' % (xa + (3 if x else 0), yy + 29, v, fl, '' if fl == 1 else 's'))
            o.append('</g>')
            x += v
            tr.append('%d (%d files)' % (v, fl))
            rows.append(['#%d' % num, name, str(v), str(fl)])
        o.append(T(X(total) + 10, yy + 4, '%d lines' % total, 'vl'))
    tbl = table(['Pull request', 'Where', 'Lines added', 'Files'], rows, 2)
    legend = ''.join(lg(c, nm) for _, nm, c in segs)
    return svg(W, H, ''.join(o), 'Lines of code added by attempts 2 and 3, by where the code lives'), tbl, legend


# ---------------------------------------------------------------- chart: flag against sealed step

def chart_pair():
    W, H = 560, 318
    a, b = 112847, 122330
    metrics = [
        ('Lines of code added', code_stats(a)['add'], code_stats(b)['add']),
        ('Code files touched', code_stats(a)['files'], code_stats(b)['files']),
        ('Lines of tests added', P[a]['by_kind']['tests']['add'], P[b]['by_kind']['tests']['add']),
        ('Commits', P[a]['commits'], P[b]['commits']),
        ('Days open', pr_days(a), pr_days(b)),
    ]
    x0, x1 = 176, 470
    o = []
    rows = []
    for i, (name, va, vb) in enumerate(metrics):
        yy = 30 + i * 58
        mx = float(max(va, vb))
        o.append(T(0, yy + 9, name, 'lb'))
        o.append(line(x0, yy - 12, x0, yy + 28, 'base'))
        for j, (v, color, who) in enumerate(((va, ORANGE, 'a flag on every plan step, #%d' % a), (vb, BLUE, 'a sealed step, #%d' % b))):
            y = yy - 8 + j * 18
            w = max((x1 - x0) * v / mx, 2)
            o.append('<g class="row" tabindex="0" data-tip="%s">' % tip(name, [[who, n(v), color]]))
            o.append('<rect class="rowbg" x="%d" y="%.1f" width="%d" height="16" rx="3"/>' % (x0, y - 2, W - x0, ))
            o.append('<path d="M%.1f %.1f h%.1f a4 4 0 0 1 4 4 v4 a4 4 0 0 1 -4 4 h-%.1f z" fill="%s"/>' % (x0 + 1, y, max(w - 4, 0.1), max(w - 4, 0.1), color))
            o.append(T(x0 + w + 8, y + 10.5, n(v), 'vl'))
            o.append('</g>')
        rows.append([name, n(va), n(vb)])
    tbl = table(['', 'Flag on every plan step (#%d, closed)' % a, 'Sealed step (#%d, merged)' % b], rows, 1)
    legend = lg(ORANGE, 'flag on every step · closed') + lg(BLUE, 'sealed step · merged')
    return svg(W, H, ''.join(o), 'Size of the two fixes for SQL SECURITY views'), tbl, legend


# ---------------------------------------------------------------- slides

def slide(eyebrow, title, sub, body, cls=''):
    return {'eyebrow': eyebrow, 'title': title, 'sub': sub, 'body': body, 'cls': cls}


def build_slides():
    S = []

    # 1 ---------------------------------------------------------------- title
    S.append({'title_slide': True, 'body': (
        '<div class="title-wrap">'
        '<div class="eyebrow">ClickHouse · an engineering retrospective</div>'
        '<h1 class="big">A long path to<br><code>system.user_query_log</code></h1>'
        '<p class="lead">One issue labelled a warmup task, three implementations, and the review comments that sent each of them back to the drawing board.</p>'
        '<div class="chips">'
        '<div class="chip"><b>Asked</b>2025-06-25<code>%s</code></div>'
        '<div class="chip"><b>Merged</b>2026-08-02<code>%s · 26.8</code></div>'
        '<div class="chip"><b>Last changed</b>2026-11-18<code>%s · 26.11</code></div>'
        '</div>'
        '<div class="hint">Navigate with <b>←</b> <b>→</b>, <b>Space</b>, the mouse wheel, or the buttons in the corner.</div>'
        '</div>') % (issue_link(82539), pr_link(110156), pr_link(130654))})

    # 2 ---------------------------------------------------------------- the ask
    issue_q = (
        '<div class="q human grow"><p>A new table, <code>system.user_query_log</code>, which is <mark>a view</mark> over system.query_log with filtering by '
        '<mark><code>currentUser()</code></mark> and <mark>definer as the default user</mark>.</p>'
        '<p>It should be possible to <mark class="ok">enable or disable this table</mark> in the server\'s configuration.</p>'
        '<p class="dimq">Additional context</p>'
        '<p>Check if there could be attacks using <code>throwIf</code> and condition pushdown, leading to the speculative reading. '
        'Out of caution, we can put the condition to <mark>PREWHERE</mark>.</p>'
        '<div class="by"><span class="tag human">Issue</span><b>Alexey Milovidov</b><span>2025-06-25</span><span class="wh">%s · label added the next day: <b class="lbl">warmup task</b></span></div></div>'
    ) % issue_link(82539)
    fates = [
        ('“a view”', 'a table engine, `SystemUserQueryLog`', '2026-07-12'),
        ('“`currentUser()`”', 'the initiating user, then top-level rows only', '2026-06-20, 2026-11-18'),
        ('“definer as the default user”', '`SQL SECURITY NONE`, then an internal context with no user at all', '2026-06-19, 2026-07-12'),
        ('“PREWHERE”', '`WHERE`: a query log with `ENGINE = Null` rejects `PREWHERE`', '2026-06-20'),
        ('“enable or disable”', 'kept as written: `query_log.enable_user_query_log`', 'survived'),
    ]
    fate_rows = ''.join('<div class="fate%s"><div class="was">%s</div><div class="now">%s<span>%s</span></div></div>' % (
        ' ok' if when == 'survived' else '', md(w), md(nw), esc(when)) for w, nw, when in fates)
    S.append(slide(
        '2025-06-25 · Issue %s' % issue_link(82539),
        'The whole specification was two sentences',
        md('`system.query_log` is what a UI needs for autocomplete and for server-side history in the client, but it is often closed to every user except `default`, and opening it to everyone would be unsafe.'),
        '<div class="grid g-ask">%s<div class="col"><div class="ch">What became of each phrase</div><div class="fates">%s</div>'
        '<div class="fnote">The one question in the issue — <code>throwIf</code> and condition pushdown — is the reason for every other row.</div></div></div>' % (issue_q, fate_rows)))

    # 3 ---------------------------------------------------------------- timeline
    tl, tl_tbl = chart_timeline()
    S.append(slide(
        'The path at a glance',
        '%d days from the issue to the merge, then three more months of consequences' % DAYS_TO_MERGE,
        md('%d pull requests by %d authors. %d were merged. Each of the %d closed ones was replaced by a different design, not by a fix.' % (
            len(P), len(AUTHORS), N_MERGED, N_CLOSED)),
        card('Issue and pull requests, by the dates they were open', tl,
             legend=lg(BLUE, 'merged') + lg(SLATE, 'closed without merging'), tbl=tl_tbl)))

    # 4 ---------------------------------------------------------------- attempt 1
    a1_left = (
        '<div class="stack"><div class="col grow"><div class="ch">What the draft did</div>'
        + code('create view system.user_query_log as\nselect * from system.query_log\n⟦prewhere⟧ user = currentUser()')
        + '<ul>'
        '<li>%s</li><li>%s</li><li>%s</li></ul></div>%s</div>'
    ) % (
        md('A `UserQueryLog` class derived from `SystemLog`, with its own `<user_query_log>` section in `config.xml`: partitioning, flush interval, buffer sizes.'),
        md('Its `getStorage` parses the statement above, creates a `StorageView`, starts it and attaches it to the `system` database. A new `SystemLog::isView` skips `prepareTable`.'),
        md('The side-channel question is answered the way the issue suggested, with `PREWHERE`. The code carries its own doubt: `// TODO: Is this correct?`'),
        tile('What stayed from this attempt', 'It is not a log',
             'Nothing is buffered or flushed. The feature is a way to read a table that already exists.', 'txt flat'),
    )
    a1_right = (
        '<div class="stack fill">'
        + quote('We really only need a view on top of the existing `system.query_log` table. Maybe I can recommend an alternative way to implement this: '
                'check how the views in `INFORMATION_SCHEMA` are defined […] do something similar for `system.user_query_log` […] '
                'add hooks in programs/server/Server.cpp […] and programs/local/LocalServer.cpp […] so that the view is created at program startup',
                'rschu1ze', '2026-03-09', 'after the server did not survive the new config section')
        + '<div class="col"><div class="ch">What changed</div><ul>'
        '<li>%s</li><li>%s</li><li>%s</li></ul></div></div>'
    ) % (
        md('The same day the branch is rewritten in one commit, titled `Attempt #2`: an `ATTACH VIEW user_query_log` next to the `INFORMATION_SCHEMA` views.'),
        md('The view has three columns, `hostname`, `current_database` and `query`: “enough for testing”.'),
        md('It stays a draft, and is closed on 2026-04-03. The design question it raised, **a view attached at startup**, is where the next attempt begins.'),
    )
    S.append(slide(
        'Attempt 1 · 2026-03-05 · %s (draft)' % pr_link(98863),
        'First idea: a system log that happens to be a view',
        md('The table was built inside the machinery that writes `system.query_log`, `system.trace_log` and the other logs: the nearest thing with “query log” in its name.'),
        '<div class="grid g2">%s%s</div>' % (a1_left, a1_right)))

    # 5 ---------------------------------------------------------------- attempt 2, day one
    a2_left = (
        '<div class="col grow"><div class="ch">The design on the first day</div>'
        + code('CREATE VIEW system.user_query_log\nDEFINER = default SQL SECURITY DEFINER AS\nSELECT * FROM system.query_log\nPREWHERE user = currentUser()')
        + '<ul><li>%s</li><li>%s</li></ul>'
        '<div class="daylog"><div><span>09:40</span>%s</div><div><span>12:44</span>%s</div></div></div>'
    ) % (
        md('Attached at startup, like the `INFORMATION_SCHEMA` views. Enabled by default; `query_log.enable_user_query_log` turns it off.'),
        md('Every user gets `SELECT` on it implicitly, next to `system.one` and `system.functions`.'),
        md('first commit, 170 lines: the view, the config switch, a test, the docs'),
        md('second commit, with the implicit grant: “Introduce a security barrier mode that prevents view inlining and outer filter pushdown, and exposes barrier view columns without wrappers.”'),
    )
    a2_right = (
        '<div class="stack">'
        + quote('`system.query_log.user` is `LowCardinality(String)`. After the view applies `PREWHERE user = currentUser()`, the resulting rows are filtered correctly, '
                'but the `LowCardinality` dictionary may still contain values from the original block, including other users. If an outer predicate such as '
                '`throwIf(user != currentUser())` is evaluated or partially evaluated against that dictionary representation, it can observe those filtered-out dictionary values and throw.',
                'Yue Ni (niyue)', '2026-05-09', 'a comment on the pull request\'s own code', kind='author')
        + tile('The first lesson of the feature', 'Filtering rows is not enough',
               'A filtered block still carries the names of other users in its dictionary, and an expression of the caller can be run over the dictionary alone.', 'txt')
        + '</div>'
    )
    S.append(slide(
        'Attempt 2 · 2026-05-09 · %s' % pr_link(104462),
        'Second idea: a view attached at startup, with a “security barrier”',
        md('Yue Ni\'s pull request had the feature working, tested and documented in its first commit. Three hours later, in the second commit, it needed a new kind of view.'),
        '<div class="grid g2">%s%s</div>' % (a2_left, a2_right)))

    # 6 ---------------------------------------------------------------- findings chart
    fc, fc_tbl = chart_findings()
    S.append(slide(
        'Attempt 2 · 2026-05-09 → 2026-07-27',
        'Then the review found one more hole, again and again, for eleven weeks',
        md('%d findings of the automated review, by theme. Almost every one was answered with one more guard; %d only asked to repair documentation that an earlier fix had left stale.' % (N_FINDINGS, N_DOCS - 1)),
        card('Findings of the automated review on #104462 · hover or focus a dot for the finding and the fix', fc, tbl=fc_tbl,
             note='The first finding asked to support a custom `query_log` database. The last one pointed out that the server does not honour that setting at all. '
                  'And the eager table creation removed on 2026-05-10 came back on 2026-07-27 as the fix for `UNKNOWN_TABLE`.')))

    # 7 ---------------------------------------------------------------- the review
    rev = [
        ('`LowCardinality` is removed from every exposed column type', 'docs/…/user_query_log.md', 'Why?'),
        ('Implicit `SELECT` for every user; `SQL SECURITY NONE`', 'src/Access/ContextAccess.cpp',
         'Why don\'t we require an explicit grant? […] At least an explicit grant will allow us not to give access to this table, as the queries can be resource-intensive.\n\n'
         'Also, why do we use SQL_SECURITY NONE instead of DEFINER? As the view is created by the server, it should be equivalent, shouldn\'t it?'),
        ('`isSecurityBarrier`, `allowsViewInlining` on every `StorageView`', 'src/Storages/StorageView.h', 'What/why?'),
        ('`bool security_barrier;`', 'src/Storages/StorageView.h', 'Why do we have all those complications?'),
        ('`readImpl` rejects `additional_result_filter` for barrier views', 'src/Storages/StorageView.cpp', 'Why?'),
        ('`additional_table_filters` is stripped from the inner context of barrier views', 'src/Storages/StorageView.cpp',
         'I\'m sure we should approach it differently. For example, all SQL SECURITY (other than INVOKER) views can\'t use `additional_table_filters`.'),
    ]
    rev_rows = ''.join(
        '<div class="rv"><div class="rv-l"><div>%s</div><span>%s</span></div><div class="rv-r">%s</div></div>' % (
            md(what), esc(where), ''.join('<p>%s</p>' % md(p) for p in said.split('\n\n')))
        for what, where, said in rev)
    S.append(slide(
        'The turning point · 2026-07-12, 01:46–01:53 UTC · %s' % pr_link(104462),
        '“Why do we have all those complications?”',
        md('After two months and 35 commits the pull request touched %d source files, %d of them in the shared engine: views, the planner, the analyzer, the interpreters, the database layer. Six comments from Alexey Milovidov, in seven minutes:' % (
            code_stats(104462)['files'], P[104462]['by_where']['shared']['files'])),
        '<div class="rvs"><div class="rv head"><div class="rv-l">What the pull request had grown</div><div class="rv-r">The comment</div></div>%s</div>'
        '<div class="strip"><b>12 hours later</b>, at 14:01 UTC the same day, %s opens with the sentence “This is a simplified implementation of #104462.”</div>' % (rev_rows, pr_link(110156))))

    # 8 ---------------------------------------------------------------- why: the plan
    def node(kind, title, sub=''):
        tagname = {'caller': 'caller', 'view': 'view', 'store': 'storage', 'sys': 'server'}[kind]
        return '<div class="node %s"><span class="nt">%s</span><div>%s</div>%s</div>' % (kind, tagname, md(title), ('<small>%s</small>' % md(sub)) if sub else '')

    arrow = '<div class="arr-d" aria-hidden="true">↑</div>'
    def ul(items):
        return '<ul>%s</ul>' % ''.join('<li>%s</li>' % md(i) for i in items)

    left_plan = (
        '<div class="plan"><div class="ph">A view: its subquery is spliced into the caller\'s plan</div>'
        '<div class="plan-b"><div class="pcol">'
        + node('caller', 'Filter: `throwIf(query LIKE \'%secret%\')`', 'written by the caller')
        + '<div class="arr-d merge" aria-hidden="true">⇅ merged and reordered by the optimizer</div>' + node('view', 'Filter: `user = currentUser()`', 'the view\'s own filter')
        + arrow + node('store', 'ReadFromMergeTree: `system.query_log`', 'rows of every user')
        + '</div><div class="pside"><div class="pch">What can reach the rows before the view\'s filter decides</div>'
        + ul([
            'filter push-down and filter merging: the two filters become one, `and(inner, outer)`',
            'which side of `and` runs first depends on `short_circuit_function_evaluation`, a setting of the caller',
            '`PREWHERE` and index analysis on the source',
            '`additional_table_filters`, `additional_result_filter`',
            '`LowCardinality` dictionaries of the source blocks',
        ])
        + '</div></div></div>'
    )
    right_plan = (
        '<div class="plan"><div class="ph">A table engine: it hands over finished rows</div>'
        '<div class="plan-b"><div class="pcol">'
        + node('caller', 'Filter: `throwIf(query LIKE \'%secret%\')`', 'written by the caller')
        + '<div class="arr-d" aria-hidden="true">↑ finished rows only</div>'
        + '<div class="sealed"><span class="nt">ReadFromUserQueryLog · opaque</span>'
        + node('sys', 'Convert: drop `LowCardinality`')
        + arrow + node('sys', 'Filter: initiating user = caller')
        + arrow + node('store', 'Read: the query log table')
        + '</div></div><div class="pside"><div class="pch">Why nothing crosses the line</div>'
        + ul([
            'the inner pipeline is built by its own interpreter, under an internal context, before the outer plan is optimized',
            'the caller\'s settings are replayed into it, except the two that inject expressions',
            'the optimizer of the outer query sees a source, not a plan',
        ])
        + '</div></div></div>'
    )
    S.append(slide(
        'Why the complications were not accidental',
        'A view is part of the caller\'s query plan. A table is not.',
        md('After analysis nothing is left of a view but its subquery, so every optimization and every expression-injecting setting has to be told, one by one, not to cross its filter.'),
        '<div class="grid g2 plans">%s%s</div>' % (left_plan, right_plan)))

    # 9 ---------------------------------------------------------------- attempt 3
    cmp_rows = [
        ('Outer `WHERE`, view inlining', 'banned in both analyzers', 'nothing to ban: the read is opaque'),
        ('`additional_table_filters`', 'stripped from the inner context', 'never applied to the inner query'),
        ('`additional_result_filter`', 'rejected, in three places', 'allowed: it runs above the user filter'),
        ('`LowCardinality` dictionaries', 'column types rewritten in `StorageView`', 'a converting cast ends the inner pipeline'),
        ('The name `system.user_query_log`', 'guards in `CREATE`, `RENAME`, attach, catalog', 'a system table: the generic rules apply'),
        ('Reading before the first flush', '`UNKNOWN_TABLE`', 'an empty result'),
        ('Whose rights the read uses', '`DEFINER = default`, then `NONE`', 'an internal context without a user'),
    ]
    cmp_tbl = ('<table class="cmp"><thead><tr><th>Concern</th><th>Attempt 2 · a view with a barrier</th><th>Attempt 3 · a table engine</th></tr></thead><tbody>%s</tbody></table>'
               % ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (md(a), md(b), md(c)) for a, b, c in cmp_rows))
    S.append(slide(
        'Attempt 3 · 2026-07-12 · %s' % pr_link(110156),
        'Third idea: not a view at all — a system table that runs its own query',
        md('`StorageSystemUserQueryLog` resolves the configured log table at query time, runs one internal `SELECT` over it, and gives the result to the outer plan as a finished source.'),
        '<div class="grid g-32">'
        '<div class="card flatp">%s</div>'
        '<div class="stack">%s%s%s</div></div>' % (
            cmp_tbl,
            tile('The first commit', '195 lines<small>in 4 source files</small>', 'against about 340 lines in 15 source files of the view at that moment', 'sm'),
            tile('Changes to `StorageView`, `Planner`, `QueryAnalyzer`, the interpreters, the database layer', '0 lines', '', 'sm'),
            quote('This makes the barrier structural instead of defending each channel separately.', 'Pull request description', '2026-07-12', kind='author', cls='tight'))))

    # 10 ---------------------------------------------------------------- not straightforward
    log = [
        ('07-12', 'The implicit grant is unconditional, but the name is special only while the feature is on', 'Grant tied to the same switch', ''),
        ('07-12', 'The fresh context ignores the caller\'s settings and query hash: quotas land under hash `0`, `max_threads` limits are bypassed', 'Settings replayed, except the two that inject expressions', ''),
        ('07-12', '`clickhouse-local` never sets the switch: `ACCESS_DENIED`', 'Mirrored in `LocalServer`', ''),
        ('07-12', 'The alias columns of the query log are missing (`ProfileEvents.Names`, …)', 'Carried over', ''),
        ('07-13', '`query_log.database = foo` slips past the name-collision check', 'Check the table name alone', ''),
        ('07-14', 'No predicate reaches the log: every lookup by every user is a full scan', 'Vetted predicate pushdown', 'design'),
        ('07-15', 'A `Distributed` query log: full access exists on this server only', 'Remote backends refused; docs and built-in help say so', 'contract'),
        ('07-18', '`lessOrEqual` in the allow-list; the function is called `lessOrEquals`', '`<=` and `>=` are pushed at last', ''),
        ('07-18', '`--only-system-tables`: no running logger does not mean no table', 'Table resolved from the config', ''),
        ('07-25', '…and that revives a stale table after `<query_log>` is removed', 'Only when the section is configured', ''),
        ('07-26', 'From CI: `EXPLAIN ANALYZE` trips `chassert(clock)`, inner processors belong to no step', 'Accounted to the read step', ''),
        ('08-01', 'Blocker: the pushdown is an oracle through `read_rows`', '“This is expected but unavoidable.”', 'accepted'),
    ]
    tagname = {'design': 'design change', 'contract': 'narrower contract', 'accepted': 'accepted'}
    log_rows = ''.join(
        '<div class="lr %s"><span class="ld">%s</span><div class="lf">%s</div><div class="lx">%s%s</div></div>' % (
            tg, d, md(f), ('<span class="tg">%s</span>' % tagname[tg]) if tg else '', md(x))
        for d, f, x, tg in log)
    S.append(slide(
        'Attempt 3 · 2026-07-12 → 2026-08-02 · %s' % pr_link(110156),
        '“It\'s not as straightforward as I expected, but all good.”',
        md('Alexey Milovidov\'s review of the pull request, 2026-07-31. The simple version took %d commits and %d review threads of its own. The barrier held from the first commit; the review found everything around it.' % (
            P[110156]['commits'], P[110156]['threads_total'])),
        '<div class="grid g-log"><div class="card flatp"><div class="lr head"><span class="ld">2026</span><div class="lf">Finding of the automated review or CI</div><div class="lx">What was done</div></div>%s</div>'
        '<div class="stack">%s%s</div></div>' % (
            log_rows,
            tile('`StorageSystemUserQueryLog.cpp`', '131 → 435<small>lines</small>', 'from the first commit to the merge; the pushdown alone is a net 226', 'sm'),
            tile('Source files touched', '%d<small>against %d</small>' % (code_stats(110156)['files'], code_stats(104462)['files']),
                 'and none of them in the shared engine', 'sm'))))

    # 11 ---------------------------------------------------------------- pushdown
    cols13 = ['event_date', 'event_time', 'event_time_microseconds', 'query_start_time', 'query_start_time_microseconds', 'query_id', 'initial_query_id',
              'type', 'query_kind', 'is_initial_query', 'user', 'initial_user', 'current_database']
    fn13 = ['and', 'or', 'not', '=', '!=', '<', '<=', '>', '>=', 'LIKE', 'NOT LIKE', 'ILIKE', 'NOT ILIKE']
    S.append(slide(
        'A design change inside attempt 3 · 2026-07-14',
        'A perfect barrier is a full scan: letting the safe predicates through',
        md('The first version put nothing but the user filter into the internal query. Looking up one `query_id` from today read the whole retained log.'),
        '<div class="grid g2">'
        '<div class="stack">%s<div class="col grow"><div class="ch">The rule</div><ul><li>%s</li><li>%s</li><li>%s</li></ul></div></div>'
        '<div class="col"><div class="ch">The allow-list: 13 columns, 13 functions</div>'
        '<div class="chipsm">%s</div><div class="chipsm fn">%s</div>'
        '<ul><li>%s</li><li>%s</li><li>%s</li></ul></div></div>'
        '<div class="strip warn">%s</div>' % (
            quote('Because `SELECT` on this table is implicit for every user, this turns routine self-service queries into an unprivileged full-scan path over `system.query_log`. '
                  'We should preserve the opaque barrier for unsafe expressions, but still push a vetted subset of safe predicates […] into the inner query',
                  'clickhouse-gh', '2026-07-14', kind='bot'),
            md('**Push only what cannot fail on a row.** A comparison of a column with a constant never throws, so it cannot report on rows the caller will not see. `throwIf`, arithmetic, a `LIKE` pattern taken from a cell can.'),
            md('Constants are computed by the outer query and inlined as values: `today()` becomes a date; a subquery or `dictGet` is never executed with full access.'),
            md('The outer filter stays in place and is applied again. `LIMIT` goes inside only when there is no `WHERE`.'),
            ''.join('<code>%s</code>' % c for c in cols13),
            ''.join('<code>%s</code>' % esc(c) for c in fn13),
            md('The read becomes a `SourceStepWithFilter`: the optimizer offers it the outer filter, and the step picks the conjuncts it trusts.'),
            md('A partition predicate now reads zero rows: `event_date > today() + 1` prunes every part.'),
            md('`query`, `exception`, `Settings`, `ProfileEvents` are not on the list: their values never take part in the inner query.'),
            md('**Four days with a typo.** The list said `lessOrEqual`; the function is `lessOrEquals`, so `<=` and `>=` were silently not pushed. An allow-list fails closed: the typo cost speed, not secrecy.'))))

    # 12 ---------------------------------------------------------------- the last blocker
    S.append(slide(
        'The last blocker · 2026-08-01 → 2026-08-02',
        'The pushdown itself is an oracle, and that was accepted',
        md('Every pushed predicate narrows the scan before the user filter, so the number of rows a query reads depends on rows the caller cannot see — and `read_rows` of that query is in the caller\'s own log.'),
        '<div class="grid g-23b">'
        '<div class="stack fill">%s%s</div>'
        '<div class="stack">%s'
        '<div class="grid g2 tight2"><div class="col"><div class="ch">What the decision accepts</div><ul><li>%s</li></ul></div>'
        '<div class="col"><div class="ch">What it does not</div><ul><li>%s</li><li>%s</li></ul></div></div>'
        '<div class="strip">%s</div></div></div>' % (
            quote('A user can run a probe such as `SELECT count() FROM system.user_query_log WHERE query_id = \'victim-id\'`, then inspect that probe query\'s own `read_rows` / runtime '
                  'via their next `system.user_query_log` lookup […] The safest fix is to stop pushing outer predicates into the inner query and keep them above the opaque `ReadFromPreparedSource` barrier.',
                  'clickhouse-gh', '2026-08-01', 'verdict: changes requested', kind='bot'),
            quote('I don\'t think the current allow-list can make this safe: even “harmless” columns like `query_id`, `user`, `initial_user`, `current_database`, or `event_date` '
                  'leak whether matching foreign rows exist once their effect is observable through `read_rows` / runtime.',
                  'clickhouse-gh', '2026-08-01', 'the review thread on the same line', kind='bot'),
            '<div class="q human big"><p>This is expected but unavoidable.</p><div class="by"><span class="tag human">Reply</span><b>Alexey Milovidov</b><span>2026-08-02, 15:39 UTC</span>'
            '<span class="wh">merged 34 minutes later</span></div></div>',
            md('From its own `read_rows` or timing, a caller can learn **whether rows matching a predicate over the 13 columns exist**: that a query id is real, that a user was active on a date.'),
            md('Any expression over the query text, the settings or the exceptions of other users.'),
            md('Any expression that can throw on a row.'),
            md('**The alternative on the table** was the first version again: no leak through statistics, and a full scan of the query log for every lookup by every user.'))))

    # 13 ---------------------------------------------------------------- what merged
    S.append(slide(
        '2026-08-02 · ClickHouse 26.8 · %s' % pr_link(110156),
        'What merged: a table engine, one internal query, and a short allow-list',
        md('The whole feature is this statement, built as text for every read, parsed, and run under a context that the caller cannot influence.'),
        '<div class="grid g-23">'
        '<div class="stack">%s<div class="strip credit">%s</div></div>'
        '<div class="col"><div class="ch">Properties</div><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul></div></div>' % (
            code('SELECT <the columns the caller asked for>\n'
                 'FROM system.query_log                   -- the configured query log table\n'
                 'WHERE if(initial_user != \'\', initial_user, user) = ⟦\'<caller>\'⟧\n'
                 '  AND (<vetted conjuncts of the caller\'s WHERE>)\n'
                 'LIMIT n                                 -- only if the caller has no WHERE\n'
                 '\n'
                 '-- then: cast to the declared columns, LowCardinality removed\n'
                 '-- then: handed to the outer plan as one source step', 'big'),
            md('**Credit.** The changelog entry reads: “The original implementation and the idea belong to Yue Ni (@niyue), #104462.” '
               'The integration test for distributed queries is taken from that pull request, and so are the `initial_user` filter and the `LowCardinality` finding.'),
            md('No grant is needed: `SELECT` is implicit while `query_log.enable_user_query_log` is on, which is the default.'),
            md('The caller needs no access to `system.query_log`, and gets none.'),
            md('Before the first flush, and when no query log is configured, the table is empty rather than an error.'),
            md('`SHOW CREATE TABLE` shows `ENGINE = SystemUserQueryLog`; `CREATE`, `RENAME` and `DROP` are refused as for any system table.'),
            md('A query log that delegates to another server, such as `Distributed`, is refused with `BAD_ARGUMENTS`.'),
            md('`clickhouse-local`: the table always exists; it is empty unless a query log is configured.'))))

    # 14 ---------------------------------------------------------------- where the code went
    wc, wc_tbl, wc_legend = chart_where()
    S.append(slide(
        'Attempt 2 against attempt 3',
        '“Simplified” did not mean smaller. It meant contained.',
        md('The merged version has more code than the one it replaced. The difference is where the code lives, and who has to know about the feature afterwards.'),
        '<div class="stack">%s<div class="grid g3 tiles-s">%s%s%s</div></div>' % (
            card('Lines of code added, by where they live (tests and docs excluded)', wc, legend=wc_legend, tbl=wc_tbl),
            tile('Shared engine files that know about the feature', '%d → 0' % P[104462]['by_where']['shared']['files'],
                 '`StorageView`, `Planner`, `QueryAnalyzer`, `InterpreterCreateQuery`, `InterpreterRenameQuery`, `DatabaseCatalog`, `DatabaseOnDisk`, …', 'sm'),
            tile('New concepts in the codebase', '2 → 0', '“security barrier views” and “reserved table names”', 'sm'),
            tile('Days in review', '%d → %d' % (pr_days(104462), pr_days(110156)), '%d and %d review threads' % (P[104462]['threads_total'], P[110156]['threads_total']), 'sm'))))

    # 15 ---------------------------------------------------------------- epilogue 1: generalization
    passes = ['filter push-down', 'filter merging', 'expression merging', 'filter into JOIN condition', 'PREWHERE', 'primary key analysis', 'read in order',
              'top-K', 'top-K through JOIN', 'JOIN runtime filters', 'LIMIT push-down', 'projections', 'vector search', 'volume-reducing functions']
    S.append(slide(
        'Epilogue 1 · 2026-08-01 · %s' % pr_link(112847),
        'If the built-in view leaked, so does every view a user builds the same way',
        md('The comment of 2026-07-12 — “all SQL SECURITY (other than INVOKER) views” — became a pull request of its own, the day before the table was merged.'),
        '<div class="grid g2">'
        '<div class="stack">%s%s</div>'
        '<div class="stack"><div class="col grow"><div class="ch">The first fix: a flag on every plan step</div>'
        '<ul><li>%s</li></ul><div class="chipsm pass">%s</div><ul><li>%s</li></ul></div>'
        '<div class="grid g3 tiles-s">%s%s%s</div></div></div>' % (
            code('CREATE VIEW user_query_log\n  DEFINER = default SQL SECURITY DEFINER\nAS SELECT * FROM system.query_log\n   WHERE user = currentUser();\nGRANT SELECT ON user_query_log TO alice;\n\n'
                 '-- as alice, who has no grant on system.query_log\nSELECT event_time FROM user_query_log\nWHERE ⟦throwIf(query LIKE \'%some probe%\', \'DISCLOSED\')⟧;\n-- DB::Exception: DISCLOSED ... While executing MergeTreeSelect\n\n'
                 '-- an exception message carries the value itself\nSELECT * FROM v_secrets\nWHERE ⟦if(owner = \'alice\', 1, toUInt8(secret))⟧ = 1;\n-- DB::Exception: Cannot parse string \'TOP-SECRET-BOB-42\' as UInt8'),
            quote('I wonder which other cases we should cover with a security barrier beyond rows being filtered', 'Algunenano', '2026-08-04', kind='human', cls='tight'),
            md('`IQueryPlanStep` gets `security_barrier`; every step of a view that can drop rows is marked; every optimization that moves something down the plan has to look for the mark. The passes that had to learn it:'),
            ''.join('<code>%s</code>' % esc(c) for c in passes),
            md('Fencing expressions was not enough. Index analysis reaches the source by another route and skips granules by the values of hidden rows, so `read_rows` tells the caller whether such a row exists: ten more walks to fence.'),
            tile('Commits', n(P[112847]['commits']), 'in %d days' % pr_days(112847), 'sm'),
            tile('Code', '+%s' % n(code_stats(112847)['add']), 'lines in %d files' % code_stats(112847)['files'], 'sm'),
            tile('Tests', '+%s' % n(P[112847]['by_kind']['tests']['add']), 'lines; not merged', 'sm'))))

    # 16 ---------------------------------------------------------------- epilogue 1b: sealed step
    pc, pc_tbl, pc_legend = chart_pair()
    S.append(slide(
        'Epilogue 1 · 2026-09-25 · %s' % pr_link(122330),
        'The same comment, one level up: do not teach every optimization — hide the plan',
        md('A flag is allow-by-default: each pass must remember to check it. During one merge of `master`, a reworked walk in `updateQueryConditionCache` dropped the check, and it had to be put back by hand.'),
        '<div class="grid g-23b">'
        '<div class="stack fill">%s%s%s</div>'
        '%s</div>' % (
            quote('I believe there could be a better fix. If we just wrap a view with `SQL SECURITY` into a special read step, it would not be transparent to all optimizations, which would resolve the issue. '
                  'We could explicitly list these steps among the optimizations that are safe to perform (for example, limit pushdown), and this should be better and safer than explicitly checking in all other optimizations',
                  'vdimir', '2026-09-25', 'changes requested on #112847'),
            quote('Checks look fragile, especially the AST one, since the query may be more complex. Why not just consider all views with sql security sealed?', 'vdimir', '2026-09-28',
                  'kept as is: a column-restricting wrapper would become a full scan', cls='tight'),
            quote('No, it is not for backport. A security hardening for a scenario that ought to be secure, but was not guaranteed.', 'Alexey Milovidov', '2026-10-01', cls='tight'),
            card('Two fixes for the same leak', pc, legend=pc_legend, tbl=pc_tbl,
                 note='Each row has its own scale. `ReadFromSealedViewStep` was merged on 2026-10-01, in 26.10. A view that is a plain projection of a table hides no rows and stays transparent, so it keeps its push-down.'))))

    # 17 ---------------------------------------------------------------- epilogue 2: whose rows
    steps = [
        ('2025-06-25', 'the issue', 'user = currentUser()', 'The obvious reading of “my queries”.'),
        ('2026-06-20', 'attempt 2', 'if(initial_user != \'\',\n   initial_user, user)\n  = currentUser()',
         'On a shard a distributed query is logged under the user of the cluster, often `default`. The caller could not see those rows, and `default` could see everyone\'s.'),
        ('2026-08-02', '26.8', 'if(initial_user != \'\',\n   initial_user, user)\n  = \'<caller>\'',
         'The same predicate, but the name is a literal taken from the client info, and the query runs without a user.'),
        ('2026-11-18', '26.11', '… = \'<caller>\'\n  AND is_initial_query = 1',
         'Bodies of `DEFINER` views are now logged as child rows that carry the caller\'s `initial_user` and list what the view reads. A forwarded name is trusted only if it is the authenticated one. Shard rows are hidden again: backward incompatible.'),
    ]
    step_rows = ''.join('<div class="st"><div class="st-d"><b>%s</b><span>%s</span></div><div class="st-b">%s<p>%s</p></div></div>' % (
        d, esc(w), code(c), md(why)) for d, w, c, why in steps)
    S.append(slide(
        'Epilogue 2 · 2026-10-16 → 2026-11-18 · %s, %s' % (pr_link(126334), pr_link(130654)),
        '“My queries” was defined four times',
        md('Once the views were sealed, the query log itself became the next channel: what a `DEFINER` view reads on behalf of the caller must be logged somewhere, and the caller reads the log.'),
        '<div class="grid g-32b"><div class="sts">%s</div>'
        '<div class="stack fill">%s%s%s</div></div>' % (
            step_rows,
            quote('The option and the `query_access_info_is_hidden` column exist only because the body\'s access info is merged into the caller\'s `query_log` row. '
                  'Once merged, something must mark the row, and the marker drags in the reader filters, the `NULL` handling and the option that ships the fix disabled.\n\n'
                  'Instead, log the body […] as a child row, like distributed execution already does',
                  'vdimir', '2026-11-10', 'on #126334'),
            quote('2 is the right path to me', 'pufit', '2026-11-17', 'the author of `SQL SECURITY`, asked to choose between the marker and the child rows', cls='tight'),
            '<div class="strip"><div>%s</div></div>' % md('**Same shape again.** A marker column with a reader filter and a default-off option is a list of checks. A child row uses columns that already mean exactly this.'))))

    # 18 ---------------------------------------------------------------- the pattern
    pat = [
        ('1', 'A `SystemLog` subclass with a view inside', 'A view attached at startup', 'rschu1ze', '2026-03-09',
         'We really only need a view on top of the existing `system.query_log` table.'),
        ('2', 'A view with a `security_barrier` flag and a reserved name', 'A table engine with an opaque read', 'Alexey Milovidov', '2026-07-12',
         'Why do we have all those complications?'),
        ('3', 'A `security_barrier` flag on every plan step', 'One sealed plan step', 'vdimir', '2026-09-25',
         'If we just wrap a view with `SQL SECURITY` into a special read step, it would not be transparent to all optimizations'),
        ('4', 'A marker column, reader filters and a server option', 'Child rows in `system.query_log`', 'vdimir', '2026-11-10',
         'The option and the […] column exist only because the body\'s access info is merged into the caller\'s `query_log` row.'),
    ]
    pat_rows = ''.join(
        '<div class="pr"><span class="pn">%s</span><div class="pa">%s</div><div class="arr-r" aria-hidden="true">→</div><div class="pb">%s</div>'
        '<div class="pq"><p>“%s”</p><span><b>%s</b> · %s</span></div></div>' % (i, md(a), md(b), md(q), esc(who), when)
        for i, a, b, who, when, q in pat)
    S.append(slide(
        'What repeated',
        'Four reimplementations, one pattern',
        md('Each time, a design that defended the boundary check by check was replaced by one where the boundary is a structure. And each time the push came from a person asking why.'),
        '<div class="prs"><div class="pr head"><span></span><div class="pa">Replaced</div><span></span><div class="pb">By</div><div class="pq">The comment that did it</div></div>%s</div>'
        '<div class="grid g3 takes">'
        '<div class="col"><div class="ch">Deny by default</div><p>%s</p></div>'
        '<div class="col"><div class="ch">Every opening is an allow-list with a named cost</div><p>%s</p></div>'
        '<div class="col"><div class="ch">Two kinds of review</div><p>%s</p></div></div>' % (
            pat_rows,
            md('A list of checks has to be re-verified on every merge of `master`. A step the optimizer cannot see into does not.'),
            md('The pushdown: 13 columns, 13 functions, constants only. The cost has a name too: `read_rows`.'),
            md('%d threads of the automated review on the two feature pull requests found holes and got them fixed. The changes of direction above came from four human comments.' % (
                P[104462]['threads'].get('clickhouse-gh[bot]', 0) + P[110156]['threads'].get('clickhouse-gh[bot]', 0))))))

    # 19 ---------------------------------------------------------------- today
    links = [
        (issue_link(82539), 'the issue', '2025-06-25'),
        (pr_link(98863), 'attempt 1, a view inside a system log', 'closed'),
        (pr_link(104462), 'attempt 2, a view with a security barrier', 'closed'),
        (pr_link(110156), 'attempt 3, the table engine', '26.8'),
        (pr_link(112847), 'a barrier flag on plan steps', 'closed'),
        (pr_link(122330), 'the sealed view step', '26.10'),
        (pr_link(126334), 'a marker column in the query log', 'closed'),
        (pr_link(130654), 'child rows in the query log', '26.11'),
    ]
    link_rows = ''.join('<div class="lk"><span class="lkn">%s</span><span class="lkt">%s</span><span class="lkv">%s</span></div>' % (a, esc(b), esc(c)) for a, b, c in links)
    S.append(slide(
        'Where it is today',
        'Three releases, one small table',
        md('The warmup task shipped as a table that every user can read without a grant, and left behind a rule for every view that hides rows.'),
        '<div class="grid g-23">'
        '<div class="stack">'
        '<div class="grid g3 tiles-s">%s%s%s</div>%s</div>'
        '<div class="col"><div class="ch">The trail</div><div class="lks">%s</div></div></div>' % (
            tile('26.8', '<code>user_query_log</code>', 'every user reads their own query log, with no grant and no access to `system.query_log`', 'sm ver'),
            tile('26.10', 'Sealed views', '`SQL SECURITY DEFINER` and `NONE` views that can hide rows are read through one opaque step', 'sm ver'),
            tile('26.11', 'Top-level rows', 'what runs under a definer is logged as child rows, and stays out of the caller\'s log', 'sm ver'),
            code('SELECT event_time, query_duration_ms, read_rows, query\n'
                 'FROM system.user_query_log\n'
                 'WHERE event_date >= yesterday()     -- pushed down: prunes partitions\n'
                 '  AND type = \'QueryFinish\'           -- pushed down\n'
                 '  AND query ILIKE \'%join%\'           -- stays above the barrier\n'
                 'ORDER BY event_time DESC\n'
                 'LIMIT 10', 'big'),
            link_rows)))
    return S


# ---------------------------------------------------------------- page

CSS = r"""
:root{--bg:#1f1f1c;--plane:#151515;--card:#282828;--stroke:#323232;--stroke2:#414141;--text:#ffffff;--title:#f9f9f9;--muted:#b3b6bd;--dim:#808080;--accent:#faff69;--blue:#437EEF;--orange:#F55A00}
*{box-sizing:border-box}
html{background:var(--plane);scroll-snap-type:y mandatory;color-scheme:dark;scrollbar-width:none;overflow-x:hidden}html::-webkit-scrollbar{display:none}
body{margin:0;color:var(--text);font-family:Inter,"SF Pro Display",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Oxygen,Ubuntu,Cantarell,"Helvetica Neue",sans-serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.slide{height:100vh;display:grid;place-items:center;scroll-snap-align:start;scroll-snap-stop:always;overflow:hidden}
.frame{--u:calc(min(100vw,177.7778vh)/80);font-size:var(--u);width:calc(var(--u)*80);height:calc(var(--u)*45);background:var(--bg);position:relative;overflow:hidden;display:flex;flex-direction:column;padding:2.2em 3.5em 2.9em}
.bar{position:absolute;left:0;top:0;height:.19em;background:var(--accent)}
code{font-family:Inconsolata,Consolas,"SFMono-Regular",Menlo,monospace;font-size:1.04em;color:#e9e9e9;overflow-wrap:anywhere}
h1 code,.eyebrow code,.chip code{white-space:nowrap}
a{color:var(--accent);text-decoration:none}a:hover{color:#feffc2;text-decoration:underline}
p{margin:0}ul{margin:0;padding:0;list-style:none}
.eyebrow{font-size:.72em;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);display:flex;align-items:center;gap:.7em}
.eyebrow a{color:var(--muted);text-decoration:underline;text-decoration-color:var(--stroke2);text-underline-offset:.2em}.eyebrow a:hover{color:var(--accent)}
.eyebrow::before{content:"";width:.6em;height:.6em;background:var(--accent);flex:none}
h1{font-size:1.92em;line-height:1.16;font-weight:600;letter-spacing:-.018em;color:var(--title);margin:.4em 0 .3em}
h1 code{font-size:.96em;font-weight:500;color:var(--title)}
.sub{font-size:.92em;color:var(--muted);line-height:1.45;margin:0;max-width:70em}
.sub code{color:#dfdfdf}
.body{flex:1;min-height:0;margin-top:1em;display:flex;flex-direction:column;gap:.7em}
.body>.card,.body>.grid,.body>.stack{flex:1;min-height:0}
.foot{position:absolute;left:3.5em;right:3.5em;bottom:.95em;display:flex;justify-content:space-between;align-items:center;font-size:.7em;color:var(--dim)}
.foot .l{display:flex;align-items:center;gap:.7em}.foot code{color:var(--dim)}
.logo{height:1.15em;width:auto;fill:var(--accent)}
.foot .r{display:flex;align-items:center;gap:.5em;font-variant-numeric:tabular-nums}
.nav{all:unset;cursor:pointer;width:1.9em;height:1.9em;display:grid;place-items:center;border:1px solid var(--stroke2);border-radius:.3em;color:var(--muted);font-size:1em;line-height:1}
.nav:hover{background:var(--stroke);color:var(--text)}.nav:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.grid{display:grid;gap:.9em;align-items:stretch;min-height:0}
.g2{grid-template-columns:1fr 1fr}.g3{grid-template-columns:repeat(3,1fr)}
.g-ask{grid-template-columns:1.12fr 1fr}.g-23{grid-template-columns:1.5fr 1fr}.g-32{grid-template-columns:2.05fr 1fr}.g-23b{grid-template-columns:1fr 1.12fr}.g-log{grid-template-columns:3.6fr 1fr}.g-32b{grid-template-columns:1.42fr 1fr}
.stack{display:flex;flex-direction:column;gap:.9em;min-height:0;min-width:0}
.stack>.grow,.grid>.grow{flex:1}
.stack.fill>*{flex:1 1 auto}.stack.fill>.q{justify-content:center}.stack.fill>.strip{display:flex;flex-direction:column;justify-content:center}
.card{background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.8em 1.1em .85em;display:flex;flex-direction:column;min-height:0;min-width:0}
.card.flatp{padding:.35em .9em .5em}.card.flatp>table{height:100%}
.stack>.card{flex:1}
.card-h{display:flex;align-items:center;gap:1.2em;margin-bottom:.5em;min-height:1.5em}
.card-t{font-size:.8em;font-weight:600;color:var(--title);flex:1}
.card-b{position:relative;flex:1;min-height:0;display:flex;align-items:center;justify-content:center}
.card-b>svg{width:100%;height:100%;max-height:100%;display:block}
.card-n{font-size:.76em;color:var(--muted);margin-top:.6em;line-height:1.45}.card-n code{color:#dfdfdf}
.lg{display:inline-flex;align-items:center;gap:.5em;font-size:.74em;color:var(--muted);white-space:nowrap}
.sw{width:.78em;height:.78em;border-radius:.16em;display:inline-block;flex:none}
.tbl-btn{all:unset;cursor:pointer;font-size:.68em;font-weight:500;color:var(--muted);border:1px solid var(--stroke2);border-radius:.35em;padding:.22em .75em;line-height:1.4}
.tbl-btn:hover{background:var(--stroke);color:var(--text)}.tbl-btn:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.tbl{display:none;position:absolute;inset:0;overflow:auto;overscroll-behavior:contain;background:var(--card)}
.show-tbl .tbl{display:block}.show-tbl .card-b>svg{visibility:hidden}
table{border-collapse:collapse;width:100%;font-size:.72em}
th{position:sticky;top:0;background:var(--card);color:var(--muted);font-weight:500;text-align:left;padding:.45em .8em;border-bottom:1px solid var(--stroke2);white-space:nowrap}
td{padding:.38em .8em;border-bottom:1px solid var(--stroke);color:var(--text);vertical-align:top;line-height:1.4}
.tbl td:first-child{white-space:nowrap;font-variant-numeric:tabular-nums}
.num{text-align:right;font-variant-numeric:tabular-nums}
table.cmp{font-size:.8em}table.cmp th{padding:.6em .8em;font-size:.92em}table.cmp td{padding:.56em .8em;color:var(--muted);line-height:1.35;vertical-align:middle}
table.cmp td:first-child{color:var(--title);font-weight:500;width:27%}table.cmp td:nth-child(2){width:35%}table.cmp td:last-child{color:var(--text)}
table.cmp tr:last-child td{border-bottom:none}table.cmp th:last-child{color:var(--accent)}
.tile{background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:1.1em 1.3em;display:flex;flex-direction:column;gap:.45em;min-height:0;justify-content:center}
.tile .k{font-size:.8em;color:var(--muted);font-weight:500;line-height:1.35}
.tile .v{font-size:2.3em;font-weight:600;letter-spacing:-.025em;line-height:1.08;color:var(--title);display:flex;align-items:baseline;gap:.28em;flex-wrap:wrap}
.tile .v small{font-size:.38em;font-weight:500;color:var(--muted);letter-spacing:0}
.tile .v code{font-size:.8em;font-weight:500;letter-spacing:-.02em}
.tile .d{font-size:.8em;color:var(--muted);line-height:1.45}.tile .d:empty{display:none}
.tile .d code,.tile .k code{color:#dfdfdf}
.tile.sm{padding:.8em 1.05em;gap:.3em}.tile.sm .v{font-size:1.7em}.tile.sm .d{font-size:.76em}.tile.sm .k{font-size:.76em}
.tile.txt .v{font-size:1.45em;letter-spacing:-.015em}.stack>.tile.flat{flex:none}
.tile.ver{justify-content:flex-start}.tile.ver .k{color:var(--accent);font-weight:600;letter-spacing:.06em}.tile.ver .v{font-size:1.25em;letter-spacing:-.01em}.tile.ver .v code{font-size:.95em}
.stack>.tile{flex:1}.tiles-s{flex:none}
/* title slide */
.title-wrap{flex:1;display:flex;flex-direction:column;justify-content:center;max-width:60em}
h1.big{font-size:3.5em;line-height:1.1;letter-spacing:-.03em;font-weight:700;margin:.5em 0 .45em}
h1.big code{font-weight:600;letter-spacing:-.02em}
.lead{font-size:1.2em;line-height:1.5;color:var(--muted);margin:0;max-width:44em}
.chips{display:flex;gap:1em;margin-top:2.4em}
.chip{display:flex;align-items:center;gap:.7em;border:1px solid var(--stroke);background:var(--card);border-radius:.3em;padding:.7em 1em;font-size:.86em}
.chip b{font-weight:600}.chip code{color:var(--muted)}.chip code a{color:var(--muted)}.chip code a:hover{color:var(--accent)}
.hint{font-size:.78em;color:var(--dim);margin-top:2.2em}.hint b{font-weight:500;color:var(--muted);border:1px solid var(--stroke2);border-radius:.35em;padding:.1em .5em}
/* quotes */
.q{background:var(--card);border:1px solid var(--stroke);border-left:.24em solid var(--accent);border-radius:.3em;padding:.85em 1.1em .8em;display:flex;flex-direction:column;gap:.55em;min-width:0}
.q.bot{border-left-color:var(--blue)}.q.author{border-left-color:var(--stroke2)}
.q p{font-size:.86em;line-height:1.5;color:var(--text)}
.q p code{color:#fff}
.q .by{font-size:.7em;color:var(--muted);display:flex;gap:.7em;align-items:center;flex-wrap:wrap;margin-top:.15em;line-height:1.4}
.q .by b{color:var(--title);font-weight:600}.q .by .wh{color:var(--dim)}.q .by .wh code{color:var(--muted)}.q .by .wh a{color:var(--muted)}
.tag{font-size:.86em;font-weight:600;letter-spacing:.07em;text-transform:uppercase;border-radius:.25em;padding:.12em .5em;border:1px solid var(--stroke2);color:var(--muted)}
.tag.human{color:#151515;background:var(--accent);border-color:var(--accent)}.tag.bot{color:#fff;background:#2b57b6;border-color:#2b57b6}
.q.tight{padding:.65em 1em .6em;gap:.4em}
.q.big{justify-content:center;padding:1.1em 1.3em}.q.big p{font-size:1.7em;font-weight:600;letter-spacing:-.02em;line-height:1.2;color:var(--title)}
.q mark{background:none;color:var(--accent);border-bottom:1px solid rgba(250,255,105,.55);padding-bottom:.04em}.q mark code{color:var(--accent)}
.q mark.ok{color:#fff;border-bottom-color:#6a6a6a}
.q .dimq{font-size:.7em;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--dim);margin-top:.5em}
.q.grow{justify-content:center;padding:1.2em 1.4em}.q.grow p{font-size:1em;line-height:1.55}.q.grow .by{margin-top:.8em}
.lbl{border:1px solid var(--stroke2);border-radius:1em;padding:.08em .6em;font-weight:500!important;color:var(--text)!important;white-space:nowrap}
/* columns and lists */
.col{background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.95em 1.2em 1em;min-width:0;display:flex;flex-direction:column;gap:.75em}
.ch{font-size:.72em;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--accent)}
.col ul{display:flex;flex-direction:column;gap:.65em}
.col li,.col>p{font-size:.82em;color:var(--muted);line-height:1.5}
.col li{padding-left:1em;position:relative}
.col li::before{content:"";position:absolute;left:0;top:.6em;width:.34em;height:.34em;background:var(--stroke2)}
.col li b,.col p b,.strip b{color:var(--text);font-weight:600}
.col li code,.col p code{color:#e3e3e3}
.strip{flex:none;background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.7em 1.1em;font-size:.82em;color:var(--muted);line-height:1.5}
.strip code{color:#e3e3e3}.strip a{font-weight:600}
.strip.warn{border-left:.24em solid var(--orange)}.strip.credit{border-left:.24em solid var(--stroke2)}
pre.code{margin:0;background:var(--plane);border:1px solid var(--stroke);border-radius:.3em;padding:.8em 1em;font-family:Inconsolata,Consolas,"SFMono-Regular",Menlo,monospace;font-size:.84em;line-height:1.5;color:#e6e6e6;white-space:pre;overflow:hidden}
pre.code .cm{color:#7d7d7d}pre.code mark{background:rgba(250,255,105,.13);color:var(--accent);border-radius:.15em;padding:.05em .2em;margin:0 -.2em}
.stack>pre.code{flex:1}
pre.code .cin{display:block}
pre.code.big{font-size:.98em;line-height:1.75;padding:1.2em 1.5em;display:flex;flex-direction:column;justify-content:center}
/* the ask */
.fates{display:flex;flex-direction:column;flex:1;justify-content:space-between}
.fate{display:grid;grid-template-columns:10.5em 1fr;gap:1em;align-items:baseline;padding:.62em 0;border-bottom:1px solid var(--stroke)}
.fate:last-child{border-bottom:none}
.fate .was{font-size:.84em;color:var(--accent);text-decoration:line-through;text-decoration-color:rgba(250,255,105,.45)}.fate .was code{color:var(--accent)}
.fate.ok .was{text-decoration:none;color:var(--text)}
.fate .now{font-size:.82em;color:var(--text);line-height:1.45}.fate .now span{display:block;font-size:.86em;color:var(--dim);font-variant-numeric:tabular-nums;margin-top:.1em}
.fnote{font-size:.78em;color:var(--muted);line-height:1.5;border-top:1px solid var(--stroke2);padding-top:.75em}
/* day log */
.daylog{margin-top:auto;display:flex;flex-direction:column;gap:.45em;border-top:1px solid var(--stroke2);padding-top:.75em}
.daylog div{font-size:.78em;color:var(--muted);line-height:1.45;display:grid;grid-template-columns:3.6em 1fr}
.daylog span{font-family:Inconsolata,Consolas,monospace;color:var(--text);font-size:1.06em}
/* the review */
.rvs{flex:1;min-height:0;display:flex;flex-direction:column;background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.2em 1.1em .3em}
.rv{flex:1;display:grid;grid-template-columns:1fr 1.25fr;gap:1.6em;align-items:center;border-bottom:1px solid var(--stroke);padding:.4em 0}
.rv:last-child{border-bottom:none}
.rv.head{flex:none;font-size:.7em;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);padding:.75em 0 .6em;border-bottom-color:var(--stroke2)}
.rv.head .rv-r{border:none;padding:0;font-size:1em;color:var(--accent);font-weight:600}
.rv-l div{font-size:.82em;color:var(--muted);line-height:1.4}.rv-l div code{color:#e3e3e3}
.rv-l span{font-family:Inconsolata,Consolas,monospace;font-size:.72em;color:var(--dim)}
.rv.head .rv-l{font-size:1em}
.rv-r{border-left:.2em solid var(--accent);padding:.1em 0 .1em 1em;display:flex;flex-direction:column;gap:.35em}
.rv-r p{font-size:.86em;line-height:1.42;color:var(--text);font-weight:500}
/* plans */
.plans{align-items:stretch}
.plan{background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.9em 1.1em 1em;display:flex;flex-direction:column;gap:.8em;min-width:0}
.ph{font-size:.86em;font-weight:600;color:var(--title)}
.plan-b{flex:1;display:grid;grid-template-columns:1.12fr 1fr;gap:1.2em;align-items:center}
.pcol{display:flex;flex-direction:column;align-items:stretch}
.node{position:relative;border:1px solid var(--stroke2);border-radius:.3em;padding:.95em .8em .6em;background:var(--bg)}
.node div{font-size:.78em;color:var(--text);line-height:1.35}.node div code{font-size:1em}
.node small{display:block;font-size:.68em;color:var(--dim);margin-top:.15em}
.nt{position:absolute;top:-.62em;left:.7em;font-size:.6em;font-weight:600;letter-spacing:.08em;text-transform:uppercase;background:var(--card);padding:0 .5em;color:var(--muted);border-radius:.2em}
.node.caller{border-color:var(--orange)}.node.caller .nt{color:#ff9457}
.node.view{border-color:var(--blue)}.node.view .nt{color:#8fb2f5}
.node.sys{border-color:var(--blue)}.node.sys .nt{color:#8fb2f5}
.arr-d{text-align:center;color:var(--dim);font-size:.72em;line-height:1.5;padding:.45em 0 .95em}.arr-d.merge{color:#ff9457}
.sealed{position:relative;border:2px solid var(--accent);border-radius:.4em;padding:1.15em .7em .7em;display:flex;flex-direction:column;background:rgba(250,255,105,.03)}
.sealed>.nt{color:var(--accent);top:-.7em;white-space:nowrap}
.sealed .node{padding:.8em .8em .5em}
.pside{display:flex;flex-direction:column;gap:.6em}
.pch{font-size:.7em;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--accent);line-height:1.4}
.pside ul{display:flex;flex-direction:column;gap:.55em}
.pside li{font-size:.78em;color:var(--muted);line-height:1.45;padding-left:1em;position:relative}
.pside li::before{content:"";position:absolute;left:0;top:.58em;width:.34em;height:.34em;background:var(--stroke2)}
.pside li code{color:#e3e3e3}
/* log */
.lr{flex:1;display:grid;grid-template-columns:3.2em 1.28fr 1fr;gap:1em;align-items:center;border-bottom:1px solid var(--stroke);padding:.2em 0}
.lr:last-child{border-bottom:none}
.lr.head{flex:none;font-size:.68em;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);padding:.6em 0 .5em;border-bottom-color:var(--stroke2)}
.lr.head .lf,.lr.head .lx,.lr.head .ld{font-size:1em;color:var(--muted)}
.ld{font-family:Inconsolata,Consolas,monospace;font-size:.8em;color:var(--dim)}
.lf{font-size:.76em;color:var(--muted);line-height:1.35}.lf code{color:#e3e3e3}
.lx{font-size:.76em;color:var(--text);line-height:1.35}
.tg{display:inline-block;font-size:.8em;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#151515;background:var(--accent);border-radius:.25em;padding:.05em .45em;margin-right:.6em;vertical-align:.08em}
.lr.contract .tg{background:none;color:var(--accent);border:1px solid var(--accent)}
.lr.design .lf,.lr.accepted .lf,.lr.contract .lf{color:var(--text)}
/* chips */
.chipsm{display:flex;flex-wrap:wrap;gap:.4em}
.chipsm code{font-size:.78em;border:1px solid var(--stroke2);border-radius:.25em;padding:.12em .5em;color:var(--text);white-space:nowrap;background:var(--bg)}
.chipsm.fn code{color:var(--muted)}
.chipsm.pass code{font-family:inherit;font-size:.72em;color:var(--muted)}
.tight2{gap:.9em;flex:1}.tight2 .col{padding:.8em 1em}
/* steps */
.sts{background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.3em 1.1em;display:flex;flex-direction:column;min-height:0}
.st{flex:1;display:grid;grid-template-columns:6.2em 1fr;gap:1.2em;align-items:center;border-bottom:1px solid var(--stroke);padding:.45em 0}
.st:last-child{border-bottom:none}
.st-d b{display:block;font-family:Inconsolata,Consolas,monospace;font-size:.86em;font-weight:500;color:var(--text)}
.st-d span{font-size:.7em;color:var(--accent);font-weight:600;letter-spacing:.06em;text-transform:uppercase}
.st-b{display:grid;grid-template-columns:1fr 1.25fr;gap:1.1em;align-items:center}
.st-b pre.code{font-size:.76em;padding:.55em .8em;line-height:1.4}
.st-b p{font-size:.74em;color:var(--muted);line-height:1.42}.st-b p code{color:#e3e3e3}
/* the pattern */
.prs{flex:1.5;min-height:0;display:flex;flex-direction:column;background:var(--card);border:1px solid var(--stroke);border-radius:.3em;padding:.2em 1.1em .3em}
.pr{flex:1;display:grid;grid-template-columns:1.6em 1fr 1.2em .85fr 1.75fr;gap:1em;align-items:center;border-bottom:1px solid var(--stroke);padding:.35em 0}
.pr:last-child{border-bottom:none}
.pr.head{flex:none;font-size:.68em;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);padding:.7em 0 .55em;border-bottom-color:var(--stroke2)}
.pr.head .pa,.pr.head .pb,.pr.head .pq{font-size:1em;color:var(--muted);font-weight:600;border:none;padding:0;text-decoration:none}
.pr.head .pb{color:var(--accent)}
.pn{font-size:.72em;font-weight:700;color:#151515;background:var(--accent);width:1.7em;height:1.7em;border-radius:.3em;display:grid;place-items:center}
.pa{font-size:.8em;color:var(--muted);line-height:1.4}.pa code{color:#cfcfcf}
.pb{font-size:.8em;color:var(--text);font-weight:500;line-height:1.4}
.arr-r{color:var(--dim);text-align:center}
.pq{border-left:.2em solid var(--accent);padding-left:1em}
.pq p{font-size:.8em;line-height:1.4;color:var(--text)}
.pq span{font-size:.68em;color:var(--dim)}.pq span b{color:var(--muted);font-weight:600}
.takes{flex:1}.takes .col{gap:.5em;justify-content:center}.takes .col p{font-size:.8em}
/* links */
.lks{display:flex;flex-direction:column;flex:1;justify-content:space-between}
.lk{display:grid;grid-template-columns:4.6em 1fr auto;gap:.8em;align-items:baseline;padding:.42em 0;border-bottom:1px solid var(--stroke);font-size:.8em}
.lk:last-child{border-bottom:none}
.lkn{font-family:Inconsolata,Consolas,monospace;font-size:1.06em}.lkt{color:var(--muted)}.lkv{color:var(--dim);font-variant-numeric:tabular-nums;font-size:.92em}
/* svg */
svg text{font-family:inherit}
.ax{font-size:11.5px;fill:var(--muted);font-variant-numeric:tabular-nums}
.lb{font-size:12.5px;fill:var(--muted)}
.lbs{font-size:11px;fill:var(--dim)}
.lbd{font-size:11px;fill:#c9ccd2;paint-order:stroke;stroke:#282828;stroke-width:4px;stroke-linejoin:round}
.gh{font-size:12.5px;fill:var(--title);font-weight:600}
.grp{font-size:9.5px;fill:var(--accent);font-weight:600;letter-spacing:.09em}
.ann{font-size:11.5px;fill:var(--accent);font-weight:600}
.vl{font-size:12.5px;fill:var(--text);font-weight:600;font-variant-numeric:tabular-nums}
.vl .lbs{font-weight:400}
.monos{font-family:Inconsolata,Consolas,"SFMono-Regular",Menlo,monospace;font-size:13px;fill:var(--text)}
line.grid{stroke:#383838;stroke-width:1}line.gridm{stroke:#2f2f2f;stroke-width:1}
line.base{stroke:#555;stroke-width:1}
line.rule{stroke:var(--accent);stroke-width:1.5}
.rowbg{fill:#fff;opacity:0}
.row:hover .rowbg,.row:focus-visible .rowbg{opacity:.05}
.row:focus,.pt:focus{outline:none}
.pt:hover .pm,.pt:focus-visible .pm{stroke:#fff}
#tip{position:fixed;z-index:10;pointer-events:none;background:#151515;border:1px solid var(--stroke2);border-radius:6px;padding:8px 10px;font-size:max(11px,calc(min(100vw,177.7778vh)/80*.74));line-height:1.45;box-shadow:0 6px 24px rgba(0,0,0,.5);max-width:30em}
#tip .tt{color:var(--muted);margin-bottom:3px;font-family:Inconsolata,Consolas,monospace;font-size:1.05em}
#tip .tr{display:flex;align-items:baseline;gap:7px}
#tip .tk{width:9px;height:9px;border-radius:2px;flex:none}
#tip b{font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;white-space:nowrap}#tip b:empty{display:none}
#tip span{color:var(--muted)}
@media print{html{scroll-snap-type:none}.slide{break-after:page}.nav,.tbl-btn{display:none}}
@page{size:1280px 720px;margin:0}
"""

JS = r"""
(function(){
  var SITE=__SITE__,FOOT=__FOOT__;
  var slides=[].slice.call(document.querySelectorAll('.slide'));
  function cur(){return Math.max(0,Math.min(slides.length-1,Math.round(window.scrollY/window.innerHeight)));}
  function go(i){i=Math.max(0,Math.min(slides.length-1,i));window.scrollTo(0,slides[i].offsetTop);}
  /* The footer is built here and not written into the page, so that its text is not indexed for every slide. */
  slides.forEach(function(s,i){
    var f=document.createElement('div');f.className='foot';
    f.innerHTML='<div class="l">'+FOOT+'</div><div class="r"><button class="nav" type="button" data-go="-1" aria-label="Previous slide">\u2039</button>'+
      '<span>'+(i+1)+' / '+slides.length+'</span><button class="nav" type="button" data-go="1" aria-label="Next slide">\u203a</button></div>';
    s.querySelector('.frame').appendChild(f);
  });
  /* Deep links: "#7" opens slide 7, and the address follows the slide on screen. */
  function hashIndex(){var m=/^#(\d+)$/.exec(location.hash);if(!m)return -1;var i=parseInt(m[1],10)-1;return(i>=0&&i<slides.length)?i:-1;}
  if(SITE){
    if(hashIndex()>0)go(hashIndex());
    window.addEventListener('hashchange',function(){var i=hashIndex();if(i>=0&&i!==cur())go(i);});
    var hashTimer=0;
    window.addEventListener('scroll',function(){
      clearTimeout(hashTimer);
      hashTimer=setTimeout(function(){
        var want=cur()?'#'+(cur()+1):'';
        if(location.hash!==want)history.replaceState(null,'',location.pathname+location.search+want);
      },150);
    },{passive:true});
  }
  document.addEventListener('keydown',function(e){
    if(e.altKey||e.ctrlKey||e.metaKey)return;
    var k=e.key,tag=(e.target.tagName||'').toUpperCase(),act=(tag==='BUTTON'||tag==='A');
    if(k==='ArrowRight'||k==='ArrowDown'||k==='PageDown'||(k===' '&&!act&&!e.shiftKey)){go(cur()+1);e.preventDefault();}
    else if(k==='ArrowLeft'||k==='ArrowUp'||k==='PageUp'||(k===' '&&!act&&e.shiftKey)){go(cur()-1);e.preventDefault();}
    else if(k==='Home'){go(0);e.preventDefault();}
    else if(k==='End'){go(slides.length-1);e.preventDefault();}
  });
  document.addEventListener('click',function(e){
    tipEl.hidden=true;
    var b=e.target.closest&&e.target.closest('.nav');
    if(b){go(cur()+parseInt(b.getAttribute('data-go'),10));return;}
    var t=e.target.closest&&e.target.closest('.tbl-btn');
    if(t){var c=t.closest('.card'),on=c.classList.toggle('show-tbl');t.setAttribute('aria-pressed',on?'true':'false');t.textContent=on?'Chart':'Table';}
  });
  var wheelLock=0,wheelAcc=0,wheelLast=0;
  window.addEventListener('wheel',function(e){
    if(e.ctrlKey)return;
    if(e.target.closest&&e.target.closest('.show-tbl .tbl'))return;
    e.preventDefault();
    var now=Date.now();
    if(now-wheelLast>250)wheelAcc=0;
    wheelLast=now;
    if(now<wheelLock)return;
    wheelAcc+=e.deltaY;
    if(Math.abs(wheelAcc)<24)return;
    go(cur()+(wheelAcc>0?1:-1));
    wheelAcc=0;wheelLock=now+650;
  },{passive:false});
  var tipEl=document.getElementById('tip');
  function show(el,x,y){
    var d;try{d=JSON.parse(el.getAttribute('data-tip'));}catch(err){return;}
    tipEl.textContent='';
    var t=document.createElement('div');t.className='tt';t.textContent=d.t;tipEl.appendChild(t);
    (d.r||[]).forEach(function(r){
      var row=document.createElement('div');row.className='tr';
      var k=document.createElement('i');k.className='tk';if(r[2])k.style.background=r[2];else k.style.visibility='hidden';
      var v=document.createElement('b');v.textContent=r[1];
      var l=document.createElement('span');l.textContent=r[0];
      row.appendChild(k);row.appendChild(v);row.appendChild(l);tipEl.appendChild(row);
    });
    tipEl.hidden=false;
    var w=tipEl.offsetWidth,h=tipEl.offsetHeight,left=x+14,top=y+16;
    if(left+w>window.innerWidth-8)left=x-w-14;
    if(top+h>window.innerHeight-8)top=y-h-14;
    tipEl.style.left=Math.max(8,left)+'px';tipEl.style.top=Math.max(8,top)+'px';
  }
  document.addEventListener('pointermove',function(e){
    var el=e.target.closest&&e.target.closest('[data-tip]');
    if(el)show(el,e.clientX,e.clientY);else tipEl.hidden=true;
  });
  document.addEventListener('pointerleave',function(){tipEl.hidden=true;});
  document.addEventListener('focusin',function(e){
    var el=e.target.closest&&e.target.closest('[data-tip]');
    if(el){var r=el.getBoundingClientRect();show(el,r.left+r.width/2,r.top+r.height/2);}
  });
  document.addEventListener('focusout',function(){tipEl.hidden=true;});
  window.addEventListener('scroll',function(){tipEl.hidden=true;},{passive:true});
})();
"""


FONT_FACES = """
@font-face{font-family:Inter;font-style:normal;font-weight:400 700;font-display:swap;src:url(fonts/inter-latin.woff2) format("woff2")}
@font-face{font-family:Inconsolata;font-style:normal;font-weight:400 600;font-display:swap;src:url(fonts/inconsolata-latin.woff2) format("woff2")}
"""

PREVIEW_CSS = """
.slide:not(:nth-of-type(1)){display:none}
.frame{--u:calc(100vw/56);width:100vw;height:100vh}
.hint,.foot .r,.bar,.chip:last-child{display:none}
"""

TITLE = 'A long path to system.user_query_log'

# Opening tags of block-level pieces: a line break before each of them changes nothing on screen
# (none of them occurs inside a code block or inside running text) and keeps the page editable by hand.
BLOCK_RE = re.compile(r'(?=<(?:section|div|ul|li|table|thead|tbody|tr|pre|svg|g|h1|p|button)\b)')


def render(only=None, site=False, preview=False):
    slides = build_slides()
    total = len(slides)
    head = ['<!DOCTYPE html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            '<title>%s</title>' % TITLE]
    if site:
        head += ['<meta property="og:image" content="pictures/preview.jpg">',
                 '<meta property="og:title" content="%s">' % TITLE,
                 '<meta property="og:type" content="website">',
                 '<meta name="twitter:card" content="summary_large_image">',
                 '<meta name="twitter:image" content="pictures/preview.jpg">']
    else:
        head += ['<link rel="preconnect" href="https://fonts.googleapis.com">',
                 '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
                 '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&amp;family=Inconsolata:wght@400;500;600&amp;display=swap" rel="stylesheet">']
    css = (FONT_FACES if site else '\n') + CSS.lstrip('\n')
    if preview:
        css += PREVIEW_CSS.lstrip('\n')
    elif only:
        css += '.slide:not(:nth-of-type(%d)){display:none}\n' % only
    head += ['<style>' + css + '</style>', '</head>', '<body>']
    body = []
    for i, s in enumerate(slides):
        num = i + 1
        part = ['<section class="slide" aria-label="Slide %d of %d"><div class="frame">' % (num, total),
                '<div class="bar" style="width:%.2f%%"></div>' % (100.0 * num / total)]
        if s.get('title_slide'):
            part.append(s['body'])
        else:
            part.append('<div class="eyebrow"><span>%s</span></div><h1>%s</h1><p class="sub">%s</p>' % (s['eyebrow'], md_title(s['title']), s['sub']))
            part.append('<div class="body">%s</div>' % s['body'])
        part.append('</div></section>')
        body.append(BLOCK_RE.sub('\n', ''.join(part)).lstrip('\n'))
    foot = LOGO + '<span>A long path to <code>system.user_query_log</code></span>'
    js = JS.replace('__SITE__', 'true' if site else 'false').replace('__FOOT__', json.dumps(foot))
    tail = ['<div id="tip" role="tooltip" hidden></div>', '<script>' + js + '</script>', '</body>', '</html>', '']
    return '\n'.join(head + ['\n\n'.join(body)] + tail), total


def md_title(s):
    return md(s)


if __name__ == '__main__':
    args = sys.argv[1:]
    dst = args[0]
    only = int(args[args.index('--only') + 1]) if '--only' in args else None
    doc, total = render(only, site='--site' in args, preview='--preview' in args)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(doc)
    print(total, 'slides,', len(doc), 'bytes')
