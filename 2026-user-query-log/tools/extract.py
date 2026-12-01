#!/usr/bin/env python3
"""Reduces the GitHub API dumps (pulls/N, pulls/N/files, pulls/N/comments, issues/N) to data/prs.json.

Usage: extract.py DUMP_DIR OUT.json
"""
import collections
import json
import os
import sys

src, dst = sys.argv[1], sys.argv[2]
PRS = [98863, 104462, 110156, 112847, 122330, 126334, 130654]

SHARED_PREFIXES = ('src/Storages/StorageView', 'src/Planner/', 'src/Analyzer/', 'src/Interpreters/', 'src/Databases/', 'src/Processors/')


def load(name):
    with open(os.path.join(src, name)) as f:
        return json.load(f)


def kind(path):
    if path.startswith(('src/', 'programs/', 'base/')):
        return 'tests' if '/tests/' in path else 'code'
    if path.startswith('tests/'):
        return 'tests'
    if path.startswith('docs/'):
        return 'docs'
    return 'other'


def where(path):
    if 'StorageSystemUserQueryLog' in path:
        return 'own'
    if path.startswith(SHARED_PREFIXES):
        return 'shared'
    return 'wiring'


out = {'prs': {}}
issue = load('issue_82539.json')
out['issue'] = {'number': issue['number'], 'title': issue['title'], 'author': issue['user']['login'],
                'created_at': issue['created_at'], 'closed_at': issue['closed_at']}
for pr in PRS:
    p = load('pr_%d.json' % pr)
    files = load('pr_%d_files.json' % pr)
    by_kind = collections.defaultdict(lambda: {'add': 0, 'del': 0, 'files': 0})
    by_where = collections.defaultdict(lambda: {'add': 0, 'files': 0})
    code_files = []
    for f in files:
        k = kind(f['filename'])
        by_kind[k]['add'] += f['additions']
        by_kind[k]['del'] += f['deletions']
        by_kind[k]['files'] += 1
        if k == 'code':
            w = where(f['filename'])
            by_where[w]['add'] += f['additions']
            by_where[w]['files'] += 1
            code_files.append([f['filename'], f['additions'], f['deletions'], w])
    rc = load('pr_%d_review_comments.json' % pr)
    threads = collections.Counter(c['user']['login'] for c in rc if not c.get('in_reply_to_id'))
    out['prs'][str(pr)] = {
        'number': pr, 'title': p['title'], 'author': p['user']['login'],
        'created_at': p['created_at'], 'closed_at': p['closed_at'], 'merged_at': p['merged_at'],
        'additions': p['additions'], 'deletions': p['deletions'], 'changed_files': p['changed_files'], 'commits': p['commits'],
        'by_kind': by_kind, 'by_where': by_where, 'code_files': sorted(code_files, key=lambda x: -x[1]),
        'review_comments': len(rc), 'threads': dict(threads), 'threads_total': sum(threads.values()),
    }
with open(dst, 'w') as f:
    json.dump(out, f, indent=1, sort_keys=True)
print('written', dst)
