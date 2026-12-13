#!/usr/bin/env python3
"""Build each commit of a branch for one board, for the commits whose files feed that build.

usage: python3 commit_sweep.py --worktree DIR --board BOARD --targets copter,plane --list COMMITS.txt
                        --out RESULTS.tsv [--from N] [--to N] [--only N,N] [--filter rp2350|shared|any]
                        [--bootloader] [--consistent] [-j N]

COMMITS.txt holds one sha per line, oldest first; positions count from 1. Each build is
incremental on the worktree's last one. Configure runs on the first build and whenever the
commits since the worktree's last build touch the hwdef tree, waf or a submodule, and
modules/ChibiOS is updated whenever its checkout is not the commit's pin, so a jump
(--only, --from) or a filtered commit cannot carry either past the sweep. A line per build
goes to RESULTS.tsv:
position, sha, targets, OK/FAIL, seconds, warning count, sha256 of each firmware output.
Logs of failed builds are kept beside RESULTS.tsv.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import time

DOC_ONLY = [r'\.md$', r'^Tools/debug/', r'^Tools/environment_install/', r'^Tools/bootloaders/',
            r'^Tools/scripts/rp2350_(heap_budget_report|ramfunc2_sizes|ramfunc2_update|pioasm)\.py$',
            r'^Tools/scripts/uploader\.py$', r'^Tools/CPUInfo/']
SHARED = [r'^libraries/(?!AP_HAL_ChibiOS/)', r'^ArduCopter/', r'^Tools/ardupilotwaf/', r'^wscript$',
          r'^modules/', r'^libraries/AP_HAL_ChibiOS/(?!hwdef/|rp2350/)[^/]+$']
RECONF = [r'^Tools/scripts/build_options\.py$', r'^libraries/AP_HAL_ChibiOS/hwdef/', r'^Tools/ardupilotwaf/',
          r'^wscript$', r'^modules/']
BOOT = [r'^Tools/AP_Bootloader/', r'hwdef-bl\.dat$', r'^libraries/AP_HAL_ChibiOS/hwdef/(common|scripts)/',
        r'^Tools/ardupilotwaf/', r'^modules/', r'^libraries/AP_HAL_ChibiOS/rp2350/']


def run(cmd, cwd, log=None):
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if log is not None:
        log.append(f'$ {" ".join(cmd)}\n{p.stdout}')
    return p.returncode, p.stdout


def files_of(wt, sha):
    _, out = run(['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', sha], wt)
    return [f for f in out.split('\n') if f]


def files_between(wt, a, b):
    _, out = run(['git', 'diff', '--name-only', a, b], wt)
    return [f for f in out.split('\n') if f]


def chibios_stale(wt):
    _, pin = run(['git', 'rev-parse', 'HEAD:modules/ChibiOS'], wt)
    _, have = run(['git', '-C', 'modules/ChibiOS', 'rev-parse', 'HEAD'], wt)
    return pin.strip() != have.strip()


def any_match(files, pats):
    return any(re.search(p, f) for f in files for p in pats)


def wanted(files, filt, bootloader):
    if bootloader:
        return any_match(files, BOOT)
    if all(any(re.search(p, f) for p in DOC_ONLY) for f in files):
        return False
    if filt == 'shared':
        return any_match(files, SHARED)
    return True


def outputs(wt, board, targets, bootloader):
    d = os.path.join(wt, 'build', board, 'bin')
    if not os.path.isdir(d):
        return ''
    hs = []
    for f in sorted(os.listdir(d)):
        if bootloader and not f.startswith('AP_Bootloader'):
            continue
        if not bootloader and not any(f.startswith('ardu' + t) or f.startswith(t) for t in targets):
            continue
        if f.endswith(('.bin', '.apj')) or (board == 'sitl' and '.' not in f):
            hs.append(f'{f}={hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest()[:16]}')
    return ' '.join(hs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--worktree', required=True)
    ap.add_argument('--board', required=True)
    ap.add_argument('--targets', default='copter')
    ap.add_argument('--list', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--from', dest='first', type=int, default=1)
    ap.add_argument('--to', type=int, default=10 ** 6)
    ap.add_argument('--only', default='')
    ap.add_argument('--filter', default='rp2350')
    ap.add_argument('--bootloader', action='store_true')
    ap.add_argument('--consistent', action='store_true')
    ap.add_argument('-j', type=int, default=6)
    a = ap.parse_args()
    shas = [s.strip() for s in open(a.list) if s.strip()]
    only = {int(x) for x in a.only.split(',') if x}
    wt = a.worktree
    targets = a.targets.split(',')
    configured = False
    built = None  # the commit the worktree last checked out for a build
    logdir = os.path.splitext(a.out)[0] + '-logs'
    os.makedirs(logdir, exist_ok=True)
    with open(a.out, 'a') as res:
        for pos, sha in enumerate(shas, 1):
            if pos < a.first or pos > a.to or (only and pos not in only):
                continue
            files = files_of(wt, sha)
            if not only and not wanted(files, a.filter, a.bootloader):
                continue
            log = []
            t0 = time.time()
            rc, _ = run(['git', 'checkout', '-q', '--detach', sha], wt, log)
            changed = files if built is None else files_between(wt, built, sha)
            built = sha
            if rc == 0 and chibios_stale(wt):
                rc, _ = run(['git', 'submodule', 'update', '--init', '--recursive', 'modules/ChibiOS'], wt, log)
            if rc == 0 and (not configured or any_match(changed, RECONF)):
                cmd = ['./waf', 'configure', '--board', a.board]
                if a.bootloader:
                    cmd.append('--bootloader')
                if a.consistent:
                    cmd.append('--consistent-builds')
                rc, _ = run(cmd, wt, log)
                configured = rc == 0
            out = ''
            if rc == 0:
                rc, out = run(['./waf', '-j', str(a.j)] + (['bootloader'] if a.bootloader else targets), wt, log)
            warns = len([ln for ln in out.split('\n') if 'warning:' in ln and '/lwip/' not in ln])
            status = 'OK' if rc == 0 else 'FAIL'
            if rc != 0 or warns:
                with open(os.path.join(logdir, f'{pos:03d}-{a.board}.log'), 'w') as f:
                    f.write('\n'.join(log))
            res.write(f'{pos}\t{sha[:10]}\t{a.board}:{a.targets if not a.bootloader else "bootloader"}\t'
                      f'{status}\t{time.time() - t0:.0f}\t{warns}\t{outputs(wt, a.board, targets, a.bootloader)}\n')
            res.flush()
            print(f'{pos} {sha[:10]} {a.board} {status} {warns} warnings', flush=True)


if __name__ == '__main__':
    sys.exit(main())
