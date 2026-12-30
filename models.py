"""Reads the Blender models (assets/models, made by tools/build_models.py and build_nature.py) and draws many copies of each with one call."""
import json, math, os
import numpy as np

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "models")

MODEL_VS = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in vec3 in_col; in vec2 in_ex;          // in_ex: distance from the root, 1 = the part that lights up
in vec3 i_pos; in vec4 i_p;                                              // turn, size, phase, how much it is lit
uniform mat4 vp; uniform float time, sway; out vec3 wp; out vec3 nrm; out vec3 col; out vec2 ex; out float lit; out float ph; out float ly;
void main(){
  vec3 p = in_pos * i_p.y, n = in_nrm; ly = in_pos.y;
  float a = sway * (sin(time * 1.3 + i_p.z * 6.28) * 0.13 + sin(time * 2.9 + i_p.z * 17.0) * 0.04), b = sway * sin(time * 1.1 + i_p.z * 11.0) * 0.09;
  p.xy = mat2(cos(a), sin(a), -sin(a), cos(a)) * p.xy; p.zy = mat2(cos(b), sin(b), -sin(b), cos(b)) * p.zy;
  float c = cos(i_p.x), s = sin(i_p.x); p = vec3(c * p.x + s * p.z, p.y, c * p.z - s * p.x); n = vec3(c * n.x + s * n.z, n.y, c * n.z - s * n.x);
  wp = p + i_pos; nrm = n; col = in_col; ex = in_ex; lit = i_p.w; ph = i_p.z; gl_Position = vp * vec4(wp, 1.0);
}
"""
MODEL_FS = """
in vec3 wp; in vec3 nrm; in vec3 col; in vec2 ex; in float lit; in float ph; in float ly; out vec4 frag;
uniform float clip_below, front, warm; uniform int grain;      // front: how far the light of a new season has climbed the tree;  warm: height of the lamp inside
void main(){
  if (clip_below > 0.5 && wp.y < -0.05) discard;
  vec3 n = normalize(nrm), v = normalize(cam_pos - wp); if (dot(n, v) < 0.0) n = -n;
  if (ex.y > 0.5) {                                                       // the core: dark glass or a small fire
    float f = 0.90 + 0.10 * sin(time * 5.0 + ph * 40.0) * sin(time * 3.1 + ph * 9.0);
    frag = vec4(mix(finish(shade(col * vec3(0.16, 0.20, 0.30), n, wp, 0.25, 0.0), wp), col * vec3(1.0, 0.86, 0.70) * (0.9 + 1.1 * abs(dot(n, v))) * f * (1.0 + 0.5 * day), lit), 1.0); return;
  }
  vec3 alb = col; float rough = 0.85; textured(alb, n, rough, wp, grain);
  alb = mix(alb, vec3(0.80, 0.84, 0.90), snow * smoothstep(0.35, 0.70, n.y + 0.3 * (noise(wp.xz * 3.0 + wp.y) - 0.5)) * 0.95);
  vec3 c = shade(alb, n, wp, rough, 0.0);
  if (warm > 0.0) c += alb * vec3(1.0, 0.52, 0.20) * lit * exp(-pow((ly - warm) * 2.6, 2.0)) * 1.1 * (1.0 - 0.6 * day);
  c = finish(c, wp);
  if (ex.x > 0.0) c += wave_col * exp(-abs(ex.x - front) * 1.5) * 1.6;
  frag = vec4(c, 1.0);
}
"""
# everything that grows, floats and flies.  One shader, many ways to move
NATURE_VS = """
in vec3 in_pos; in vec3 in_nrm; in vec3 in_col; in vec2 in_ex;           // in_ex: how much of its own colour it takes, 1 = glows
in vec3 i_pos; in vec4 i_p; in vec3 i_col;                               // turn, size, dice 0..1, extra / the colour of this one
uniform mat4 vp; uniform int mode; uniform vec4 show; uniform float front, hero, age; uniform vec3 origin; uniform float blink;
out vec3 wp; out vec3 nrm; out vec3 col; out vec2 ex; out vec3 own; out float lit; out float ph;
float h1(float n){ return fract(sin(n) * 43758.5453); }
void spin(inout vec3 p, inout vec3 n, float a){ float c = cos(a), s = sin(a); p = vec3(c * p.x + s * p.z, p.y, c * p.z - s * p.x); n = vec3(c * n.x + s * n.z, n.y, c * n.z - s * n.x); }
void nod(inout vec3 p, inout vec3 n, float a){ float c = cos(a), s = sin(a); p = vec3(p.x, c * p.y - s * p.z, s * p.y + c * p.z); n = vec3(n.x, c * n.y - s * n.z, s * n.y + c * n.z); }
void roll(inout vec3 p, inout vec3 n, float a){ float c = cos(a), s = sin(a); p = vec3(c * p.x - s * p.y, s * p.x + c * p.y, p.z); n = vec3(c * n.x - s * n.y, s * n.x + c * n.y, n.z); }
vec3 leaf_colour(vec4 sn, float r){
  vec3 gold = r < 0.45 ? vec3(0.86, 0.50, 0.06) : r < 0.8 ? vec3(0.90, 0.66, 0.12) : vec3(0.72, 0.20, 0.04);
  return sn.x * mix(vec3(0.96, 0.50, 0.63), vec3(1.0, 0.76, 0.82), r) + sn.y * mix(vec3(0.13, 0.29, 0.06), vec3(0.26, 0.43, 0.11), r) + sn.z * gold + sn.w * vec3(0.84, 0.88, 0.95);
}
void main(){
  float turn = i_p.x, size = i_p.y; ph = i_p.z; vec3 at = i_pos, p = in_pos, n = in_nrm; own = i_col; lit = 0.0; ex = in_ex; col = in_col;
  vec4 sn = season_at(at); if (hero > 0.5) sn = mix(season_a, season_b, clamp((front - i_p.w - ph * 1.5) * 1.2, 0.0, 1.0));
  size *= smoothstep(0.0, 0.08, dot(sn, show) - fract(ph * 7.13) + 0.04);                          // how many of them a season has
  if (mode == 0) size *= smoothstep(0.25, 0.65, distance(at + vec3(0.0, 0.75 * size, 0.0), cam_pos)); if (mode == 5) size *= smoothstep(0.5, 1.2, distance(at, cam_pos));      // nothing right in front of the eyes
  if (mode == 0) {                                                       // rooted: the wind goes through the meadow in waves, stems give way to whoever walks here
    float h = in_pos.y; spin(p, n, turn); p *= size;
    float gust = 0.5 + 0.5 * sin(time * 0.7 - at.x * 0.10 + at.z * 0.13), w = (sin(time * 1.8 + at.x * 0.4 + at.z * 0.3 + ph * 6.0) * 0.05 + 0.05) * (0.5 + gust);
    p.xz += vec2(w, w * 0.4) * h * h * 1.5; vec2 off = at.xz - cam_pos.xz; float od = length(off);
    float give = (1.0 - smoothstep(0.25, 1.4, od)) * (1.0 - smoothstep(1.4, 2.6, cam_pos.y - at.y)); p.xz += off / max(od, 0.1) * 0.62 * give * h; p.y *= 1.0 - 0.45 * give;
    if (blink > 0.0) { float beat = time * blink * (0.7 + ph) * 0.5 + ph * 50.0, slot = floor(beat); lit = mix(step(0.55, h1((slot - 1.0) * 13.1 + ph * 91.7)), step(0.55, h1(slot * 13.1 + ph * 91.7)), smoothstep(0.0, 0.7, beat - slot)); }
  } else if (mode == 1) {                                                // on the water
    nod(p, n, 0.025 * sin(time * 1.1 + ph * 20.0)); roll(p, n, 0.025 * sin(time * 0.9 + ph * 31.0)); spin(p, n, turn + 0.05 * sin(time * 0.3 + ph * 9.0)); p *= size; at.y += 0.018 * sin(time * 1.2 + ph * 6.0); lit = i_p.w;
  } else if (mode == 2) {                                                // butterflies: the wings beat, the body rocks against them
    float beat = time * 11.0 + ph * 50.0, glide = smoothstep(0.2, 0.6, sin(time * 0.9 + ph * 40.0)), f = mix(0.15 + 0.95 * sin(beat), 0.35, glide * 0.8), side = in_pos.x < 0.0 ? -1.0 : 1.0, x = abs(in_pos.x);
    p = vec3(side * x * cos(f), in_pos.y + x * sin(f) - 0.10 * sin(beat) * (1.0 - glide), in_pos.z); n = vec3(-side * sin(f) * n.y + cos(f) * n.x, cos(f) * n.y, n.z);
    if (i_p.w < 0.5) {
      float tt = time * (0.45 + 0.3 * fract(ph * 3.1)) + ph * 30.0; vec3 way = vec3(2.1 * cos(tt * 0.7), 0.0, -1.5 * sin(tt * 0.5));
      at += vec3(3.0 * sin(tt * 0.7), 0.55 * sin(tt * 1.3) + 0.10 * sin(tt * 5.0), 3.0 * cos(tt * 0.5)); turn = atan(-way.x, -way.z);
    }
    nod(p, n, 0.35); spin(p, n, turn); p *= size;
  } else if (mode == 3) {                                                // petals, leaves or snow on their way down
    float fall = mod(time * 0.8 + ph * 20.0, 20.0); at += vec3(sin(time * 0.7 + ph * 13.0) * 1.5 + fall * 0.4, -fall, cos(time * 0.5 + ph * 9.0) * 0.8);
    p *= mix(vec3(1.0), vec3(0.55), sn.w); nod(p, n, time * (1.4 + ph) + ph * 40.0); roll(p, n, time * (0.8 + ph * 0.7)); spin(p, n, turn + time * 0.6); p *= size; own = leaf_colour(sn, fract(ph * 31.0));
  } else if (mode == 4) {                                                // paper lanterns rising
    float rise = mod(time * (0.35 + 0.3 * fract(ph * 7.3)) + ph * 40.0, 42.0); at.y += rise; at.x += 0.8 * sin(time * 0.3 + ph * 11.0); at.z += 0.5 * sin(time * 0.23 + ph * 17.0);
    roll(p, n, 0.07 * sin(time * 0.8 + ph * 5.0)); nod(p, n, 0.06 * sin(time * 0.7 + ph * 9.0)); spin(p, n, turn + time * 0.08); p *= size * smoothstep(0.0, 3.0, rise) * (1.0 - smoothstep(34.0, 42.0, rise)); lit = 1.0;
  } else if (mode == 5) {                                                // on a twig
    nod(p, n, (fract(ph * 17.0) - 0.5) * i_col.x + 0.10 * sin(time * 1.7 + ph * 30.0 + at.x)); spin(p, n, turn); p *= size; at += 0.035 * vec3(sin(time * 1.3 + at.x + ph * 6.0), 0.4 * sin(time * 1.7 + ph * 6.0), cos(time * 1.1 + at.z)); 
    own = i_col.y > 0.5 ? leaf_colour(sn, fract(ph * 31.0)) : vec3(0.98, 0.52 + 0.2 * ph, 0.66 + 0.14 * ph);
    if (hero > 0.5) lit = exp(-abs(front - i_p.w) * 0.9);
  } else if (mode == 6) {                                                // flowers that jump out of the water
    float a = i_pos.x * 6.2832; at = origin + vec3(cos(a), 0.0, sin(a)) * (0.6 + 2.8 * i_pos.z) * (1.0 - exp(-age * 1.6)) * 1.3; at.y += (2.5 + 5.0 * i_pos.y) * (1.0 - exp(-age * 2.0)) * 0.8 - 0.55 * age * age;
    nod(p, n, 0.6 * sin(age * 2.0 + ph * 20.0)); spin(p, n, turn + age * 2.0); p *= size * smoothstep(0.0, 0.2, age) * (1.0 - smoothstep(2.4, 3.6, age)); lit = 0.6;
  } else if (mode == 7) {                                                // trees
    spin(p, n, turn); p *= size; p.x += 0.012 * sin(time * 0.9 + at.x * 0.2 + at.z * 0.15) * in_pos.y * in_pos.y * size;
  } else if (mode == 8) {                                                // the fairy
    float leg = smoothstep(0.42, 0.0, in_pos.y), hair = smoothstep(0.01, 0.06, -in_pos.z) * smoothstep(0.55, 0.7, in_pos.y) * smoothstep(0.83, 0.70, in_pos.y);
    p.z -= leg * (0.10 + 0.04 * sin(time * 1.7 + sign(in_pos.x))) + hair * 0.012 * sin(time * 2.2 + in_pos.y * 14.0); p.x += leg * 0.012 * sin(time * 1.3) + hair * 0.010 * sin(time * 1.7 + in_pos.y * 11.0);
    float skirt = smoothstep(0.52, 0.30, in_pos.y) * step(0.27, in_pos.y); p.xz *= 1.0 + 0.07 * skirt * sin(time * 2.4 + atan(in_pos.x, in_pos.z) * 3.0); nod(p, n, i_p.w); spin(p, n, turn); p *= size;
  } else if (mode == 9) {                                                // her wings
    float f = 0.50 * sin(time * 26.0) + 0.30, side = in_pos.x < 0.0 ? -1.0 : 1.0, x = abs(in_pos.x), z = in_pos.z + 0.046; p = vec3(side * (x * cos(f) + z * sin(f)), in_pos.y, -0.046 - x * sin(f) + z * cos(f));
    nod(p, n, i_p.w); spin(p, n, turn); p *= size;
  }
  wp = at + p; nrm = n; gl_Position = vp * vec4(wp, 1.0);
}
"""
NATURE_FS = """
in vec3 wp; in vec3 nrm; in vec3 col; in vec2 ex; in vec3 own; in float lit; in float ph; uniform float clip_below, rough, trans, alpha, ever, hero; uniform int grain, mode; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.02) discard;
  vec3 n = normalize(nrm), v = normalize(cam_pos - wp); if (dot(n, v) < 0.0) n = -n;
  if (ex.y > 0.5) {                                                      // paper with a flame behind it
    float f = 0.90 + 0.10 * sin(time * 5.0 + ph * 40.0) * sin(time * 3.1 + ph * 9.0), low = 1.0 - ex.x; vec3 paper = col * (0.90 + 0.2 * noise(vec2(atan(nrm.x, nrm.z) * 9.0, ex.x * 14.0)));
    frag = vec4(finish(shade(paper * 0.5, n, wp, 0.9, 0.6) + paper * paper * vec3(1.5, 1.1, 0.75) * f * (0.25 + 1.5 * low * low) * (1.0 - 0.35 * day), wp), 1.0); return;
  }
  vec3 alb = col * mix(vec3(1.0), own, ex.x); float ro = rough; textured(alb, n, ro, wp, grain);
  float frost = snow * smoothstep(0.30, 0.75, n.y + 0.4 * (noise(wp.xz * 5.0 + wp.y * 3.0) - 0.5)); if (mode != 1 && mode != 8 && mode != 9) alb = mix(alb, vec3(0.80, 0.84, 0.90), frost * (mode == 7 ? 0.92 : 0.6));
  alb = seasoned(alb, wp, ever);
  vec3 c = shade(alb, n, wp, ro, trans);
  if (mode == 9) { float rim = pow(1.0 - abs(dot(n, v)), 2.0); c += (0.5 + 0.5 * cos(6.28 * (rim * 1.3 + vec3(0.0, 0.33, 0.67) + wp.y * 2.0))) * (0.06 + 0.5 * rim) * (sun_col * 0.35 + 0.15); }
  if (mode == 0) c += alb * ex.x * lit * mix(0.10, 0.75, night) * (1.0 - 0.9 * day);                 // the fairy lights of the garden
  if (mode == 1) c += alb * lit * vec3(1.0, 0.75, 0.70) * (1.0 - 0.45 * day);                        // a lotus that holds a letter
  if (mode == 6) c += alb * lit * 0.4;
  if (mode == 8) c += alb * (0.05 + 0.10 * night);
  c = finish(c, wp); if (hero > 0.5) c += wave_col * lit * 0.9;
  frag = vec4(c, 1.0) * alpha;
}
"""
DEPTH_FS = "#version 330\nvoid main(){}"


def points():
    out = {}
    for name in ("points.json", "points_nature.json"):
        with open(os.path.join(FOLDER, name)) as f: out.update(json.load(f))
    return out


_read = {}


def read(name):
    if name not in _read: _read[name] = _parse(name)
    return _read[name]


def _parse(name):
    """an .obj with vertex colours -> one row per corner: place, normal, colour, distance from the root, lights up?"""
    pos, dist, rows, core = [], [], [], 0.0
    with open(os.path.join(FOLDER, name + ".obj")) as f:
        for line in f:
            k, _, rest = line.partition(" ")
            if k == "v": pos.append([float(x) for x in rest.split()])
            elif k == "vt": dist.append(float(rest.split()[0]))
            elif k == "usemtl": core = 1.0 if rest.strip().startswith("core") else 0.0
            elif k == "f":
                c = [p.split("/") for p in rest.split()]
                for tri in ((0, i, i + 1) for i in range(1, len(c) - 1)):
                    rows += [(int(c[j][0]) - 1, int(c[j][1]) - 1 if len(c[j]) > 1 and c[j][1] else -1, core) for j in tri]
    P, r = np.array(pos), np.array(rows); D = np.array(dist + [0.0]); i = r[:, 0].astype(int); xyz = P[i, :3]
    rgb = P[i, 3:6]; rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)              # Blender writes screen colours
    t = xyz.reshape(-1, 3, 3); n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    # round things get round shading, real edges stay edges
    area = np.repeat(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), 3, 0); face = np.repeat(n, 3, 0); same = np.unique(np.round(P[:, :3], 5), axis=0, return_inverse=True)[1].reshape(-1)[i]
    soft = np.stack([np.bincount(same, area[:, k], same.max() + 1) for k in range(3)], 1)[same]; soft /= np.maximum(np.linalg.norm(soft, axis=1, keepdims=True), 1e-12)
    normal = np.where((soft * face).sum(1, keepdims=True) > 0.72, soft, face)
    return np.concatenate([xyz, normal, rgb, D[r[:, 1].astype(int)][:, None], r[:, 2:]], 1).astype("f4")


def turn_to(v):
    """the turn that brings a model's x axis to the direction v"""
    return math.atan2(-v[2], v[0])


