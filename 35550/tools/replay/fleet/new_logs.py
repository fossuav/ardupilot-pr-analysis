#!/usr/bin/env python3
"""List .bin logs under the D: log roots that are not yet in the replay cache
and that carry a replayable RFRH stream, using replay_fleet.py's own test.

usage: new_logs.py CACHE_FLEET_DIR ROOT...   (prints one path per new log)
"""
import concurrent.futures
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
import replay_fleet  # noqa: E402

cache, roots = sys.argv[1], sys.argv[2:]
# the cache keeps paths below the common root of the list it was made from,
# so with roots D/logs and D/support, D/logs/x.bin is cached as CACHE/logs/x.bin
base = os.path.commonpath(roots) if len(roots) > 1 else os.path.dirname(roots[0])
todo = []
for root in roots:
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            if not f.lower().endswith('.bin'):
                continue
            p = os.path.join(dirpath, f)
            if not os.path.exists(os.path.join(cache, os.path.relpath(p, base))):
                todo.append(p)
print("%d not in the cache, scanning" % len(todo), file=sys.stderr)
with concurrent.futures.ThreadPoolExecutor(16) as ex:
    for p, ok in zip(todo, ex.map(replay_fleet.scan_rfrh, todo)):
        if ok:
            print(p, flush=True)
