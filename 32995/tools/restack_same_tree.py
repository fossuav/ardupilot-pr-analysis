#!/usr/bin/env python3
"""Replay the commits OLD_BASE..TIP onto NEW_BASE when the two bases have the same
tree, as after a fold of #32995 that leaves its head's tree unchanged.

Each commit keeps its own tree, message, author, committer and dates, so only the
parent chain changes, nothing can conflict, and the result is the same on any
clone. Writes branch NEW_BRANCH and checks every new commit's tree against its
original.

usage: restack_same_tree.py REPO OLD_BASE NEW_BASE TIP NEW_BRANCH
"""
import os
import subprocess
import sys

repo, old_base, new_base, tip, new_branch = sys.argv[1:6]


def git(*args, env=None, inp=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run(['git', '-C', repo] + list(args), env=e, input=inp,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        sys.exit('git %s failed: %s' % (' '.join(args), p.stderr))
    return p.stdout


if git('rev-parse', old_base + '^{tree}') != git('rev-parse', new_base + '^{tree}'):
    sys.exit('the bases have different trees; this tool only restacks onto an identical tree')
if git('rev-list', '--merges', '--count', '%s..%s' % (old_base, tip)).strip() != '0':
    sys.exit('merge commits above the base; not handled')
old = git('rev-list', '--reverse', '%s..%s' % (old_base, tip)).split()
first_parent = git('rev-parse', old[0] + '^').strip()
if first_parent != git('rev-parse', old_base).strip():
    sys.exit('the first commit above the base is not its child')

parent = git('rev-parse', new_base).strip()
pairs = []
for sha in old:
    tree = git('rev-parse', sha + '^{tree}').strip()
    fmt = git('log', '-1', '--format=%an%x00%ae%x00%ad%x00%cn%x00%ce%x00%cd', '--date=raw', sha)
    an, ae, ad, cn, ce, cd = fmt.rstrip('\n').split('\x00')
    # the raw message: %B adds a newline, and commit-tree keeps it
    msg = git('cat-file', 'commit', sha).split('\n\n', 1)[1]
    env = dict(GIT_AUTHOR_NAME=an, GIT_AUTHOR_EMAIL=ae, GIT_AUTHOR_DATE=ad,
               GIT_COMMITTER_NAME=cn, GIT_COMMITTER_EMAIL=ce, GIT_COMMITTER_DATE=cd)
    parent = git('commit-tree', tree, '-p', parent, env=env, inp=msg).strip()
    pairs.append((sha, parent))
git('branch', new_branch, parent)

bad = [(o, n) for o, n in pairs
       if git('rev-parse', o + '^{tree}') != git('rev-parse', n + '^{tree}')
       or git('cat-file', 'commit', o).split('\n', 1)[1].split('\n', 1)[1]
       != git('cat-file', 'commit', n).split('\n', 1)[1].split('\n', 1)[1]]
print('%s: %d commits replayed onto %s, head %s' % (new_branch, len(pairs), new_base[:10], parent[:10]))
print('every tree, message, author and date identical' if not bad else 'MISMATCH: %s' % bad[:5])