def place(p, at, turn):
    """a point of a model, in the valley"""
    c, s = math.cos(turn), math.sin(turn); return np.array([at[0] + c * p[0] + s * p[2], at[1] + p[1], at[2] + c * p[2] - s * p[0]])


def mesh(ctx, name):
    """the model on the graphics card: every corner once, and the order in which triangles use them"""
    V = read(name); u, i = np.unique(np.round(V, 4), axis=0, return_inverse=True); return ctx.buffer(u.astype("f4").tobytes()), ctx.buffer(i.reshape(-1).astype("i4").tobytes())


class Copies:
    """one model, standing in many places: rows of x, y, z, turn, size, phase, lit"""
    def __init__(self, ctx, program, name, rows, shade=None):
        self.rows = np.array(rows, "f4").reshape(-1, 7); self.buf = ctx.buffer(self.rows.tobytes(), dynamic=True); corners, order = mesh(ctx, name)
        self.va = ctx.vertex_array(program, [(corners, "3f 3f 3f 2f", "in_pos", "in_nrm", "in_col", "in_ex"), (self.buf, "3f 4f/i", "i_pos", "i_p")], order)
        self.va_shade = ctx.vertex_array(shade, [(corners, "3f 32x", "in_pos"), (self.buf, "3f 4f/i", "i_pos", "i_p")], order) if shade else None

    def light(self, values): self.rows[:, 6] = values; self.buf.write(self.rows.tobytes())

    def draw(self): self.va.render(instances=len(self.rows))

    def draw_shade(self): self.va_shade.render(instances=len(self.rows))


