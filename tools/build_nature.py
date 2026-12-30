"""
Everything that grows, floats and flies in the valley, as real 3D models:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/build_nature.py

Each plant comes in up to three weights: _0 to look at from close by, _1 for the middle distance, _2 for far away.
The number stored with every vertex ("dist") says how much of the plant's own colour it takes: 1 = petal, 0 = leaf, stem, centre.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

TAU = 2 * math.pi
lerp = lambda a, b, t: a + (b - a) * t
mixc = lambda a, b, t: tuple(lerp(x, y, max(0, min(1, t))) for x, y in zip(a, b))
STEM, LEAF, LEAF2 = (.13, .24, .06), (.12, .27, .06), (.24, .40, .10)


def sheet(m, f, nu, nv, col, mask=0.0, M=None):
    """a curved surface: f(u, v) -> place, col(u, v) -> colour;  u 0..1 along it, v -1..1 across"""
    rows = []
    for i in range(nu + 1):
        row = []
        for j in range(nv + 1):
            u, v = i / nu, 2 * j / nv - 1; p = V(f(u, v)); x = m.bm.verts.new(M @ p if M else p)
            x[m.col] = (*col(u, v), 1); x[m.dist] = mask(u, v) if callable(mask) else mask; x[m.hold] = 1; row.append(x)
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for j in range(nv):
            try: m.bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
            except ValueError: pass


def aim(d, spin=0.0):
    """turns z to the direction d"""
    return V((0, 0, 1)).rotation_difference(V(d).normalized()).to_matrix().to_4x4() @ rot("Z", math.degrees(spin))


# ───────────── flowers of the meadow: a whole plant, foot at 0, about 0.8 m high ─────────────
def head(m, M, kind, lod, R):
    """one flower looking along z, radius about 0.1"""
    fine = lod == 0
    if kind == "cosmos":
        n, L = 8, .115
        for k in range(n):
            a = k / n * TAU + R.uniform(-.06, .06); lift = R.uniform(.10, .30) + (.10 if k % 2 else 0); w = R.uniform(.044, .050); l = L * R.uniform(.92, 1.05); tone = R.uniform(.88, 1.06)
            def f(u, v):
                tip = 1 - .10 * (abs(math.sin(v * 4.7)) if fine else 0) * u ** 6
                return (v * w * (.20 + .95 * math.sin(min(1, u * 1.12) * 1.45) ** 1.1) * (1 - .16 * max(0, u - .8) * 5), .010 + u * l * tip, l * (lift * u - .34 * u * u + .10 * u ** 4) + .006 * (1 - v * v) * math.sin(u * 3) + (.0035 * math.cos(v * 9) * u if fine else 0))
            def c(u, v): s = tone * (.70 + .34 * u) * (1 - (.10 * (.5 + .5 * math.cos(v * 14)) if fine else 0)); return (s, s, s)
            sheet(m, f, *((6, 6) if fine else (2, 2)), c, 1.0, M @ rot("Z", math.degrees(a)))
        m.ball(M @ at(0, 0, .008), (.021, .021, .013), (.80, .50, .06), 1 if fine else 0, hold=True, vary=.12)
        if fine:
            for i in range(34): a, r = i * 2.4, .022 * math.sqrt(i / 34); m.box(M @ at(r * math.cos(a), r * math.sin(a), .021 - r * .25), (.0042, .0042, .011), (.98, .66, .10) if i % 3 else (.42, .20, .05), hold=True)
    elif kind == "daisy":
        n = 18 if fine else 9
        for k in range(n):
            a = k / n * TAU + R.uniform(-.05, .05); l = .088 * R.uniform(.9, 1.06); w = .0125 if fine else .024; lift = R.uniform(-.05, .22); s = R.uniform(.88, 1.05)
            f = lambda u, v: (v * w * math.sin(.35 + min(1, u) * 2.35) ** .7, .016 + u * l, l * (lift * u - .22 * u * u) + .003 * (1 - v * v)); sheet(m, f, *((4, 2) if fine else (1, 2)), lambda u, v: (s * (.80 + .2 * u),) * 3, 1.0, M @ rot("Z", math.degrees(a)))
        m.ball(M @ at(0, 0, .004), (.027, .027, .016), (.92, .60, .06), 2 if fine else 0, hold=True, vary=.15)
    elif kind == "anemone":
        for ring, (n, l, lift) in enumerate(((6, .092, .42), (6, .078, .75)) if fine else ((6, .092, .5),)):
            for k in range(n):
                a = (k + .5 * ring) / n * TAU + R.uniform(-.08, .08); w = .043; s = R.uniform(.86, 1.05)
                f = lambda u, v: (v * w * math.sin(.25 + min(1, u) * 2.2) ** .8, .008 + u * l * (1 - .08 * v * v), l * (lift * u - .10 * u * u + .30 * u * v * v * .5))
                sheet(m, f, *((5, 4) if fine else (2, 2)), lambda u, v: tuple(s * mixc((1.35, 1.35, 1.35), (.72 + .3 * u,) * 3, u * 4)[i] for i in range(3)), lambda u, v: min(1, .15 + u * 3.5), M @ rot("Z", math.degrees(a)))
        m.ball(M @ at(0, 0, .012), (.014, .014, .012), (.03, .03, .05), 1 if fine else 0, hold=True)
        if fine:
            for i in range(26): a = i / 26 * TAU + R.uniform(-.1, .1); r = R.uniform(.019, .029); m.tube([(M @ V((.010 * math.cos(a), .010 * math.sin(a), .012))), (M @ V((r * math.cos(a), r * math.sin(a), .026)))], [.0008, .0022], 3, (.05, .04, .07), hold=True)


def plant(kind, lod):
    m = Model(f"{kind}_{lod}", 7 + len(kind)); R = random.Random(90 + len(kind)); heads = 1 if kind == "lupin" else 3
    for h in range(heads):
        a = h / 3 * TAU + .5; lean = R.uniform(.09, .20); H = (.86, .70, .56)[h] * R.uniform(.96, 1.04); top = V((math.cos(a) * lean, math.sin(a) * lean, H)); bend = R.uniform(-.05, .05)
        pts = [V((top.x * t ** 1.6 + bend * math.sin(t * 3.1), top.y * t ** 1.6, top.z * t)) for t in ([i / 7 for i in range(8)] if lod == 0 else [0, .5, 1])]
        if lod < 2: m.tube(pts, [lerp(.0085, .0045, i / (len(pts) - 1)) for i in range(len(pts))], 6 if lod == 0 else 3, STEM, hold=True)
        else: sheet(m, lambda u, v: (top.x * u + v * .007, top.y * u, top.z * u), 1, 1, lambda u, v: STEM)
        if kind == "lupin":                                                     # a tall spike of small bells
            n = (90, 26, 9)[lod]
            for i in range(n):
                t = i / n; b = i * 2.4; r = .048 * (1 - t) ** .7 + .010; z = H * (.42 + .62 * t); s = (.030, .046, .085)[lod] * (1.08 - .7 * t); c = mixc((1.0, .92, .98), (.70, .74, .66), t)
                p = V((top.x * (z / H) ** 1.6 + math.cos(b) * r, top.y * (z / H) ** 1.6 + math.sin(b) * r, z)); d = V((math.cos(b), math.sin(b), .35 + t)).normalized(); M = Matrix.Translation(p) @ aim(d, i)
                if lod == 0:
                    for q in (-1, 1): sheet(m, lambda u, v: (q * (.32 * math.sin(u * 2.6) * s + .02 * s) , v * .36 * s * math.sin(.3 + u * 2.3), u * s), 2, 2, lambda u, v: tuple(k * (.65 + .4 * u) for k in c), 1.0, M)
                else: sheet(m, lambda u, v: (v * .42 * s * math.sin(.5 + u * 2.0), .12 * s * (1 - v * v), u * s - .2 * s), 1, 2 if lod == 1 else 1, lambda u, v: tuple(k * (.7 + .35 * u) for k in c), 1.0, M)
            continue
        look = V((math.cos(a) * .45 + R.uniform(-.15, .15), math.sin(a) * .45 + R.uniform(-.15, .15), 1)); M = Matrix.Translation(top) @ aim(look, R.uniform(0, 6)); M = M @ Matrix.Scale((1.0, .92, .80)[h] * (1.10 if lod else 1.0), 4)
        if lod < 2:
            head(m, M, kind, lod, R)
            if lod == 0: m.cone(M @ at(0, 0, -.022), .004, .016, .026, 7, STEM, hold=True)
        else:                                                                   # far away: a small star
            n = 5 if kind != "daisy" else 6; c0 = m.bm.verts.new(M @ V((0, 0, .004))); c0[m.col] = (*((.85, .55, .1) if kind != "anemone" else (.3, .3, .3)), 1); c0[m.dist] = .35; r = .105 if kind != "daisy" else .095
            ring = [m.bm.verts.new(M @ V((r * math.cos(k / n * TAU), r * math.sin(k / n * TAU), .012))) for k in range(n)]
            for v in ring: v[m.col] = (.95, .95, .95, 1); v[m.dist] = 1.0
            for k in range(n): m.bm.faces.new((c0, ring[k], ring[(k + 1) % n]))
    # leaves
    if lod == 0:
        for i in range(16 if kind == "cosmos" else 11):
            z = R.uniform(.03, .52); a = R.uniform(0, TAU); L = R.uniform(.10, .20)
            if kind == "cosmos":                                                # feathery
                for k in range(5): b = a + (k - 2) * .34; l = L * (1 - .12 * abs(k - 2)); sheet(m, lambda u, v: (math.cos(b) * l * u * .9 + v * .0035 * -math.sin(b), math.sin(b) * l * u * .9 + v * .0035 * math.cos(b), z + l * (.75 * u - .45 * u * u)), 3, 1, lambda u, v: mixc(LEAF, LEAF2, u))
            elif kind == "lupin":                                               # a hand of leaflets
                for k in range(7): b = k / 7 * TAU; c = V((math.cos(a) * L * .7, math.sin(a) * L * .7, z + .06)); sheet(m, lambda u, v: (c.x + math.cos(b) * .085 * u - math.sin(b) * v * .013 * math.sin(.3 + u * 2.6), c.y + math.sin(b) * .085 * u + math.cos(b) * v * .013 * math.sin(.3 + u * 2.6), c.z + .05 * u - .07 * u * u), 3, 2, lambda u, v: mixc(LEAF, LEAF2, u * (1 - abs(v) * .5)))
            else: sheet(m, lambda u, v: (math.cos(a) * L * u * .9 - math.sin(a) * v * .022 * math.sin(.2 + u * 2.7), math.sin(a) * L * u * .9 + math.cos(a) * v * .022 * math.sin(.2 + u * 2.7), z * .5 + L * (.95 * u - .75 * u * u) + .008 * v * v), 4, 2, lambda u, v: mixc(LEAF, LEAF2, u * .7 + .3 * (1 - abs(v))))
    elif lod == 1:
        for i in range(7): z = .05 + i * .06; a = i * 2.4; L = .16; sheet(m, lambda u, v: (math.cos(a) * L * u - math.sin(a) * v * .016 * (1 - u), math.sin(a) * L * u + math.cos(a) * v * .016 * (1 - u), z + L * (.9 * u - .6 * u * u)), 2, 1, lambda u, v: mixc(LEAF, LEAF2, u))
    m.save(99999)


def bloom():
    """a single open flower without a stem: jumps out of the water, floats, is a wish"""
    m = Model("bloom", 3); head(m, Matrix.Scale(9.0, 4), "anemone", 0, random.Random(4)); m.save(9999)
    m = Model("petal", 3); sheet(m, lambda u, v: (v * .55 * math.sin(.25 + u * 2.2), u * 2 - 1, .30 * u * u + .28 * v * v), 4, 2, lambda u, v: (.86 + .14 * u,) * 3, 1.0); m.save(99)


def grass(lod):
    m = Model(f"grass_{lod}", 11); R = random.Random(3); n = (16, 11, 6)[lod]
    for i in range(n):
        a = R.uniform(0, TAU); r = R.uniform(.0, .13); b = a + R.uniform(-.8, .8); L = R.uniform(.45, 1.0); w = (.0075, .011, .020)[lod] * R.uniform(.8, 1.2); bend = R.uniform(.12, .55) * L; x, y = r * math.cos(a), r * math.sin(a); tone = R.uniform(.8, 1.2); dry = R.random() < .14
        root, tip = ((.05, .10, .025), (.27, .40, .10)) if not dry else ((.16, .15, .06), (.62, .52, .26))
        sheet(m, lambda u, v: (x + math.cos(b) * bend * u * u - math.sin(b) * v * w * (1 - u ** 2.2), y + math.sin(b) * bend * u * u + math.cos(b) * v * w * (1 - u ** 2.2), L * (u - .18 * u * u * bend / L * 2)), (5, 3, 1)[lod], 1, lambda u, v: tuple(k * tone for k in mixc(root, tip, u ** .8)))
        if lod == 0 and i % 5 == 0:                                             # an ear of seeds
            t = V((x + math.cos(b) * bend, y + math.sin(b) * bend, L * (1 - .36 * bend / L)))
            for k in range(9): m.ball(Matrix.Translation(t + V((math.cos(b) * .012 * k, math.sin(b) * .012 * k, -.004 * k * k * .3))) @ rot("X", k * 40), (.004, .004, .009), (.66, .54, .28), 0, hold=True)
    m.save(9999)


# ───────────── on the water ─────────────
def lotus(lod):
    m = Model(f"lotus_{lod}", 21); R = random.Random(8); rings = ((9, .98, 14, .30), (9, .90, 34, .29), (8, .76, 54, .25), (6, .56, 70, .19)) if lod < 2 else ((7, .98, 22, .42), (6, .74, 55, .34)); nu, nv = ((9, 6), (3, 2), (2, 2))[lod]
    for r, (n, L, up, w) in enumerate(rings):
        for k in range(n):
            a = (k + .5 * (r % 2)) / n * TAU + R.uniform(-.07, .07); e = math.radians(up + R.uniform(-6, 6)); l = L * R.uniform(.94, 1.05); s = R.uniform(.94, 1.04)
            def f(u, v):
                wd = w * max(0, math.sin(min(1, u * .97 + .03) * math.pi) ** .62 * (1 - .25 * u)); ang = e + .85 * (u - .35) * (1 - up / 130); y = .05 + l * u * math.cos(e + .30 * u); z = .06 + l * (u * math.sin(e) + .22 * u * u * math.cos(e)); cup = .42 * wd * v * v
                return (v * wd, y - cup * math.sin(e), z + cup * math.cos(e) + (.006 * math.sin(v * 11) * u if lod == 0 else 0))
            def c(u, v):
                base = mixc((.98, .93, .74), (.99, .80, .84), u * 2.2); base = mixc(base, (.93, .30, .50), (u - .42) * 1.7); vein = 1 - (.09 * (.5 + .5 * math.cos(v * 22)) * (1 - abs(v)) if lod == 0 else 0); return tuple(x * vein * s for x in base)
            sheet(m, f, nu, nv, c, 1.0, rot("Z", math.degrees(a)))
    m.cone(at(0, 0, .10), .055, .115, .15, (16, 8, 5)[lod], (.72, .68, .18), hold=True)
    if lod == 0:
        for i in range(13): a, q = i * 2.4, .095 * math.sqrt(i / 13); m.ball(at(q * math.cos(a), q * math.sin(a), .253), (.011, .011, .007), (.42, .46, .10), 1, hold=True)
        for i in range(70): a = i * 2.4; q, h = R.uniform(.14, .23), R.uniform(.17, .27); m.tube([(.07 * math.cos(a), .07 * math.sin(a), .09), (q * .8 * math.cos(a), q * .8 * math.sin(a), h * .8), (q * math.cos(a), q * math.sin(a), h)], [.0035, .0035, .008], 3, (.99, .74, .16), hold=True)
    elif lod == 1:
        for i in range(12): a = i / 12 * TAU; sheet(m, lambda u, v: (math.cos(a) * (.07 + .12 * u) - math.sin(a) * v * .02, math.sin(a) * (.07 + .12 * u) + math.cos(a) * v * .02, .10 + .13 * u), 1, 1, lambda u, v: (.99, .74, .16))
    m.save(99999)


def pad(lod):
    m = Model(f"pad_{lod}", 23); nu, nv = ((9, 72), (3, 20), (1, 9))[lod]; R = random.Random(2)
    def f(u, v):
        a = v * (math.pi - .13 * min(1, .3 + u)); rim = max(0, u - .86) / .14; wave = .022 * math.sin(a * 5 + 1) * u * u + .014 * math.sin(a * 11) * u ** 4
        return (u * math.cos(a) * (1 - .03 * rim), u * math.sin(a) * (1 - .03 * rim), .010 + .055 * rim ** 1.5 + wave * .8 - .012 * (1 - u) + (.010 * abs(math.cos(a * 9)) * math.sin(u * 3) if lod == 0 else 0))
    def c(u, v):
        a = v * math.pi; vein = abs(math.cos(a * 9)) ** 14 * (1 - u * .6) if lod == 0 else 0; g = mixc((.13, .27, .07), (.20, .36, .09), .5 + .5 * math.sin(a * 3 + u * 4)); g = mixc(g, (.40, .52, .20), vein * .8); g = mixc(g, (.42, .20, .10), max(0, u - .90) * 6); return g
    sheet(m, f, nu, nv, c); m.save(9999)


# ───────────── things that fly ─────────────
def butterfly(lod):
    m = Model(f"butterfly_{lod}", 31); black = (.02, .015, .015); n = (12, 10) if lod == 0 else (2, 2)
    for s in (-1, 1):
        def fore(u, v): r = u; a = math.radians(lerp(6, 66, v * .5 + .5)); L = .98 * (1 - .20 * (1 - (v * .5 + .5)) ** 2 + .05 * math.sin(v * 7) * u) * (.86 + .14 * (v * .5 + .5)); return (s * (.03 + r * L * math.cos(a)), r * L * math.sin(a) + .08, .03 * math.sin(u * 3))
        def hind(u, v): a = math.radians(lerp(-74, 4, v * .5 + .5)); L = .72 * (1 + .05 * math.cos(v * 13) * u - .12 * v * v); return (s * (.03 + u * L * math.cos(a)), u * L * math.sin(a) + .02, .02 * math.sin(u * 3) - .012)
        def paint(edge, cells):
            def c(u, v):
                vein = abs(math.sin((v + 1) * cells * math.pi / 2)); k = 1.0 if u < edge else 0.0; dot = u > edge + .04 and u < .97 and abs(math.sin((v + 1) * cells * math.pi)) > .75
                return (.95, .93, .88) if dot else black if (vein < .22 and u > .25) or not k or u < .06 else tuple(x * (.75 + .4 * u) for x in (1, 1, 1))
            def mk(u, v): c_ = c(u, v); return 1.0 if c_[0] > .3 and not (u > edge) else 0.0
            return c, mk
        c, mk = paint(.80, 4); sheet(m, fore, *n, c, mk); c, mk = paint(.78, 5); sheet(m, hind, *n, c, mk)
    if lod == 0:
        m.ball(at(0, .06, 0), (.045, .13, .05), (.06, .045, .04), 2, hold=True); m.ball(at(0, -.20, -.01), (.032, .22, .034), (.07, .05, .04), 2, hold=True); m.ball(at(0, .22, .01), (.04, .045, .04), (.05, .04, .04), 1, hold=True)
        for s in (-1, 1): m.tube([(s * .015, .25, .02), (s * .08, .38, .07), (s * .15, .50, .09)], [.005, .004, .006], 4, black, hold=True); m.ball(at(s * .15, .51, .09), (.011, .016, .011), black, 1, hold=True)
    else: m.box(at(0, 0, 0), (.06, .5, .05), black, hold=True)
    m.save(9999)


def sky_lantern(lod):
    m = Model(f"sky_lantern_{lod}", 33); nu, nv = ((14, 32), (5, 10))[lod]
    prof = lambda u: .46 + .27 * math.sin(min(1, u * 1.12) * math.pi * .62) if u < .82 else lerp(.71, .10, ((u - .82) / .18) ** 1.5)
    def f(u, v): a = v * math.pi; r = prof(u) * (1 + (.018 * math.cos(a * 8) * math.sin(u * 3) if lod == 0 else 0)) * (1 + .012 * math.sin(u * 19 + a * 3)); return (r * math.cos(a), r * math.sin(a), -.9 + 1.9 * (u if u < .82 else .82 + .13 * math.sin((u - .82) / .18 * 1.57)))
    def c(u, v): k = 1.25 - .80 * u; seam = .80 if lod == 0 and abs(math.sin(v * math.pi * 4)) < .10 else 1; return tuple(x * k * seam for x in mixc((1.0, .62, .20), (.92, .30, .16), u * 1.1))
    sheet(m, f, nu, nv, c, lambda u, v: u)
    for x in m.bm.faces: x.material_index = 1
    if lod == 0:
        m.tube([(.465 * math.cos(i / 24 * TAU), .465 * math.sin(i / 24 * TAU), -.9) for i in range(25)], .014, 5, (.30, .19, .09), hold=True)
        for a in (0, 1.5708): m.tube([(.46 * math.cos(a), .46 * math.sin(a), -.9), (-.46 * math.cos(a), -.46 * math.sin(a), -.9)], .006, 4, (.25, .2, .15), hold=True)
        m.box(at(0, 0, -.88), (.13, .13, .05), (.35, .25, .15), hold=True); m.cone(at(0, 0, -.86), .075, .0, .30, 8, (3.0, 2.0, .8), core=True)
    m.save(9999)


# ───────────── twigs: blossom, leaf, oleander, needles ─────────────
def flower5(m, M, r, lod, R, col=(1, 1, 1), notch=True):
    for k in range(5):
        f = lambda u, v: (v * r * .52 * math.sin(.35 + u * 1.75), .06 * r + u * r * (1 - (.13 if notch else 0) * (1 - abs(v)) * u ** 4), r * (.34 * u - .16 * u * u + .12 * v * v * u)); s = R.uniform(.92, 1.04)
        sheet(m, f, *((3, 2) if lod == 0 else (1, 1)), lambda u, v: tuple(x * s for x in mixc((.92, .42, .52), col, .25 + u * 2.2)), lambda u, v: min(1, .4 + u), M @ rot("Z", 72 * k))
    if lod == 0:
        for i in range(9): a = i * 2.4; q = r * R.uniform(.14, .30); p, e = M @ V((0, 0, .03 * r)), M @ V((q * math.cos(a), q * math.sin(a), r * R.uniform(.34, .48))); m.tube([p, e], [r * .012, r * .032], 3, (.95, .72, .30), hold=True)


def sprig(name, lod):
    m = Model(f"{name}_{lod}", 41); R = random.Random(17)
    if name == "cherry":
        m.tube([(-.15, 0, -.03), (0, .01, 0), (.16, -.01, .05)], [.007, .005, .003], 5 if lod == 0 else 3, (.20, .12, .10), hold=True)
        for i in range((8, 7, 5)[lod]):
            d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(.25, 1))).normalized(); p = d * R.uniform(.09, .16)
            if lod < 2: flower5(m, Matrix.Translation(p) @ aim(d, R.uniform(0, 6)), .082 if lod == 0 else .092, lod, R)
            else: M = Matrix.Translation(p) @ aim(d, i); sheet(m, lambda u, v: (v * .10, (u - .5) * .2, .02 * u), 1, 1, lambda u, v: (.96, .90, .92), 1.0, M)
    elif name == "leaf":
        for i in range((11, 9, 6)[lod]):
            d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(.1, .7))).normalized(); L = R.uniform(.15, .22) * (1.15 if lod else 1); w = L * .27; M = Matrix.Translation(d * .03) @ aim(d, R.uniform(0, 6)); s = R.uniform(.78, 1.12)
            f = lambda u, v: (v * w * math.sin(min(1, u) * math.pi) ** .75 * (1 - .3 * u) * (1.0 if lod < 2 else 1.2), .30 * L * u * u + .16 * w * abs(v) * (1 if lod == 0 else 0), u * L)
            sheet(m, f, *((5, 2), (2, 2), (2, 1))[lod], lambda u, v: (s * (1.18 if abs(v) < .1 and lod == 0 else .92),) * 3, 1.0, M)
    elif name == "oleander_leaf":
        m.tube([(0, 0, -.35), (0, 0, .30)], .008, 4, (.22, .24, .10), hold=True)
        for i in range((15, 12, 7)[lod]):
            z = -.30 + .62 * (i // 3) / 5 if lod < 2 else -.25 + .08 * i; a = i * TAU / 3 + (i // 3) * 1.0; L = R.uniform(.30, .44); w = (.030, .032, .05)[lod]; s = R.uniform(.8, 1.1); up = .9 + .8 * (i / 15)
            sheet(m, lambda u, v: (v * w * math.sin(.12 + min(1, u) * 2.95) ** .8, L * u * .82, L * (up * u * .75 - .42 * u * u) + .010 * abs(v)), *((6, 2), (3, 2), (2, 1))[lod], lambda u, v: tuple(x * s for x in ((.30, .42, .16) if abs(v) < .1 and lod == 0 else mixc((.07, .17, .05), (.13, .26, .07), u))), 0, at(0, 0, z) @ rot("Z", math.degrees(a)))
    elif name == "oleander":
        for i in range((9, 7, 5)[lod]): d = V((R.gauss(0, .8), R.gauss(0, .8), 1)).normalized(); p = V((d.x * .22, d.y * .22, d.z * .20 - .1)); flower5(m, Matrix.Translation(p) @ aim(d, R.uniform(0, 6)), .125, min(lod, 1), R, notch=False)
        if lod == 0:
            for i in range(8): d = V((R.gauss(0, .7), R.gauss(0, .7), 1)).normalized(); m.cone(Matrix.Translation(d * .10) @ aim(d), .010, .014, .12, 5, (.86, .22, .42), hold=True)
    elif name == "needles":
        twig = [(-.42 + .84 * t, .03 * math.sin(t * 5), -.16 * t * t) for t in (i / 6 for i in range(7))]; m.tube(twig, [.012 - .0014 * i for i in range(7)], 4 if lod == 0 else 3, (.26, .16, .10), hold=True)
        for i in range((190, 64, 20)[lod]):
            t = R.random(); q = V((-.42 + .84 * t, .03 * math.sin(t * 5), -.16 * t * t)); a = R.uniform(0, TAU); d = V((.55, math.cos(a), math.sin(a) * .8 + .15)).normalized(); L = R.uniform(.13, .22); w = (.0028, .0060, .016)[lod]; s = R.uniform(.75, 1.2); side = d.cross(V((.3, .2, 1))).normalized() * w
            vs = [m.bm.verts.new(q - side), m.bm.verts.new(q + side), m.bm.verts.new(q + d * L + V((0, 0, -.02)))]; m.bm.faces.new(vs)
            for v, c in zip(vs, ((.05, .11, .04), (.05, .11, .04), (.17, .29, .10))): v[m.col] = (*[x * s for x in c], 1)
    m.save(9999)


# ───────────── trees ─────────────
def pine(kind, lod):
    m = Model(f"pine_{'abc'[kind]}_{lod}", 50 + kind); R = random.Random(60 + kind); bark = (.17, .115, .085); slim = (.21, .17, .25)[kind]           # 1 m high, scaled in the valley
    dark, light = (.030, .070, .034), (.085, .155, .060)
    if lod == 2:
        for lvl in range(6):
            z = .12 + .145 * lvl; r = slim * (1.05 - lvl / 6.2); n = 8; top = m.bm.verts.new((0, 0, z + .24)); top[m.col] = (*light, 1); ring = []
            for k in range(n * 2): a = (k + lvl * .7) / (2 * n) * TAU; q = r * (1.0 if k % 2 else .62) * R.uniform(.85, 1.15); v = m.bm.verts.new((q * math.cos(a), q * math.sin(a), z - (.028 if k % 2 else -.02))); v[m.col] = (*(mixc(dark, light, .75) if k % 2 else dark), 1); ring.append(v)
            for k in range(2 * n): m.bm.faces.new((top, ring[k], ring[(k + 1) % (2 * n)]))
        m.cone(at(0, 0, -.03), .016, .010, .2, 5, bark, hold=True); m.save(999); return
    m.tube([(0, 0, -.03), (.003, 0, .3), (0, .002, .65), (0, 0, .99)], [.019, .014, .008, .0015], 9 if lod == 0 else 5, bark, hold=True)
    levels = (26, 13)[lod]
    for i in range(levels):
        t = i / (levels - 1); z = .11 + .85 * t; n = (9, 7)[lod] if t < .85 else 5; r = slim * (1.03 - t) ** .85 * (1 - .28 * max(0, .12 - t) / .12) + .012
        for k in range(n):
            a = (k + R.uniform(-.25, .25)) / n * TAU + i * 1.9; L = r * R.uniform(.78, 1.12); droop = lerp(.50, -.15, t) * R.uniform(.8, 1.2); tone = R.uniform(.75, 1.2); ca, sa = math.cos(a), math.sin(a)
            P = lambda u: V((ca * L * u, sa * L * u, z + L * (-droop * u + .32 * droop * u ** 3 + .10 * u))); side = V((-sa, ca, 0)); q = (9, 4)[lod]
            for j in range(q):                                                  # twigs to both sides, needles hanging under them
                u0 = .10 + .88 * j / q; w = L * (.42, .50)[lod] * math.sin(.55 + 2.3 * u0) * R.uniform(.85, 1.15); p0, p1 = P(u0), P(min(1.05, u0 + (.17, .34)[lod]))
                for s in (-1, 1):
                    tip = p0 + side * s * w + (p1 - p0) * .95 + V((0, 0, -w * .28)); vs = [m.bm.verts.new(p0), m.bm.verts.new(p1), m.bm.verts.new(tip)]; m.bm.faces.new(vs)
                    for v, c in zip(vs, (dark, mixc(dark, light, .55), light)): v[m.col] = (*[x * tone * (.75 + .4 * u0) for x in c], 1)
                    if lod == 0: d = m.bm.verts.new((p0 + tip) / 2 + V((0, 0, -L * .13))); d[m.col] = (*[x * tone for x in dark], 1); e = [m.bm.verts.new(p0), m.bm.verts.new(tip)]; [v.__setitem__(m.col, (*[x * tone for x in mixc(dark, light, .4)], 1)) for v in e]; m.bm.faces.new((e[0], e[1], d))
    m.save(99999)


def cherry_tree(kind):
    """trunk and branches; the blossom is put on its twigs by the game"""
    m = Model("cherry_tree_" + "abc"[kind], 70 + kind); R = random.Random(300 + kind); bark = (.235, .155, .13); segs, tips = [], []
    def grow(p, d, L, r, depth):
        n = 6 if depth == 0 else 4; line = [(p.copy(), r)]
        for i in range(n): d = (d + V((R.uniform(-.17, .17), R.uniform(-.17, .17), R.uniform(-.05, .09 if depth < 3 else .02)))).normalized(); p = p + d * L / n; r *= .93; line.append((p.copy(), r)); (depth >= 3 and tips.append(p.copy()))
        segs.append((depth, line))
        if depth == 5: return
        k = 3 if depth < 2 else 2; a0 = R.uniform(0, 6)
        for j in range(k):
            ax = d.cross(V((.2, .1, 1)) if abs(d.z) < .9 else V((1, 0, 0))).normalized(); ax = Matrix.Rotation(a0 + j / k * TAU + R.uniform(-.4, .4), 3, d) @ ax; c = (Matrix.Rotation(R.uniform(.5, .85) if depth == 0 else R.uniform(.35, .72), 3, ax) @ d).normalized(); c.z = max(c.z * .85, -.15); grow(p, c.normalized(), L * R.uniform(.70, .86), r * (.66 if k == 3 else .74), depth + 1)
    grow(V((0, 0, -.3)), V((R.uniform(-.15, .15), R.uniform(-.15, .15), 1)).normalized(), 2.5, .30, 0)
    for depth, line in segs:
        if depth == 0: line = [(p, r * (1.55 if i == 0 else 1.12 if i == 1 else 1)) for i, (p, r) in enumerate(line)]
        m.tube([p for p, _ in line], [max(r, .012) for _, r in line], (12, 9, 7, 5, 4, 3)[depth], bark)
    for i in range(6): a = i / 6 * TAU + R.uniform(-.2, .2); L = R.uniform(.8, 1.3); m.tube([(L * u * math.cos(a + .3 * u), L * u * math.sin(a + .3 * u), .22 * (1 - u) ** 2 - .12 * u) for u in (.1, .35, .65, 1)], [.17, .12, .07, .03], 6, bark)
    points["cherry_tree_" + "abc"[kind]] = [[round(c, 3) for c in p] for p in tips]; m.moss(-.05); m.save(99999); print("tips", len(tips))


def rock(kind, lod):
    m = Model(f"rock_{'abc'[kind]}_{lod}", 80); off = V((kind * 7.3, 2.1, 5.5)); m.ball(at(0, 0, 0), (1, 1, 1), (.36, .335, .325), (4, 2)[lod], hold=False, vary=.05)
    for v in m.bm.verts:
        d = v.co.normalized(); n = noise.noise(d * 1.1 + off) * .42 + noise.noise(d * 2.6 + off) * .20 + noise.noise(d * 6 + off) * .075 + (noise.noise(d * 14 + off) * .03 if lod == 0 else 0); c = noise.noise(d * 5 + off * 2)
        q = d * (1 + n); q = V((q.x * 1.2, q.y * .95, q.z * .72)); s = 1 + c * .45 + n * .5; v.co = q; v[m.col] = (*[x * s for x in v[m.col][:3]], 1)
    m.moss(.10); m.save(99999)


def slab(kind):
    m = Model("slab_" + "ab"[kind], 85 + kind); R = random.Random(5 + kind); n = 11; base = [(1 + R.uniform(-.13, .10)) for _ in range(n)]; rings = []
    for r, z in ((1.0, -.30), (1.0, .055), (.955, .092), (.80, .104), (.42, .108)): rings.append([m.bm.verts.new((r * base[i] * (abs(math.cos(i / n * TAU)) ** .7 * math.copysign(1, math.cos(i / n * TAU))) * .36, r * base[i] * (abs(math.sin(i / n * TAU)) ** .7 * math.copysign(1, math.sin(i / n * TAU))) * .54, z + R.uniform(-.006, .006))) for i in range(n)]); m.paint(rings[-1], (.44, .425, .41), vary=.07)
    for a, b in zip(rings, rings[1:]):
        for i in range(n): m.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    m.bm.faces.new(rings[-1]); m.moss(-.42); m.save(999)


def numeral(i, text):
    m = Model(f"numeral_{i + 1}", 90); cu = bpy.data.curves.new("n", "FONT"); cu.body = text; cu.size = 1; cu.extrude = .045; cu.bevel_depth = .012; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    ob = bpy.data.objects.new("n", cu); bpy.context.collection.objects.link(ob); bpy.context.view_layer.update(); me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); vs = [m.bm.verts.new(V((v.co.x, -v.co.z, v.co.y))) for v in me.vertices]
    for p in me.polygons:
        try: m.bm.faces.new([vs[k] for k in p.vertices]).material_index = 1
        except ValueError: pass
    m.paint(vs, (1.0, .92, .76), vary=.0, hold=True); bpy.data.objects.remove(ob); m.save(2000)


# ───────────── the fairy: about 1 high, looks along -y ─────────────
def fairy():
    skin, hair, R = (.74, .47, .35), (.30, .13, .055), random.Random(12)
    J = dict(hip=((0, 0, .50), .050), waist=((0, .003, .575), .036), chest=((0, 0, .665), .047), neck=((0, .004, .735), .018), chin=((0, .002, .765), .017))
    for s, n in ((-1, "l"), (1, "r")):
        J.update({n + "h": ((s * .032, 0, .47), .037), n + "k": ((s * .040, -.012 - .012 * (s > 0), .275), .023), n + "c": ((s * .042, .008, .19), .021), n + "a": ((s * .040, .024 + .02 * (s > 0), .075), .0115), n + "t": ((s * .043, -.012, .022), .010),
                  n + "s": ((s * .062, .002, .705), .021), n + "e": ((s * .120, .018, .600), .0135), n + "w": ((s * .172, -.030, .545), .0095), n + "f": ((s * .193, -.052, .528), .0085)})
    E = [("hip", "waist"), ("waist", "chest"), ("chest", "neck"), ("neck", "chin")] + [e for n in "lr" for e in (("hip", n + "h"), (n + "h", n + "k"), (n + "k", n + "c"), (n + "c", n + "a"), (n + "a", n + "t"), ("chest", n + "s"), (n + "s", n + "e"), (n + "e", n + "w"), (n + "w", n + "f"))]
    names = list(J); me = bpy.data.meshes.new("b"); me.from_pydata([J[k][0] for k in names], [(names.index(a), names.index(b)) for a, b in E], []); ob = bpy.data.objects.new("b", me); bpy.context.collection.objects.link(ob); bpy.context.view_layer.objects.active = ob
    ob.modifiers.new("Skin", "SKIN").use_smooth_shade = True
    for i, k in enumerate(names): me.skin_vertices[0].data[i].radius = (J[k][1],) * 2; me.skin_vertices[0].data[i].use_root = k == "hip"
    ob.modifiers.new("Sub", "SUBSURF").levels = 2; bpy.context.view_layer.update(); ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); m = Model("fairy_body", 95)
    vs = [m.bm.verts.new(v.co) for v in ev.vertices]; m.paint(vs, skin, vary=.0, hold=True); [m.bm.faces.new([vs[k] for k in p.vertices]) for p in ev.polygons]; bpy.data.objects.remove(ob)
    # head and face
    H = m.ball(at(0, -.004, .815), (.046, .052, .060), skin, 4, hold=True, vary=0)
    for v in H:
        x, y, z = v.co.x, v.co.y, v.co.z - .815
        if z < 0: v.co.x *= 1 + z * 5.2; v.co.y += z * .10 * (y < 0)
        if y < -.02:
            v.co.y -= .0062 * math.exp(-((x / .0062) ** 2 + ((z + .012) / .008) ** 2)) + .0022 * math.exp(-((x / .005) ** 2 + ((z - .004) / .016) ** 2)) + .0035 * math.exp(-((x / .012) ** 2 + ((z + .030) / .005) ** 2)); v.co.y += .0055 * sum(math.exp(-(((x - s * .019) / .010) ** 2 + ((z - .004) / .008) ** 2)) for s in (-1, 1))
            lip, cheek = math.exp(-((x / .012) ** 2 + ((z + .0305) / .0042) ** 2) * 1.6), .35 * sum(math.exp(-(((x - s * .026) / .012) ** 2 + ((z + .013) / .010) ** 2)) for s in (-1, 1)); c = mixc(mixc(skin, (.90, .42, .36), cheek), (.72, .18, .20), lip * 1.1); v[m.col] = (*c, 1)
    for s in (-1, 1):
        e = at(s * .0185, -.0445, .8195); m.ball(e, (.0092, .0052, .0048), (.80, .77, .74), 2, hold=True, vary=0); m.ball(e @ at(0, -.0030, 0), (.0056, .0028, .0050), (.13, .075, .04), 2, hold=True, vary=0); m.ball(e @ at(0, -.0050, 0), (.0030, .0012, .0030), (.01, .008, .008), 1, hold=True, vary=0); m.ball(e @ at(0, .0004, .0030), (.0102, .0054, .0036), mixc(skin, (.55, .28, .24), .45), 2, hold=True, vary=0)
        m.tube([(s * .0095, -.0490, .8240), (s * .0185, -.0510, .8272), (s * .0285, -.0445, .8238)], [.0009, .0017, .0009], 4, (.06, .03, .02), hold=True); m.tube([(s * .009, -.0510, .8350), (s * .019, -.0510, .8385), (s * .030, -.0430, .8350)], [.0010, .0013, .0005], 4, (.25, .12, .06), hold=True)
        m.ball(at(s * .0465, .004, .812), (.006, .011, .016), skin, 2, hold=True, vary=0)
        for k in range(4): b = V((s * .193, -.052, .528)); d = V((s * (.45 + .12 * k), -.75 + .22 * k, -.42)).normalized(); m.tube([b, b + d * .013, b + d * .024 + V((0, 0, -.003))], [.0042, .0034, .0022], 5, skin, hold=True, vary=0)
    # hair: a cap, long strands swept back, a bun, small flowers
    m.ball(at(0, .010, .829), (.0505, .0520, .0545), hair, 3, hold=True, vary=.05)
    for i in range(150):
        a = R.uniform(-1.95, 1.95); s0 = R.uniform(.2, 1); x, y = math.sin(a), math.cos(a); L = R.uniform(.10, .22) * (1.15 - .30 * abs(a)); w = R.uniform(-.012, .012); tone = R.uniform(.7, 1.5)
        pts = [(x * .030 * s0, .008 + y * .026 * s0, .882 - .010 * s0), (x * .049, .010 + y * .050, .846), (x * .054, .014 + y * .056, .800), (x * .050 + w, .026 + y * .058, .800 - L * .55), (x * .040 + 2 * w, .040 + y * .050 + R.uniform(-.01, .02), .800 - L)]
        m.tube(pts, [.0040, .0056, .0056, .0044, .0008], 4, tuple(k * tone for k in hair), hold=True, vary=.06)
    for i in range(11): a = -1.25 + 2.5 * i / 10 + math.pi; flower5(m, Matrix.Translation((math.sin(a) * .0535, .006 + math.cos(a) * .050 * .9, .856 + .010 * abs(math.sin(a * 1)))) @ aim((math.sin(a), math.cos(a), .75), i), .0125, 0, R, (1.0, .92, .94))
    # the dress: a bodice and three layers of petals
    sheet(m, lambda u, v: ((.0515 - .013 * math.sin(u * 3.0)) * 1.08 * math.cos(v * math.pi), (.0465 - .013 * math.sin(u * 3.0)) * 1.05 * math.sin(v * math.pi), .515 + .165 * u + .008 * math.cos(v * math.pi * 6) * (u > .95)), 9, 36, lambda u, v: mixc((.92, .42, .58), (.98, .70, .78), u))
    for layer, (n, L, spread, z, c0, c1) in enumerate(((9, .245, .60, .535, (.74, .20, .38), (.90, .52, .64)), (9, .200, .78, .545, (.80, .30, .48), (.92, .62, .72)), (8, .145, 1.0, .553, (.86, .42, .56), (.94, .74, .80)))):
        for k in range(n):
            a = (k + .5 * (layer % 2)) / n * TAU; w = .052 - .006 * layer
            f = lambda u, v: (v * w * math.sin(.40 + min(1, u) * 1.95) * 1.05, .040 + L * spread * .62 * (u - .22 * u * u) + .010 * v * v + .005 * math.sin(v * 7 + k) * u, z - L * (.16 * u + .84 * u ** 1.25) * (1 - .06 * abs(v) ** 3) + .004 * math.cos(v * 8) * u)
            sheet(m, f, 10, 8, lambda u, v: tuple(q * (1 - .10 * abs(math.sin(v * 12)) * (1 - u * .5)) for q in mixc(c0, c1, u * 1.05)), 0, rot("Z", math.degrees(a)))
    m.save(60000)
    # wings: two pairs, clear with veins;  "dist" = distance from the back
    m = Model("fairy_wings", 96)
    for s in (-1, 1):
        for ang, L, w, droop in ((47, .47, .118, 0), (-22, .34, .088, .02)):
            a = math.radians(ang); d, n = V((s * math.cos(a), .12, math.sin(a))), V((-s * math.sin(a), 0, math.cos(a)))
            f = lambda u, v: tuple(V((s * .010, .046, .665 - droop)) + d * L * u * (1 - .04 * v * v) + n * v * w * math.sin(math.pi * min(1, u * .97 + .015) ** 1.35) ** .8 + V((0, .035 * math.sin(u * 2.4) + .012 * v * v, 0)))
            def c(u, v): vein = min(1, abs(math.sin((v + .15 * u) * 7)) * 3.2) * min(1, abs(math.sin(u * 15 + abs(v) * 3)) * 4); rim = 1 if abs(v) > .93 or u > .97 else 0; return mixc((1.15, 1.0, .80), mixc((.50, .80, .92), (.95, .66, .90), u * .8 + .25 * v), vein * (1 - rim))
            sheet(m, f, 26, 14, c, lambda u, v: u)
    m.save(9999)


for l in range(3): [plant(k, l) for k in ("cosmos", "daisy", "anemone", "lupin")]; grass(l); lotus(l); pad(l); [sprig(k, l) for k in ("cherry", "leaf", "oleander_leaf", "oleander", "needles")]; [pine(k, l) for k in range(3)]
for l in range(2): butterfly(l); sky_lantern(l); [rock(k, l) for k in range(3)]
bloom(); [cherry_tree(k) for k in range(3)]; [slab(k) for k in range(2)]; [numeral(i, t) for i, t in enumerate(("I", "II", "III", "IV"))]; fairy()
json.dump({k: [[p[0], p[2], -p[1]] for p in v] for k, v in points.items()}, open(os.path.join(OUT, "points_nature.json"), "w"))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "nature_models.blend"), compress=True)
