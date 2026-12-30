"""
The year inside the valley: 90 stone lanterns climbing the hill, letters in the lotus flowers, wishes as stars and rare flowers,
four season gates, goals as lights over the pavilion and columns on the hilltop tower, the hero cherry tree, the weather of the mood,
the fairy who flies ahead of you and the butterfly who shows the way.  What is lit comes from diary.py, the shapes from Blender (models.py).
The hero tree and its seasons that climb from the roots come from "One tree · four seasons" by @arpita_techai.
"""
import math, os
import numpy as np
import moderngl
import models

LAMPS = 90
TRAIL = (-78.0, -332.0)                       # the path runs down the valley on the right bank and climbs to the top of the hill
GATES = [(-94.0, 0), (-102.0, 1), (-110.0, 2), (-118.0, 3)]     # (z, season), on the left bank
GATE_OFF = 11.6
COLOURS = [(1.25, 0.60, 0.85), (0.55, 1.15, 0.50), (1.35, 0.80, 0.24), (0.55, 0.85, 1.25)]       # I blossom, II green, III gold, IV snow
MOODS = [dict(air=(1.0, 1.0, 1.0), water_tint=(1.0, 1.0, 1.0)), dict(air=(0.98, 1.06, 0.93), water_tint=(0.72, 1.18, 0.95)),
         dict(air=(1.09, 0.97, 0.80), water_tint=(1.12, 0.92, 0.66)), dict(air=(0.88, 0.97, 1.14), water_tint=(0.80, 0.98, 1.22))]
TREE_Z, BRIDGE_Z = -215.0, -150.0              # the island with the hero tree; the bridge
PAVILION, TOWER = (-162.0, -15.8), (-338.0, 69.0)                  # (z, how far from the middle of the river)
GARDEN, WATCH = (-77.0, -18.5), (-71.0, 21.0)                       # two places of our own: the white roses on the left, the observatory on the right
SPOTS = [(*GARDEN, 5.6), (*WATCH, 6.2), (*PAVILION, 3.9), (*TOWER, 2.9), (BRIDGE_Z, 10.0, 2.0), (BRIDGE_Z, -10.0, 2.0)]


def trail_off(z):
    """how far the path is from the middle of the river at z"""
    u = np.clip((z - TRAIL[0]) / (TRAIL[1] - TRAIL[0]), 0, 1)
    return 9.9 + 59.0 * u ** 1.35 + 2.6 * np.sin(u * 24.0) * np.minimum(1, u * 5) * np.minimum(1, (1 - u) * 8)


