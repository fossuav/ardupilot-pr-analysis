"""Minimum free stack per thread over a log (STAK), and how often each thread was logged.

usage: python3 ft_stak.py LOG.BIN
"""
import sys
from collections import defaultdict

from pymavlink import mavutil

m = mavutil.mavlink_connection(sys.argv[1])
low = {}
tot = {}
n = defaultdict(int)
while True:
    x = m.recv_match(type='STAK')
    if x is None:
        break
    k = (x.Id, x.Name)
    n[k] += 1
    tot[k] = x.Total
    low[k] = min(low.get(k, 1 << 30), x.Free)
for k in sorted(low):
    print(f'{k[0]:4d} {k[1]:12s} total {tot[k]:5d} min free {low[k]:5d}  n {n[k]}')
