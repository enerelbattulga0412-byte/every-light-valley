"""The two places on the river banks: a garden of white roses around a floating diamond, and an observatory.
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/build_places.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

SILVER, NIGHT, RUBY, WHITE, LEAF = (.74, .74, .80), (.15, .14, .18), (.62, .04, .09), (.96, .94, .93), (.10, .24, .09)
BRASS, COPPER = (.72, .52, .20), (.13, .27, .33)
cos, sin, pi = math.cos, math.sin, math.pi


def petal(m, base, out, up, wide, long, cup, colour, nu=4, nv=4):
    """a curved petal: grows from base along up, leans towards out"""
    out, up = V(out).normalized(), V(up).normalized(); s = up.cross(out).normalized(); rows = []
    for j in range(nv + 1):
        v = j / nv; w = wide * (sin(pi * min(1, .16 + .74 * v)) ** .7); lean = cup * v + .55 * max(0, v - .72) * 1.6
        rows.append([m.bm.verts.new(V(base) + up * long * v + out * (long * lean + .35 * w * (1 - (2 * i / nu - 1) ** 2)) + s * w * (2 * i / nu - 1)) for i in range(nu + 1)])
        m.paint(rows[-1], [c * (.80 + .20 * v) for c in colour], hold=True, vary=.02)
    for a, b in zip(rows, rows[1:]):
        for i in range(nu): m.bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))


def bloom(m, p, n, size, colour=WHITE, layers=((3, .10, .55, .02), (5, .22, .72, .16), (6, .32, .80, .42), (7, .38, .82, .80))):
    n = V(n).normalized(); a = n.cross(V((.3, .9, .21))).normalized(); b = n.cross(a); t = 0
    for count, wide, long, cup in layers:
        for i in range(count): w = t + i / count * 2 * pi; o = a * cos(w) + b * sin(w); petal(m, V(p) + o * .05 * size, o, n, wide * size, long * size, cup, colour)
        t += .7


def rose():
    m = Model("rose", 71)
    m.tube([(0, 0, 0), (.02, .01, .3), (.0, .03, .55), (.01, .0, .74)], [.012, .010, .009, .010], 5, LEAF, hold=True); bloom(m, (.01, 0, .73), (.1, -.25, 1), .17)
    for i, z in enumerate((.2, .33, .46, .56)):
        a = i * 2.4; o = V((cos(a), sin(a), .35))
        for d in (-.5, 0, .5): q = V((cos(a + d), sin(a + d), .3)); m.leaf(V((.01, .02, z)) + q * .11, V((-q.x * .4, -q.y * .4, 1)), .055, LEAF, 1.3)
    m.save(1500)


def garden():
    m = Model("rose_garden", 72)
    m.cone(at(0, 0, -1.6), 3.6, 3.5, 1.75, 40, NIGHT, .0, vary=.05); m.cone(at(0, 0, .15), 3.15, 3.1, .17, 40, (.22, .21, .26), vary=.05)
    for r, z in ((3.42, .155), (3.02, .325), (1.5, .325)): m.tube([(r * cos(i / 48 * 2 * pi), r * sin(i / 48 * 2 * pi), z) for i in range(49)], .022, 5, SILVER, hold=True)
    for i in range(8): a = i * pi / 4; m.box(at(2.25 * cos(a), 2.25 * sin(a), .32) @ rot("Z", math.degrees(a)), (1.4, .035, .02), SILVER, hold=True)
    C = V((0, 0, 2.55)); n = 64                                               # the crescent, open at the top left
    ring = [(C + V((cos(a) * 1.75, .25, sin(a) * 1.75)), .018 + .13 * sin(pi * i / n) ** 1.5) for i in range(n + 1) for a in [math.radians(108 + 324 * i / n)]]
    m.tube([p for p, _ in ring], [r for _, r in ring], 10, SILVER, hold=True, vary=.03)
    for s in (-1, 1):                                                             # two ears, a cat looking down
        e = [C + V((s * 1.52, .25, .92)), C + V((s * 1.62, .25, 2.05)), C + V((s * .62, .25, 1.66))]; m.tube([e[0], e[0].lerp(e[1], .5) + V((s * .10, 0, 0)), e[1]], [.05, .04, .006], 7, SILVER, hold=True); m.tube([e[1], e[1].lerp(e[2], .5) + V((0, 0, .06)), e[2]], [.006, .035, .05], 7, SILVER, hold=True)
    for k in range(2):                                                            # the red ribbon winds around it
        pts = [C + V((cos(a) * R, .25 + .24 * cos(a * 3.5 + k * pi), sin(a) * R)) for i in range(91) for a in [math.radians(150 + 240 * i / 90)] for R in [1.75 + .24 * sin(a * 3.5 + k * pi)]]; m.tube(pts, [.045 * sin(pi * (i + 1) / 92) ** .3 for i in range(91)], 5, RUBY, hold=True, vary=.05)
    R = random.Random(5)
    for i in range(30):                                                           # roses on the lower half of the ring
        a = math.radians(R.uniform(188, 352)); q = V((cos(a), 0, sin(a))); p = C + q * (1.75 + R.uniform(-.12, .14)) + V((0, .25 - R.uniform(.05, .22), 0)); bloom(m, p, (q.x * .35, -1, .35), R.uniform(.17, .27), layers=((3, .12, .5, .05), (5, .28, .7, .30), (6, .36, .75, .75)))
        for _ in range(3): m.leaf(p + V((R.uniform(-.2, .2), .06, R.uniform(-.2, .2))), (R.uniform(-.5, .5), -1, .4), .09, LEAF, 1.3)
    m.cone(at(0, 0, .3), .55, .34, .30, 8, NIGHT); m.cone(at(0, 0, .6), .24, .20, .55, 8, (.22, .21, .26)); m.cone(at(0, 0, 1.15), .22, .36, .10, 8, SILVER)
    m.save(16000)


def diamond():
    """a cut stone, its middle at 0"""
    m = Model("diamond", 73); prof = [(.0, -.62), (.30, -.18), (.42, .10), (.36, .22), (.22, .34), (.0, .34)]; k = 8; rows = []
    for j, (r, z) in enumerate(prof): rows.append([m.bm.verts.new((r * cos((i + .5 * (j % 2)) / k * 2 * pi), r * sin((i + .5 * (j % 2)) / k * 2 * pi), z)) for i in range(k)] if r else [m.bm.verts.new((0, 0, z))])
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(k):
            if len(a) == 1: m.bm.faces.new((a[0], b[(i + 1) % k], b[i]))
            elif len(b) == 1: m.bm.faces.new((a[i], a[(i + 1) % k], b[0]))
            else:
                o = j % 2; m.bm.faces.new((a[i], a[(i + 1) % k], b[(i + o) % k])); m.bm.faces.new((a[(i + 1) % k], b[(i + 1 + o) % k], b[(i + o) % k])) if o == 0 else (m.bm.faces.new((a[(i + 1) % k], b[(i + 1) % k + 0], b[i])) if False else m.bm.faces.new((a[(i + 1) % k], b[(i + 2) % k], b[(i + 1) % k])))
    bmesh.ops.split_edges(m.bm, edges=list(m.bm.edges)); m.bm.faces.ensure_lookup_table()          # every facet catches the light in its own way
    for f in m.bm.faces: b = m.R.choice((.34, .48, .62, .80, .98)); m.paint(f.verts, (.98 * b, (.60 + .25 * b) * b, (.68 + .27 * b) * b), core=True, vary=0)
    m.save(400)


def white_lantern():
    m = Model("white_lantern", 74); m.tube([(0, 0, -.3), (0, 0, .62)], .016, 6, SILVER, hold=True)
    for z in (.60, 1.02): m.cone(at(0, 0, z), .13, .10, .035, 6, SILVER, hold=True)
    m.cone(at(0, 0, .635), .105, .135, .19, 6, (1.0, .95, .92), core=True); m.cone(at(0, 0, .825), .135, .10, .195, 6, (1.0, .95, .92), core=True)
    for i in range(6): a = i * pi / 3; m.tube([(.108 * cos(a), .108 * sin(a), .63), (.140 * cos(a), .140 * sin(a), .825), (.104 * cos(a), .104 * sin(a), 1.02)], .007, 4, SILVER, hold=True)
    m.cone(at(0, 0, 1.055), .11, .0, .15, 6, SILVER, hold=True); m.ball(at(0, 0, 1.23), (.02, .02, .035), RUBY, hold=True); m.save(600)


def observatory():
    m = Model("observatory", 75); s = (.46, .43, .42); z = -1.6; R = m.R
    m.cone(at(0, 0, -1.8), 3.7, 3.55, 1.92, 28, STONE, .0); m.cone(at(0, 0, .12), 3.2, 3.15, .16, 28, s, .0)
    for k in range(9):                                                            # rows of blocks
        h = .40; r = 2.22 - .022 * k; n = 18
        for i in range(n):
            a = (i + .5 * (k % 2)) / n * 2 * pi; front = abs((a + pi / 2 + pi) % (2 * pi) - pi)
            if k < 5 and front < .26: continue                                    # the door
            m.box(at(r * cos(a), r * sin(a), .28 + h * (k + .5)) @ rot("Z", math.degrees(a)), (.42, 2 * pi * r / n - .025, h - .022), s, bevel=.025, rough=.006, vary=.16)
    m.cone(at(0, 0, .25), 2.06, 1.96, 3.6, 24, (.22, .20, .20)); z = 3.88
    m.box(at(0, -2.10, 1.18), (.98, .12, 1.9), WOOD); [m.box(at(x, -2.18, 1.18), (.03, .04, 1.86), (.12, .07, .05)) for x in (-.25, 0, .25)]; m.ball(at(.32, -2.22, 1.15), (.05, .05, .05), BRASS, hold=True)
    for x in (-.6, .6): m.box(at(x, -2.2, 1.25), (.18, .30, 2.05), (.56, .52, .49), bevel=.02)
    m.box(at(0, -2.2, 2.36), (1.5, .36, .24), (.56, .52, .49), bevel=.03)
    for deg in (-90 - 52, -90 + 52, 20, 90, 160):                                  # round windows with light inside
        a = math.radians(deg); M = at(2.26 * cos(a), 2.26 * sin(a), 2.55) @ rot("Z", deg) @ rot("Y", 90); m.cone(M @ at(0, 0, -.1), .34, .34, .16, 14, BRASS, hold=True); m.cone(M @ at(0, 0, -.02), .27, .27, .10, 14, (1.0, .78, .42), core=True)
        for q in (0, 90): m.box(M @ at(0, 0, .09) @ rot("Z", q), (.56, .03, .03), BRASS, hold=True)
    m.cone(at(0, 0, z), 2.42, 2.36, .18, 32, (.56, .52, .49)); m.cone(at(0, 0, z + .18), 2.24, 2.24, .12, 32, BRASS, hold=True); z += .3
    nu, nv, r = 40, 10, 2.16; gap = 3; dome = {}
    for i in range(nu + 1):
        for j in range(nv + 1): a = -pi / 2 + (i / nu) * 2 * pi; e = j / nv * pi / 2 * .985; dome[i, j] = m.bm.verts.new((r * cos(e) * cos(a), r * cos(e) * sin(a), z + r * sin(e))); m.paint([dome[i, j]], COPPER, vary=.10, hold=True)
    for i in range(nu):
        if i < gap or i >= nu - gap: continue
        for j in range(nv): m.bm.faces.new((dome[i, j], dome[i + 1, j], dome[i + 1, j + 1], dome[i, j + 1]))
    for i in list(range(gap, nu - gap + 1, 4)) + [nu - gap]: a = -pi / 2 + i / nu * 2 * pi; m.tube([(1.012 * r * cos(e) * cos(a), 1.012 * r * cos(e) * sin(a), z + 1.012 * r * sin(e)) for e in (j / 10 * pi / 2 * .985 for j in range(11))], .035, 5, BRASS, hold=True)
    m.ball(at(0, 0, z), (2.09, 2.09, 2.09), (.035, .04, .07), sub=3, hold=True)          # the dark inside
    m.ball(at(0, 0, z + r + .06), (.13, .13, .16), BRASS, hold=True)
    d = V((0, -cos(math.radians(42)), sin(math.radians(42)))); c = V((0, .1, z + .25)); T = lambda q: c + d * q
    m.tube([T(-.3), T(1.5)], .30, 14, (.18, .20, .26), hold=True); m.tube([T(1.4), T(2.75)], .22, 14, (.18, .20, .26), hold=True)
    for q, w in ((.6, .33), (1.45, .33), (2.05, .245), (2.72, .275)): m.tube([T(q), T(q + .10)], w, 14, BRASS, hold=True)
    m.tube([T(2.80), T(2.83)], .20, 14, (.55, .78, 1.0), core=True)
    A = V((0, -2.75, 1.15)); m.cone(at(A.x, A.y, .25), .24, .10, .52, 8, s)         # the armillary sphere in front of the door
    for ax, deg, w in (("X", 90, .42), ("X", 24, .40), ("Y", 62, .38), ("Y", -58, .36)): M = at(*A) @ rot(ax, deg); m.tube([M @ V((w * cos(i / 28 * 2 * pi), w * sin(i / 28 * 2 * pi), 0)) for i in range(29)], .016, 5, BRASS, hold=True)
    m.ball(at(*A), (.11, .11, .11), (1.0, .82, .50), sub=2, core=True); m.moss(-.12); m.save(16000)


rose(); garden(); diamond(); white_lantern(); observatory()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "places_models.blend"))
