#!/usr/bin/env python3
"""Per-frame picture statistics of a video, to find a video dropout and its kind.

Decodes at FPS frames a second, scaled to 160x90 grey, and writes one row per frame:
time (s from the first frame), mean luma, luma standard deviation, mean absolute
difference from the previous frame, and high-frequency energy (mean absolute
Laplacian). Snow reads high on difference and high-frequency energy; a blank or
"no signal" screen reads low standard deviation; a frozen picture reads near-zero
difference.

usage: video_stats.py FFMPEG VIDEO OUT.csv [FPS]
"""
import subprocess
import sys

import numpy as np

ff, video, out = sys.argv[1], sys.argv[2], sys.argv[3]
fps = float(sys.argv[4]) if len(sys.argv) > 4 else 10.0
W, H = 160, 90
cmd = [ff, '-hide_banner', '-loglevel', 'error', '-i', video, '-an',
       '-vf', 'fps=%g,scale=%d:%d,format=gray' % (fps, W, H), '-f', 'rawvideo', '-']
p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
prev = None
n = 0
with open(out, 'w') as f:
    f.write('t,mean,std,diff,hf\n')
    while True:
        buf = p.stdout.read(W * H)
        if len(buf) < W * H:
            break
        a = np.frombuffer(buf, dtype=np.uint8).reshape(H, W).astype(np.float32)
        lap = np.abs(4 * a[1:-1, 1:-1] - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]).mean()
        d = np.abs(a - prev).mean() if prev is not None else 0.0
        f.write('%.2f,%.1f,%.1f,%.2f,%.2f\n' % (n / fps, a.mean(), a.std(), d, lap))
        prev = a
        n += 1
p.wait()
print('frames', n)
