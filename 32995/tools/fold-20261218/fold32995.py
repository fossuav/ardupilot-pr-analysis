#!/usr/bin/env python3
"""#32995 fold of 2026-12-18: the two ChibiOS pin bumps into #1, and the PIO UART
echo window commit (#49) into #45, which it rewrites.

Every commit from #1 pins the last bump's ChibiOS; #45 to #48 carry #49's patch
(nothing in #46-#48 touches its files); #49 and the two bumps (#101, #102) go.
Trees are written through a scratch index and commits with commit-tree, keeping
each commit's author, committer and dates; #1 and #45 take msg1.new and
msg45.new. Then it checks the result: the head's tree identical to the old
head's, each commit's tree differing from its original only by the pin and, for
#45-#48, by exactly #49's patch.

usage: fold32995.py REPO OLD_HEAD BASE BRANCH
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PIN = '6809535eb3c224148bf74aad9820342c1fc09598'
FOLD_POS = 49           # the echo window commit
INTO_POS = 45           # the commit it rewrites
DROP = {FOLD_POS, 101, 102}
MSGS = {1: 'msg1.new', INTO_POS: 'msg45.new'}

repo, old_head, base, branch = sys.argv[1:5]


def git(*args, env=None, inp=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run(['git', '-C', repo] + list(args), env=e, input=inp,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        sys.exit('git %s failed: %s' % (' '.join(args), p.stderr))
    return p.stdout


old = git('rev-list', '--reverse', '%s..%s' % (base, old_head)).split()
assert len(old) == 102, len(old)
fold_sha = old[FOLD_POS - 1]
patch = git('diff', '--binary', fold_sha + '^', fold_sha)
fold_files = git('diff', '--name-only', fold_sha + '^', fold_sha).split()

idx = tempfile.NamedTemporaryFile(prefix='fold-index-', delete=False).name
ienv = {'GIT_INDEX_FILE': idx}
parent = git('rev-parse', base).strip()
new = []
for pos, sha in enumerate(old, 1):
    if pos in DROP:
        continue
    git('read-tree', sha + '^{tree}', env=ienv)
    if INTO_POS <= pos < FOLD_POS:
        git('apply', '--cached', '--whitespace=nowarn', env=ienv, inp=patch)
    git('update-index', '--cacheinfo', '160000,%s,modules/ChibiOS' % PIN, env=ienv)
    tree = git('write-tree', env=ienv).strip()
    fmt = git('log', '-1', '--format=%an%x00%ae%x00%ad%x00%cn%x00%ce%x00%cd', '--date=raw', sha)
    an, ae, ad, cn, ce, cd = fmt.rstrip('\n').split('\x00')
    if pos in MSGS:
        msg = open(os.path.join(HERE, MSGS[pos])).read().rstrip('\n') + '\n'
    else:
        # the raw message: %B adds a newline, and commit-tree keeps it
        msg = git('cat-file', 'commit', sha).split('\n\n', 1)[1]
    cenv = dict(ienv, GIT_AUTHOR_NAME=an, GIT_AUTHOR_EMAIL=ae, GIT_AUTHOR_DATE=ad,
                GIT_COMMITTER_NAME=cn, GIT_COMMITTER_EMAIL=ce, GIT_COMMITTER_DATE=cd)
    parent = git('commit-tree', tree, '-p', parent, env=cenv, inp=msg).strip()
    new.append((pos, sha, parent))
os.unlink(idx)
git('branch', branch, parent)

# checks
problems = []
if git('rev-parse', parent + '^{tree}').strip() != git('rev-parse', old_head + '^{tree}').strip():
    problems.append('head tree differs from %s' % old_head)
want = git('diff', fold_sha + '^', fold_sha, '--', *fold_files)
for pos, sha, nsha in new:
    names = set(git('diff', '--name-only', sha, nsha).split())
    expect = {'modules/ChibiOS'} | (set(fold_files) if INTO_POS <= pos < FOLD_POS else set())
    if names != expect:
        problems.append('#%d %s: changed %s, expected %s' % (pos, sha[:10], sorted(names), sorted(expect)))
    if pos not in MSGS and (git('cat-file', 'commit', sha).split('\n\n', 1)[1]
                            != git('cat-file', 'commit', nsha).split('\n\n', 1)[1]):
        problems.append('#%d: message differs from the original' % pos)
    if INTO_POS <= pos < FOLD_POS:
        got = git('diff', sha, nsha, '--', *fold_files)
        strip = lambda d: [l for l in d.splitlines() if not l.startswith('index ')]
        if strip(got) != strip(want):
            problems.append('#%d: the folded change is not exactly #%d\'s patch' % (pos, FOLD_POS))
with open(os.path.join(HERE, 'old.lst'), 'w') as f:
    f.write('\n'.join(old) + '\n')
with open(os.path.join(HERE, 'new.lst'), 'w') as f:
    f.write('\n'.join(n for _, _, n in new) + '\n')
print('%s: %d commits, head %s' % (branch, len(new), parent[:10]))
print('\n'.join(problems) if problems else 'checks passed: head tree identical, every commit differs only as intended')
