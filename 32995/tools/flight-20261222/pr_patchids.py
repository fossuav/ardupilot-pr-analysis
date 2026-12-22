#!/usr/bin/env python3
"""For each PR head, which of its commits a branch carries, by git patch-id --stable.

usage: pr_patchids.py BRANCH BASE PR=HEAD [PR=HEAD ...]
BASE is the upstream master the branch sits on; each PR's own commits are
merge-base(HEAD, upstream/master)..HEAD.
"""
import subprocess
import sys


def git(*args, inp=None):
    return subprocess.run(['git', *args], input=inp, capture_output=True, text=True, check=True).stdout


def patch_ids(rev_range):
    revs = git('rev-list', '--reverse', '--no-merges', rev_range).split()
    out = []
    for r in revs:
        pid = git('patch-id', '--stable', inp=git('show', r)).split()
        out.append((r, pid[0] if pid else None, git('log', '-1', '--format=%s', r).strip()))
    return out


def main():
    branch, base = sys.argv[1], sys.argv[2]
    carried = {pid: r for r, pid, _ in patch_ids(f'{base}..{branch}')}
    for spec in sys.argv[3:]:
        pr, head = spec.split('=')
        mb = git('merge-base', head, 'upstream/master').strip()
        commits = patch_ids(f'{mb}..{head}')
        hit = sum(1 for _, pid, _ in commits if pid in carried)
        print(f'#{pr} head {head[:10]}: {hit} of {len(commits)} commits patch-identical on {branch}')
        for r, pid, subj in commits:
            mark = carried.get(pid)
            print(f'    {"=" if mark else "x"} {r[:10]} {"-> " + mark[:10] if mark else "          "}  {subj[:70]}')


if __name__ == '__main__':
    main()
