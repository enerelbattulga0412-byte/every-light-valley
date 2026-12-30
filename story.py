"""
The year inside the valley: 90 stone lanterns climbing the hill, letters in the lotus flowers, wishes as stars and rare flowers,
four season gates, the fairy who flies ahead of you and the butterfly who shows the way.  What is lit comes from diary.py.
"""
import math, os
import numpy as np
import moderngl
from PIL import Image, ImageDraw, ImageFont

LAMPS = 90
TRAIL = (-78.0, -332.0)                       # the path runs down the valley on the right bank and climbs to the top of the hill
GATES = [(-94.0, 0), (-102.0, 1), (-110.0, 2), (-118.0, 3)]     # (z, season), on the left bank
GATE_OFF = 11.6
COLOURS = [(0.55, 0.85, 1.25), (1.25, 0.60, 0.85), (0.55, 1.15, 0.62), (1.30, 0.72, 0.28)]       # winter, spring, summer, autumn
MOODS = [dict(air=(0.88, 0.97, 1.14), water_tint=(0.80, 0.98, 1.22), snow=1.0, autumn=0.0),
         dict(air=(1.0, 1.0, 1.0), water_tint=(1.0, 1.0, 1.0), snow=0.0, autumn=0.0),
         dict(air=(0.98, 1.07, 0.92), water_tint=(0.72, 1.18, 0.95), snow=0.0, autumn=0.0),
         dict(air=(1.10, 0.94, 0.80), water_tint=(1.18, 0.88, 0.62), snow=0.0, autumn=1.0)]


def trail_off(z):
    """how far the path is from the middle of the river at z"""
    u = np.clip((z - TRAIL[0]) / (TRAIL[1] - TRAIL[0]), 0, 1)
    return 9.9 + 59.0 * u ** 1.35 + 2.6 * np.sin(u * 24.0) * np.minimum(1, u * 5) * np.minimum(1, (1 - u) * 8)


def keep_clear(x, z, river_x, margin=0.0):
    """True where neither the path nor a gate is in the way"""
    x, z = np.asarray(x, "f8"), np.asarray(z, "f8"); d = x - river_x(z) - trail_off(z)
    ok = ~((d > -1.0 - margin) & (d < 1.75 + margin) & (z < TRAIL[0] + 2 + margin) & (z > TRAIL[1] - 2 - margin))
    for gz, _ in GATES: ok &= np.hypot(x - (river_x(gz) - GATE_OFF), z - gz) > 2.1 + margin
    return ok


LIGHT_VS = """
#version 330
in vec3 i_pos; in vec3 i_col; in float i_size;
uniform mat4 vp; uniform float px_scale; out vec3 col;
void main(){ gl_Position = vp * vec4(i_pos, 1.0); col = i_col; gl_PointSize = clamp(i_size * px_scale / max(gl_Position.w, 0.1), 1.5, 240.0); }
"""
LIGHT_FS = """
#version 330
in vec3 col; uniform float gain; out vec4 frag;
void main(){ vec2 d = gl_PointCoord * 2.0 - 1.0; float r = dot(d, d); if (r > 1.0) discard;
  frag = vec4(col * gain * (exp(-r * 22.0) * 1.3 + exp(-r * 4.5) * 0.30) * (1.0 - r), 0.0); }
"""
GATE_VS = """
#version 330
in vec3 in_pos; in vec2 in_uv; in vec4 in_col; uniform mat4 vp; out vec2 uv; out vec4 col; out vec3 wp;
void main(){ uv = in_uv; col = in_col; wp = in_pos; gl_Position = vp * vec4(in_pos, 1.0); }
"""
GATE_FS = """
in vec2 uv; in vec4 col; in vec3 wp; uniform sampler2D tex; uniform float here; out vec4 frag;    // col.a: which season
void main(){
  vec2 q = uv * vec2(1.0, 1.35); float s = col.a;
  float w = fbm(q * 3.0 + vec2(0.0, -time * 0.35) + s * 7.0), v = fbm(q * 5.0 + w * 2.5 + time * 0.15);
  float edge = smoothstep(0.0, 0.10, uv.x) * smoothstep(1.0, 0.90, uv.x) * smoothstep(0.0, 0.04, uv.y) * smoothstep(1.0, 0.93, uv.y);
  float rim = 1.0 - edge, on = abs(here - s) < 0.5 ? 1.0 : 0.0;
  vec3 c = col.rgb * (0.16 + 0.75 * smoothstep(0.42, 0.75, v) + rim * 0.9) * (0.75 + 0.5 * on);
  vec2 g = (uv - vec2(0.5, 0.60)) / vec2(0.60, 0.40) + 0.5;
  float sign_ = 0.0; if (all(greaterThan(g, vec2(0.0))) && all(lessThan(g, vec2(1.0)))) sign_ = texture(tex, vec2((g.x + s) / 4.0, 1.0 - g.y)).r;
  c += vec3(1.0, 0.94, 0.82) * sign_ * (0.75 + 0.35 * on);
  float a = 0.30 + 0.25 * v + 0.45 * sign_;
  frag = vec4(c, a);
}
"""


