#!/usr/bin/env python3
"""Compare the re-run EKF cores (C >= 100) of two Replay output logs.

usage: ab_bytes.py BASE.BIN VARIANT.BIN BASE.out VARIANT.out
Prints one JSON line: whether anything differs, per type the differing rows,
first differing time, and the largest velocity/position/height differences.
"""
import json
import struct
import sys

TYPES = ('XKF1', 'XKF2', 'XKF3', 'XKF4', 'XKF5', 'XKF7', 'XKFA', 'XKFS', 'XKQ')
FCH = {'b': 'b', 'B': 'B', 'h': 'h', 'H': 'H', 'i': 'i', 'I': 'I', 'f': 'f', 'd': 'd',
       'n': '4s', 'N': '16s', 'Z': '64s', 'c': 'h', 'C': 'H', 'e': 'i', 'E': 'I',
       'L': 'i', 'M': 'B', 'q': 'q', 'Q': 'Q', 'a': '64s'}


def read(path):
    data = open(path, 'rb').read()
    n = len(data)
    fmts = {0x80: (89, 'FMT', 'BBnNZ', [])}
    recs = {t: [] for t in TYPES}
    pos = 0
    while pos + 3 <= n:
        if data[pos] != 0xA3 or data[pos + 1] != 0x95:
            pos += 1
            continue
        t = data[pos + 2]
        f = fmts.get(t)
        if f is None:
            pos += 1
            continue
        length, name, fmt, cols = f
        body = data[pos + 3:pos + length]
        if t == 0x80:
            typ, ln, nm, fm, co = struct.unpack('<BB4s16s64s', body)
            nm = nm.rstrip(b'\0').decode()
            fm = fm.rstrip(b'\0').decode()
            co = co.rstrip(b'\0').decode().split(',')
            fmts[typ] = (ln, nm, fm, co)
        elif name in recs:
            recs[name].append((fmt, cols, body))
        pos += length
    out = {}
    for name, rows in recs.items():
        keep = []
        for fmt, cols, body in rows:
            ci = cols.index('C')
            vals = struct.unpack('<' + ''.join(FCH[c] for c in fmt), body)
            if vals[ci] >= 100:
                keep.append((cols, vals, body))
        out[name] = keep
    return out


def msgs(path):
    return [ln.strip() for ln in open(path, errors='replace') if 'EKF3' in ln and 'TOGCS' in ln]


def main():
    a, b = read(sys.argv[1]), read(sys.argv[2])
    ma, mb = msgs(sys.argv[3]), msgs(sys.argv[4])
    res = {'differs': False, 'types': {}, 'msgs_equal': ma == mb, 'n_msgs': [len(ma), len(mb)]}
    if ma != mb:
        res['differs'] = True
        sa, sb = set(ma), set(mb)
        res['msgs_only_base'] = sorted(sa - sb)[:6]
        res['msgs_only_variant'] = sorted(sb - sa)[:6]
    for name in TYPES:
        ra, rb = a[name], b[name]
        if len(ra) != len(rb):
            res['differs'] = True
            res['types'][name] = {'rows': [len(ra), len(rb)]}
            continue
        nd = 0
        first = None
        mx = {}
        for (cols, va, ba), (_, vb, bb) in zip(ra, rb):
            if ba == bb:
                continue
            nd += 1
            if first is None:
                first = va[cols.index('TimeUS')] * 1e-6
            for f in ('VN', 'VE', 'VD', 'PN', 'PE', 'PD', 'HAGL', 'HAgl', 'VAgl'):
                if f in cols:
                    i = cols.index(f)
                    key = '%s.%s' % (name, f)
                    mx[key] = max(mx.get(key, 0.0), abs(va[i] - vb[i]))
        if nd:
            res['differs'] = True
            res['types'][name] = {'rows_differ': nd, 'of': len(ra), 'first_s': round(first, 3),
                                  'max': {k: round(v, 4) for k, v in mx.items()}}
    print(json.dumps(res))


if __name__ == '__main__':
    main()