def keep_clear(x, z, river_x, margin=0.0):
    """True where neither the path nor a gate is in the way"""
    x, z = np.asarray(x, "f8"), np.asarray(z, "f8"); d = x - river_x(z) - trail_off(z)
    ok = ~((d > -1.0 - margin) & (d < 1.75 + margin) & (z < TRAIL[0] + 2 + margin) & (z > TRAIL[1] - 2 - margin))
    for gz, _ in GATES: ok &= np.hypot(x - (river_x(gz) - GATE_OFF), z - gz) > 2.1 + margin
    for sz, off, rad in SPOTS: ok &= np.hypot(x - river_x(sz) - off, z - sz) > rad + margin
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
in vec2 uv; in vec4 col; in vec3 wp; uniform float here; out vec4 frag;    // col.a: which season
void main(){
  vec2 q = uv * vec2(1.0, 1.35); float s = col.a;
  float w = fbm(q * 3.0 + vec2(0.0, -time * 0.35) + s * 7.0), v = fbm(q * 5.0 + w * 2.5 + time * 0.15);
  float edge = smoothstep(0.0, 0.10, uv.x) * smoothstep(1.0, 0.90, uv.x) * smoothstep(0.0, 0.04, uv.y) * smoothstep(1.0, 0.93, uv.y);
  float rim = 1.0 - edge, on = abs(here - s) < 0.5 ? 1.0 : 0.0;
  vec3 c = col.rgb * (0.16 + 0.75 * smoothstep(0.42, 0.75, v) + rim * 0.9) * (0.75 + 0.5 * on);
  float a = 0.30 + 0.25 * v; c *= 1.0 - 0.45 * day;
  frag = vec4(c, a);
}
"""


BEAM_VS = """
#version 330
in vec2 in_corner; in vec3 i_pos; in vec3 i_col; in vec2 i_size; uniform mat4 vp; uniform vec3 cam_right; out vec2 q; out vec3 col;
void main(){ q = in_corner; col = i_col; vec3 r = normalize(vec3(cam_right.x, 0.0, cam_right.z)); gl_Position = vp * vec4(i_pos + r * in_corner.x * i_size.x + vec3(0.0, (in_corner.y * 0.5 + 0.5) * i_size.y, 0.0), 1.0); }
"""
BEAM_FS = """
#version 330
in vec2 q; in vec3 col; uniform float gain; out vec4 frag;
void main(){ float x = q.x * q.x, h = q.y * 0.5 + 0.5; frag = vec4(col * gain * (exp(-x * 40.0) * 0.9 + exp(-x * 6.0) * 0.28) * (1.0 - x) * pow(1.0 - h, 1.3) * smoothstep(0.0, 0.01, h), 0.0); }
"""
RAIN_VS = """
in vec2 in_corner; in vec4 i_seed; uniform mat4 vp; uniform vec3 cam_right; out float a; out float flake; out vec2 q;
void main(){
  vec3 box = vec3(26.0, 15.0, 26.0); vec3 p0 = i_seed.xyz * box; vec3 wp = cam_pos; flake = snow;
  p0.y -= time * mix(13.0 + 4.0 * i_seed.w, 1.6 + i_seed.w, flake); p0.x += mix(0.0, sin(time * 0.9 + i_seed.w * 20.0) * 0.8, flake);
  vec3 p = mod(p0 - cam_pos, box) - box * 0.5 + cam_pos;
  float d = distance(p, cam_pos); vec2 s = mix(vec2(0.0045 + 0.0006 * d, 0.30), vec2(0.030), flake);
  p += cam_right * in_corner.x * s.x + vec3(0.05, 1.0, 0.0) * in_corner.y * s.y; q = in_corner;
  a = smoothstep(0.7, 2.5, d) * smoothstep(13.0, 8.0, d); if (p.y < 0.0) a = 0.0; gl_Position = vp * vec4(p, 1.0);
}
"""
RAIN_FS = """
in float a; in float flake; in vec2 q; out vec4 frag;
void main(){ float m = flake > 0.5 ? smoothstep(1.0, 0.3, length(q)) * 0.9 : (1.0 - q.y * q.y) * 0.30; float k = a * m * rain; frag = vec4((vec3(0.62, 0.70, 0.82) * mix(vec3(1.0), tint, 0.75) + 0.05) * k, k * 0.7); }
"""


class Story:
    def __init__(self, world, v):
        """world: the Valley, v: everything defined in valley.py"""
        self.w, self.ctx, ctx = world, world.ctx, world.ctx
        self.rx, self.bank_frame = v["rx"], v["bank_frame"]
        self.p_light = ctx.program(vertex_shader=LIGHT_VS, fragment_shader=LIGHT_FS)
        self.p_gate = ctx.program(vertex_shader=GATE_VS, fragment_shader=v["COMMON"] + GATE_FS)
        P = lambda vs, fs: ctx.program(vertex_shader=vs, fragment_shader=fs); C = v["COMMON"]
        self.p_model, self.p_model_d = P(models.MODEL_VS, C + models.MODEL_FS), P(models.MODEL_VS, models.DEPTH_FS)
        self.p_beam, self.p_rain = P(BEAM_VS, BEAM_FS), P(v["COMMON_VS"] + RAIN_VS, C + RAIN_FS)
        world.world_progs += [self.p_light, self.p_gate, self.p_model, self.p_beam, self.p_rain]; world.depth_progs += [self.p_model_d]
        self.season, self.save = 0, None
        self.mood = {k: np.array(x, "f8") for k, x in MOODS[0].items()}; self.dim = self.dim_goal = 0.0; self.flash = 0.0
        self.lit, self.lit_goal = np.zeros(LAMPS), np.zeros(LAMPS)
        self.letters, self.days, self.wishes, self.beams = [], {}, [], []
        self.fairy, self.fairy_v, self.trailing, self.show_fairy = np.array([0.0, 40.0, 0.0]), np.zeros(3), [], 0.0
        self.guide, self.guide_goal, self.guide_left = None, None, 0.0
        self.time, self.night, self.day = 0.0, 0.0, 0.0
        self.old_season, self.wave, self.wave_at, self.climb, self.mist, self.mist_t = 0, 1e4, (0.0, 0.0), 1e3, 0.0, 9.0      # the change of season
        self.weather = self.weather_goal = 0.0        # -1 = rain and mist, 0 = as always, 1 = the clearest day
        self.goals = []
        self.perch = None                             # where the fairy sits while she reads
        self._build()

    # ── building ──
    def _build(self):
        ctx, w = self.ctx, self.w; at = lambda x, z: float(w.hat(np.float32(x), np.float32(z))); R = np.random.default_rng(9)
        gate = []; copies = lambda name, rows: models.Copies(ctx, self.p_model, name, rows, self.p_model_d)

        # the path: flat stones, and a lantern stand beside every 90th part of it
        zs = np.linspace(TRAIL[0], TRAIL[1], 290); xs = np.array([self.rx(z) for z in zs]) + trail_off(zs); slabs = [[], []]
        for i, (x, z) in enumerate(zip(xs, zs)):
            j = min(i, len(zs) - 2); d = np.array([xs[j + 1] - xs[j], 0, zs[j + 1] - zs[j]]); d /= np.linalg.norm(d); s = np.array([-d[2], 0, d[0]])
            a = R.uniform(-0.25, 0.25); dx = d * math.cos(a) + s * math.sin(a); dz = s * math.cos(a) - d * math.sin(a); x += R.uniform(-0.12, 0.12)
            top = max(at(x + p * dx[0] * .3 + q * dz[0] * .42, z + p * dx[2] * .3 + q * dz[2] * .42) for p in (-1, 1) for q in (-1, 1))
            slabs[i % 2].append((x, top - 0.045, z, math.atan2(dx[0], dx[2]) , R.uniform(0.86, 1.08), R.random(), 0))
        self.slabs = [copies("slab_" + "ab"[k], v) for k, v in enumerate(slabs)]
        # 90 stone lanterns of four kinds; self.lamps = the fire inside each of them
        spots = models.points(); self.lamps = np.zeros((LAMPS, 3)); kinds = [[], [], [], []]; self.kind_of = [[], [], [], []]; hang = []
        for i, z in enumerate(np.linspace(TRAIL[0] - 0.5, TRAIL[1], LAMPS)):
            x = self.rx(z) + float(trail_off(z)) + 1.05; y = at(x, z); k = int(R.choice(4, p=(0.36, 0.26, 0.20, 0.18))); turn, size = R.uniform(-0.5, 0.5), R.uniform(1.12, 1.30)
            kinds[k].append((x, y, z, turn, size, R.random(), 0)); self.kind_of[k].append(i)
            self.lamps[i] = models.place(np.array(spots["toro_core"][k]) * size, (x, y, z), turn); w.blocks.append((x, z, 0.42, 1.2))
        self.toro = [copies("toro_" + "abcd"[k], kinds[k]) for k in range(4)]
        self.still = []                                                       # what stands in one place
        def stand(name, p, turn, hung=()):
            self.still.append(copies(name, [(*p, turn, 1.0, 0.0, 1.0)])); hang.extend((*models.place(h, p, turn), R.uniform(0, 6), 1.0) for h in hung)

        # the gates: two pillars, a double beam, a rope, and the light of a season between them
        self.gates = []
        for z, s in GATES:
            c = np.array([self.rx(z) - GATE_OFF, 0, z]); _, out, _ = self.bank_frame(z, -1)
            n = out * 0.66 + np.array([0, 0, -0.75]); n /= np.linalg.norm(n); a = np.array([-n[2], 0, n[0]]); y = at(c[0], c[2]); c[1] = y      # n: the way through
            for k in (-1, 1): p = c + a * 1.42 * k; w.blocks.append((p[0], p[2], 0.42, 3.4))
            stand("gate_%d" % (s + 1), c, models.turn_to(a), spots["gate_%d" % (s + 1)])
            self.numerals = getattr(self, "numerals", []) + [copies("numeral_%d" % (s + 1), [(*(c + [0, 1.62, 0]), models.turn_to(a), 0.95, R.random(), 1.0)])]
            f = lambda i, j: (*(c + a * 1.18 * i + np.array([0, 0.12 + 2.62 * j, 0])), i * 0.5 + 0.5, j, *COLOURS[s], float(s))
            gate += [f(-1, 0), f(1, 0), f(-1, 1), f(1, 0), f(1, 1), f(-1, 1)]
            self.gates.append((c, n, a, s))
        self.trees = [copies(name, rows) for name, rows in w.cherry_trees]
        # the bridge, the pavilion of goals, the tower on the hilltop, the island and its tree
        c, out, along = self.bank_frame(BRIDGE_Z, 1); self.bridge = (c, out, along); stand("bridge", c, models.turn_to(out), spots["bridge"])
        x = self.rx(PAVILION[0]) + PAVILION[1]; self.pavilion = np.array([x, at(x, PAVILION[0]), PAVILION[0]]); stand("pavilion", self.pavilion, 0.0, spots["pavilion"])
        for i in range(6): t = math.radians(60 * i + 30); w.blocks.append((x + 2.0 * math.cos(t), PAVILION[0] + 2.0 * math.sin(t), 0.35, 3.0))
        x = self.rx(TOWER[0]) + TOWER[1]; self.tower = np.array([x, at(x, TOWER[0]), TOWER[0]]); stand("tower", self.tower, 0.4); w.blocks.append((x, TOWER[0], 2.0, 9.0))
        # the garden of white roses with its diamond, and the observatory with its stars.  Each: (middle, where the fairy stops, how far the mouse feels it)
        ground = lambda x, z, r: float(np.mean([at(x + r * math.cos(a), z + r * math.sin(a)) for a in np.linspace(0, 6.28, 9)[:8]])) + 0.12
        x = self.rx(GARDEN[0]) + GARDEN[1]; g = self.garden = np.array([x, ground(x, GARDEN[0], 3.0), GARDEN[0]]); self.g_turn = 1.35; w.blocks.append((x, GARDEN[0], 0.5, 2.0))
        x = self.rx(WATCH[0]) + WATCH[1]; o = self.watch = np.array([x, ground(x, WATCH[0], 3.0), WATCH[0]]); self.o_turn = -1.30; w.blocks.append((x, WATCH[0], 2.45, 6.0))
        ball = np.array(models.place((0, 1.15, 2.75), o, self.o_turn)); w.blocks.append((ball[0], ball[2], 0.35, 1.6))
        self.places = [(g + [0, 2.3, 0], g + [0, 2.3, 0], 1.7), (o + [0, 3.2, 0], ball, 2.7)]
        self.own = [(1, copies("observatory", [(*o, self.o_turn, 1.0, 0.0, 1.0)])), (0, copies("rose_garden", [(*g, self.g_turn, 1.0, 0.0, 1.0)]))]; self.gem = copies("diamond", [(*(g + [0, 2.35, 0]), 0.0, 1.0, 0.3, 1.0)]); self.white = None
        n = 210; a = R.uniform(0, 6.28, n); q = R.uniform(3.75, 5.3, n); q[np.abs((a - 0.2 + math.pi) % 6.283 - math.pi) < 0.34] = 0; a, q = a[q > 0], q[q > 0]; n = len(a); X, Z = g[0] + q * np.cos(a), g[2] - q * np.sin(a)
        w.field(np.stack([X, [at(i, j) - 0.03 for i, j in zip(X, Z)], Z, R.uniform(0, 6.28, n), R.uniform(0.75, 1.25, n), R.random(n), np.zeros(n), np.ones(n), np.ones(n), np.ones(n)], 1), [("rose", 90)], 0, reach=0.7, rough=0.6, trans=0.7, shade=0, ever=1.0)
        up = np.random.default_rng(27); self.stars = [o + np.array([4.2 * math.cos(b) * math.cos(e), 5.6 + 4.2 * math.sin(e), 4.2 * math.sin(b) * math.cos(e)]) for b, e in zip(np.arange(60) * 2.39996, np.arcsin(np.linspace(0.18, 0.97, 60)))]; self.stars = [self.stars[i] for i in np.argsort([math.atan2(p[2] - o[2], p[0] - o[0]) for p in self.stars])]
        self.chapters = self.works = 0
        self.tree = np.array([self.rx(TREE_Z), 0.0, TREE_Z]); stand("island", self.tree, 0.0); w.blocks.append((self.tree[0], TREE_Z, 0.95, 5.0))
        self.hero = copies("hero_tree", [(*self.tree, 0.0, 1.0, 0.0, 0.0)])
        hang += [(*(self.tree + h), R.uniform(0, 6), R.uniform(1.1, 1.6)) for h in np.array(spots["hero_hang"])]
        self.hung = np.array([h[:3] for h in hang]); self.hang = copies("hang", [(*h[:4], h[4], R.random(), 1.0) for h in hang])
        tw = np.array(spots["hero_twigs"]); n = 7800; pick = R.integers(0, len(tw), n); o = R.normal(0, 0.24, (n, 3)); p = tw[pick, :3] + o + self.tree; H = self.hung - [0, 0.75, 0]; ok = np.ones(n, bool)
        for h in H: ok &= np.hypot(np.linalg.norm((p - h)[:, [0, 2]], axis=1), (p - h)[:, 1] * 0.7) > 1.0          # room for the lanterns
        p, pick, n = p[ok], pick[ok], int(ok.sum())
        w.twigs(np.concatenate([p, np.stack([R.uniform(0, 6.28, n), R.uniform(1.1, 1.8, n), R.random(n), tw[pick, 3], np.full(n, 5.0), np.ones(n), np.zeros(n)], 1)], 1), hero=1.0)
        one = lambda name, mode, **k: models.Field(w, np.zeros((1, 10)), [(name, 1e6)], mode, shade=0, **k)
        self.body, self.wings, self.leader = one("fairy_body", 8, rough=0.55, trans=0.12, ever=1.0), one("fairy_wings", 9, rough=0.25, trans=0.8, ever=1.0), one("butterfly_0", 2, rough=0.6, trans=0.6); self.face = 0.0; self.letter_f = self.wish_f = None
        self.beam_buf = ctx.buffer(reserve=32 * 80, dynamic=True); self.beam_va = ctx.vertex_array(self.p_beam, [(w._quad(), "2f", "in_corner"), (self.beam_buf, "3f 3f 2f/i", "i_pos", "i_col", "i_size")])
        self.drops_n = 2600; self.drops = ctx.vertex_array(self.p_rain, [(w._quad(), "2f", "in_corner"), (w._ibuf(R.random((self.drops_n, 4))), "4f/i", "i_seed")])
        self.gate = ctx.vertex_array(self.p_gate, [(w._ibuf(np.array(gate)), "3f 2f 4f", "in_pos", "in_uv", "in_col")])
        self.light_buf = ctx.buffer(reserve=28 * 2000, dynamic=True); self.light_va = ctx.vertex_array(self.p_light, [(self.light_buf, "3f 3f 1f", "i_pos", "i_col", "i_size")])

    def deck(self, x, z, y):
        """the height of what we can stand on at x, z: the bridge, the island, the floor of the pavilion, or the ground y"""
        c, out, along = self.bridge; dx, dz = x - c[0], z - c[2]; a, b = dx * out[0] + dz * out[2], dx * along[0] + dz * along[2]
        if abs(a) < 9.6 and abs(b) < 1.15: y = max(y, 0.42 + 1.9 * (1 - (a / 9.6) ** 2))
        d = math.hypot(x - self.tree[0], z - self.tree[2])
        if d < 3.7: y = max(y, 0.74 * (1 - (d / 3.7) ** 2))
        if math.hypot(x - self.pavilion[0], z - self.pavilion[2]) < 2.4: y = max(y, self.pavilion[1] + 0.46)
        if math.hypot(x - self.garden[0], z - self.garden[2]) < 3.5: y = max(y, self.garden[1] + 0.32)
        if math.hypot(x - self.watch[0], z - self.watch[2]) < 3.5: y = max(y, self.watch[1] + 0.28)
        return y

    def butterflies(self): return max(0.0, min(1.0, 0.6 + 0.8 * self.weather))

    def change_season(self, save, season, gate):
        """through a gate: mist on the glass, then the new season spreads from here over the whole valley and up the tree"""
        old = self.season; self.set_save(save, season); self.old_season, self.wave, self.climb = old, 0.0, 0.0
        c = self.gates[gate][0]; self.wave_at = (float(c[0]), float(c[2])); self.mist_t = 0.0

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
        for p, k in self.letters:
            if abs(p[2] - TREE_Z) < 7: p[0] = self.rx(p[2]) + math.copysign(5.9, math.sin(k * 2.4))       # around the island
        self.wishes = []
        for i, (text, done, note) in enumerate(save.wishes):
            if not done: continue
            z = -74.0 - 37.0 * (i % 7) - 5.0 * (i // 7); side = -1 if i % 2 == 0 else 1; B = self.w.solid
            while (np.hypot(B[:, 0] - self.rx(z) - side * 9.0, B[:, 1] - z) < B[:, 2] + 0.9).any(): z -= 0.7          # not inside a bush
            x = self.rx(z) + side * 9.0
            az, el = math.radians(-34 + 68 * ((i * 0.382 + 0.2) % 1)), math.radians(17 + 17 * ((i * 0.618) % 1))
            self.wishes.append((np.array([x, float(self.w.hat(np.float32(x), np.float32(z))) + 1.05, z]), text, note, np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)])))
        w = self.w; grown = lambda rows, name, size, **k: models.Field(w, rows, [(name + "_0", 9), (name + "_1", 30), (name + "_2", 400)], **k) if len(rows) else None
        self.letter_f = grown([(*(p + [0, 0.03, 0]), k * 1.7, 0.62, k * 0.37 % 1, 0.55, 1.0, 0.92, 0.95) for p, k in self.letters], "lotus", 1, mode=1, rough=0.5, trans=0.8)
        self.wish_f = grown([(p[0], p[1] - 1.07, p[2], i, 1.45, 0.02 + i * 0.31 % 0.1, 0, 1.0, 0.86, 0.62) for i, (p, *_) in enumerate(self.wishes)], "anemone", 1, mode=0, rough=0.6, trans=0.8, blink=0.001)
        # a white lantern in the garden for every #зохиол day of the year, a star over the observatory for every #код day
        self.chapters, self.works = len(save.tagged("story")), len(save.tagged("code")); rows = []
        for i in range(min(self.chapters, 90)):
            ring = i % 30; a = 0.2 + (0.42 + (ring // 2) * 0.187) * (1 if ring % 2 else -1); q = (2.72, 2.10, 5.55)[i // 30]; x, z = self.garden[0] + q * math.cos(a), self.garden[2] - q * math.sin(a)
            rows.append((x, self.garden[1] + 0.32 if i < 60 else float(self.w.hat(np.float32(x), np.float32(z))), z, a, 0.86, i * 0.37 % 1, 1.0))
        self.white = models.Copies(self.ctx, self.p_model, "white_lantern", rows, self.p_model_d) if rows else None; self.white_at = [(r[0], r[1] + 0.72, r[2]) for r in rows]
        # goals: a ring of lights over the pavilion, brighter as they grow; a finished one also raises a column of light on the tower
        n = max(1, len(save.goals)); self.goals = [(self.pavilion + np.array([1.9 * math.cos(i / n * 6.283), 5.0 + 0.55 * (i % 3), 1.9 * math.sin(i / n * 6.283)]), *g) for i, g in enumerate(save.goals)]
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
        self.weather += (self.weather_goal - self.weather) * to(0.7); self.mist_t += dt; self.mist = math.sin(math.pi * min(1.0, self.mist_t / 1.9)) ** 1.5
        if self.wave < 900:
            self.wave += (6 + self.wave * 0.75) * dt
            if self.wave > math.hypot(self.tree[0] - self.wave_at[0], self.tree[2] - self.wave_at[1]) - 3: self.climb += 7.5 * dt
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
            look = eye - self.fairy if self.perch is not None and math.dist(self.perch, eye) < 5.5 else aim + 0.25 * self.fairy_v; turn = (math.atan2(look[0], look[2]) - self.face + math.pi) % (2 * math.pi) - math.pi; self.face += turn * to(3.5)      # she turns to you when she reads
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
        w = self.weather; low, high = max(0.0, -w), max(0.0, w); on = 1.0 if self.wave < 900 else 0.0; four = lambda s: tuple(float(s == i) for i in range(4))
        out["sun_col"] = tuple(float(a * dark * (1 - 0.88 * low)) for a in light["sun_col"]); out["tint"] = tuple(float(a * (1 - 0.34 * low + 0.10 * high)) for a in out["tint"]); out["key"] = tuple(float(a * (1 - 0.8 * low)) for a in light["key"])
        out.update(season_a=four(self.old_season), season_b=four(self.season), wave_at=self.wave_at, wave_r=float(self.wave), wave_col=tuple(float(a * on * max(0.0, 1 - self.wave / 520)) for a in COLOURS[self.season]),
                   haze=float(low - 0.35 * high), gloom=float(low * 0.9), rain=self.rain(), murk=float(1 + 0.9 * low - 0.5 * high))
        out.update(air=tuple(float(a * (0.35 + 0.65 * dark)) for a in self.mood["air"]), water_tint=tuple(float(a) for a in self.mood["water_tint"]))
        return out

    def rain(self): k = max(0.0, min(1.0, (-self.weather - 0.25) / 0.5)); return float(k * k * (3 - 2 * k))

    def passed(self, old, new):
        """the season whose gate lies between two steps, or None"""
        for c, n, a, s in self.gates:
            f = lambda p: ((p[0] - c[0]) * n[0] + (p[1] - c[2]) * n[2], (p[0] - c[0]) * a[0] + (p[1] - c[2]) * a[2]); (d0, _), (d1, b) = f(old), f(new)
            if d0 * d1 <= 0 and d0 != d1 and abs(b) < 1.25: return s
        return None

    def near(self):
        """what the fairy is looking at: ("letter" / "lamp" / "wish", its number) or None"""
        f, best = self.fairy, (9.0, None)
        for kind, reach, items in (("letter", 2.3, [(p + [0, 0.7, 0], k) for p, k in self.letters]), ("wish", 1.7, [(q[0], i) for i, q in enumerate(self.wishes)]), ("goal", 1.5, [(q[0], i) for i, q in enumerate(self.goals)]), ("place", 2.2, [(q[1], i) for i, q in enumerate(self.places)]), ("lamp", 1.7, [(p, k) for k, p in enumerate(self.lamps)])):
            for p, k in items:
                d = math.dist(p, f) / reach
                if d < min(1.0, best[0]): best = (d, (kind, k))
        return best[1]

    def pick(self, o, d):
        """what the mouse points at, along the ray o + d: a list of places to walk through, or None"""
        best = (1e9, None); self.perch = None; self.stop = 2.9; o, d = np.array(o, float), np.array(d, float)
        spots = [(p + [0, 0.5, 0], 0.75, None) for p, _ in self.letters] + [(p, 0.6, None) for p in self.lamps] + [(q[0], 0.6, None) for q in self.wishes] + [(q[0], 0.45, None) for q in self.goals] + [(c + [0, 1.5, 0], 1.45, n) for c, n, a, s in self.gates] + [(p, r, i) for i, (p, _, r) in enumerate(self.places)]
        for p, r, n in spots:
            k = float((p - o) @ d)
            if 0.5 < k < min(70, best[0]) and np.linalg.norm(o + d * k - p) < r + k * 0.006:
                if n is None: best = (k, [(float(p[0]), float(p[2]))]); self.perch = p.copy(); self.stop = 2.9
                elif isinstance(n, int): self.stop = 4.3; self.perch = np.array(self.places[n][1], float); best = (k, [(float(self.perch[0]), float(self.perch[2]))])
                else:
                    self.perch = None; self.stop = 2.9; s = 1.0 if (p - o) @ n > 0 else -1.0; best = (k, [(p[0] - n[0] * 3.2 * s, p[2] - n[2] * 3.2 * s), (p[0] + n[0] * 3.4 * s, p[2] + n[2] * 3.4 * s)] + ([(self.rx(p[2] - 14), p[2] - 14)] if s > 0 else []))      # and back out to the river, to see the new season
        return best[1]

    def place_at(self, o, d):
        """the garden (0) or the observatory (1) under the mouse, or None"""
        for i, (p, _, r) in enumerate(self.places):
            k = float((p - o) @ d)
            if k > 0.2 and np.linalg.norm(np.array(o) + np.array(d) * k - p) < r: return i
        return None

    # ── drawing (called by Valley) ──
    def _things(self): return [*self.slabs, *self.toro, *self.still, *self.trees, self.hero, self.hang, *[k for _, k in self.own], self.gem, *([self.white] if self.white else [])]

    def draw_shade(self):
        p = self.p_model_d
        for k in self._things():
            if "sway" in p: p["sway"].value = 1.0 if k is self.hang else 0.0
            k.draw_shade()
        if self.show_fairy > 0.5 and self.body.n[0]: self.body.n[1] = 1; self.body.buf[1].write(self.body.last); self.body.draw_shade(0)

    def draw_solid(self, reflection):
        w = self.w; m = self.p_model
        for k, ids in zip(self.toro, self.kind_of): k.light(self.lit[ids])
        m["sway"].value = 0.0; m["front"].value = 1e3 if self.wave >= 900 else self.climb; m["warm"].value = 0.85; m["grain"].value = 1
        for k in self.toro: k.draw()
        m["warm"].value = 0.0
        for k in self.slabs: k.draw()
        for i, k in enumerate(self.still): m["grain"].value = (2, 1, 2, 1, 2, 0, 1, 0)[i] if i < 8 else 0; k.draw()      # wood, stone, wood, stone / bridge, pavilion, tower, island
        for grain, k in self.own: m["grain"].value = grain; k.draw()
        m["grain"].value = 0; self.gem.rows[0, 1] = self.garden[1] + 2.45 + 0.07 * math.sin(self.time * 0.9); self.gem.rows[0, 3] = self.time * 0.35; self.gem.buf.write(self.gem.rows.tobytes()); self.gem.draw()
        if self.white: self.white.draw()
        m["grain"].value = 2; self.hero.draw()
        for k in self.trees: k.draw()
        m["grain"].value = 0; m["sway"].value = 1.0; self.hang.draw(); m["sway"].value = 0.25
        for k in self.numerals: k.draw()
        if reflection: return
        cam = w.last[0]
        for f in (self.letter_f, self.wish_f):
            if f: f.choose(cam, w.proj @ w.view); f.draw()
        t = self.time
        if self.guide is not None:
            d = self.lamps[self.guide_goal] - self.guide; self._one(self.leader, self.guide + [0.25 * math.sin(t * 2.1), 0.18 * math.sin(t * 3.3), 0.2 * math.cos(t * 1.7)], math.atan2(-d[0], -d[2]), 0.17 * min(1.0, self.guide_left), 1.0, (1.0, 0.42, 0.05)); self.leader.draw()
        if self.show_fairy > 0.02: self._one(self.body, self.fairy - [0, 0.34, 0], self.face, 0.62 * self.show_fairy, self._lean()); self.body.draw()

    def _lean(self): return min(0.45, 0.06 + 0.05 * float(np.linalg.norm(self.fairy_v)))

    def _one(self, f, p, turn, size, extra, col=(1.0, 1.0, 1.0)): row = np.array([[*p, turn, size, 0.03, extra, *col]], "f4"); f.last = row.tobytes(); f._put(0, row)

    def draw_weather(self, reflection, cam, right):
        if reflection or self.rain() < 0.02: return
        ctx = self.ctx; ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA; self.w.ms.depth_mask = False
        self.p_rain["cam_right"].value = tuple(float(a) for a in right); self.drops.render(moderngl.TRIANGLE_STRIP, instances=self.drops_n); self.w.ms.depth_mask = True

    def draw_light(self, reflection, cam, px):
        ctx, w, t = self.ctx, self.w, self.time
        ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        self.p_gate["here"].value = float(self.season); self.gate.render()
        if not reflection and self.show_fairy > 0.02: self._one(self.wings, self.fairy - [0, 0.34, 0], self.face, 0.62 * self.show_fairy, self._lean()); self.wings.set["alpha"] = 0.62; w.ms.depth_mask = False; self.wings.draw(); w.ms.depth_mask = True
        # soft lights: lanterns, letters, the fairy's dust, wishes in the sky, a shaft of light on a new lantern
        L = []; gain = 0.55 * (1 - 0.8 * self.day); done = [i for i, g in enumerate(self.goals) if g[2] >= 1]
        beams = [(*(self.tower + [0.95 * math.cos(j * 2.4), 8.4, 0.95 * math.sin(j * 2.4)]), 0.95, 0.66, 0.34, 1.5, 95 + 6 * math.sin(t * 0.7 + j)) for j in range(len(done))]
        for p, k in zip(self.lamps, self.lit):
            if k > 0.02: L.append((*p, *(np.array([1.0, 0.56, 0.22]) * k * (0.62 + 0.05 * math.sin(t * 5 + p[2]))), 1.5)); L.append((p[0] - 0.5, p[1] - 0.7, p[2], 0.42 * k, 0.21 * k, 0.07 * k, 4.6))
        for p, k in self.letters: b = 0.5 + 0.14 * math.sin(t * 1.6 + k); L.append((p[0], 0.75, p[2], 1.0 * b, 0.55 * b, 0.72 * b, 2.3)); h = 1.35 + 0.10 * math.sin(t * 1.3 + k * 1.7); L.append((p[0], h, p[2], 1.9, 1.45, 0.75, 0.55)); L += [(p[0] + 0.22 * math.sin(j * 2.1 + t), 0.5 + (t * 0.35 + j * 0.33 + k * 0.1) % 1.0, p[2] + 0.22 * math.cos(j * 2.1 + t), 1.1, 0.8, 0.45, 0.10) for j in range(3)]
        g = self.garden; b = 0.55 + 0.06 * math.sin(t * 1.4); L += [(g[0], g[1] + 2.45, g[2], 1.0 * b, 0.62 * b, 0.74 * b, 3.4), (g[0], g[1] + 2.45, g[2], 0.9, 0.75, 0.85, 0.9)]
        for p in self.white_at: L.append((*p, 0.46, 0.42, 0.46, 1.5))
        for i in range(60):                                                                        # the map of stars: faint, then lit one by one and joined by a thread
            p = self.stars[i]; on = i < self.works; b = 0.8 + 0.2 * math.sin(t * 2.0 + i * 1.7); c = (1.5 * b, 1.7 * b, 2.3 * b, 0.62) if on else (0.16, 0.20, 0.34, 0.24); L.append((*p, *c))
            if on and i: q = self.stars[i - 1]; L += [(*(q + (p - q) * j / 9), 0.30, 0.40, 0.70, 0.11) for j in range(1, 9)]
        for p in self.hung: L.append((p[0], p[1] - 0.62, p[2], 0.42, 0.21, 0.08, 1.7))
        for i, (p, _, done, _) in enumerate(self.goals):
            b = 0.16 + 0.95 * done; q = p + [0, 0.10 * math.sin(t * 0.9 + i), 0]; L.append((*q, 1.25 * b, 0.86 * b, 0.42 * b, 0.55 + 0.75 * done))
            if done >= 1: L += [(q[0] + 0.3 * math.sin(j * 2.1 + t * 1.5), q[1] + (t * 0.5 + j * 0.25) % 1.0, q[2] + 0.3 * math.cos(j * 2.1 + t * 1.5), 1.3, 1.0, 0.6, 0.10) for j in range(4)]
        tall = sum(g[2] for g in self.goals) / max(1, len(self.goals)); L.append((*(self.tower + [0, 7.4, 0]), 0.5 + tall, 0.38 + 0.7 * tall, 0.2 + 0.4 * tall, 5.0))
        for p, *_ in self.wishes: L.append((*p, 0.12, 0.60, 0.48, 1.7))
        if not reflection:
            f = self.show_fairy; L.append((*self.fairy, 0.62 * f, 0.50 * f, 0.34 * f, 1.5))
            for p, s0, r in self.trailing: a = (t - s0) / 1.5; L.append((p[0], p[1] - 0.5 * a * a - 0.1, p[2], *(np.array([1.5, 1.15, 0.6]) * max(0.0, 1 - a) ** 1.5 * f), 0.05 + 0.03 * abs(r[0])))
            if self.guide is not None: g = min(1.0, self.guide_left); L.append((*self.guide, 1.0 * g, 0.62 * g, 0.45 * g, 2.0))
            for p, s0 in self.beams:
                a = t - s0
                if a > 0:
                    k = min(1, a * 2.5) * max(0, 1 - a / 3.2) ** 1.2
                    beams.append((*p, 1.5 * k, 1.15 * k, 0.65 * k, 0.75, 34))
                    for i in range(8): h = (i * 3.1 + 20 - a * 9) % 24; L.append((p[0] + 0.4 * math.sin(i * 2.4 + a * 3), p[1] + h, p[2] + 0.4 * math.cos(i * 2.4 + a * 3), 1.6 * k, 1.3 * k, 0.9 * k, 0.16))
        if self.night > 0.02 and self.wishes:
            for i, (_, _, _, d) in enumerate(self.wishes):
                b = self.night * (1.0 + 0.25 * math.sin(t * 1.9 + i * 2)); q = cam + d * 900
                L += [(*q, 1.05 * b, 0.95 * b, 0.70 * b, 26.0), (*q, 0.25 * b, 0.35 * b, 0.60 * b, 70.0)]
            n = int(t / 8.0); a = (t - n * 8.0) / 1.3                                    # a wish that came true falls across the sky now and then
            if a < 1.0:
                d = self.wishes[n % len(self.wishes)][3]; way = np.array([0.50 if d[0] < 0 else -0.50, -0.22, 0.0])
                for j in range(34): u = a - j * 0.011; q = d + np.array([0, 0.10, 0]) + way * u; L.append((*(cam + q / np.linalg.norm(q) * 900), *(np.array([1.2, 1.15, 1.0]) * self.night * math.sin(math.pi * a) * (1 - j / 34) ** 1.6 * (u > 0)), 15.0 - 0.3 * j))
        if beams:
            B = np.array(beams[:80], "f4"); ctx.blend_func = moderngl.ONE, moderngl.ONE; self.w.ms.depth_mask = self.w.refl.depth_mask = False; self.beam_buf.orphan(); self.beam_buf.write(B.tobytes())
            self.p_beam["gain"].value = gain; self.p_beam["cam_right"].value = w.cam_right; self.beam_va.render(moderngl.TRIANGLE_STRIP, instances=len(B)); self.w.ms.depth_mask = self.w.refl.depth_mask = True
        if L:
            A = np.array(L[:2000], "f4")
            ctx.blend_func = moderngl.ONE, moderngl.ONE; ctx.enable(moderngl.PROGRAM_POINT_SIZE); self.w.ms.depth_mask = self.w.refl.depth_mask = False
            self.light_buf.orphan(); self.light_buf.write(A.tobytes()); self.p_light["px_scale"].value = px; self.p_light["gain"].value = gain; self.light_va.render(moderngl.POINTS, vertices=len(A))
            self.w.ms.depth_mask = self.w.refl.depth_mask = True
