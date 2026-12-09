#!/usr/bin/env python3
"""Judge SITL logs flown on #34933 against #34933 and its base.

For each log: replay through BINDIR/Replay-fix and BINDIR/Replay-base and run
the tree's Tools/Replay/check_replay.py on each output (does the replayed EKF
match the flown one bit for bit?); then replay through BINDIR/Replay-fix-instr
and BINDIR/Replay-base-instr (built with instrument.py) and count, from 6 s
of log time, the updates that leave P indefinite. Every Replay must be built
with the same `./waf configure` as the SITL binary that flew the log.

usage: judge_sitl.py WORKTREE BINDIR LOG.BIN[.gz]...
"""
import csv
import glob
import gzip
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

wt, bindir, logs = sys.argv[1], sys.argv[2], sys.argv[3:]
spec = importlib.util.spec_from_file_location("check_replay", os.path.join(wt, "Tools/Replay/check_replay.py"))
check_replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_replay)
work = tempfile.mkdtemp(prefix="judge34933-")


def replay(binary, log, outdir):
    os.makedirs(outdir)
    subprocess.run([binary, log], cwd=outdir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   env=dict(os.environ, FF_CSV="ff.csv"), timeout=900)
    outs = sorted(glob.glob(os.path.join(outdir, "logs", "*.BIN")))
    return outs[-1] if outs else None


def matches(path):
    with redirect_stdout(io.StringIO()):
        return check_replay.check_log(path, progress=print, verbose=False)


def indefinite(ff, from_ms=6000):
    rows = [r for r in csv.DictReader(open(ff)) if int(r["t_ms"]) >= from_ms]
    bad = [r for r in rows if r["pd"] == "0" and float(r["minpiv"]) < -1e-9]
    flow = sum(1 for r in rows if r["fn"] == "FuseOptFlow")
    return len(bad), len(rows), flow, min((float(r["minpiv"]) for r in rows), default=float("nan"))


for log in logs:
    name = os.path.basename(log)
    if log.endswith(".gz"):
        raw = os.path.join(work, name[:-3])
        with gzip.open(log) as f, open(raw, "wb") as g:
            shutil.copyfileobj(f, g)
        log = raw
    d = os.path.join(work, name)
    ok = {b: (lambda o: matches(o) if o else False)(replay(os.path.join(bindir, "Replay-" + b), log, os.path.join(d, b)))
          for b in ("fix", "base")}
    cnt = {}
    for b in ("fix-instr", "base-instr"):
        replay(os.path.join(bindir, "Replay-" + b), log, os.path.join(d, b))
        cnt[b] = indefinite(os.path.join(d, b, "ff.csv"))
    print("%s\n  check_replay: #34933 %s, base %s\n  from 6 s, %d updates (%d flow): P indefinite after #34933 %d (worst pivot %.3g), base %d (worst pivot %.3g)" % (
        name, "match" if ok["fix"] else "differ", "match" if ok["base"] else "differ",
        cnt["fix-instr"][1], cnt["fix-instr"][2], cnt["fix-instr"][0], cnt["fix-instr"][3],
        cnt["base-instr"][0], cnt["base-instr"][3]))
shutil.rmtree(work)