class Field:
    """thousands of one plant: close ones are drawn in full detail, far ones lightly, those behind us not at all.
    rows: x, y, z, turn, size, dice, extra, r, g, b.   lods: [(model, up to this many metres), ...]"""
    def __init__(self, world, rows, lods, mode, reach=1.0, rough=0.7, trans=0.5, show=(1, 1, 1, 1), shade=None, mirror=None, grain=0, blink=0.0, ever=0.0, hero=0.0):
        ctx = world.ctx; R = np.array(rows, "f4").reshape(-1, 10); self.rows = R[np.argsort(R[:, 2])]; self.z = self.rows[:, 2].copy(); self.world, self.lods, self.reach, self.shade, self.mirror, self.show = world, lods, reach, shade, mirror, show
        self.set = dict(mode=mode, rough=rough, trans=trans, show=tuple(float(k) for k in show), grain=grain, blink=blink, ever=ever, hero=hero, alpha=1.0)
        self.mesh = [mesh(ctx, m) for m, _ in lods]; self.buf = [ctx.buffer(reserve=max(40, self.rows.nbytes), dynamic=True) for _ in range(len(lods) + 2)]; self.n = [0] * (len(lods) + 2); self.vas = {}

    def _put(self, i, rows):
        self.n[i] = len(rows)
        if len(rows): self.buf[i].orphan(); self.buf[i].write(rows.tobytes())

    def alive(self): s = self.world.story; return self.show[s.season] > 0 or (s.wave < 900 and self.show[s.old_season] > 0)

    def choose(self, cam, vp):
        if not self.alive(): return
        far = self.lods[-1][1]; a, b = np.searchsorted(self.z, (cam[2] - far, cam[2] + far)); R = self.rows[a:b]; X = R[:, :3]
        cx, cw = X @ vp[0, :3] + vp[0, 3], X @ vp[3, :3] + vp[3, 3]; ok = (np.abs(cx) < cw * 1.16 + self.reach * 2.5) & (cw > -self.reach); R = R[ok]; d = R[:, :3] - cam; d = np.sqrt((d * d).sum(1)); o = np.argsort(d); R, d = R[o], d[o]; lo = -1.0          # near ones first: what they hide costs nothing
        for i, (_, hi) in enumerate(self.lods): self._put(i, R[(d > lo) & (d <= hi)]); lo = hi

    def choose_shade(self, which, centre, radius):
        a, b = np.searchsorted(self.z, (centre[2] - radius, centre[2] + radius)); R = self.rows[a:b]; self._put(len(self.lods) + which, R[np.abs(R[:, 0] - centre[0]) < radius])

    def _va(self, buf, mesh, depth):
        if (buf, mesh, depth) not in self.vas:
            w = self.world; m, order = self.mesh[mesh]; inst = (self.buf[buf], "3f 4f 3f/i", "i_pos", "i_p", "i_col")
            self.vas[buf, mesh, depth] = w.ctx.vertex_array(w.p_nature_d, [(m, "3f 32x", "in_pos"), (self.buf[buf], "3f 4f 3f/i", "i_pos", "i_p", "i_col")], order) if depth else w.ctx.vertex_array(w.p_nature, [(m, "3f 3f 3f 2f", "in_pos", "in_nrm", "in_col", "in_ex"), inst], order)
        return self.vas[buf, mesh, depth]

    def _set(self, p):
        for k, v in self.set.items():
            if k in p: p[k].value = v

    def draw(self, mirrored=False):
        if not self.alive() or (mirrored and self.mirror is None): return
        self._set(self.world.p_nature)
        for i in range(len(self.lods)):
            if self.n[i]: self._va(i, max(i, self.mirror) if mirrored else i, False).render(instances=self.n[i])

    def draw_shade(self, which):
        i = len(self.lods) + which
        if self.shade is None or not self.n[i] or not self.alive(): return
        self._set(self.world.p_nature_d); self._va(i, min(self.shade + which, len(self.lods) - 1), True).render(instances=self.n[i])
