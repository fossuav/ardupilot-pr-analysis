#!/usr/bin/env python3
'''Cut the Lua image cache (and optionally the code/constants accessors)
out of final-state files, to make the intermediate commits of the clean
lua-flash-store series.

usage: carve_series.py <stage> <in> <out>
  stage "core":   no cache, no accessor macros
  stage "access": no cache, accessor macros unconditional
'''
import re
import sys

stage, src, dst = sys.argv[1:4]
lines = open(src).read().split('\n')


def cond_value(cond):
    '''value of a #if condition that mentions the cache, with no cache;
    None if the condition does not mention it'''
    c = cond.strip()
    if 'LUA_IMAGE_CACHE' not in c:
        return None
    table = {
        'LUA_IMAGE_CACHE > 0': False,
        'AP_SCRIPTING_LUA_IMAGE_ENABLED && LUA_IMAGE_CACHE > 0': False,
        'LUA_IMAGE_ENABLED && LUA_IMAGE_CACHE > 0': False,
        '!LUA_IMAGE_ENABLED || LUA_IMAGE_CACHE <= 0': True,
    }
    if c not in table:
        raise SystemExit('%s: unknown cache condition %r' % (src, c))
    return table[c]


out = []
# stack of (handled, keeping) for each open #if; handled means the #if
# mentions the cache and its directives are dropped
stack = []


def keeping():
    return all(k for (_, k) in stack)


for line in lines:
    m = re.match(r'#\s*if\s+(.*)$', line)
    if m and not line.lstrip().startswith('#ifdef') and not line.lstrip().startswith('#ifndef'):
        v = cond_value(m.group(1))
        if v is not None:
            stack.append((True, v))
            continue
        stack.append((False, True))
        if keeping():
            out.append(line)
        continue
    if re.match(r'#\s*if(n?def)\b', line):
        stack.append((False, True))
        if keeping():
            out.append(line)
        continue
    if re.match(r'#\s*else\b', line):
        handled, k = stack[-1]
        if handled:
            stack[-1] = (True, not k)
            continue
        if keeping():
            out.append(line)
        continue
    if re.match(r'#\s*endif\b', line):
        handled, _ = stack.pop()
        if handled:
            continue
        if keeping():
            out.append(line)
        continue
    if keeping():
        out.append(line)

text = '\n'.join(out)

# blocks with no #if of their own
removals = {
    'AP_Scripting_config.h': [
        '''
// RAM given to copies of the code and constants of the functions scripts
// call most, so they run from RAM rather than from the image in flash; 0
// runs everything from flash. Counting calls takes about 1.3 KB more.
#ifndef AP_SCRIPTING_LUA_IMAGE_CACHE_BYTES
#define AP_SCRIPTING_LUA_IMAGE_CACHE_BYTES 0
#endif
''',
    ],
    'luaconf.h': [
        '''
/*
@@ LUA_IMAGE_CACHE is the RAM, in bytes, a state running code from an
** image gives to copies of its most called functions; 0 for none
*/
#ifndef LUA_IMAGE_CACHE
#define LUA_IMAGE_CACHE AP_SCRIPTING_LUA_IMAGE_CACHE_BYTES
#endif
''',
    ],
}
for name, blocks in removals.items():
    if src.endswith(name):
        for b in blocks:
            if text.count(b) != 1:
                raise SystemExit('%s: block not found once: %r' % (src, b[:60]))
            text = text.replace(b, '', 1)

if src.endswith('limage.h'):
    # the accessor macros the cache commit makes conditional; the #if
    # around them was dropped above, leaving them unconditional
    block = '''/* without an image cache, a function runs its own code and constants */
#define luaI_enterframe(g,ci,p)  ((ci)->u.l.savedpc = (p)->code)
#define luaI_codeof(g,p)  ((p)->code)
#define luaI_frameconstants(ci,p)  ((p)->k)
#define luaI_moveframe(to,from)  ((void)0)
'''
    if text.count(block) != 1:
        raise SystemExit('limage.h: accessor block not found')
    if stage == 'core':
        text = text.replace(block + '\n', '')
    else:
        text = text.replace(block, '''/* the code and constants a function runs with */
#define luaI_enterframe(g,ci,p)  ((ci)->u.l.savedpc = (p)->code)
#define luaI_codeof(g,p)  ((p)->code)
#define luaI_frameconstants(ci,p)  ((p)->k)
#define luaI_moveframe(to,from)  ((void)0)
''')

open(dst, 'w').write(text)
