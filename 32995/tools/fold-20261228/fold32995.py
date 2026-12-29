#!/usr/bin/env python3
"""#32995 fold of 2026-12-28: 929798d38f, 143 commits, with the same tree.

FOLD maps an old position to the one it goes into. SPLIT folds one file of a
commit into each target. A commit older than its target is applied before it,
otherwise after. Commits are written with commit-tree, keeping author,
committer, dates and the raw message, except the messages in msgs/N.new.

usage: fold32995.py REPO BRANCH
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = '8463fe86f837d534fe2658b88d8fdb84dfa4fa14'
HEAD = '929798d38fef6bb7fb6e50e6bcd66d5161f869db'
FOLD = {95: 29, 96: 10, 97: 72, 106: 10, 110: 9, 111: 130, 112: 134, 113: 5, 116: 32,
        117: 58, 119: 8, 123: 134, 129: 118, 131: 134, 133: 29, 135: 122,
        137: 60, 138: 32,
        # Andy, 2026-12-28: log 63 flew DShot and RC on a PIO UART on this code with
        # nothing broken, which is enough for the silent ESC and PIO UART changes
        94: 8, 98: 8, 99: 8, 100: 8, 108: 8, 121: 8, 124: 8, 125: 8, 136: 8,
        120: 67, 126: 92, 127: 92, 132: 92}
HWDEF = 'libraries/AP_HAL_ChibiOS/hwdef/'
SPLIT = {115: [(27, HWDEF + 'Pico2/README.md'), (29, HWDEF + 'RPI_UAVFC/README.md')]}
repo, branch = sys.argv[1:3]


def git(*args, env=None, inp=None, check=True):
    p = subprocess.run(['git', '-C', repo] + list(args), env=dict(os.environ, **(env or {})),
                       input=inp, capture_output=True)
    if check and p.returncode != 0:
        sys.exit('git %s failed: %s' % (' '.join(args), p.stderr.decode()))
    return p.stdout.decode() if check else p


SIM = {k: 'fold' for k in ('GIT_AUTHOR_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_COMMITTER_NAME', 'GIT_COMMITTER_EMAIL')}
old = [None] + git('rev-list', '--reverse', BASE + '..' + HEAD).split()
assert len(old) == 144


def scratch(tree, parent):
    return git('commit-tree', tree, '-p', parent, '-m', 'scratch', env=SIM).strip()


def raw(sha):
    return git('cat-file', 'commit', sha).split('\n\n', 1)[1]


def files(a, b):
    return set(git('diff', '--name-only', a, b).split())


into = {}
for pos, target in FOLD.items():
    into.setdefault(target, []).append((pos, old[pos]))
tmp = tempfile.TemporaryDirectory()
for pos, parts in SPLIT.items():
    assert files(old[pos] + '^', old[pos]) == {p for _, p in parts}
    for target, path in parts:
        ienv = {'GIT_INDEX_FILE': os.path.join(tmp.name, 'index')}
        git('read-tree', old[pos] + '^', env=ienv)
        blob = git('rev-parse', old[pos] + ':' + path).strip()
        git('update-index', '--cacheinfo', '100644,%s,%s' % (blob, path), env=ienv)
        into.setdefault(target, []).append((pos, scratch(git('write-tree', env=ienv).strip(), old[pos] + '^')))

parent = BASE
new = []
pending = set()        # files of folds already in, whose originals are still ahead
problems = []
for pos in range(1, 144):
    if pos in FOLD or pos in SPLIT:
        continue
    src = sorted(into.get(pos, []))
    picks = [s for s in src if s[0] < pos] + [(pos, old[pos])] + [s for s in src if s[0] > pos]
    cur = parent
    for p, c in picks:
        r = git('merge-tree', '--write-tree', '--name-only', '--merge-base=' + c + '^', cur, c, check=False)
        if r.returncode != 0:
            sys.exit('conflict folding #%d into #%d: %s' % (p, pos, r.stdout.decode()))
        cur = scratch(r.stdout.decode().split()[0], cur)
    fmt = git('log', '-1', '--format=%an%x00%ae%x00%ad%x00%cn%x00%ce%x00%cd', '--date=raw', old[pos])
    keys = ['GIT_%s_%s' % (w, f) for w in ('AUTHOR', 'COMMITTER') for f in ('NAME', 'EMAIL', 'DATE')]
    msgfile = os.path.join(HERE, 'msgs', '%d.new' % pos)
    msg = open(msgfile).read() if os.path.exists(msgfile) else raw(old[pos])
    prev = parent
    parent = git('commit-tree', git('rev-parse', cur + '^{tree}').strip(), '-p', prev,
                 env=dict(zip(keys, fmt.rstrip('\n').split('\x00'))), inp=msg.encode()).strip()
    new.append((pos, parent))
    if raw(parent) != msg:
        problems.append('#%d: message differs' % pos)
    if git('log', '-1', '--format=%an%x00%ae%x00%ad%x00%cn%x00%ce%x00%cd', '--date=raw', parent) != fmt:
        problems.append('#%d: author, committer or date differs' % pos)
    # the tree may differ from the original's only in files of folds moved across this position
    moved = set()
    for t, items in into.items():
        for p, c in items:
            if min(p, t) <= pos < max(p, t):
                moved |= files(c + '^', c)
    extra = files(old[pos], parent) - moved
    if extra:
        problems.append('#%d: unexpected difference in %s' % (pos, sorted(extra)))
if git('rev-parse', parent + '^{tree}') != git('rev-parse', HEAD + '^{tree}'):
    problems.append('head tree differs')
with open(os.path.join(HERE, 'old_to_new.txt'), 'w') as f:
    done = dict(new)
    num = {p: i for i, (p, _) in enumerate(new, 1)}
    for pos in range(1, 144):
        ts = [pos] if pos in done else [FOLD[pos]] if pos in FOLD else [t for t, _ in SPLIT[pos]]
        f.write('%d %s %s\n' % (pos, old[pos][:10], ' '.join('%d %s' % (num[t], done[t][:10]) for t in sorted(set(ts)))))
with open(os.path.join(HERE, 'new.lst'), 'w') as f:
    f.write('\n'.join(s for _, s in new) + '\n')
if problems:
    sys.exit('\n'.join(problems))
git('branch', branch, parent)
print('%s: %d commits, head %s, all checks passed' % (branch, len(new), parent))
