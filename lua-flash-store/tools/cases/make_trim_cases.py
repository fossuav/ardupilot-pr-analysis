#!/usr/bin/env python3
'''Write the three scanner-trim cases round 2 of the review raised: two
functions of 400 long strings (d1), 280 ended long locals before a large
table (d2), and 1500 pending gotos across a nested function (d3). Compare
"build peak" from imgtest between two builds of the tools.'''
import sys


def s60(tag, i):
    return ("%s_%d_" % (tag, i)).ljust(60, 'x')


out = sys.argv[1] if len(sys.argv) > 1 else '.'
with open(out + '/d1.lua', 'w') as f:
    for tag in ('a', 'b'):
        f.write('local function f_%s()\n  local t = {\n' % tag)
        f.write(''.join('    "%s",\n' % s60(tag, i) for i in range(400)))
        f.write('  }\n  local function e() end\n  return t\nend\n')
    f.write('print(#f_a(), #f_b())\n')
with open(out + '/d2.lua', 'w') as f:
    for i in range(280):
        f.write('do local %s = %d end\n' % (('v_%d_' % i).ljust(44, 'q'), i))
    f.write('local function e() end\n')
    f.write('local t = {' + ','.join('0' for _ in range(6000)) + '}\n')
    f.write('print(#t)\n')
with open(out + '/d3.lua', 'w') as f:
    f.write('local x = 0\n')
    f.write(''.join('if x == %d then goto done end\n' % i for i in range(1500)))
    f.write('do\nlocal t = {\n' + ''.join('  "%s",\n' % s60('c', i) for i in range(600)) + '}\n')
    f.write('local function e() return #t end\n')
    f.write('x = e()\nend\n::done::\nprint(x)\n')
