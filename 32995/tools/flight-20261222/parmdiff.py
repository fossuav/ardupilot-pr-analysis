#!/usr/bin/env python3
"""Parameters that differ between two logs' PARM dumps (log_extract.py extract --types PARM CSVs), last value of each.

usage: parmdiff.py A.csv B.csv
"""
import csv, sys
def load(p):
    d = {}
    with open(p) as f:
        r = csv.DictReader(f)
        for row in r:
            d[row['Name']] = float(row['Value'])
    return d
a, b = load(sys.argv[1]), load(sys.argv[2])
keys = sorted(set(a) | set(b))
for k in keys:
    va, vb = a.get(k), b.get(k)
    if va is None or vb is None or abs(va - vb) > 1e-6 * max(1, abs(va)):
        print(f"{k:20s} {va!s:>14} {vb!s:>14}")