def fairy_pictures(n=512):
    """the fairy, seen from behind: a small figure of light in a flower dress, and her wings"""
    k = 2; S = n * k
    body = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(body); P = lambda *q: [(x * S, y * S) for x, y in q]
    line = lambda a, b, w, c: (d.line(P(a, b), fill=c, width=int(w * S)), [d.ellipse((x * S - w * S / 2, y * S - w * S / 2, x * S + w * S / 2, y * S + w * S / 2), fill=c) for x, y in (a, b)])
    skin, hair = (255, 226, 190, 255), (196, 112, 58, 255)
    for a, b, c in (((.475, .66), (.462, .80), (.445, .93)), ((.525, .66), (.545, .79), (.575, .90))): line(a, b, .026, skin); line(b, c, .021, skin)
    for a, b, c in (((.455, .37), (.375, .45), (.31, .41)), ((.545, .37), (.625, .46), (.70, .43))): line(a, b, .021, skin); line(b, c, .017, skin)
    line((.5, .27), (.5, .34), .03, skin)
    for i, ang in enumerate((-46, 46, -30, 30, -15, 15, 0)):                      # the dress: petals of a cosmos
        a = math.radians(ang); L, w = .31 - .02 * abs(i % 3 - 1), .058; ax, ay = math.sin(a), math.cos(a); pts = []
        for t in np.linspace(0, 1, 24): pts.append((.5 + ax * L * t + ay * w * math.sin(math.pi * t ** .75), .465 + ay * L * t - ax * w * math.sin(math.pi * t ** .75)))
        for t in np.linspace(1, 0, 24): pts.append((.5 + ax * L * t - ay * w * math.sin(math.pi * t ** .75), .465 + ay * L * t + ax * w * math.sin(math.pi * t ** .75)))
        d.polygon(P(*pts), fill=((255, 150, 190, 255), (255, 176, 204, 255), (255, 200, 216, 255))[i // 2 % 3], outline=(255, 226, 170, 255), width=int(.004 * S))
    d.polygon(P((.452, .345), (.548, .345), (.535, .43), (.54, .49), (.46, .49), (.465, .43)), fill=(255, 132, 178, 255))
    d.ellipse((.437 * S, .155 * S, .563 * S, .295 * S), fill=hair); d.ellipse((.462 * S, .098 * S, .538 * S, .176 * S), fill=(214, 130, 70, 255))      # hair, tied up
    for x, y in ((.452, .185), (.476, .168), (.5, .163), (.524, .168), (.548, .185)): d.ellipse(((x - .013) * S, (y - .013) * S, (x + .013) * S, (y + .013) * S), fill=(255, 240, 190, 255))
    wings = Image.new("RGBA", (S, S), (0, 0, 0, 0)); w = ImageDraw.Draw(wings)
    for side in (-1, 1):
        for ang, L, wd, c in ((52, .47, .105, (190, 236, 255, 175)), (112, .33, .080, (255, 214, 240, 175))):
            a = math.radians(ang); ax, ay = side * math.sin(a), -math.cos(a); edge = []
            for t in np.linspace(0, 2, 60):
                u = t if t <= 1 else 2 - t; q = wd * math.sin(math.pi * u ** 1.5) * (1 if t <= 1 else -1); edge.append((.5 + ax * L * u - ay * q, .40 + ay * L * u + ax * q))
            w.polygon(P(*edge), fill=c, outline=(255, 246, 214, 255), width=int(.006 * S))
            for off in (-.5, 0, .5): w.line(P(*[(.5 + ax * L * u - ay * off * wd * math.sin(math.pi * u ** 1.5), .40 + ay * L * u + ax * off * wd * math.sin(math.pi * u ** 1.5)) for u in np.linspace(0, .97, 20)]), fill=(255, 250, 230, 190), width=int(.003 * S))
    return [im.resize((n, n), Image.LANCZOS) for im in (body, wings)]


class Story:
    def __init__(self, world, v):
        """world: the Valley, v: everything defined in valley.py"""
        self.w, self.ctx, ctx = world, world.ctx, world.ctx
        self.rx, self.bank_frame = v["rx"], v["bank_frame"]
        self.p_light = ctx.program(vertex_shader=LIGHT_VS, fragment_shader=LIGHT_FS)
        self.p_gate = ctx.program(vertex_shader=GATE_VS, fragment_shader=v["COMMON"] + GATE_FS)
        world.world_progs += [self.p_light, self.p_gate]
        self.season, self.save = 0, None
        self.mood = {k: np.array(x, "f8") for k, x in MOODS[1].items()}; self.dim = self.dim_goal = 0.0; self.flash = 0.0
        self.lit, self.lit_goal = np.zeros(LAMPS), np.zeros(LAMPS)
        self.letters, self.days, self.wishes, self.beams = [], {}, [], []
        self.fairy, self.fairy_v, self.trailing, self.show_fairy = np.array([0.0, 40.0, 0.0]), np.zeros(3), [], 0.0
        self.guide, self.guide_goal, self.guide_left = None, None, 0.0
        self.time, self.night, self.day = 0.0, 0.0, 0.0
        self.perch = None                             # where the fairy sits while she reads
        self._build()

    # ── building ──
    def _build(self):
        ctx, w = self.ctx, self.w; at = lambda x, z: float(w.hat(np.float32(x), np.float32(z))); R = np.random.default_rng(9)
        stone, rope, gate = [], [], []

        def box(c, ax, az, hx, hy, hz):
            """a stone block: centre, two directions along the ground, half sizes"""
            c, ax, az = np.array(c, float), np.array(ax, float), np.array(az, float); up = np.array([0, 1.0, 0]); s0 = R.random() * 5
            for n, a, b, hn, ha, hb in ((ax, az, up, hx, hz, hy), (-ax, az, up, hx, hz, hy), (az, ax, up, hz, hx, hy), (-az, ax, up, hz, hx, hy), (up, ax, az, hy, hx, hz), (-up, ax, az, hy, hx, hz)):
                q = lambda i, j: (*(c + n * hn + a * ha * i + b * hb * j), *n, s0 + ha * i * 0.5, s0 + hb * j * 0.5)
                for i, j in ((-1, -1), (1, -1), (-1, 1), (1, -1), (1, 1), (-1, 1)): stone.append(q(i, j))

        # the path: flat stones, and a lantern stand beside every 90th part of it
        zs = np.linspace(TRAIL[0], TRAIL[1], 290); xs = np.array([self.rx(z) for z in zs]) + trail_off(zs)
        for i, (x, z) in enumerate(zip(xs, zs)):
            j = min(i, len(zs) - 2); d = np.array([xs[j + 1] - xs[j], 0, zs[j + 1] - zs[j]]); d /= np.linalg.norm(d); s = np.array([-d[2], 0, d[0]])
            a = R.uniform(-0.25, 0.25); dx = d * math.cos(a) + s * math.sin(a); dz = s * math.cos(a) - d * math.sin(a); x += R.uniform(-0.12, 0.12)
            top = max(at(x + p * dx[0] * .3 + q * dz[0] * .42, z + p * dx[2] * .3 + q * dz[2] * .42) for p in (-1, 1) for q in (-1, 1))
            box((x, top - 0.10, z), dx, dz, R.uniform(0.27, 0.36), 0.14, R.uniform(0.40, 0.52))
        self.lamps = np.zeros((LAMPS, 3)); ex, ez = np.array([1.0, 0, 0]), np.array([0, 0, 1.0])
        for i, z in enumerate(np.linspace(TRAIL[0] - 0.5, TRAIL[1], LAMPS)):
            x = self.rx(z) + float(trail_off(z)) + 1.05; y = at(x, z)
            box((x, y + 0.02, z), ex, ez, 0.27, 0.16, 0.27); box((x, y + 0.45, z), ex, ez, 0.12, 0.30, 0.12); box((x, y + 0.80, z), ex, ez, 0.25, 0.055, 0.25)
            self.lamps[i] = x, y + 1.17, z
            w.blocks.append((x, z, 0.42, 1.2))
        self.lamp_inst = np.zeros((LAMPS, 7), "f4"); self.lamp_inst[:, :3] = self.lamps; self.lamp_inst[:, 3] = 0.40; self.lamp_inst[:, 5] = R.random(LAMPS)
        self.lamp_buf = ctx.buffer(self.lamp_inst.tobytes(), dynamic=True)
        sprite = lambda buf: ctx.vertex_array(w.p_sprite, [(w._quad(), "2f", "in_corner"), (buf, "3f 4f/i", "i_pos", "i_p")])
        self.lamp_va = sprite(self.lamp_buf)

        # the gates: two pillars, a double beam, a rope, and the light of a season between them
        self.gates = []
        for z, s in GATES:
            c = np.array([self.rx(z) - GATE_OFF, 0, z]); _, out, _ = self.bank_frame(z, -1)
            n = out * 0.66 + np.array([0, 0, -0.75]); n /= np.linalg.norm(n); a = np.array([-n[2], 0, n[0]]); y = at(c[0], c[2]); c[1] = y      # n: the way through
            for k in (-1, 1):
                p = c + a * 1.38 * k; g = at(p[0], p[2])
                box(p + [0, g - y + 0.05, 0], a, n, 0.34, 0.30, 0.34); box(p + [0, 1.65, 0], a, n, 0.20, 1.65, 0.20); w.blocks.append((p[0], p[2], 0.42, 3.4))
            box(c + [0, 2.86, 0], a, n, 1.62, 0.10, 0.13); box(c + [0, 3.36, 0], a, n, 2.0, 0.13, 0.25); box(c + [0, 3.55, 0], a, n, 2.2, 0.06, 0.32)
            t = np.linspace(-1, 1, 25); line = [c + a * 1.2 * k + n * 0.17 + np.array([0, 2.80 - 0.34 * (1 - k * k), 0]) for k in t]
            for i in range(24):
                d = line[i + 1] - line[i]; d /= np.linalg.norm(d); u = np.cross(n, d)
                for j in range(6):
                    e = lambda jj: n * math.cos(jj * math.pi / 3) + u * math.sin(jj * math.pi / 3)
                    f = lambda ii, jj: (*(line[ii] + e(jj) * 0.05), *e(jj), ii * 0.45, jj / 6)
                    rope += [f(i, j), f(i, j + 1), f(i + 1, j), f(i, j + 1), f(i + 1, j + 1), f(i + 1, j)]
            f = lambda i, j: (*(c + a * 1.18 * i + np.array([0, 0.12 + 2.62 * j, 0])), i * 0.5 + 0.5, j, *COLOURS[s], float(s))
            gate += [f(-1, 0), f(1, 0), f(-1, 1), f(1, 0), f(1, 1), f(-1, 1)]
            self.gates.append((c, n, a, s))
        solid = lambda data: ctx.vertex_array(w.p_tex, [(w._ibuf(np.array(data)), "3f 3f 2f", "in_pos", "in_nrm", "in_uv")])
        self.stone, self.rope = solid(stone), solid(rope)
        self.gate = ctx.vertex_array(self.p_gate, [(w._ibuf(np.array(gate)), "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        im = Image.new("L", (1024, 256), 0); d = ImageDraw.Draw(im); font = ImageFont.load_default(170)
        for i, r in enumerate(("I", "II", "III", "IV")): d.text((128 + 256 * i, 128), r, 255, font=font, anchor="mm")
        self.signs = self._picture(im)
        body, wings = fairy_pictures(); self.t_body, self.t_wings = self._picture(body), self._picture(wings)
        self.one = ctx.buffer(reserve=28, dynamic=True); self.one_va = sprite(self.one)
        self.light_buf = ctx.buffer(reserve=28 * 1200, dynamic=True); self.light_va = ctx.vertex_array(self.p_light, [(self.light_buf, "3f 3f 1f", "i_pos", "i_col", "i_size")])
        self.letter_va = self.wish_va = self.wish_stem = None; self.grid = np.linspace(-1, 1, 6)

    def _picture(self, im):
        t = self.ctx.texture(im.size, len(im.getbands()), im.tobytes()); t.build_mipmaps(); t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = False
        return t

    # ── what the sheet says ──
    def set_save(self, save, season, animate=False):
        """show this save file; returns the lamps and letters that are new since the last one"""
        old = set(self.days) if self.save is not None and season == self.season else set()
        was = {k for k, v in self.days.items() if v[1]}
        changed = season != self.season; self.save, self.season = save, season; self.days = save.season(season)
        lit = save.lit(season); self.lit_goal[:] = 0; self.lit_goal[lit] = 1
        if not animate: self.lit[:] = self.lit_goal
        # one letter for every note; each day has its own place on the river, so letters never move
        self.letters = [(np.array([self.rx(z) + 3.6 * math.sin(k * 2.4), 0.0, z]), k) for k, v in sorted(self.days.items()) if v[2] for z in [-70.0 - 2.75 * k]]
        self.wishes = []
        for i, (text, done, note) in enumerate(save.wishes):
            if not done: continue
            z = -74.0 - 37.0 * (i % 7) - 5.0 * (i // 7); side = -1 if i % 2 == 0 else 1; B = self.w.solid
            while (np.hypot(B[:, 0] - self.rx(z) - side * 9.0, B[:, 1] - z) < B[:, 2] + 0.9).any(): z -= 0.7          # not inside a bush
            x = self.rx(z) + side * 9.0
            az, el = math.radians(-34 + 68 * ((i * 0.382 + 0.2) % 1)), math.radians(17 + 17 * ((i * 0.618) % 1))
            self.wishes.append((np.array([x, float(self.w.hat(np.float32(x), np.float32(z))) + 1.05, z]), text, note, np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)])))
        w = self.w; sprite = lambda a: self.ctx.vertex_array(w.p_sprite, [(w._quad(), "2f", "in_corner"), (w._ibuf(a), "3f 4f/i", "i_pos", "i_p")])
        self.letter_va = sprite(np.array([(*p, 1.0, 0, k * 0.37 % 1, 0.8) for p, k in self.letters])) if self.letters else None
        self.wish_va = None
        if self.wishes:
            V = w._ibuf(np.array([(*p, 0.16, 1.0, 0.86, 0.62, i % 4, i * 0.31 % 1, 1.0) for i, (p, *_) in enumerate(self.wishes)])); lay = (V, "3f 3f 4f/i", "i_pos", "i_col", "i_p"); g = self.grid
            tri = np.array([(g[i + a], g[j + b]) for i in range(5) for j in range(5) for a, b in ((0, 0), (1, 0), (0, 1), (1, 0), (1, 1), (0, 1))])
            self.wish_va = self.ctx.vertex_array(w.p_fairy, [(w._ibuf(tri), "2f", "in_corner"), lay]); self.wish_stem = self.ctx.vertex_array(w.p_fairy, [(w._quad(), "2f", "in_corner"), lay])
        new_lamps = [k for k in lit if k not in was] if not changed else []
        if animate:
            self.beams = [(self.lamps[k], self.time + 0.10 * i) for i, k in enumerate(new_lamps[-12:])]; self.flash = 0.55 if new_lamps or set(self.days) - old else 0.15
        return new_lamps, sorted(set(self.days) - old)

    def send_guide(self, eye):
        """a glowing butterfly comes and leads to the lantern that was lit last"""
        lit = np.nonzero(self.lit_goal)[0]
        if len(lit): self.guide, self.guide_goal, self.guide_left = np.array(eye, float) + [1.5, 0.6, -4.0], int(lit[-1]), 6.0

    # ── one step of time ──
    def update(self, dt, eye=None, aim=None):
        """eye, aim: where we are and which way we look (None during the opening flight). Returns "found" when the butterfly has brought us there"""
        self.time += dt; to = lambda r: 1 - math.exp(-r * dt); done = None
        for k, goal in MOODS[self.season].items(): self.mood[k] = self.mood[k] + (np.array(goal) - self.mood[k]) * to(1.6)
        self.dim += (self.dim_goal - self.dim) * to(0.8); self.flash *= math.exp(-2.2 * dt)
        wait = np.zeros(LAMPS, bool)
        for p, s in self.beams: wait |= (self.lamps == p).all(1) & (self.time < s + 0.9)
        self.lit += np.where(wait, 0, self.lit_goal - self.lit) * to(3.0); self.beams = [b for b in self.beams if self.time < b[1] + 3.2]
        self.show_fairy += ((0.0 if eye is None else 1.0) - self.show_fairy) * to(2.0)
        if eye is not None:
            eye, aim = np.array(eye, float), np.array(aim, float); side = np.array([-aim[2], 0, aim[0]]); t = self.time
            goal = eye + aim * 2.9 + side * 0.32 * math.sin(t * 0.7) + np.array([0, -0.30 + 0.09 * math.sin(t * 1.9), 0])
            if self.perch is not None and math.dist(self.perch, eye) < 5.5:
                back = eye - self.perch; goal = self.perch + back / np.linalg.norm(back) * 0.75 + side * 0.32 + np.array([0, 0.25 + 0.06 * math.sin(t * 1.9), 0])
            goal[1] = max(goal[1], self.w.floor(goal[0], goal[2]) + 0.75)
            if np.linalg.norm(self.fairy - eye) > 30: self.fairy = goal + np.array([0, 2.0, 0])
            old = self.fairy; self.fairy = old + (goal - old) * to(5.5); self.fairy_v = (self.fairy - old) / max(dt, 1e-3)
            self.trailing = [q for q in self.trailing if t - q[1] < 1.5]
            if not self.trailing or t - self.trailing[-1][1] > 0.035:
                r = np.random.default_rng(int(t * 1000)).normal(0, 1, 3); self.trailing.append((self.fairy + r * 0.07, t, r))
        if self.guide is not None and eye is not None:
            goal = self.lamps[self.guide_goal] + np.array([0, 0.55, 0]); d = goal - self.guide; far = np.linalg.norm(d); lead = np.linalg.norm((self.guide - eye)[[0, 2]])
            if far > 0.3: self.guide = self.guide + d / far * min(far, 10.0 * max(0.0, min(1.0, (9.0 - lead) / 4.0)) * dt)
            self.guide[1] = max(self.guide[1], self.w.floor(self.guide[0], self.guide[2]) + 1.5)
            if far < 0.6 and (lead < 6.0 or self.guide_left < 6.0):
                if self.guide_left == 6.0: done = "found"
                self.guide_left -= dt
                if self.guide_left <= 0: self.guide = None
        return done

    def uniforms(self, light):
        """the season and the silence, on top of the time of day"""
        self.night, self.day = light["night"], light["day"]; dark = 1 - self.dim; out = dict(light); out["tint"] = tuple(float(a * b * dark) for a, b in zip(light["tint"], self.mood["air"]))
        out.update(air=tuple(float(a * (0.35 + 0.65 * dark)) for a in self.mood["air"]), water_tint=tuple(float(a) for a in self.mood["water_tint"]), snow=float(self.mood["snow"]), autumn=float(self.mood["autumn"]))
        return out

    def passed(self, old, new):
        """the season whose gate lies between two steps, or None"""
        for c, n, a, s in self.gates:
            f = lambda p: ((p[0] - c[0]) * n[0] + (p[1] - c[2]) * n[2], (p[0] - c[0]) * a[0] + (p[1] - c[2]) * a[2]); (d0, _), (d1, b) = f(old), f(new)
            if d0 * d1 <= 0 and d0 != d1 and abs(b) < 1.25: return s
        return None

    def near(self):
        """what the fairy is looking at: ("letter" / "lamp" / "wish", its number) or None"""
        f, best = self.fairy, (9.0, None)
        for kind, reach, items in (("letter", 2.3, [(p + [0, 0.7, 0], k) for p, k in self.letters]), ("wish", 1.7, [(q[0], i) for i, q in enumerate(self.wishes)]), ("lamp", 1.7, [(p, k) for k, p in enumerate(self.lamps)])):
            for p, k in items:
                d = math.dist(p, f) / reach
                if d < min(1.0, best[0]): best = (d, (kind, k))
        return best[1]

    def pick(self, o, d):
        """what the mouse points at, along the ray o + d: a list of places to walk through, or None"""
        best = (1e9, None); self.perch = None; o, d = np.array(o, float), np.array(d, float)
        spots = [(p + [0, 0.5, 0], 0.75, None) for p, _ in self.letters] + [(p, 0.6, None) for p in self.lamps] + [(q[0], 0.6, None) for q in self.wishes] + [(c + [0, 1.5, 0], 1.45, n) for c, n, a, s in self.gates]
        for p, r, n in spots:
            k = float((p - o) @ d)
            if 0.5 < k < min(70, best[0]) and np.linalg.norm(o + d * k - p) < r + k * 0.006:
                if n is None: best = (k, [(float(p[0]), float(p[2]))]); self.perch = p.copy()
                else:
                    self.perch = None; s = 1.0 if (p - o) @ n > 0 else -1.0; best = (k, [(p[0] - n[0] * 3.2 * s, p[2] - n[2] * 3.2 * s), (p[0] + n[0] * 3.4 * s, p[2] + n[2] * 3.4 * s)])
        return best[1]

    # ── drawing (called by Valley) ──
    def _one(self, prog, tex, kind, p, size, angle, phase, extra):
        self.one.write(np.array([*p, size, angle, phase, extra], "f4").tobytes()); prog["kind"].value = kind; tex.use(0); self.one_va.render(moderngl.TRIANGLE_STRIP, instances=1)

    def draw_solid(self, reflection):
        w = self.w; w.p_tex["tex"].value = 0
        w.tex["stone"].use(0); self.stone.render(); w.tex["rope"].use(0); self.rope.render()
        if reflection: return
        if self.wish_va:
            f = w.p_fairy; w.tex["fairy"].use(0); f["stem"].value = 0.0; self.wish_va.render(moderngl.TRIANGLES, instances=len(self.wishes))
            f["stem"].value = 1.0; self.wish_stem.render(moderngl.TRIANGLE_STRIP, instances=len(self.wishes))
        if self.letter_va:
            w.p_sprite["kind"].value = 0; w.tex["lotus"].use(0); self.letter_va.render(moderngl.TRIANGLE_STRIP, instances=len(self.letters))

    def draw_light(self, reflection, cam, px):
        ctx, w, t = self.ctx, self.w, self.time; s = w.p_sprite
        ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        self.signs.use(0); self.p_gate["tex"].value = 0; self.p_gate["here"].value = float(self.season); self.gate.render()
        self.lamp_inst[:, 6] = self.lit; self.lamp_buf.write(self.lamp_inst.tobytes()); s["kind"].value = 4; w.tex["lantern"].use(0)
        self.lamp_va.render(moderngl.TRIANGLE_STRIP, instances=LAMPS)
        if not reflection and self.guide is not None:
            self._one(s, w.tex["butterfly"], 7, self.guide + [0.25 * math.sin(t * 2.1), 0.18 * math.sin(t * 3.3), 0.2 * math.cos(t * 1.7)], 0.42, 0.2 * math.sin(t * 1.3), 0.3, min(1.0, self.guide_left))
        if not reflection and self.show_fairy > 0.02:
            lean = max(-0.5, min(0.5, float(self.fairy_v @ np.array([-(self.fairy - cam)[2], 0, (self.fairy - cam)[0]])) * -0.04))
            for tex, kind in ((self.t_wings, 7), (self.t_body, 6)): self._one(s, tex, kind, self.fairy, 0.40, lean, 0.1, self.show_fairy)
        # soft lights: lanterns, letters, the fairy's dust, wishes in the sky, a shaft of light on a new lantern
        L = []; gain = 1 - 0.65 * self.day
        for p, k in zip(self.lamps, self.lit):
            if k > 0.02: L.append((*p, *(np.array([1.0, 0.56, 0.22]) * k * (0.62 + 0.05 * math.sin(t * 5 + p[2]))), 1.9)); L.append((p[0] - 0.5, p[1] - 0.7, p[2], 0.42 * k, 0.21 * k, 0.07 * k, 4.6))
        for p, k in self.letters: b = 0.5 + 0.14 * math.sin(t * 1.6 + k); L.append((p[0], 0.75, p[2], 1.0 * b, 0.55 * b, 0.72 * b, 2.3)); h = 1.35 + 0.10 * math.sin(t * 1.3 + k * 1.7); L.append((p[0], h, p[2], 1.9, 1.45, 0.75, 0.55)); L += [(p[0] + 0.22 * math.sin(j * 2.1 + t), 0.5 + (t * 0.35 + j * 0.33 + k * 0.1) % 1.0, p[2] + 0.22 * math.cos(j * 2.1 + t), 1.1, 0.8, 0.45, 0.10) for j in range(3)]
        for p, *_ in self.wishes: L.append((*p, 0.12, 0.60, 0.48, 1.7))
        if not reflection:
            f = self.show_fairy; L.append((*self.fairy, 0.62 * f, 0.50 * f, 0.34 * f, 1.5))
            for p, s0, r in self.trailing: a = (t - s0) / 1.5; L.append((p[0], p[1] - 0.5 * a * a - 0.1, p[2], *(np.array([1.5, 1.15, 0.6]) * max(0.0, 1 - a) ** 1.5 * f), 0.05 + 0.03 * abs(r[0])))
            if self.guide is not None: g = min(1.0, self.guide_left); L.append((*self.guide, 1.0 * g, 0.62 * g, 0.45 * g, 2.0))
            for p, s0 in self.beams:
                a = t - s0
                if a > 0:
                    k = min(1, a * 2.5) * max(0, 1 - a / 3.2) ** 1.2
                    for h in np.linspace(0, 26, 46): L.append((p[0], p[1] + h, p[2], *(np.array([1.0, 0.80, 0.50]) * k * 0.62 * (1 - h / 30)), 1.7))
                    for i in range(8): h = (i * 3.1 + 20 - a * 9) % 24; L.append((p[0] + 0.4 * math.sin(i * 2.4 + a * 3), p[1] + h, p[2] + 0.4 * math.cos(i * 2.4 + a * 3), 1.6 * k, 1.3 * k, 0.9 * k, 0.16))
        if self.night > 0.02 and self.wishes:
            for i, (_, _, _, d) in enumerate(self.wishes):
                b = self.night * (1.0 + 0.25 * math.sin(t * 1.9 + i * 2)); q = cam + d * 900
                L += [(*q, 1.05 * b, 0.95 * b, 0.70 * b, 26.0), (*q, 0.25 * b, 0.35 * b, 0.60 * b, 70.0)]
            n = int(t / 8.0); a = (t - n * 8.0) / 1.3                                    # a wish that came true falls across the sky now and then
            if a < 1.0:
                d = self.wishes[n % len(self.wishes)][3]; way = np.array([0.50 if d[0] < 0 else -0.50, -0.22, 0.0])
                for j in range(34): u = a - j * 0.011; q = d + np.array([0, 0.10, 0]) + way * u; L.append((*(cam + q / np.linalg.norm(q) * 900), *(np.array([1.2, 1.15, 1.0]) * self.night * math.sin(math.pi * a) * (1 - j / 34) ** 1.6 * (u > 0)), 15.0 - 0.3 * j))
        if L:
            A = np.array(L[:1200], "f4")
            ctx.blend_func = moderngl.ONE, moderngl.ONE; ctx.enable(moderngl.PROGRAM_POINT_SIZE); self.w.ms.depth_mask = self.w.refl.depth_mask = False
            self.light_buf.orphan(); self.light_buf.write(A.tobytes()); self.p_light["px_scale"].value = px; self.p_light["gain"].value = gain; self.light_va.render(moderngl.POINTS, vertices=len(A))
            self.w.ms.depth_mask = self.w.refl.depth_mask = True
