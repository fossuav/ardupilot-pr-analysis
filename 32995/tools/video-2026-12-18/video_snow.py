#!/usr/bin/env python3
"""Analog RF breakup score per frame: high-frequency energy in the chroma planes.

A clean analog picture has smooth chroma; snow and colour noise put pixel-scale
energy into U and V. Decodes at FPS, scaled to 320x180 yuv420p (chroma 160x90),
and writes t, chroma high-frequency energy, and the colour saturation (mean
distance of U,V from neutral), which drops when the receiver loses colour lock.

usage: video_snow.py FFMPEG VIDEO OUT.csv [FPS]
"""
import subprocess
import sys

import numpy as np

ff, video, out = sys.argv[1], sys.argv[2], sys.argv[3]
fps = float(sys.argv[4]) if len(sys.argv) > 4 else 10.0
W, H = 320, 180
cw, ch = W // 2, H // 2
fsz = W * H + 2 * cw * ch
cmd = [ff, '-hide_banner', '-loglevel', 'error', '-i', video, '-an',
       '-vf', 'fps=%g,scale=%d:%d,format=yuv420p' % (fps, W, H), '-f', 'rawvideo', '-']
p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
n = 0


def hf(a):
    return np.abs(4 * a[1:-1, 1:-1] - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]).mean()


with open(out, 'w') as f:
    f.write('t,chf,sat\n')
    while True:
        buf = p.stdout.read(fsz)
        if len(buf) < fsz:
            break
        a = np.frombuffer(buf, dtype=np.uint8).astype(np.float32)
        u = a[W * H:W * H + cw * ch].reshape(ch, cw)
        v = a[W * H + cw * ch:].reshape(ch, cw)
        # the picture area only: the DVR letterboxes the 4:3 camera image
        u, v = u[5:-5, 20:-20], v[5:-5, 20:-20]
        sat = np.sqrt((u - 128) ** 2 + (v - 128) ** 2).mean()
        f.write('%.2f,%.2f,%.2f\n' % (n / fps, hf(u) + hf(v), sat))
        n += 1
p.wait()
print('frames', n)
