"""Apply variant F to libraries/AP_Math/AP_Math.cpp: the function built at O2 in a pragma region, and the range
check as one unsigned compare of the angle's bit pattern."""
import sys
p = sys.argv[1]
s = open(p).read()
def rep(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)
rep("""// outside the fast range; out of line, so that the fast path needs no stack frame
static NOINLINE void sincosf_libm(""", """// built at O2: at the -Os most boards use, its code runs about 0.9 points of an H743 slower in a notch
#pragma GCC push_options
#pragma GCC optimize("O2")

// outside the fast range; out of line, so that the fast path needs no stack frame
static NOINLINE void sincosf_libm(""")
rep("""   It is fast from 0 to pi. Any other angle, an infinity or a NaN goes to
   sinf() and cosf(), and gets exactly their results. For -0 the sine is +0,
   where sinf() gives -0.
""", """   It is fast from 0 to pi. Any other angle, -0, an infinity or a NaN goes
   to sinf() and cosf(), and gets exactly their results.
""")
rep("""    static constexpr float PI_HIGH_RAD = 3.14159274f;
""", """    static constexpr float PI_HIGH_RAD = 3.14159274f;
    static constexpr uint32_t PI_HIGH_BITS = 0x40490fdb;  // PI_HIGH_RAD's bit pattern
""")
rep("""    // quiet comparisons, so that a quiet NaN reaches sinf() and cosf() without
    // the invalid operation exception an ordered comparison raises, which SITL traps
    if (!(isgreaterequal(angle_rad, 0.0f) && islessequal(angle_rad, PI_HIGH_RAD))) {""",
"""    // one unsigned comparison of the bit pattern: a negative angle (-0 too), an
    // infinity and a NaN all lie above pi's, and no floating point exception is raised
    uint32_t angle_bits;
    memcpy(&angle_bits, &angle_rad, sizeof(angle_bits));
    if (angle_bits > PI_HIGH_BITS) {""")
assert s.rstrip().endswith("}")
s = s.rstrip("\n") + "\n\n#pragma GCC pop_options\n"
open(p, 'w').write(s)
