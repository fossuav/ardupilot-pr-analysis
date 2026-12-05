"""Find where Plane's pitch controller left its "inverted" branch (|ATT.Roll| >= 90, where it skips
input shaping and resets the shaper) and how far the shaped pitch target (ATIS.pAng) went below the
demand (CTUN.NavPitch) in the 2 s after.

usage: python3 ft_shapescan.py LOG.bin
"""
import sys

from pymavlink import DFReader

log = DFReader.DFReader_binary(sys.argv[1], zero_time_base=False)
t0 = None
nav = 0.0
inv_since = None
events = []  # [inverted from, inverted to, pitch on leaving, worst deg below demand, at]
while True:
    m = log.recv_match(type=['ATIS', 'CTUN', 'ATT'])
    if m is None:
        break
    if t0 is None:
        t0 = m.TimeUS
    t = (m.TimeUS - t0) * 1e-6
    k = m.get_type()
    if k == 'CTUN':
        nav = m.NavPitch
    elif k == 'ATT':
        if abs(m.Roll) >= 90 and inv_since is None:
            inv_since = t
        elif abs(m.Roll) < 90 and inv_since is not None:
            events.append([inv_since, t, m.Pitch, None, None])
            inv_since = None
    elif events and t - events[-1][1] < 2.0:
        e = events[-1]
        under = nav - m.pAng
        if e[3] is None or under > e[3]:
            e[3], e[4] = under, t
for a, b, p, under, tw in events:
    print(f'inverted {a:8.2f}-{b:8.2f} s (pitch {p:5.1f} on leaving), shaped target up to '
          f'{under if under is not None else 0:5.1f} deg below demand at {tw if tw else 0:.2f} s')
