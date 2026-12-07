#!/usr/bin/env python3
"""List every replayable log in the replay cache once: logs that carry an RFRH
stream, with copies of the same file (the cache holds some logs twice, under
fleet/ and under an older topic directory) dropped in favour of the fleet/ path.

usage: make_list.py CACHE_DIR > all.txt   (counts to stderr)
"""
import hashlib
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
import replay_fleet  # noqa: E402


def fingerprint(path):
    size = os.path.getsize(path)
    h = hashlib.sha1(str(size).encode())
    with open(path, 'rb') as f:
        h.update(f.read(1 << 20))
        f.seek(max(0, size - (1 << 20)))
        h.update(f.read(1 << 20))
    return h.hexdigest()


cache = sys.argv[1]
paths = []
for dirpath, _dirs, files in os.walk(cache):
    paths += [os.path.join(dirpath, f) for f in files if f.lower().endswith('.bin')]
# fleet/ first, so its copy is the one kept
paths.sort(key=lambda p: (not p.startswith(os.path.join(cache, 'fleet') + '/'), p))
seen, kept, dup, norfrh = set(), [], 0, 0
for p in paths:
    if not replay_fleet.scan_rfrh(p):
        norfrh += 1
        continue
    fp = fingerprint(p)
    if fp in seen:
        dup += 1
        continue
    seen.add(fp)
    kept.append(p)
for p in sorted(kept):
    print(p)
print("%d .bin, %d without RFRH, %d duplicates, %d kept" % (len(paths), norfrh, dup, len(kept)),
      file=sys.stderr)
