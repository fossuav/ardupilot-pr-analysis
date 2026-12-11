#!/usr/bin/env python3
"""Rebuild #32995 with late commits folded into the commits they amend.

Each new commit's tree is the original commit's tree with the folded
commits' hunks applied, in their original order, wherever their old text
is found (from a minimum position T for code), plus hand-written
replacements for text the hunks cannot reach (old names in earlier
versions). No existing branch is touched: commits are made with
commit-tree and the result is printed.

  fold32995.py report            what applies where, nothing written
  fold32995.py build BRANCH      write the commits and point BRANCH at them
"""
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.expanduser("~/github/ardupilot-rp2350")
HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = "220b33ead4de3a48d5f0032ed554a44ea65d21a3"
BASE = "caa5f0d2725b1f1ccffce2c209bc8199f9502a62"
NEW_CHIBIOS = None  # read from HEAD's gitlink


def git(*args, inp=None, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    r = subprocess.run(["git", "-C", REPO] + list(args), input=inp, capture_output=True, env=e)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout


OLD = git("rev-list", "--reverse", f"{BASE}..{HEAD}").decode().split()
assert len(OLD) == 117


def c(n):
    return OLD[n - 1]


# ---------------------------------------------------------------- folds
# (position p of the folded commit, {file: T}) - T is the lowest position
# the fold applies at; None means "wherever its old text is found".
DEV = "libraries/AP_HAL_ChibiOS/rp2350/DEVELOPMENT.md"
MCU = "libraries/AP_HAL_ChibiOS/rp2350/rp2350_mcuconf.h"
HW = "libraries/AP_HAL_ChibiOS/hwdef/"
FOLDS = [
    (70, {"libraries/AP_Scheduler/AP_Scheduler.cpp": 23.5,
          "libraries/AP_Scheduler/AP_Scheduler_config.h": 23.5}),
    (71, {HW + "Laurel/defaults.parm": 28, HW + "Laurel/hwdef.dat": 28,
          HW + "RPI_UAVFC/defaults.parm": 29, HW + "RPI_UAVFC/hwdef.dat": 29}),
    (72, {DEV: None}),
    (73, {"libraries/AP_HAL_ChibiOS/rp2350/rp2350_ramfunc2_sections.sh": 11}),
    (74, {"Tools/ardupilotwaf/chibios.py": 8}),
    (75, {"Tools/debug/rp2350_pc_profiler.py": 31,
          "Tools/scripts/rp2350_ramfunc2_sizes.py": 32,
          "Tools/scripts/rp2350_ramfunc2_update.py": 59}),
    (105, {HW + "Laurel/README.md": None, HW + "Pico2/README.md": None,
           HW + "RPI_UAVFC/README.md": None}),
    (106, {DEV: None}),
    (107, {"libraries/AP_HAL_ChibiOS/PIOUART.cpp": 9,
           "libraries/AP_HAL_ChibiOS/UARTDriver.cpp": 9,
           "libraries/AP_HAL_ChibiOS/UARTDriver.h": 9}),
    (109, {"libraries/AP_HAL_ChibiOS/PIOUART.cpp": 9}),
    (110, {MCU: 11, DEV: None}),
    (111, {MCU: 11}),
    (112, {HW + "common/chibios_board_rp2350.mk": 26}),
    (113, {"modules/ChibiOS": 1}),
    (114, {MCU: 11, DEV: None}),
    (115, {MCU: 11, DEV: None}),
    (116, {HW + "Pico2/README.md": None}),
    (117, {"libraries/AP_HAL_ChibiOS/SPIDevice.cpp": 13}),
]
REMOVED = {p for p, _ in FOLDS if p != 70} | {70}
# new order: (old position whose diff/message it carries, virtual position v)
NEW = [(n, n) for n in range(1, 24)] + [(70, 23.5)] + \
      [(n, n) for n in range(24, 70)] + [(n, n) for n in range(76, 105)] + [(108, 108)]
assert len(NEW) == 100


def base_of(n, v):
    """The original commit whose tree a new commit starts from."""
    return c(23) if n == 70 else c(n)


# ------------------------------------------------------------ hunk logic
def parse_hunks(p, path):
    out = git("diff", "--no-color", "-U3", c(p - 1), c(p), "--", path).decode()
    hunks, cur = [], None
    for line in out.splitlines(keepends=True):
        if line.startswith("@@"):
            cur = []
            hunks.append(cur)
        elif cur is None or line.startswith("\\"):
            continue
        elif line[:1] in " +-":
            cur.append((line[0], line[1:]))
    return hunks


def seq_variants(h):
    ch = [i for i, (o, _) in enumerate(h) if o != " "]
    first, last = ch[0], ch[-1]
    lead, mid, trail = h[:first], h[first:last + 1], h[last + 1:]
    out = []
    for a in range(len(lead) + 1):
        for b in range(len(trail) + 1):
            l2 = lead[a:]
            t2 = trail[:len(trail) - b]
            old = [x for o, x in l2 + mid + t2 if o in " -"]
            new = [x for o, x in l2 + mid + t2 if o in " +"]
            if old:
                out.append((len(l2) + len(t2), old, new))
    out.sort(key=lambda x: -x[0])
    return out


def find(lines, seq):
    n = len(seq)
    hits = [i for i in range(len(lines) - n + 1) if lines[i:i + n] == seq]
    return hits


def apply_hunk(text, h):
    lines = text.splitlines(keepends=True)
    for _, old, new in seq_variants(h):
        hits = find(lines, old)
        if len(hits) == 1:
            i = hits[0]
            return "".join(lines[:i] + new + lines[i + len(old):]), "applied"
        if len(hits) == 0 and len(find(lines, new)) == 1:
            return text, "already"
    return text, "missing"


# ------------------------------------------------- hand-written replacements
CUSTOM = json.load(open(os.path.join(HERE, "custom.json"))) \
    if os.path.exists(os.path.join(HERE, "custom.json")) else []


def blob_text(sha):
    return git("cat-file", "blob", sha).decode()


def ls_tree(commit):
    ent = {}
    for line in git("ls-tree", "-r", "-z", commit).decode().split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        mode, typ, sha = meta.split()
        ent[path] = (mode, typ, sha)
    return ent


def transform(n, v, report):
    """New contents for the files the folds change, for new commit (n, v)."""
    ents = ls_tree(base_of(n, v))
    changed = {}
    for p, files in FOLDS:
        if not (v < p):
            continue
        for path, T in files.items():
            if T is not None and v < T:
                continue
            if path not in ents and path not in changed:
                continue
            if path == "modules/ChibiOS":
                changed[path] = ("160000", NEW_CHIBIOS)
                continue
            text = changed.get(path, (None, None))[1]
            if text is None:
                text = blob_text(ents[path][2])
            for i, h in enumerate(parse_hunks(p, path)):
                text, st = apply_hunk(text, h)
                report.append((n, v, p, path, i, st))
            changed[path] = (ents[path][0], text)
    for cu in CUSTOM:
        path = cu["file"]
        lo, hi = cu["range"]
        if not (lo <= v <= hi):
            continue
        if path not in ents:
            continue
        text = changed.get(path, (None, None))[1]
        if text is None:
            text = blob_text(ents[path][2])
        cnt = text.count(cu["old"])
        if cnt == 1:
            text = text.replace(cu["old"], cu["new"])
            report.append((n, v, "C", path, cu["id"], "applied"))
        elif cu["new"] in text:
            report.append((n, v, "C", path, cu["id"], "already"))
        else:
            report.append((n, v, "C", path, cu["id"], f"missing({cnt})"))
        changed[path] = (ents[path][0], text)
    return ents, changed


def main():
    global NEW_CHIBIOS
    NEW_CHIBIOS = ls_tree(HEAD)["modules/ChibiOS"][2]
    mode = sys.argv[1]
    report = []
    results = []
    for n, v in NEW:
        ents, changed = transform(n, v, report)
        results.append((n, v, ents, changed))
    if mode == "report":
        for r in report:
            if r[5] != "applied" or "-v" in sys.argv:
                print(r)
        return
    branch = sys.argv[2]
    msgs = json.load(open(os.path.join(HERE, "messages.json"))) \
        if os.path.exists(os.path.join(HERE, "messages.json")) else {}
    parent = BASE
    idx = tempfile.mktemp()
    env = {"GIT_INDEX_FILE": idx}
    log = []
    for k, (n, v, ents, changed) in enumerate(results, 1):
        orig = c(n)
        git("read-tree", orig if n != 70 else c(23), env=env)
        for path, (mode_, content) in changed.items():
            if mode_ == "160000":
                git("update-index", "--cacheinfo", f"160000,{content},{path}", env=env)
            else:
                sha = git("hash-object", "-w", "--stdin", inp=content.encode()).decode().strip()
                git("update-index", "--cacheinfo", f"{mode_},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
        fmt = git("log", "-1", "--format=%an%x00%ae%x00%ad", "--date=raw", orig).decode().strip()
        an, ae, ad = fmt.split("\0")
        raw = git("cat-file", "commit", orig).decode()
        body = raw.split("\n\n", 1)[1]
        msg = msgs.get(str(n), body)
        new = git("commit-tree", tree, "-p", parent,
                  inp=msg.encode(),
                  env={"GIT_AUTHOR_NAME": an, "GIT_AUTHOR_EMAIL": ae,
                       "GIT_AUTHOR_DATE": ad}).decode().strip()
        log.append((k, n, orig[:10], new[:10]))
        parent = new
    os.unlink(idx)
    git("branch", "-f", branch, parent)
    for row in log:
        print(*row)
    print("head", parent, "tree", git("rev-parse", parent + "^{tree}").decode().strip(),
          "old head tree", git("rev-parse", HEAD + "^{tree}").decode().strip())


if __name__ == "__main__":
    main()
