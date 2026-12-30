"""
Builds every 3D model of the valley in Blender and saves them for the game.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/build_models.py

Result: assets/models/*.obj (vertex colours, no textures), assets/models/points.json (where lanterns hang, where twigs end)
and tools/valley_models.blend, to open and change by hand.  Material "core" = the part that lights up.
The hero tree grows with the branching of "One tree · four seasons" by @arpita_techai.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *


# ───────────── the 90 stone lanterns: four kinds ─────────────
def toro(kind):
    m = Model("toro_" + "abcd"[kind], 10 + kind); lean = rot("X", (0, 0, 9, -4)[kind]) @ rot("Y", (0, 2, -5, 0)[kind]); s = (.40, .39, .40)
    if kind == 3:                                                               # the low one with a wide roof, made for snow
        for a in range(3): m.tube([(.30 * math.cos(a * 2.094), .30 * math.sin(a * 2.094), -.1), (.27 * math.cos(a * 2.094), .27 * math.sin(a * 2.094), .3), (.16 * math.cos(a * 2.094), .16 * math.sin(a * 2.094), .55)], [.07, .06, .07], 5, s)
        base, sides, roof = .52, 6, .50
    else:
        sides = (6, 4, 6)[kind]; T = rot("Z", 45 if sides == 4 else 0)
        m.cone(lean @ T @ at(0, 0, -.12), .32, .28, .24, sides, s, .008); m.cone(lean @ T @ at(0, 0, .10), .22, .15, .10, sides, s, .006)
        m.cone(lean @ at(0, 0, .18), .115, .10, .46, 8 if kind != 1 else 4, s, .006); base, roof = .62, .40
    T = rot("Z", 45 if sides == 4 else 0); m.cone(lean @ T @ at(0, 0, base), .15, .29, .10, sides, s, .006); m.cone(lean @ T @ at(0, 0, base + .10), .29, .27, .05, sides, s, .006)
    for i in range(sides): a = (i + .0) / sides * 2 * math.pi + (math.pi / 4 if sides == 4 else 0); m.box(lean @ at(.19 * math.cos(a), .19 * math.sin(a), base + .275) @ rot("Z", math.degrees(a)), (.06, .06, .26), s)
    m.cone(lean @ T @ at(0, 0, base + .16), .145, .145, .23, sides, (1.0, .62, .26), core=True, vary=.02)
    m.cone(lean @ T @ at(0, 0, base + .40), .30, .27, .04, sides, s, .004); m.cone(lean @ T @ at(0, 0, base + .43), roof, .20, .10, sides, s, .010); m.cone(lean @ T @ at(0, 0, base + .53), .20, .06, .11, sides, s, .006)
    m.ball(lean @ at(0, 0, base + .68), (.055, .055, .075), s); m.moss((.05, .12, .55, .28)[kind])
    points.setdefault("toro_core", []).append([round(c, 3) for c in (lean @ V((0, 0, base + .27)))])
    m.save(500)


# ───────────── the four gates: 2.4 m wide inside, each season its own ─────────────
def beam(m, half, z, w, h, colour, lift=0.0, n=8, y=0.0, **kw):
    for i in range(n):
        f = lambda k: V((half * (2 * k / n - 1), y, z + lift * abs(2 * k / n - 1) ** 2.4)); a, b = f(i), f(i + 1); d = b - a
        m.box(Matrix.Translation((a + b) / 2) @ rot("Y", -math.degrees(math.atan2(d.z, d.x))), (d.length * 1.05, w, h), colour, vary=.05, **kw)


def gate(season):
    m = Model("gate_%d" % (season + 1), 30 + season); R = m.R; X = 1.40
    if season == 0:                                                             # spring: a cherry-wood torii with a blossoming vine
        red = (.58, .17, .15)
        for s in (-1, 1): m.cone(at(s * 1.46, 0, -.25), .30, .24, .45, 8, STONE, .01); m.tube([(s * 1.46, 0, .1), (s * 1.42, 0, 1.7), (s * 1.36, 0, 3.35)], [.17, .16, .14], 9, red)
        beam(m, 1.85, 2.84, .13, .20, red, n=4); beam(m, 2.25, 3.42, .26, .15, red, .24); beam(m, 2.38, 3.55, .36, .10, (.20, .12, .13), .28); m.box(at(0, 0, 3.13), (.16, .12, .42), red)
        vine = [(-1.42 + .22 * math.cos(t * .55), .22 * math.sin(t * .55), .1 + t * .115) for t in range(27)] + [(-1.3 + t * .17, -.10 - .04 * math.sin(t), 3.22 + .07 * math.sin(t * 1.3)) for t in range(13)]
        m.tube(vine, .025, 4, (.24, .17, .08), hold=True)
        for p in vine[2:]:
            for _ in range(3): q = V(p) + V([R.uniform(-.13, .13) for _ in range(3)]); m.leaf(q, (R.uniform(-1, 1), -1, R.uniform(-.2, 1)), R.uniform(.05, .10), (1.0, .60, .74) if R.random() < .72 else (.36, .50, .16))
        hang = [(-1.95, 0, 3.36), (1.95, 0, 3.36)]
    elif season == 1:                                                           # summer: a stone arch grown over with ivy
        grey = (.42, .42, .40); arch = []
        for s in (-1, 1):
            z = -.2
            for i in range(5): h = R.uniform(.46, .56); m.box(at(s * 1.46, 0, z + h / 2) @ rot("Z", R.uniform(-6, 6)), (.50 - .02 * i, .54, h * .97), grey, .04, .012); z += h
        for i in range(9): a = math.pi * (i + .5) / 9; m.box(at(1.50 * math.cos(a), 0, 2.32 + 1.42 * math.sin(a)) @ rot("Y", 90 - math.degrees(a)), (.52 if i != 4 else .46, .50 if i != 4 else .62, .46 if i != 4 else .62), grey, .04, .012)
        for s in (-1, 1): arch += [V((s * 1.46, 0, z)) for z in (.3, .7, 1.1, 1.5, 1.9, 2.3)]
        arch += [V((1.5 * math.cos(a), 0, 2.32 + 1.42 * math.sin(a))) for a in (math.pi * k / 14 for k in range(1, 14))]
        for p in arch:
            for _ in range(15): d = V((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-.5, 1))).normalized(); m.leaf(p + V((d.x * .32, d.y * .33, d.z * .32)), d, R.uniform(.07, .13), (.22, .46, .12) if R.random() < .8 else (.46, .66, .20))
        for x in (-.9, -.45, .1, .6, 1.0):
            L = R.uniform(.25, .6); top = 2.32 + 1.2 * math.sqrt(max(0, 1 - (x / 1.42) ** 2))
            for k in range(7): m.leaf((x + R.uniform(-.03, .03), -.18, top - L * k / 6), (0, -1, .3), .06, (.30, .54, .16))
        hang = [(-1.12, -.42, 3.10), (1.12, -.42, 3.10)]
    elif season == 2:                                                           # autumn: a timber gate with a thatched roof and maple leaves
        for s in (-1, 1):
            m.cone(at(s * 1.46, 0, -.25), .28, .25, .40, 4, STONE, .01); m.box(at(s * 1.46, 0, 1.6), (.24, .24, 3.1), WOOD, .02); m.box(at(s * 1.15, 0, 2.72) @ rot("Y", s * 45), (.12, .12, .75), WOOD)
            m.box(at(s * 1.46, 0, 3.05), (.16, 1.15, .16), WOOD)
        beam(m, 2.0, 2.98, .20, .20, WOOD, n=3); straw = (.66, .46, .18)
        for s in (-1, 1):
            for layer in range(4):
                for i in range(6): m.box(at(-1.75 + .70 * i, s * (.16 + .20 * layer), 3.86 - .17 * layer) @ rot("X", -s * 40), (.74, .40, .15), straw, rough=.022, vary=.16)
        m.tube([(-2.15, 0, 3.98), (0, 0, 3.94), (2.15, 0, 3.98)], .11, 6, (.42, .28, .12))
        for _ in range(150):
            if R.random() < .6: p = (R.uniform(-2.1, 2.1), y := R.uniform(-.85, .85), 4.0 - abs(y) * .80 + .06)
            else: s = R.choice((-1, 1)); p = (s * 1.46 + R.uniform(-.4, .4), R.uniform(-.5, .5), .05 + R.uniform(0, .1))
            m.leaf(p, (R.uniform(-.4, .4), R.uniform(-.4, .4), 1), R.uniform(.07, .12), R.choice(((.95, .32, .07), (.82, .13, .05), (1.0, .64, .12))))
        hang = [(-1.78, -.05, 2.88), (1.78, -.05, 2.88)]
    else:                                                                       # winter: heavy old stone under snow, with icicles
        ice = (.40, .44, .52)
        for s in (-1, 1): m.box(at(s * 1.48, 0, 0), (.72, .72, .42), ice, .05, .012); m.box(at(s * 1.46, 0, 1.6), (.44, .44, 2.9), ice, .06, .014); m.ball(at(s * 1.48, 0, .24), (.40, .40, .10), SNOW, hold=True)
        beam(m, 2.0, 2.90, .34, .28, ice, n=4, bevel=.03); beam(m, 2.35, 3.42, .48, .30, ice, .16, bevel=.04)
        beam(m, 2.38, 3.64, .54, .16, SNOW, .16, rough=.03, hold=True); beam(m, 1.98, 3.07, .30, .07, SNOW, n=5, rough=.015, hold=True)
        for i in range(24): x = -2.2 + 4.4 * (i + R.random() * .7) / 24; L = R.uniform(.12, .42); m.cone(at(x, -.20, 3.30 + .16 * abs(x / 2.35) ** 2.4) @ rot("X", 180), .032, 0, L, 4, (.72, .90, 1.10), hold=True)
        hang = [(-1.98, 0, 3.32), (1.98, 0, 3.32)]
    m.rope((-1.28, -.26, 2.98), (1.28, -.26, 2.98), .30)
    if season != 0: m.moss((0, .30, .10, -.25)[season])
    points["gate_%d" % (season + 1)] = hang; m.save(2000)


# ───────────── a paper lantern that swings from its string ─────────────
def hang():
    m = Model("hang", 50); m.tube([(0, 0, 0), (0, 0, -.32)], .008, 3, (.12, .08, .07)); m.cone(at(0, 0, -.36), .085, .06, .05, 8, (.16, .09, .08))
    prof = [(.09, -.36), (.165, -.42), (.195, -.52), (.195, -.60), (.165, -.70), (.09, -.76)]
    m.tube([(0, 0, z) for _, z in prof], [r for r, _ in prof], 10, (1.0, .56, .24), core=True, vary=.03); m.cone(at(0, 0, -.80), .06, .085, .05, 8, (.16, .09, .08)); m.tube([(0, 0, -.80), (0, 0, -1.0)], [.012, .022], 4, (.75, .18, .16)); m.save(300)


# ───────────── bridge, pavilion, tower, island ─────────────
def bridge():
    m = Model("bridge", 60); deck = lambda x: .42 + 1.9 * (1 - (x / 9.6) ** 2); red = (.52, .17, .13); n = 46
    for i in range(n):
        x = -9.6 + 19.2 * (i + .5) / n; m.box(at(x, 0, deck(x) - .05) @ rot("Y", math.degrees(math.atan(2 * 1.9 * x / 92.16))), (.39, 2.3, .08), WOOD, rough=.008, vary=.18)
    for y in (-1.08, 1.08):
        side = [(-9.6 + 1.2 * i, y, deck(-9.6 + 1.2 * i)) for i in range(17)]; m.tube([(x, y * .85, z - .2) for x, y, z in side], .13, 5, WOOD)
        for dz, r in ((.98, .055), (.55, .035)): m.tube([(x, y, z + dz) for x, y, z in side], r, 6, red)
        for i, (x, y_, z) in enumerate(side):
            if i % 2 == 0: m.box(at(x, y, z + .5), (.12, .12, 1.15), red); m.cone(at(x, y, z + 1.07), .085, .02, .14, 6, (.60, .46, .20))
        for x in (-4.8, 0, 4.8): m.tube([(x, y * .8, -3.5), (x, y * .8, deck(x) - .1)], .14, 7, WOOD)
    points["bridge"] = [(x, s * 1.12, deck(x) + .52) for x in (-7.2, -2.4, 2.4, 7.2) for s in (-1, 1)]; m.moss(-.15); m.save(3600)


def pavilion():
    m = Model("pavilion", 61); P = [(2.0 * math.cos(math.radians(60 * i + 30)), 2.0 * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    m.cone(at(0, 0, -.6), 2.9, 2.75, .82, 6, STONE, .02); m.cone(at(0, 0, .2), 2.5, 2.45, .24, 6, STONE, .01); m.cone(at(0, 0, .43), 2.3, 2.3, .03, 6, (.34, .21, .14))
    for i, (x, y) in enumerate(P):
        m.tube([(x, y, .4), (x, y, 3.0)], .10, 8, (.50, .17, .13)); q = P[(i + 1) % 6]; a, b = V((x, y, 2.85)), V((*q, 2.85)); m.tube([a, b], .085, 5, WOOD)
        if i != 4: m.tube([a - V((0, 0, 1.75)), b - V((0, 0, 1.75))], .05, 5, WOOD); mid = (a + b) / 2; m.box(at(mid.x * .86, mid.y * .86, .85) @ rot("Z", 60 * i + 150), (1.55, .38, .07), WOOD)
    prof = [(3.0, 2.86), (2.55, 3.05), (1.95, 3.42), (1.25, 3.95), (.62, 4.55), (.16, 5.05)]; ring = []
    for k, (r, z) in enumerate(prof):
        ring.append([m.bm.verts.new((r * (1.10 if k == 0 else 1.0) * math.cos(math.radians(60 * i + 30)), r * (1.10 if k == 0 else 1.0) * math.sin(math.radians(60 * i + 30)), z + (.16 if k == 0 else 0))) for i in range(6)]); m.paint(ring[-1], (.20, .24, .30), vary=.12)
    for a, b in zip(ring, ring[1:]):
        for i in range(6): m.bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]))
    m.bm.faces.new(ring[0][::-1]); m.bm.faces.new(ring[-1])
    for i in range(6): m.tube([(r * (1.10 if k == 0 else 1) * math.cos(math.radians(60 * i + 30)), r * (1.10 if k == 0 else 1) * math.sin(math.radians(60 * i + 30)), z + (.20 if k == 0 else .04)) for k, (r, z) in enumerate(prof)], .06, 5, (.30, .32, .36))
    m.cone(at(0, 0, 5.02), .20, .10, .16, 8, (.62, .47, .20)); m.ball(at(0, 0, 5.36), (.20, .20, .24), (1.0, .74, .38), core=True)
    points["pavilion"] = [(x * 1.28, y * 1.28, 2.92) for x, y in P]; m.moss(-.05); m.save(2000)


def tower():
    m = Model("tower", 62); s = (.44, .41, .44); z = -.8
    for k in range(9): h = .82; r = 1.62 - .095 * k; m.cone(at(0, 0, z) @ rot("Z", 11 * k), r, r - .07, h, 8, s, .025, vary=.12); z += h
    for k in range(20): a = k * .62; r = 1.62 - .058 * k; m.box(at(r * math.cos(a), r * math.sin(a), .2 + k * .31) @ rot("Z", math.degrees(a)), (.62, .55, .12), s, rough=.01)
    m.cone(at(0, 0, z), 1.05, 1.25, .25, 8, s, .01); z += .25
    for i in range(4): a = math.pi / 4 + i * math.pi / 2; m.tube([(.86 * math.cos(a), .86 * math.sin(a), z), (.80 * math.cos(a), .80 * math.sin(a), z + 1.6)], .11, 6, s)
    m.cone(at(0, 0, z + .28), .05, .40, .42, 6, (1.0, .80, .48), core=True); m.cone(at(0, 0, z + .70), .40, .02, .72, 6, (1.0, .80, .48), core=True)
    m.cone(at(0, 0, z + 1.6), 1.25, 1.05, .14, 8, s, .01); m.cone(at(0, 0, z + 1.74), 1.05, .10, .95, 8, (.24, .26, .34)); m.ball(at(0, 0, z + 2.78), (.10, .10, .16), (.62, .47, .20))
    points["tower_core"] = [0, 0, z + .8]; m.moss(.10); m.save(2000)


def island():
    m = Model("island", 63); R = m.R; rings = []; prof = [(0, .74), (1.2, .68), (2.2, .50), (3.1, .24), (3.7, -.04), (4.1, -.7), (4.2, -2.4)]
    for r, z in prof: rings.append([m.bm.verts.new((r * (1 + .06 * math.sin(i * 2.3)) * math.cos(i * math.pi / 9), r * (1 + .06 * math.sin(i * 2.3)) * math.sin(i * math.pi / 9), z + (R.uniform(-.03, .03) if r else 0))) for i in range(18)]) if r else rings.append([m.bm.verts.new((0, 0, z))])
    for r in rings[:4]: m.paint(r, (.24, .34, .11), hold=True)
    for r in rings[4:]: m.paint(r, (.36, .31, .28), hold=True)
    for i in range(18): m.bm.faces.new((rings[0][0], rings[1][i], rings[1][(i + 1) % 18]))
    for a, b in zip(rings[1:], rings[2:]):
        for i in range(18): m.bm.faces.new((a[i], b[i], b[(i + 1) % 18], a[(i + 1) % 18]))
    for i in range(17): a = i / 17 * 6.283 + R.uniform(-.1, .1); s = R.uniform(.22, .55); m.ball(at(3.62 * math.cos(a), 3.62 * math.sin(a), .02) @ rot("Z", R.uniform(0, 360)), (s * 1.2, s, s * .7), STONE)
    m.moss(.25); m.save(1500)


# ───────────── the hero cherry tree ─────────────
def hero():
    m = Model("hero_tree", 2027); R = random.Random(2026); MAX = 6; segs, twigs, forks = [], [], []; up = V((0, 0, 1))
    def perp(d, az): a = up if abs(d.z) < .9 else V((1, 0, 0)); p = d.cross(a).normalized(); return (p * math.cos(az) + d.cross(p).normalized() * math.sin(az)).normalized()
    turn = lambda d, ax, ang: (Matrix.Rotation(ang, 3, ax) @ d).normalized()
    def branch(p, d, length, rad, depth, az0, d0=0.0):
        n = 7 if depth == 0 else 5 if depth < 3 else 3; cur, d, r = p.copy(), d.copy(), rad; line = [(cur.copy(), r, d0)]
        for i in range(n):
            d = (d + V((R.uniform(-.15, .15), R.uniform(-.15, .15), R.uniform(-.06, .06)))).normalized()
            if depth >= 3: d = (d - V((0, 0, .05))).normalized()
            cur = cur + d * length / n; r *= .72 if depth == 0 and i == 0 else .95; db = d0 + (i + 1) / n * length; line.append((cur.copy(), r, db))
            if 2 <= depth < MAX and i == n // 2 and R.random() < .75: branch(cur, turn(d, perp(d, R.random() * 6.28), .7 + R.random() * .3), length * .5, r * .6, depth + 2, 0, db)
            if depth >= MAX - 1 and i >= n - 2: twigs.append((cur.copy(), db))
        segs.append((depth, line))
        if depth >= MAX: twigs.append((cur.copy(), d0 + length)); return
        forks.append((cur.copy(), depth)); k = 3 if depth == 0 or R.random() < .35 else 2
        for j in range(k):
            az = az0 + j / k * 6.283 + R.uniform(-.35, .35); c = turn(d, perp(d, az), .62 + R.random() * .15 if depth == 0 else .38 + R.random() * .32)
            if depth >= 2: c.z *= .82; c.normalize()
            branch(cur, c, length * (.95 if depth == 0 else .74 + R.random() * .12), r * (.66 if k == 3 else .76), depth + 1, az + 1.3, d0 + length)
    branch(V((0, 0, 0)), V((.04, .02, 1)).normalized(), 1.75, .27, 0, .4)
    k = 10.5 / max(p.z for _, l in segs for p, *_ in l); bark = (.27, .175, .14)
    for depth, line in segs:
        pts = [p * k for p, *_ in line]; rad = [max(r * k * 1.25, .018) for _, r, _ in line]; ds = [d * k for *_, d in line]
        if depth == 0:                                                          # the trunk: strands twisted around each other
            fine = [(pts[i].lerp(pts[i + 1], u / 3), rad[i] + (rad[i + 1] - rad[i]) * u / 3, ds[i] + (ds[i + 1] - ds[i]) * u / 3) for i in range(len(pts) - 1) for u in range(3)] + [(pts[-1], rad[-1], ds[-1])]
            for s in range(5):
                a0 = s * 1.2566; m.tube([p + V((math.cos(a0 + i * .17), math.sin(a0 + i * .17), 0)) * r * .52 - V((0, 0, .5 if i == 0 else 0)) for i, (p, r, _) in enumerate(fine)], [r * .60 for _, r, _ in fine], 7, bark, [d for *_, d in fine])
        elif depth < 6 or R.random() < .5: m.tube(pts, rad, 8 if depth < 2 else 5 if depth < 4 else 3, bark, ds)
    for i in range(9):                                                          # roots running over the island
        a = i / 9 * 6.283 + R.uniform(-.2, .2); L = R.uniform(1.5, 2.7); m.tube([(L * u * math.cos(a + .35 * math.sin(u * 4)), L * u * math.sin(a + .35 * math.sin(u * 4)), .74 - .10 * (L * u) ** 1.7 * .55 + .28 * (1 - u) ** 3 - .06) for u in (0.12, .3, .5, .7, .85, 1)], [.30, .22, .16, .11, .07, .03], 6, bark, [.1 + u for u in range(6)])
    rnd = lambda p, *x: [round(v, 3) for v in (*p, *x)]
    points["hero_twigs"] = [rnd(p * k, d * k) for p, d in twigs]; low = sorted((p * k for p, d in forks if 2 <= d <= 4 and 3.0 < p.z * k < 7.5 and (p * k).xy.length > 1.5), key=lambda p: math.atan2(p.y, p.x))
    points["hero_hang"] = [rnd(low[int(i * len(low) / 16)]) for i in range(16)] if len(low) >= 16 else [rnd(p) for p in low]
    m.moss(-.20); m.save(16000); print("twigs", len(twigs), "hang", len(points["hero_hang"]))


for i in range(4): toro(i); gate(i)
hang(); bridge(); pavilion(); tower(); island(); hero()
turn_y = lambda p: [round(p[0], 3), round(p[2], 3), round(-p[1], 3), *p[3:]]                       # Blender: z is up; the game: y is up
json.dump({k: turn_y(v) if not hasattr(v[0], "__len__") else [turn_y(p) for p in v] for k, v in points.items()}, open(os.path.join(OUT, "points.json"), "w"))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "valley_models.blend"), compress=True)
