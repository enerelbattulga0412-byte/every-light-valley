"""
Every Light Was Waiting For You  —  a glowing sunset valley, made entirely in code
crafted by @arpita_techai

Python + ModernGL (OpenGL 3.3).  Everything you see is built here:
the land, the winding river with its reflection, the lavender mountains,
80,000 flowers, 220,000 blades of grass, cherry trees, pines, lotus with a golden shine,
lily pads, butterflies, rising lanterns, fireflies, falling petals and the cloud sea.

main.py opens it in a window.  render.py saves it as a video.
"""
import math, os
import numpy as np
import moderngl
from PIL import Image
import story

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
rng = np.random.default_rng(2027)

# how heavy the world is: lower these on a slow laptop
QUALITY = dict(grass=220_000, flowers=72_000, blossoms_per_tree=1700, pines=4200, fireflies=5000,
               petals=2600, lanterns=420, butterflies=150, oleanders=46, rocks=230)

DURATION = 14.0
# stone landings with a rope railing: (distance down the valley z, side of the river)
LANDINGS = [(-62.0, 1), (-128.0, -1), (-212.0, 1)]
# the flowers of the floating flower garden, now growing along both banks of the river (same names as in floating-flower-garden)
FLOWERS = 21000                     # bright flowers near the water
MEADOW = 11000                      # dimmer flowers further up the bank
RIM = 2600                          # white flowers right at the water's edge
BLINK_SPEED = 3.0                   # fairy-light blinks per second
BUTTERFLIES = 130
FLOWER_COLOURS = ["#ff4f8b", "#ffb03a", "#b45cff", "#4f8bff", "#ff7ad9", "#fff2c4"]
RIM_COLOUR = "#ffffff"
HOUR = 19.0                         # the time of day the valley opens with: 19 = sunset, 23 = moon and stars, 12 = noon
EYE = 1.12                          # how high the eyes are while walking among the flowers, in metres
# old pines leaning over the river: (z, side, how far the bough reaches, share of rust-coloured needles)
OLD_PINES = [(-199.0, -1, 8.6, 0.12), (-203.0, 1, 8.2, 0.45), (-128.0, 1, 7.0, 0.25)]
FOV = 56.0                # how wide the camera sees, in degrees
LOOK_ANGLE = 38.0         # how far the mouse can turn the camera left and right, in degrees



# ───────────────────────────── the land ─────────────────────────────
def river_x(z):
    """where the river flows: it winds left and right on its way to the sunset"""
    return 7.0 * np.sin(z * 0.035) + 3.0 * np.sin(z * 0.083 + 1.0)


def value_noise(shape, cells, seed):
    import cv2
    r = np.random.default_rng(seed).random((cells[0] + 3, cells[1] + 3)).astype("f4")
    big = cv2.resize(r, (shape[1] + (shape[1] * 3) // cells[1], shape[0] + (shape[0] * 3) // cells[0]), interpolation=cv2.INTER_CUBIC)
    return big[:shape[0], :shape[1]]


def fbm(shape, base, seed, octaves=5):
    out = np.zeros(shape, "f4"); amp, tot = 1.0, 0.0
    for o in range(octaves):
        c = (max(2, int(base[0] * 2 ** o)), max(2, int(base[1] * 2 ** o)))
        out += amp * value_noise(shape, c, seed + o); tot += amp; amp *= 0.5
    return out / tot


X0, X1, Z0, Z1 = -190.0, 190.0, 70.0, -700.0
NX, NZ = 460, 900


def build_heightfield():
    xs = np.linspace(X0, X1, NX, dtype="f4"); zs = np.linspace(Z0, Z1, NZ, dtype="f4")
    X, Z = np.meshgrid(xs, zs)
    ad = np.abs(X - river_x(Z))
    rw = 8.0
    n1 = fbm(X.shape, (12, 8), 11, 4); n2 = fbm(X.shape, (6, 4), 23, 6); n3 = fbm(X.shape, (4, 6), 37, 4)
    k = np.clip(ad / rw, 0, 1)
    bed = -5.5 * (1 - k ** 2) + 0.35 * k ** 4
    bank = 0.35 + 0.03 * np.maximum(ad - rw, 0) ** 1.3 + 0.9 * (n1 - 0.5) * np.clip((ad - rw) / 6, 0, 1)
    h = np.where(ad < rw, bed, bank)
    s = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    h += 26 * s(22, 90, ad) * (0.45 + 0.75 * n2)                      # hills on both sides
    ridge = 1 - np.abs(n3 * 2 - 1)
    far = s(-380, -620, Z)
    h += far * (30 + 110 * ridge ** 1.3 * (0.4 + n2)) * (0.25 + 0.75 * s(10, 90, ad))   # the far mountains
    return xs, zs, X, Z, h.astype("f4"), ad.astype("f4")


def height_at(xs, zs, H, x, z):
    fx = (x - X0) / (X1 - X0) * (NX - 1); fz = (z - Z0) / (Z1 - Z0) * (NZ - 1)
    fx = np.clip(fx, 0, NX - 1.001); fz = np.clip(fz, 0, NZ - 1.001)
    i, j = fx.astype(int), fz.astype(int); u, v = fx - i, fz - j
    return (H[j, i] * (1 - u) * (1 - v) + H[j, i + 1] * u * (1 - v) + H[j + 1, i] * (1 - u) * v + H[j + 1, i + 1] * u * v).astype("f4")


# ───────────────────────────── camera ─────────────────────────────
def perspective(fovy, aspect, near, far):
    f = 1 / math.tan(math.radians(fovy) / 2)
    return np.array([[f / aspect, 0, 0, 0], [0, f, 0, 0], [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]], "f4")


def look_at(eye, target, roll=0.0):
    eye, target = np.array(eye, "f4"), np.array(target, "f4")
    f = target - eye; f /= np.linalg.norm(f)
    up = np.array([math.sin(roll), math.cos(roll), 0], "f4")
    s = np.cross(f, up); s /= np.linalg.norm(s); u = np.cross(s, f)
    m = np.eye(4, dtype="f4"); m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def rx(z): return float(river_x(np.float32(z)))


def bank_frame(z, side):
    """middle of the river at z, the direction out to the bank, and the direction along it"""
    m = (rx(z + 0.5) - rx(z - 0.5)); k = math.hypot(1, m)
    return np.array([rx(z), 0, z]), np.array([side / k, 0, -side * m / k]), np.array([m / k, 0, 1 / k])


def inside_valley(x, z):
    """how far one can travel: from the start of the river to the foot of the great mountains, and up into the forest on both sides"""
    z = min(4.0, max(-345.0, z)); off = x - rx(z)
    return rx(z) + math.copysign(min(72.0, abs(off)), off), z


def off_landings(x, z):
    """True where no stone landing is in the way"""
    keep = np.ones(len(x), bool)
    for lz, side in LANDINGS:
        c, out, along = bank_frame(lz, side); dx, dz = x - c[0], z - c[2]
        a, b = dx * out[0] + dz * out[2], dx * along[0] + dz * along[2]
        keep &= ~((a > 5) & (a < 11.9) & (np.abs(b) < 1.9))
    return keep & story.keep_clear(x, z, river_x)                    # nor the lantern path, nor a season gate


# the journey, written along the river: (time, distance down the valley z, sideways offset, height, look ahead, look up/down)
KEYS = [
    (0.0, 34.0, 0.0, 104.0, 150.0, -66.0),       # falling through the clouds
    (1.6, 8.0, 0.0, 60.0, 140.0, -52.0),
    (4.0, -40.0, 3.5, 13.0, 90.0, -10.0),
    (6.4, -76.0, 0.0, 1.6, 30.0, -0.5),          # skimming the golden lotus
    (9.0, -110.0, -1.0, 1.5, 30.0, -0.8),
    (11.5, -150.0, 1.0, 3.5, 40.0, 0.5),
    (14.0, -190.0, 0.0, 7.0, 60.0, 2.0),         # rising to meet the sunset
]


def _cr(p0, p1, p2, p3, u):
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def camera_at(t):
    t = min(max(t, 0.0), KEYS[-1][0])
    ts = [k[0] for k in KEYS]
    i = max(0, min(len(KEYS) - 2, int(np.searchsorted(ts, t, "right")) - 1))
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    g = lambda j: np.array(KEYS[max(0, min(len(KEYS) - 1, j))][1:], "f4")
    z, off, y, ahead, dy = _cr(g(i - 1), g(i), g(i + 1), g(i + 2), u)
    pos = np.array([rx(z) + off, y, z], "f4")
    zt = z - ahead
    tgt = np.array([rx(zt) + off, y + dy, zt], "f4")
    return pos, tgt, 0.035 * math.sin(t * 0.6)


def smooth(a, b, x):
    k = min(1.0, max(0.0, (x - a) / (b - a))); return k * k * (3 - 2 * k)


def dusk_at(t):          # the sun slowly sinks into a pinker light
    return 0.12 * smooth(0, 14, t)


# ───────────────────────────── time of day ─────────────────────────────
def sun_at(h):
    """the sun rises behind us at 6:00, passes overhead and sets at the end of the river at about 19:20"""
    a = math.pi * (h - 6) / 13.3258
    return np.array([0.0, math.sin(a), math.cos(a)])


def moon_at(h):
    """the moon crosses the sky in front of us, from left to right, 19:12 - 5:48"""
    k = ((h - 19.2) % 24) / 10.6
    az, el = math.radians(-30 + 60 * min(k, 1.0)), math.radians(25 * math.sin(math.pi * k) if k <= 1 else -20)
    return np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)])


def light_at(h):
    """everything the shaders need to know about the hour"""
    h = h % 24; sun, moon = sun_at(h), moon_at(h)
    night = smooth(19.4, 20.9, h) if h > 12 else 1 - smooth(4.6, 6.2, h)
    day = smooth(6.4, 8.6, h) * (1 - smooth(17.0, 18.6, h))
    k = smooth(19.7, 20.5, h) if h > 12 else 1 - smooth(5.0, 5.9, h)
    main = sun * (1 - k) + moon * k + np.array([0, 0.6 * k * (1 - k), 0]); main /= np.linalg.norm(main)
    mix3 = lambda evening, noon, dark: tuple(float(e + (n - e) * day + (d - e) * night) for e, n, d in zip(evening, noon, dark))
    low = math.degrees(math.asin(max(-1.0, min(1.0, sun[1]))))
    return dict(sun_dir=tuple(float(v) for v in main), sun_at=tuple(float(v) for v in sun), moon_at=tuple(float(v) for v in moon), night=night, day=day,
                tint=mix3((1, 1, 1), (1.30, 1.40, 1.28), (0.27, 0.36, 0.62)), key=mix3((1, 1, 1), (0.45, 0.6, 0.8), (0.30, 0.48, 0.95)),
                sky_shift=math.radians(max(-26.0, min(11.0, 4.4 - low))), morning=1.0 if h < 12 else 0.0)


# ───────────────────────────── shaders ─────────────────────────────
COMMON = """
#version 330
uniform sampler2D sky_tex;
uniform vec3 sun_dir; uniform float dusk; uniform float time; uniform vec3 cam_pos;
uniform vec3 tint, key, sun_at, moon_at; uniform float night, day, sky_shift, morning;      // the time of day
uniform vec3 air, water_tint; uniform float snow, autumn;      // the season
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float s = 0.0, a = 0.5; for(int i=0;i<5;i++){ s += a*noise(p); p = p*2.03 + 7.1; a *= 0.5; } return s; }
// the painted sunset sky wrapped around the world
vec3 sunset(vec3 d){
  float yaw = atan(d.x, -d.z);
  float el = asin(clamp(d.y, -1.0, 1.0));
  float u = 0.5 + yaw / radians(150.0);
  u = 1.0 - abs(mod(u, 2.0) - 1.0);
  if (morning > 0.5) u = yaw < 0.0 ? 0.15 - yaw * 0.35 / 3.14159 : abs(0.15 - yaw * 0.65 / 3.14159);       // at sunrise the painted sun is behind us
  float v = 1.0 - clamp((el + radians(7.5) * dusk + sky_shift) / radians(38.0), 0.0, 1.0);
  float lod = 6.0 * smoothstep(radians(18.0), radians(36.0), el + max(sky_shift, 0.0) * 1.5);
  vec3 c = textureLod(sky_tex, vec2(u, v), lod).rgb;
  float back = morning > 0.5 ? 0.0 : 0.5 * smoothstep(radians(145.0), radians(180.0), abs(yaw));          // straight behind: melt the two ends of the painting together
  if (back > 0.0) c = mix(c, textureLod(sky_tex, vec2(1.0 - u, v), lod).rgb, back);
  c = mix(c, vec3(0.42, 0.30, 0.62), smoothstep(radians(26.0), radians(60.0), el));
  float s = max(dot(d, sun_dir), 0.0);
  c += vec3(1.0, 0.62, 0.32) * (pow(s, 80.0) * 0.45 + pow(s, 8.0) * 0.1) * (1.0 - dusk) * (morning > 0.5 ? 0.0 : 1.0);
  return c;
}
vec3 sky(vec3 d){
  float up = max(d.y, 0.0);
  vec3 c = vec3(0.0);
  if (day < 1.0 && night < 1.0) c = sunset(d);
  if (day > 0.0) {                                     // blue sky with white clouds
    vec3 b = mix(vec3(0.66, 0.82, 0.95), vec3(0.13, 0.36, 0.80), pow(up, 0.55));
    vec2 q = d.xz / (up + 0.18) * 0.9 + vec2(time * 0.006, 0.0);
    float cl = smoothstep(0.46, 0.74, fbm(q)) * smoothstep(0.0, 0.12, up);
    b = mix(b, mix(vec3(0.80, 0.86, 0.95), vec3(1.05), smoothstep(0.5, 0.85, fbm(q + 0.08))), cl * 0.85);
    b += vec3(1.0, 0.9, 0.7) * pow(max(dot(d, sun_at), 0.0), 60.0) * 0.35;
    c = mix(c, b, day);
  }
  if (night > 0.0) {                                   // deep blue night, brighter around the moon
    vec3 n = mix(vec3(0.13, 0.16, 0.34), vec3(0.018, 0.026, 0.095), pow(up, 0.5));
    float m = max(dot(d, moon_at), 0.0);
    n += vec3(0.30, 0.40, 0.70) * (pow(m, 40.0) * 0.22 + pow(m, 6.0) * 0.07) * smoothstep(-0.1, 0.1, moon_at.y);
    float cl = smoothstep(0.50, 0.85, fbm(d.xz / (up + 0.2) * 0.8 + vec2(time * 0.004, 3.0)));
    n += vec3(0.07, 0.08, 0.15) * cl * smoothstep(0.02, 0.2, up) * (0.5 + pow(m, 8.0) * 2.0);
    c = mix(c, n, night);
  }
  return c * air;
}
float hash3(vec3 p){ p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
// what only the sky itself shows: the stars, the moon, the sun of the day
vec3 sky_lights(vec3 d){
  vec3 c = vec3(0.0);
  if (night > 0.0) {
    vec3 n = normalize(vec3(0.75, 0.45, 0.48)); float band = exp(-pow(dot(d, n) * 3.2, 2.0));      // the milky way
    float dust = fbm(d.xy * 5.0 + d.z * 3.0);
    vec3 st = vec3(0.20, 0.22, 0.40) * band * smoothstep(0.35, 0.8, dust) * 0.55;
    for (int k = 0; k < 2; k++) {
      vec3 p = d * (k == 0 ? 75.0 : 150.0), i = floor(p), f = fract(p) - 0.5; float h = hash3(i + 100.0 + float(k) * 40.0);
      float lim = (k == 0 ? 0.955 : 0.93) - 0.06 * band;
      if (h > lim) { float tw = 0.65 + 0.35 * sin(time * (1.5 + 3.0 * fract(h * 97.0)) + h * 900.0);
        st += mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.88, 0.70), fract(h * 531.0)) * smoothstep(k == 0 ? 0.16 : 0.22, 0.0, length(f)) * tw * (k == 0 ? 2.6 : 1.1); }
    }
    float m = dot(d, moon_at), r = acos(clamp(m, -1.0, 1.0)) / radians(2.5);
    float disc = 1.0 - smoothstep(0.96, 1.0, r);
    c += st * smoothstep(0.02, 0.22, d.y) * (1.0 - disc) * night;
    if (r < 1.0) {
      vec3 a = normalize(cross(moon_at, vec3(0.0, 1.0, 0.0))), b = cross(a, moon_at); vec2 q = vec2(dot(d, a), dot(d, b)) / radians(2.5);
      float sea = smoothstep(0.42, 0.62, fbm(q * 1.7 + 5.3));
      c += vec3(1.02, 0.99, 0.90) * (1.0 - 0.42 * sea) * (0.72 + 0.28 * sqrt(max(1.0 - r * r, 0.0))) * disc * night;
    }
  }
  if (day > 0.0) { float s = max(dot(d, sun_at), 0.0); c += vec3(1.0, 0.95, 0.82) * (smoothstep(0.99955, 0.9998, s) * 7.0 + pow(s, 900.0) * 1.2) * day; }
  return c;
}
vec3 horizon(vec3 d){ return sky(normalize(vec3(d.x, 0.03, d.z))); }
vec3 fog(vec3 c, vec3 wp){
  vec3 v = wp - cam_pos; float dist = length(v); vec3 d = v / dist;
  float f = 1.0 - exp(-dist * 0.0036 * (1.0 - 0.45 * day));
  float mist = exp(-max(wp.y - 1.0, 0.0) * 0.12) * (1.0 - exp(-dist * 0.012)) * 0.55 * (1.0 - 0.6 * day);
  vec3 hz = horizon(d);
  vec3 fc = mix(hz, vec3(dot(hz, vec3(0.33))) * mix(vec3(1.0, 0.72, 1.05), vec3(1.0), max(day, night)), 0.35) * 0.9 + vec3(1.0, 0.55, 0.35) * key * pow(max(dot(d, sun_dir), 0.0), 12.0) * 0.25;
  return mix(c, fc, clamp(f + mist, 0.0, 1.0));
}
// every lit surface: painted for the sunset, tinted for the hour, then the mist
vec3 apply_fog(vec3 c, vec3 wp){
  float leaf = max(c.g - max(c.r * 0.85, c.b), 0.0);                                  // whatever is green follows the season
  c += leaf * (snow * vec3(2.6, 1.7, 3.0) + autumn * vec3(2.6, 0.1, -0.2));
  return fog(c * tint, wp);
}
"""

SKY_VS = "#version 330\nin vec2 in_pos; out vec2 ndc; void main(){ ndc = in_pos; gl_Position = vec4(in_pos, 0.9999, 1.0); }"
SKY_FS = COMMON + """
in vec2 ndc; uniform mat4 inv_vp; out vec4 frag;
void main(){
  vec4 a = inv_vp * vec4(ndc, -1.0, 1.0), b = inv_vp * vec4(ndc, 1.0, 1.0);
  vec3 d = normalize(b.xyz / b.w - a.xyz / a.w);
  frag = vec4(sky(d) + sky_lights(d), 1.0);
}
"""

TERRAIN_VS = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in float in_ad;
uniform mat4 vp;
out vec3 wp; out vec3 nrm; out float ad;
void main(){ wp = in_pos; nrm = in_nrm; ad = in_ad; gl_Position = vp * vec4(in_pos, 1.0); }
"""
TERRAIN_FS = COMMON + """
in vec3 wp; in vec3 nrm; in float ad; uniform float clip_below; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.05) discard;
  vec3 n = normalize(nrm);
  float slope = 1.0 - n.y;
  float nz = fbm(wp.xz * 0.15), fine = noise(wp.xz * 2.3);
  vec3 grass = mix(vec3(0.16, 0.25, 0.07), vec3(0.45, 0.46, 0.13), nz);
  float flw = smoothstep(0.62, 0.7, noise(wp.xz * 1.7) * 0.6 + nz * 0.5) * (1.0 - smoothstep(10.0, 55.0, ad));
  grass = mix(grass, mix(vec3(1.0, 0.45, 0.62), vec3(1.0, 0.78, 0.86), fine), flw * 0.8);   // the far meadow is painted with flowers
  vec3 rock = mix(vec3(0.28, 0.22, 0.34), vec3(0.45, 0.36, 0.46), fine);
  vec3 alb = mix(grass, rock, smoothstep(0.25, 0.5, slope + 0.15 * nz));
  alb = mix(alb, vec3(1.0, 0.9, 0.93), smoothstep(52.0, 64.0, wp.y + 8.0 * nz) * (1.0 - smoothstep(0.55, 0.8, slope)));   // snow
  alb = mix(alb, vec3(0.86, 0.90, 1.0), snow * smoothstep(0.30, 0.62, nz + 0.25 * fine) * (1.0 - smoothstep(0.35, 0.6, slope)) * smoothstep(0.1, 0.5, wp.y) * 0.85);
  alb = mix(alb, mix(vec3(0.62, 0.30, 0.08), vec3(0.80, 0.52, 0.14), fine), autumn * 0.6 * (1.0 - smoothstep(0.25, 0.5, slope)));
  float bed = 1.0 - smoothstep(-0.4, 0.2, wp.y);
  alb = mix(alb, mix(vec3(0.30, 0.27, 0.20), vec3(0.55, 0.48, 0.36), smoothstep(0.5, 0.8, noise(wp.xz * 3.0))), bed);
  // backlit by the sunset: soft wrap light, lavender sky fill, golden rim on every crest
  float wrap = pow(clamp(dot(n, sun_dir) * 0.5 + 0.5, 0.0, 1.0), 2.0);
  vec3 v = normalize(cam_pos - wp);
  vec3 c = alb * (vec3(0.40, 0.33, 0.52) * (0.6 + 0.4 * n.y) + vec3(1.0, 0.64, 0.45) * wrap * 0.62) * (1.0 - 0.55 * dusk);
  float rim = pow(1.0 - max(dot(n, v), 0.0), 3.0) * max(dot(-v, sun_dir), 0.0);
  c += vec3(1.0, 0.6, 0.3) * rim * 0.55;
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

SOLID_VS = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in vec3 in_col;
uniform mat4 vp; out vec3 wp; out vec3 nrm; out vec3 col;
void main(){ wp = in_pos; nrm = in_nrm; col = in_col; gl_Position = vp * vec4(in_pos, 1.0); }
"""
SOLID_FS = COMMON + """
in vec3 wp; in vec3 nrm; in vec3 col; uniform float clip_below; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.05) discard;
  vec3 n = normalize(nrm); vec3 v = normalize(cam_pos - wp);
  float wrap = pow(clamp(dot(n, sun_dir) * 0.5 + 0.5, 0.0, 1.0), 2.0);
  vec3 alb = mix(col, vec3(0.80, 0.86, 0.98), snow * smoothstep(0.35, 0.60, n.y + 0.25 * (noise(wp.xz * 2.0 + wp.y) - 0.5)) * 0.75);
  vec3 c = alb * (vec3(0.42, 0.34, 0.52) * (0.6 + 0.4 * n.y) + vec3(1.0, 0.66, 0.42) * wrap * 0.6) * (1.0 - 0.5 * dusk);
  c += vec3(1.0, 0.58, 0.3) * pow(1.0 - abs(dot(n, v)), 3.0) * max(dot(-v, sun_dir), 0.0) * 0.9;
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

GRASS_VS = """
#version 330
in vec3 in_base; in vec4 in_blade;   // height, width, angle, phase
uniform mat4 vp; uniform float time;
out vec3 wp; out float h01; out float shade;
void main(){
  int k = gl_VertexID;
  float side = (k == 0) ? -1.0 : (k == 1 ? 1.0 : 0.0);
  float tip = (k == 2) ? 1.0 : 0.0;
  vec3 dir = vec3(cos(in_blade.z), 0.0, sin(in_blade.z));
  float wind = sin(time * 1.9 + in_base.x * 0.35 + in_base.z * 0.22 + in_blade.w) * 0.22 + 0.12;
  vec3 p = in_base + dir * side * in_blade.y + vec3(wind * 0.6, 1.0, wind * 0.3) * tip * in_blade.x;
  wp = p; h01 = tip; shade = fract(in_blade.w * 3.7);
  gl_Position = vp * vec4(p, 1.0);
}
"""
GRASS_FS = COMMON + """
in vec3 wp; in float h01; in float shade; out vec4 frag;
void main(){
  vec3 base = mix(vec3(0.07, 0.13, 0.04), vec3(0.14, 0.2, 0.05), shade);
  vec3 tipc = mix(vec3(0.75, 0.62, 0.2), vec3(1.0, 0.72, 0.35), shade);   // sun shining through the tips
  vec3 c = mix(base, tipc, pow(clamp(h01, 0.0, 1.0), 1.6)) * 0.85 * (1.0 - 0.5 * dusk);
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

# flower heads: each one a painted flower facing the sunset sky, swaying on its stem
FLOWER_VS = """
#version 330
in vec2 in_corner;
in vec3 i_pos; in vec4 i_p;   // size, spin, phase, hue
uniform mat4 vp; uniform float time; uniform float stem; uniform vec3 cam_pos;
out vec2 uv; out vec3 wp; out float hue; out float isstem;
void main(){
  float sway = sin(time * 1.7 + i_pos.x * 0.4 + i_pos.z * 0.3 + i_p.z) * 0.08 + 0.04;
  vec3 head = i_pos + vec3(sway, 0.0, sway * 0.4);
  vec2 off = i_pos.xz - cam_pos.xz; float od = length(off);
  head += vec3(off.x, -0.35, off.y) / max(od, 0.1) * 0.42 * (1.0 - smoothstep(0.2, 1.3, od)) * (1.0 - smoothstep(1.2, 2.5, cam_pos.y - i_pos.y));   // lean away from whoever walks here
  vec3 p;
  if (stem > 0.5) {
    vec3 bottom = vec3(i_pos.x, i_pos.y - 0.9 * (0.6 + i_p.x), i_pos.z);
    p = mix(bottom, head, in_corner.y * 0.5 + 0.5) + vec3(in_corner.x * 0.012, 0.0, 0.0);
    isstem = 1.0;
  } else {
    vec3 n = normalize(vec3(0.25 * sin(i_p.y * 3.0), 1.0, 0.75 + 0.25 * cos(i_p.y * 5.0)));
    vec3 a = normalize(cross(n, vec3(0.0, 0.0, 1.0) + vec3(0.3 * sin(i_p.y), 0.0, 0.0)));
    vec3 b = cross(n, a);
    float c = cos(i_p.y), s = sin(i_p.y);
    vec2 q = vec2(c * in_corner.x - s * in_corner.y, s * in_corner.x + c * in_corner.y);
    p = head + (a * q.x + b * q.y) * i_p.x * smoothstep(0.15, 0.6, distance(head, cam_pos));
    isstem = 0.0;
  }
  uv = in_corner * 0.5 + 0.5; wp = p; hue = i_p.w;
  gl_Position = vp * vec4(p, 1.0);
}
"""
FLOWER_FS = COMMON + """
in vec2 uv; in vec3 wp; in float hue; in float isstem; uniform sampler2D tex; out vec4 frag;
vec3 recolour(vec3 c, float h){
  // one painted cosmos becomes pink, white, lavender and magenta flowers
  if (h < 0.25) return c;
  if (h < 0.45) return mix(c, vec3(dot(c, vec3(0.35))) * vec3(1.15, 1.05, 1.1) + 0.25, 0.8);
  if (h < 0.65) return c * vec3(0.78, 0.75, 1.25);
  if (h < 0.85) return c * vec3(1.05, 0.55, 0.85);
  return c * vec3(1.15, 0.85, 0.7);
}
void main(){
  vec3 c; float a;
  if (isstem > 0.5) { c = vec3(0.12, 0.2, 0.06); a = 1.0; }
  else {
    vec4 t = texture(tex, uv); a = t.a; if (a < 0.4) discard;
    c = recolour(t.rgb, hue) * 1.05 * 0.82 * (1.0 - 0.45 * dusk) + vec3(1.0, 0.6, 0.35) * 0.06;   // warm evening light
  }
  frag = vec4(apply_fog(c, wp), a);
}
"""

# billboards: lotus, cherry blossom clusters, lanterns, falling petals
SPRITE_VS = """
#version 330
in vec2 in_corner;
in vec3 i_pos; in vec4 i_p;    // size, spin, phase, extra
uniform mat4 vp; uniform vec3 cam_right; uniform vec3 cam_up; uniform float time; uniform int kind;
out vec2 uv; out vec3 wp; out float glow; out float ph;
void main(){
  vec3 p = i_pos; float sz = i_p.x; float ang = i_p.y; glow = 0.0; ph = i_p.z;
  vec3 R = cam_right, U = cam_up;
  if (kind == 0) {                // lotus: stands upright on the water
    U = vec3(0.0, 1.0, 0.0); R = normalize(vec3(cam_right.x, 0.0, cam_right.z)); ang = 0.0;
    p.y += 0.04 * sin(time * 1.2 + ph * 6.0); glow = i_p.w;
  } else if (kind == 1) {         // cherry blossom
    p += 0.06 * vec3(sin(time * 1.1 + ph * 9.0), cos(time * 0.9 + ph * 7.0), 0.0);
    ang += sin(time + ph * 5.0) * 0.3;
  } else if (kind == 2) {         // lantern: rises slowly, glows
    float rise = mod(time * (0.55 + 0.5 * fract(ph * 7.3)) + ph * 40.0, 42.0);
    p.y += rise; p.x += 0.6 * sin(time * 0.4 + ph * 11.0); ang = 0.05 * sin(time + ph * 5.0);
    U = vec3(0.0, 1.0, 0.0); R = normalize(vec3(cam_right.x, 0.0, cam_right.z));
    glow = 1.0 - smoothstep(30.0, 42.0, rise);
  } else if (kind == 3) {         // petal: drifting down through the air
    float fall = mod(time * 0.9 + ph * 20.0, 20.0);
    p += vec3(sin(time * 0.7 + ph * 13.0) * 1.5 + fall * 0.4, -fall, cos(time * 0.5 + ph * 9.0) * 0.8);
    ang = time * (1.0 + ph) + ph * 6.0;
    R *= abs(sin(time * 2.0 + ph * 8.0)) * 0.7 + 0.3;
  }
  else if (kind >= 4) {           // story.py: 4 = lantern on its stone, 6 = the fairy, 7 = wings; i_p.w = how much it shines
    glow = i_p.w;
    if (kind == 4) { U = vec3(0.0, 1.0, 0.0); R = normalize(vec3(cam_right.x, 0.0, cam_right.z)); }
    if (kind == 7) R *= 0.55 + 0.45 * sin(time * 15.0 + ph * 9.0);
  }
  float c = cos(ang), s = sin(ang);
  vec2 q = vec2(c * in_corner.x - s * in_corner.y, s * in_corner.x + c * in_corner.y);
  vec3 w = p + (R * q.x + U * q.y) * sz;
  if (kind == 0) w = p + (R * in_corner.x + U * (in_corner.y * 0.66 + 0.5)) * sz;
  uv = in_corner * 0.5 + 0.5; uv.y = 1.0 - uv.y; wp = w;
  gl_Position = vp * vec4(w, 1.0);
}
"""
SPRITE_FS = COMMON + """
in vec2 uv; in vec3 wp; in float glow; in float ph; uniform sampler2D tex; uniform int kind; uniform float clip_below; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.02) discard;
  vec4 t = texture(tex, uv);
  if (kind == 2) {
    vec3 c = t.rgb * (1.4 + 0.15 * sin(time * 6.0 + ph * 30.0));
    vec2 d = uv - vec2(0.5, 0.62); float halo = exp(-dot(d, d) * 9.0) * 0.55 * glow;
    float a = t.a * glow;
    frag = vec4(c * a + vec3(1.0, 0.55, 0.25) * halo, a);
    return;
  }
  if (kind == 4) {
    if (t.a < 0.05) discard;
    vec3 off = apply_fog(vec3(dot(t.rgb, vec3(0.30))) * vec3(0.62, 0.56, 0.66), wp);
    frag = vec4(mix(off, t.rgb * (1.35 + 0.12 * sin(time * 5.0 + ph * 30.0)), glow) * t.a, t.a); return;
  }
  if (kind >= 6) {
    if (t.a < 0.03) discard;
    float a = t.a * glow; frag = vec4(t.rgb * (kind == 6 ? 0.98 : 1.15) * mix(vec3(1.0), tint, 0.25) * a, a * (kind == 6 ? 1.0 : 0.75)); return;
  }
  if (t.a < 0.35) discard;
  float gold = 0.0;
  if (kind == 0) {
    // golden shine: glowing petal edges + a sparkle that travels over each flower
    float a2 = texture(tex, uv + vec2(0.012, 0.0)).a + texture(tex, uv - vec2(0.012, 0.0)).a + texture(tex, uv + vec2(0.0, 0.012)).a + texture(tex, uv - vec2(0.0, 0.012)).a;
    float edge = clamp((t.a * 4.0 - a2) * 1.6, 0.0, 1.0);
    float sweep = pow(max(0.0, sin((uv.x + uv.y) * 6.0 - time * 1.6 + ph * 12.0)), 18.0);
    vec2 cell = floor(uv * 14.0); float sp = hash(cell + floor(time * 1.5 + ph * 9.0));
    float spark = step(0.94, sp) * smoothstep(0.35, 0.0, length(fract(uv * 14.0) - 0.5));
    gold = edge * 1.1 + sweep * 0.55 * t.a + spark * 1.6;
  }
  vec3 c = (t.rgb * (kind == 1 ? 1.0 : 0.9) + vec3(1.0, 0.55, 0.4) * 0.05) * (1.0 - 0.45 * dusk);
  if (kind == 3) c = mix(mix(c * 1.2, vec3(1.15, 1.2, 1.3), snow), dot(c, vec3(0.4)) * vec3(1.7, 0.75, 0.18), autumn);      // petals, snowflakes or leaves
  if (kind == 0) c += t.rgb * glow * vec3(0.95, 0.75, 0.85);                                          // a lotus that holds a letter
  c += vec3(1.0, 0.78, 0.38) * gold * 1.4;
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

# lily pads floating on the river
PAD_VS = """
#version 330
in vec2 in_corner; in vec3 i_pos; in vec4 i_p;
uniform mat4 vp; uniform float time; out vec2 q; out vec3 wp; out float rot;
void main(){
  float a = i_p.y; vec2 c = vec2(cos(a) * in_corner.x - sin(a) * in_corner.y, sin(a) * in_corner.x + cos(a) * in_corner.y);
  vec3 p = i_pos + vec3(c.x, 0.0, c.y) * i_p.x; p.y += 0.02 * sin(time * 1.3 + i_p.z * 9.0);
  q = in_corner; wp = p; rot = i_p.z; gl_Position = vp * vec4(p, 1.0);
}
"""
PAD_FS = COMMON + """
in vec2 q; in vec3 wp; in float rot; out vec4 frag;
void main(){
  float r = length(q); float ang = atan(q.y, q.x);
  if (r > 1.0 || (abs(ang) < 0.18 && r > 0.05)) discard;
  float veins = 0.5 + 0.5 * cos(ang * 18.0);
  vec3 c = mix(vec3(0.12, 0.25, 0.1), vec3(0.3, 0.42, 0.15), 0.5 * veins * r + 0.3 * rot);
  c += vec3(1.0, 0.65, 0.35) * smoothstep(0.85, 1.0, r) * 0.5;      // golden edge in the sunset
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

# butterflies: two painted wings that really flap
BFLY_VS = """
#version 330
in vec2 in_corner; in vec3 i_pos; in vec4 i_p;  // size, heading, phase, wing(-1 left, +1 right)
uniform mat4 vp; uniform float time; out vec2 uv; out vec3 wp;
void main(){
  float ph = i_p.z;
  float tt = time * (0.5 + 0.3 * fract(ph * 3.1)) + ph * 30.0;
  vec3 c = i_pos + vec3(3.0 * sin(tt * 0.7), 0.6 * sin(tt * 1.3), 3.0 * cos(tt * 0.5) - abs(mod(time * 1.2 + 17.0, 34.0) - 17.0));
  float head = atan(cos(tt * 0.7) * 0.7, -sin(tt * 0.5) * 0.5 - 1.2);
  float flap = sin(time * 13.0 + ph * 50.0) * 0.95 + 0.15;
  float side = i_p.w, wx = in_corner.x * 0.5 + 0.5;
  vec3 local = vec3(side * wx * cos(flap), wx * sin(flap), in_corner.y * 0.5) * i_p.x;
  float ch = cos(head), sh = sin(head);
  vec3 p = c + vec3(local.x * ch - local.z * sh, local.y, local.x * sh + local.z * ch);
  uv = vec2(0.5 + side * wx * 0.5, 0.5 - in_corner.y * 0.5); wp = p;
  gl_Position = vp * vec4(p, 1.0);
}
"""
BFLY_FS = COMMON + """
in vec2 uv; in vec3 wp; uniform sampler2D tex; out vec4 frag;
void main(){ vec4 t = texture(tex, uv); if (t.a < 0.35) discard; frag = vec4(t.rgb * 1.5, 1.0); }
"""

# the river: reflects the whole world, ripples, and a golden path of sunlight
WATER_VS = """
#version 330
in vec3 in_pos; uniform mat4 vp; out vec3 wp; void main(){ wp = in_pos; gl_Position = vp * vec4(in_pos, 1.0); }
"""
WATER_FS = COMMON + """
in vec3 wp; uniform sampler2D refl; uniform vec2 res; uniform vec3 drops[6]; out vec4 frag;   // drops: x, z, age of each touch
const float TAU = 6.2831853;
float river_x(float z){ return 7.0 * sin(z * 0.035) + 3.0 * sin(z * 0.083 + 1.0); }
float bank_dist(vec2 p){ return abs(p.x - river_x(p.y)); }
float depth_at(vec2 p){ float k = clamp(bank_dist(p) / 8.0, 0.0, 1.0); return max(5.5 * (1.0 - k * k) - 0.35 * k * k * k * k, 0.0); }
// long swells: only their slope is needed, the surface itself stays flat for the lotus
void swell(vec2 p, vec2 d, float A, float L, float w, inout vec2 g){ float k = TAU / L; g += d * k * A * cos(k * dot(d, p) - w * time); }
// fine wind chop, its phase bent by noise so it never looks regular
float chop(vec2 p){
  float w = noise(p * 1.7) * 2.5, h = 0.0;
  h += 0.0110 * sin(dot(p, vec2( 0.80, -0.600)) * (TAU / 0.55) + w       - time * 5.2);
  h += 0.0070 * sin(dot(p, vec2(-0.30, -0.954)) * (TAU / 0.38) + w * 1.3 - time * 6.3);
  h += 0.0040 * sin(dot(p, vec2( 0.95,  0.310)) * (TAU / 0.24) - w       + time * 7.6);
  return h;
}
// the net of sunlight dancing on the river bed
float caustic(vec2 uv){
  float T = time * 1.3; vec2 p = mod(uv * TAU, TAU) - 250.0, i = p; float c = 1.0;
  for (int n = 0; n < 4; n++) {
    float t = T * (1.0 - 3.5 / float(n + 1));
    i = p + vec2(cos(t - i.x) + sin(t + i.y), sin(t - i.y) + cos(t + i.x));
    c += 1.0 / length(vec2(p.x / (sin(i.x + t) / 0.005), p.y / (cos(i.y + t) / 0.005)));
  }
  return clamp(pow(abs(1.17 - pow(c / 4.0, 1.4)), 8.0), 0.0, 2.0);
}
vec3 seabed(vec2 q){
  float n1 = fbm(q * 0.9 + 1.7), n2 = fbm(q * 3.0 + 4.2), n3 = noise(q * 9.0);
  vec3 sand = vec3(0.64, 0.54, 0.36) * (0.8 + 0.35 * n2) * (0.9 + 0.2 * n3) * (0.93 + 0.1 * sin(q.x * 6.0 + q.y * 2.0 + n1 * 6.0));
  vec3 rock = mix(vec3(0.07, 0.08, 0.055), vec3(0.15, 0.17, 0.08), smoothstep(0.35, 0.65, n1));
  rock = mix(rock, vec3(0.17, 0.11, 0.07), smoothstep(0.5, 0.8, n2) * 0.6) * (0.6 + 1.2 * n3 * n2);
  return mix(sand, rock, smoothstep(0.5, 0.62, n1 + (n2 - 0.5) * 0.3));
}
void main(){
  vec2 st = gl_FragCoord.xy / res;
  vec3 v = wp - cam_pos; float dist = length(v); v /= dist;
  vec2 p = wp.xz; float ad = bank_dist(p), d = depth_at(p);

  // the surface: soft ripples + swell + wind chop that calms down with distance
  float n1 = noise(p * vec2(0.5, 1.2) + vec2(0.0, time * 0.45)), n2 = noise(p * vec2(1.9, 3.2) - vec2(time * 0.18, time * 0.8));
  vec2 g = vec2(0.0);
  swell(p, vec2(0.55, -0.835), 0.050, 11.0, 1.57, g); swell(p, vec2(0.30, -0.954), 0.018, 5.2, 2.6, g); swell(p, vec2(0.90, -0.436), 0.006, 2.6, 3.7, g);
  float ring = 0.0;
  for (int i = 0; i < 6; i++) {                       // rings spreading from where the mouse touched the river
    float age = drops[i].z; if (age < 0.0 || age > 5.0) continue;
    vec2 q = p - drops[i].xy; float rr = length(q), k = rr - age * 2.2;
    float w = exp(-k * k * 1.1) * exp(-age * 0.7) * smoothstep(0.0, 0.15, age);
    g += q / max(rr, 0.05) * cos(k * 6.0) * w * 0.55; ring += w * smoothstep(0.75, 1.0, cos(k * 6.0));
  }
  float e = 0.012, h0 = chop(p), near = exp(-dist * 0.07);
  vec2 cg = vec2(chop(p + vec2(e, 0.0)) - h0, chop(p + vec2(0.0, e)) - h0) / e * near;
  vec3 n = normalize(vec3((n1 - 0.5) * 0.07 + (n2 - 0.5) * 0.04 - g.x * 0.5 - cg.x * 0.16, 1.0, (n2 - 0.5) * 0.07 - g.y * 0.5 - cg.y * 0.16));

  // look through it: bend the ray, find the river bed, light it with caustics, let the water absorb the red
  vec3 R = refract(v, n, 0.75); float ry = max(-R.y, 0.2);
  float dd = mix(d, depth_at(p + R.xz * (d / ry)), 0.7);
  vec2 hit = p + R.xz * (dd / ry); float path = dd / ry + dd * 0.6;
  float cst = mix(0.55, caustic(hit * 0.33 + 0.25 * noise(hit * 0.4)), exp(-dd * 0.13) * exp(-dist * 0.015));
  vec3 bed = seabed(hit) * (0.40 + 2.6 * cst) * vec3(1.12, 0.95, 0.82);
  vec3 body = bed * exp(-vec3(0.50, 0.11, 0.07) * path);
  body += mix(vec3(0.10, 0.60, 0.58), vec3(0.04, 0.24, 0.36), 1.0 - exp(-0.09 * path)) * (1.0 - exp(-0.20 * path)) * 0.85;
  body *= (1.0 - 0.5 * dusk) * tint * water_tint;

  // the sunset on top of it
  vec3 r = texture(refl, st + n.xz * 0.6 * vec2(0.6, 1.0)).rgb * 0.85;
  float fres = 0.07 + 0.85 * pow(1.0 - max(-v.y, 0.0), 4.0);
  vec3 c = mix(body, r, fres);
  vec3 ng = normalize(n + vec3(-cg.x, 0.0, -cg.y) * 0.5);
  float spec = pow(max(dot(n, normalize(sun_dir - v)), 0.0), 900.0) * 5.0 + pow(max(dot(reflect(v, n), sun_dir), 0.0), 160.0) * 0.5
             + pow(max(dot(reflect(v, ng), sun_dir), 0.0), 500.0) * 3.0 * near;
  c += vec3(1.0, 0.78, 0.5) * mix(vec3(1.0), vec3(0.62, 0.95, 1.7), night) * spec * (1.0 - 0.6 * dusk) * (1.0 - 0.3 * night);

  c += vec3(1.0, 0.82, 0.70) * ring * 0.30 * mix(vec3(1.0), tint, 0.6);

  // foam: small waves run up both banks, break into lace and drain away
  float shore = 7.75 - ad, wob = fbm(p * 0.5) * 1.6;
  float u = fract(time / 4.0 + shore * 0.55 + wob * 0.8);                    // 0 = the crest just passed
  float brk = 1.0 - smoothstep(0.2, 2.0, shore + (wob - 0.8) * 0.5);
  float bub = fbm(p * 5.0 + vec2(0.0, floor(time / 4.0 + shore * 0.55 + wob * 0.8) * 3.7)), fine = noise(p * 21.0);
  float lace = smoothstep(0.84, 0.97, 1.0 - abs(2.0 * fbm(p * 2.6 + 0.15 * sin(time * 0.6 + p.yx)) - 1.0)) * smoothstep(0.25, 0.6, fine + 0.2);
  float crest = (1.0 - smoothstep(0.0, 0.22, u)) * smoothstep(0.40, 0.56, bub + 0.14 * fine);
  float foam = brk * max(crest, lace * (1.0 - smoothstep(0.25, 1.0, u)));
  foam = max(foam, (1.0 - smoothstep(0.0, 0.22, shore)) * smoothstep(0.38, 0.55, bub + 0.1 * fine) * 0.9);
  c = mix(c, vec3(1.0, 0.86, 0.80) * (0.9 + 0.3 * fine) * (1.0 - 0.4 * dusk) * tint, clamp(foam, 0.0, 1.0) * 0.85);
  frag = vec4(fog(c, wp), mix(0.6, 1.0, smoothstep(0.0, 0.25, d)));
}
"""

# stone and rope: like SOLID, but with a painted texture; stone near the water is wet and dark
TEXTURED_VS = """
#version 330
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
uniform mat4 vp; out vec3 wp; out vec3 nrm; out vec2 uv;
void main(){ wp = in_pos; nrm = in_nrm; uv = in_uv; gl_Position = vp * vec4(in_pos, 1.0); }
"""
TEXTURED_FS = COMMON + """
in vec3 wp; in vec3 nrm; in vec2 uv; uniform sampler2D tex; uniform float clip_below; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.05) discard;
  vec3 n = normalize(nrm), v = normalize(cam_pos - wp);
  vec3 alb = texture(tex, uv).rgb * mix(vec3(0.42, 0.40, 0.42), vec3(0.95), smoothstep(0.05, 0.4, wp.y + 0.15 * noise(wp.xz * 4.0)));
  float wrap = pow(clamp(dot(n, sun_dir) * 0.5 + 0.5, 0.0, 1.0), 2.0);
  vec3 c = alb * (vec3(0.44, 0.36, 0.52) * (0.6 + 0.4 * n.y) + vec3(1.0, 0.66, 0.42) * wrap * 0.75) * (1.0 - 0.5 * dusk);
  c += vec3(1.0, 0.58, 0.3) * pow(1.0 - abs(dot(n, v)), 3.0) * max(dot(-v, sun_dir), 0.0) * 0.5;
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

# oleander and pine: painted sprigs from a 4 x 2 atlas, moving in the breeze
FOLIAGE_VS = """
#version 330
in vec2 in_corner; in vec3 i_pos; in vec4 i_p; in vec2 i_q;    // size, angle, phase, sway / tile, light
uniform mat4 vp; uniform vec3 cam_right; uniform vec3 cam_up; uniform float time; uniform vec3 cam_pos;
out vec2 uv; out vec3 wp; out float light;
void main(){
  float ang = i_p.y + sin(time * 3.7 + i_p.z * 1.7) * 0.05, c = cos(ang), s = sin(ang);
  vec2 q = vec2(c * in_corner.x - s * in_corner.y, s * in_corner.x + c * in_corner.y) * i_p.x * 0.5;
  float sw = sin(time * 2.1 + i_p.z) * 0.7 + sin(time * 4.7 + i_p.z * 2.3) * 0.3;
  q *= smoothstep(0.7, 1.7, distance(i_pos, cam_pos));                    // branches make way for the eyes
  vec3 w = i_pos + cam_right * q.x + cam_up * q.y + (cam_right + cam_up * 0.3) * sw * i_p.w * (0.8 + 0.2 * in_corner.y);
  vec2 tile = vec2(mod(i_q.x, 4.0), 1.0 - floor(i_q.x / 4.0 + 0.001));
  uv = (vec2(in_corner.x, -in_corner.y) * 0.496 + 0.5 + tile) * vec2(0.25, 0.5);
  wp = w; light = i_q.y; gl_Position = vp * vec4(w, 1.0);
}
"""
FOLIAGE_FS = COMMON + """
in vec2 uv; in vec3 wp; in float light; uniform sampler2D tex; uniform float clip_below; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.02) discard;
  vec4 t = texture(tex, uv); if (t.a < 0.45) discard;
  vec3 v = normalize(wp - cam_pos);
  vec3 c = mix(t.rgb, vec3(dot(t.rgb, vec3(0.33))), 0.12) * light * vec3(1.0, 0.86, 0.88) * (1.0 - 0.45 * dusk);
  c += t.rgb * vec3(1.0, 0.6, 0.3) * pow(max(dot(v, sun_dir), 0.0), 6.0) * 0.7;       // sun shining through the leaves
  frag = vec4(apply_fog(c, wp), 1.0);
}
"""

# fireflies: soft glowing points
GLOW_VS = """
#version 330
in vec3 i_pos; in vec3 i_col; in vec4 i_p;   // size(world), phase
uniform mat4 vp; uniform float time; uniform float px_scale;
out vec3 col; out float alpha;
void main(){
  float ph = i_p.y;
  vec3 p = i_pos + vec3(sin(time * 0.8 + ph * 17.0), 0.5 * sin(time * 1.1 + ph * 9.0), cos(time * 0.7 + ph * 13.0)) * 0.6;
  alpha = pow(0.5 + 0.5 * sin(time * 2.6 + ph * 40.0), 3.0);
  col = i_col;
  vec4 vpos = vp * vec4(p, 1.0);
  gl_Position = vpos;
  gl_PointSize = clamp(i_p.x * px_scale / max(vpos.w, 0.1), 1.0, 64.0);
}
"""
GLOW_FS = """
#version 330
in vec3 col; in float alpha; uniform float day; out vec4 frag;
void main(){ vec2 d = gl_PointCoord * 2.0 - 1.0; float r2 = dot(d, d); if (r2 > 1.0) discard;
  float g = exp(-r2 * 4.0) + 0.35 * exp(-r2 * 1.2); frag = vec4(col * g * alpha * (1.0 - 0.9 * day), 0.0); }
"""

# the flowers of the floating flower garden: four shapes, six colours, each one blinking like a fairy light.
# Every head is a small cupped mesh on a stem, so it can be looked at from very close.
FAIRY_VS = """
#version 330
in vec2 in_corner; in vec3 i_pos; in vec3 i_col; in vec4 i_p;     // i_p: size, shape, phase, kind (0 near the water, 1 border, -1 meadow, 2 butterfly)
uniform mat4 vp; uniform float time; uniform float stem; uniform float blink; uniform vec3 cam_pos; uniform vec3 cam_right; uniform vec3 cam_up;
out vec3 wp; out vec3 col; out float lit; out vec2 q; out float part; flat out vec2 cell; flat out float seed;
float hash1(float n){ return fract(sin(n) * 43758.5453); }
void main(){
  float ph = i_p.z; vec3 p; q = in_corner; part = stem; seed = ph;
  if (i_p.w > 1.5) {                                  // butterflies circle above the flowers
    float a = ph * 6.28 + time * (0.2 + 0.4 * hash1(ph * 7.0)), rad = 0.8 + 3.0 * hash1(ph * 13.0);
    p = i_pos + vec3(cos(a) * rad, 0.2 * sin(time * 1.3 + ph * 6.28), sin(a) * rad);
    float flap = 0.25 + 0.75 * abs(sin(time * (7.0 + 5.0 * ph)));
    float near = smoothstep(0.2, 0.7, distance(p, cam_pos)) * (1.0 - stem);
    p += (normalize(vec3(cam_right.x, 0.0, cam_right.z)) * in_corner.x * flap + cam_up * in_corner.y) * i_p.x * near;
    lit = 1.0; cell = vec2(2.0, 0.0);
  } else {
    float sway = sin(time * 1.6 + i_pos.x * 0.5 + i_pos.z * 0.3 + ph * 4.0) * 0.06 + 0.03;
    vec3 head = i_pos + vec3(sway, 0.0, sway * 0.4);
    vec2 off = i_pos.xz - cam_pos.xz; float od = length(off);
    head += vec3(off.x, -0.35, off.y) / max(od, 0.1) * 0.42 * (1.0 - smoothstep(0.2, 1.3, od)) * (1.0 - smoothstep(1.2, 2.5, cam_pos.y - i_pos.y));
    if (stem > 0.5) {
      float k = in_corner.y * 0.5 + 0.5;
      p = mix(i_pos - vec3(0.0, 0.95, 0.0), head, k); p.x += in_corner.x * 0.011 + 0.05 * sin(k * 3.14) * (ph - 0.5);
    } else {
      float t = ph * 6.2832;
      vec3 n = normalize(vec3(0.45 * sin(t * 3.0), 1.0, 0.55 + 0.45 * cos(t * 5.0)));
      vec3 a = normalize(cross(n, vec3(0.3 * sin(t), 0.0, 1.0))), b = cross(n, a);
      vec2 c = vec2(cos(t) * in_corner.x - sin(t) * in_corner.y, sin(t) * in_corner.x + cos(t) * in_corner.y);
      float r2 = dot(in_corner, in_corner), cup = (mod(i_p.y, 2.0) < 0.5 ? 0.42 : 0.22) * r2 - 0.10 * r2 * r2;
      p = head + (a * c.x + b * c.y + n * cup) * i_p.x * smoothstep(0.12, 0.5, distance(head, cam_pos));
    }
    float beat = time * blink * (0.7 + ph) * 0.5 + ph * 50.0, slot = floor(beat);
    float on = mix(step(0.45, hash1((slot - 1.0) * 13.1 + ph * 91.7)), step(0.45, hash1(slot * 13.1 + ph * 91.7)), smoothstep(0.0, 0.5, beat - slot));      // on and off at its own random moments
    lit = i_p.w > 0.5 ? 0.9 + 0.15 * sin(time * 3.0 + ph * 20.0) : (0.05 + 0.85 * on) * (i_p.w < -0.5 ? 0.6 : 1.0);
    cell = vec2(mod(i_p.y, 2.0), floor(i_p.y / 2.0));
  }
  wp = p; col = i_col; gl_Position = vp * vec4(p, 1.0);
}
"""
FAIRY_FS = COMMON + """
in vec3 wp; in vec3 col; in float lit; in vec2 q; in float part; flat in vec2 cell; flat in float seed; uniform sampler2D tex; uniform float clip_below; out vec4 frag;
void main(){
  if (clip_below > 0.5 && wp.y < -0.02) discard;
  if (part > 0.5) { frag = vec4(apply_fog(mix(vec3(0.10, 0.20, 0.06), vec3(0.22, 0.34, 0.10), q.y * 0.5 + 0.5), wp), 1.0); return; }
  vec2 uv = q * 0.5 + 0.5; uv.y = 1.0 - uv.y;
  vec4 t = texture(tex, (cell + clamp(uv, 0.01, 0.99)) / vec2(3.0, 2.0)); if (t.a < 0.3) discard;
  float r = length(q), a = atan(q.y, q.x);
  vec3 c = col * t.rgb;
  if (cell.x < 1.5) {
    float centre = 1.0 - smoothstep(0.13, 0.155, r);
    c = col * (0.50 + 0.55 * smoothstep(0.45, 1.0, t.a));                                          // petals: bright where they overlap
    c = mix(c, c * c * 1.15, 0.45 * (1.0 - smoothstep(0.12, 0.55, r)));                              // deeper colour towards the middle
    c *= 0.93 + 0.07 * sin(a * 64.0 + 3.0 * noise(q * 6.0 + seed * 40.0)) * smoothstep(0.15, 0.5, r);   // fine veins
    float pollen = noise(q * 70.0 + seed * 90.0);
    c = mix(c, vec3(1.0, 0.72, 0.22) * (0.65 + 0.6 * pollen), centre);
  } else c = t.rgb * col * (0.55 + 0.6 * smoothstep(0.3, 1.0, t.a));
  vec3 s = apply_fog(c * 0.92, wp);                                                                 // lit by the sky, like everything else
  float lamp = cell.x > 1.5 ? 0.25 + 0.45 * night : lit * mix(mix(0.42, 1.25, night), 0.10, day);           // plus its own light, strongest at night
  frag = vec4(s + c * lamp * exp(-distance(wp, cam_pos) * 0.012), 1.0);
}
"""

# a click makes flowers jump out of that spot
BURST_VS = """
#version 330
in vec4 i_seed; uniform mat4 vp; uniform float px_scale; uniform vec3 origin; uniform float age; uniform vec3 palette[6];
out vec3 wp; out vec3 col; out float lit; out float flap; flat out vec2 cell;
void main(){
  float a = i_seed.x * 6.2832, up = 2.5 + 5.0 * i_seed.y, side = 0.6 + 2.8 * i_seed.z;
  vec3 p = origin + vec3(cos(a) * side, 0.0, sin(a) * side) * (1.0 - exp(-age * 1.6)) * 1.3;
  p.y += up * (1.0 - exp(-age * 2.0)) * 0.8 - 0.55 * age * age;
  p.x += 0.25 * sin(age * 3.0 + i_seed.w * 20.0);
  wp = p; flap = 1.0; lit = 1.25; col = palette[int(i_seed.w * 5.99)];
  float sh = floor(i_seed.y * 3.99); cell = vec2(mod(sh, 2.0), floor(sh / 2.0));
  gl_Position = vp * vec4(p, 1.0);
  gl_PointSize = clamp((0.16 + 0.2 * i_seed.z) * smoothstep(0.0, 0.2, age) * (1.0 - smoothstep(2.4, 3.6, age)) * px_scale / max(gl_Position.w, 0.1), 0.0, 130.0);
}
"""
SPARK_FS = COMMON + """
in vec3 wp; in vec3 col; in float lit; in float flap; flat in vec2 cell; uniform sampler2D tex; out vec4 frag;
void main(){
  vec4 t = texture(tex, (cell + gl_PointCoord) / vec2(3.0, 2.0)); if (t.a < 0.35) discard;
  frag = vec4(col * t.rgb * lit * (smoothstep(0.45, 1.0, t.a) * 0.6 + 0.58), 1.0);
}
"""

# the cloud sea we fall through at the start
CLOUD_VS = """
#version 330
in vec3 in_pos; uniform mat4 vp; uniform float layer_y; uniform vec3 cam_pos; out vec3 wp;
void main(){ vec3 p = in_pos + vec3(cam_pos.x, layer_y, cam_pos.z); wp = p; gl_Position = vp * vec4(p, 1.0); }
"""
CLOUD_FS = COMMON + """
in vec3 wp; uniform float seed; uniform float fade; out vec4 frag;
void main(){
  vec2 q = wp.xz * 0.012 + vec2(seed * 3.1, seed * 1.7) + vec2(time * 0.01, 0.0);
  float d = fbm(q) * 1.2 + 0.3 * fbm(q * 3.0);
  float a = smoothstep(0.55, 0.9, d) * fade;
  vec3 v = normalize(wp - cam_pos);
  vec3 lit = mix(vec3(0.68, 0.48, 0.70), vec3(1.0, 0.72, 0.62), smoothstep(0.6, 1.1, d));
  lit += vec3(1.0, 0.6, 0.35) * pow(max(dot(v, sun_dir), 0.0), 5.0) * 0.6;
  lit *= tint;
  lit = mix(lit, horizon(v), 1.0 - exp(-length(wp - cam_pos) * 0.0025));
  frag = vec4(lit * a, a);
}
"""

QUAD_VS = "#version 330\nin vec2 in_pos; out vec2 uv; void main(){ uv = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.0, 1.0); }"
BRIGHT_FS = """
#version 330
in vec2 uv; uniform sampler2D src; uniform float thr; out vec4 frag;
void main(){ vec3 c = texture(src, uv).rgb; if (any(isnan(c))) c = vec3(0.0); frag = vec4(min(max(c - thr, 0.0), vec3(20.0)), 1.0); }
"""
BLUR_FS = """
#version 330
in vec2 uv; uniform sampler2D src; uniform vec2 dir; out vec4 frag;
void main(){ float w[6] = float[](0.2, 0.18, 0.14, 0.1, 0.06, 0.03); vec3 s = texture(src, uv).rgb * w[0];
  for (int i = 1; i < 6; i++) { s += (texture(src, uv + dir * float(i)).rgb + texture(src, uv - dir * float(i)).rgb) * w[i]; }
  frag = vec4(s / 1.22, 1.0); }
"""
RAYS_FS = """
#version 330
in vec2 uv; uniform sampler2D src; uniform vec2 light; out vec4 frag;
void main(){ vec2 d = (light - uv) / 40.0; vec2 p = uv; vec3 s = vec3(0.0); float w = 1.0;
  for (int i = 0; i < 40; i++) { s += texture(src, p).rgb * w; w *= 0.965; p += d; }
  frag = vec4(s / 40.0, 1.0); }
"""
FINAL_FS = """
#version 330
in vec2 uv; uniform sampler2D scene, bloom1, bloom2, rays; uniform float time, cloud_in, fade_in, ray_amt, flash; uniform vec3 cloud_col; out vec4 frag;
void main(){
  vec3 c = texture(scene, uv).rgb; if (any(isnan(c))) c = vec3(0.5, 0.3, 0.35);
  c += texture(bloom1, uv).rgb * 0.35 + texture(bloom2, uv).rgb * 0.45 + texture(rays, uv).rgb * ray_amt;
  c = mix(c, cloud_col, cloud_in);
  c += vec3(1.0, 0.86, 0.62) * flash * (0.35 + 0.65 * uv.y);
  c = c / (1.0 + c * 0.38) * 1.12;                                // soft film curve, highlights roll off gently
  c = pow(c, vec3(1.05, 1.0, 0.98));
  vec2 d = uv - 0.5; c *= 1.0 - 0.42 * dot(d * vec2(1.1, 0.85), d * vec2(1.1, 0.85));
  c += (fract(sin(dot(uv * 1000.0 + time, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 0.014;
  frag = vec4(c * fade_in, 1.0);
}
"""


# ───────────────────────────── the world ─────────────────────────────
class Valley:
    def __init__(self, ctx, width=1080, height=1350, quality=None):
        self.ctx, self.W, self.H = ctx, width, height
        q = dict(QUALITY); q.update(quality or {})
        P = lambda vs, fs: ctx.program(vertex_shader=vs, fragment_shader=fs)
        self.p_sky, self.p_ter, self.p_solid, self.p_grass = P(SKY_VS, SKY_FS), P(TERRAIN_VS, TERRAIN_FS), P(SOLID_VS, SOLID_FS), P(GRASS_VS, GRASS_FS)
        self.p_flower, self.p_sprite, self.p_pad, self.p_bfly = P(FLOWER_VS, FLOWER_FS), P(SPRITE_VS, SPRITE_FS), P(PAD_VS, PAD_FS), P(BFLY_VS, BFLY_FS)
        self.p_water, self.p_glow, self.p_cloud = P(WATER_VS, WATER_FS), P(GLOW_VS, GLOW_FS), P(CLOUD_VS, CLOUD_FS)
        self.p_fairy, self.p_burst = P(FAIRY_VS, FAIRY_FS), P(BURST_VS, SPARK_FS)
        self.p_tex, self.p_fol = P(TEXTURED_VS, TEXTURED_FS), P(FOLIAGE_VS, FOLIAGE_FS)
        self.p_bright, self.p_blur, self.p_rays, self.p_final = P(QUAD_VS, BRIGHT_FS), P(QUAD_VS, BLUR_FS), P(QUAD_VS, RAYS_FS), P(QUAD_VS, FINAL_FS)
        self.world_progs = [self.p_sky, self.p_ter, self.p_solid, self.p_grass, self.p_flower, self.p_sprite, self.p_pad,
                            self.p_bfly, self.p_water, self.p_cloud, self.p_glow, self.p_tex, self.p_fol, self.p_fairy, self.p_burst]
        self.tex = {k: self._load(k) for k in ["sky", "cosmos", "cherry", "lotus", "lantern", "butterfly", "foliage", "stone", "rope", "fairy"]}
        for k in ("stone", "rope"): self.tex[k].repeat_x = self.tex[k].repeat_y = True

        xs, zs, X, Z, Hh, AD = build_heightfield()
        self.xs, self.zs = xs, zs
        self.touches, self.now, self.fov, self.light = [], 0.0, FOV, light_at(HOUR)      # what the mouse has touched
        hat = lambda x, z: height_at(xs, zs, Hh, x, z)
        self.hat, self.blocks = hat, []                                  # blocks: x, z, radius, height of what one can not walk through
        self._build_terrain(X, Z, Hh, AD)
        v = np.array([[X0, 0, Z0], [X1, 0, Z0], [X0, 0, Z1], [X1, 0, Z1]], "f4")
        self.water = ctx.vertex_array(self.p_water, [(self._ibuf(v), "3f", "in_pos")])
        self._build_pines(q["pines"], hat)
        self._build_cherry_trees(q["blossoms_per_tree"], hat)
        self._build_grass(q["grass"], hat)
        self._build_flowers(q["flowers"], hat)
        self._build_river_life()
        self._build_air_life(q, hat)
        self._build_shore(q, hat)
        self._build_fairy_flowers(hat)
        self.story = story.Story(self, globals())
        self.solid = np.array(self.blocks, "f8")
        v = np.array([[-900, 0, -900], [900, 0, -900], [-900, 0, 900], [900, 0, 900]], "f4")
        self.cloud = ctx.vertex_array(self.p_cloud, [(self._ibuf(v), "3f", "in_pos")])
        self._build_targets()
        self.last = None

    # ── building ──
    def _load(self, name):
        im = Image.open(os.path.join(ASSETS, name + ".png"))
        im = im.convert("RGBA") if name != "sky" else im.convert("RGB")
        t = self.ctx.texture(im.size, len(im.getbands()), im.tobytes())
        t.build_mipmaps(); t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.anisotropy = 4.0
        t.repeat_x = t.repeat_y = False
        return t

    def _ibuf(self, arr): return self.ctx.buffer(np.ascontiguousarray(arr, "f4").tobytes())

    def _quad(self): return self._ibuf(np.array([[-1, -1], [1, -1], [-1, 1], [1, 1]], "f4"))

    def _build_terrain(self, X, Z, Hh, AD):
        gz, gx = np.gradient(Hh, self.zs, self.xs)
        N = np.stack([-gx, np.ones_like(Hh), -gz], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
        V = np.concatenate([np.stack([X, Hh, Z], -1), N, AD[..., None]], -1).reshape(-1, 7).astype("f4")
        i = np.arange(NZ - 1)[:, None] * NX + np.arange(NX - 1)[None, :]
        I = np.stack([i, i + 1, i + NX, i + 1, i + NX + 1, i + NX], -1).reshape(-1).astype("i4")
        self.terrain = self.ctx.vertex_array(self.p_ter, [(self._ibuf(V), "3f 3f 1f", "in_pos", "in_nrm", "in_ad")], self.ctx.buffer(I.tobytes()))

    def _build_pines(self, n, hat):
        z = rng.uniform(Z1 + 40, Z0, n * 3); off = rng.uniform(16, 110, n * 3) * rng.choice([-1, 1], n * 3)
        x = river_x(z) + off; y = hat(x, z)
        keep = (y > 1.5) & (y < 70) & story.keep_clear(x, z, river_x, 3.6); x, z, y = x[keep][:n], z[keep][:n], y[keep][:n]
        ang = np.linspace(0, 2 * np.pi, 10)[:-1]; verts = []
        for xi, yi, zi in zip(x, y, z):
            hgt = rng.uniform(6, 14); rad = hgt * rng.uniform(0.2, 0.26); self.blocks.append((xi, zi, rad + 0.35, hgt * 0.9))
            col = np.array([0.08, 0.17, 0.12]) * rng.uniform(0.8, 1.25)
            for lvl in range(3):                                   # three stacked cones
                b = yi + hgt * (0.15 + 0.25 * lvl); top = b + hgt * 0.45; r = rad * (1 - 0.28 * lvl)
                for a0, a1 in zip(ang, np.roll(ang, -1)):
                    am = (a0 + a1) / 2; n_ = np.array([math.cos(am), 0.55, math.sin(am)]); n_ /= np.linalg.norm(n_)
                    for p in ((xi + r * math.cos(a0), b, zi + r * math.sin(a0)), (xi + r * math.cos(a1), b, zi + r * math.sin(a1)), (xi, top, zi)):
                        verts.append((*p, *n_, *col))
        self.pines = self.ctx.vertex_array(self.p_solid, [(self._ibuf(np.array(verts)), "3f 3f 3f", "in_pos", "in_nrm", "in_col")])

    def _build_cherry_trees(self, per_tree, hat):
        trunks, blossoms = [], []
        zz = np.arange(-20, -330, -17.0) + rng.uniform(-5, 5, 19)
        for k, z in enumerate(zz):
            side = 1 if k % 2 else -1
            x = rx(z) + side * rng.uniform(11, 19)
            while not story.keep_clear(x, z, river_x, 1.2): x += side * 0.5             # make room for the path and the gates
            y = float(hat(np.float32(x), np.float32(z)))
            hgt = rng.uniform(5.5, 7.5); ends = []; self.blocks.append((x, z, 0.75, 5.0))

            def limb(a, b, r0, r1):
                a, b = np.array(a), np.array(b); d = b - a; d /= np.linalg.norm(d)
                s = np.cross(d, [0, 0, 1.0]); s /= np.linalg.norm(s) + 1e-6; u = np.cross(d, s)
                for i in range(6):
                    t0, t1 = i / 6 * 2 * np.pi, (i + 1) / 6 * 2 * np.pi
                    q = lambda c, r, t: c + (s * math.cos(t) + u * math.sin(t)) * r
                    n0 = s * math.cos(t0) + u * math.sin(t0); n1 = s * math.cos(t1) + u * math.sin(t1)
                    for p, n_ in ((q(a, r0, t0), n0), (q(a, r0, t1), n1), (q(b, r1, t0), n0), (q(a, r0, t1), n1), (q(b, r1, t1), n1), (q(b, r1, t0), n0)):
                        trunks.append((*p, *n_, 0.22, 0.12, 0.1))
            fork = (x + rng.uniform(-0.5, 0.5), y + hgt * 0.45, z)
            limb((x, y - 0.3, z), fork, 0.38, 0.26)
            for j in range(5):
                a = j / 5 * 2 * np.pi + rng.uniform(-0.3, 0.3)
                e = (fork[0] + math.cos(a) * rng.uniform(2.2, 3.6), fork[1] + rng.uniform(1.6, 3.2), fork[2] + math.sin(a) * rng.uniform(2.2, 3.6))
                limb(fork, e, 0.2, 0.08); ends.append(e)
            for e in ends:                                          # a cloud of blossom around every branch tip
                m = per_tree // len(ends)
                d = rng.normal(0, 1, (m, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
                r = rng.uniform(0, 1, m) ** 0.5
                p = np.array(e)[None] + d * r[:, None] * np.array([2.6, 1.6, 2.6])[None] + np.array([0, 0.4, 0])
                blossoms.append(np.concatenate([p, np.stack([rng.uniform(0.16, 0.3, m), rng.uniform(0, 6.28, m), rng.random(m), np.zeros(m)], 1)], 1))
        self.trunks = self.ctx.vertex_array(self.p_solid, [(self._ibuf(np.array(trunks)), "3f 3f 3f", "in_pos", "in_nrm", "in_col")])
        B = np.concatenate(blossoms).astype("f4")
        self.blossoms, self.blossom_n = self._sprites(B), len(B)

    def _sprites(self, inst):
        return self.ctx.vertex_array(self.p_sprite, [(self._quad(), "2f", "in_corner"), (self._ibuf(inst), "3f 4f/i", "i_pos", "i_p")])

    def _bank_points(self, n, hat, lo=8.3, hi=36.0, z0=40.0, z1=-330.0, power=1.8):
        z = rng.uniform(z1, z0, n)
        d = lo + (hi - lo) * rng.random(n) ** power
        x = river_x(z) + d * rng.choice([-1, 1], n)
        return x.astype("f4"), hat(x, z), z.astype("f4")

    def _build_grass(self, n, hat):
        x, y, z = self._bank_points(n, hat, 8.0, 42.0, power=1.5)
        blade = np.stack([rng.uniform(0.35, 0.95, n), rng.uniform(0.025, 0.05, n), rng.uniform(0, 6.28, n), rng.uniform(0, 100, n)], 1)
        inst = np.concatenate([np.stack([x, y - 0.05, z], 1), blade], 1)[off_landings(x, z)]
        self.grass = self.ctx.vertex_array(self.p_grass, [(self._ibuf(inst), "3f 4f/i", "in_base", "in_blade")])
        self.grass_n = len(inst)

    def _build_flowers(self, n, hat):
        x, y, z = self._bank_points(n, hat, 8.2, 32.0, power=2.0)
        size = rng.uniform(0.16, 0.3, n) * (1 + 0.5 * (rng.random(n) < 0.15))
        y = y + 0.35 + rng.uniform(0, 0.5, n)
        inst = np.concatenate([np.stack([x, y, z], 1), np.stack([size, rng.uniform(0, 6.28, n), rng.uniform(0, 6.28, n), rng.random(n)], 1)], 1)[off_landings(x, z)]
        inst = inst[np.arange(len(inst)) % 3 > 0]                    # leave room for the fairy-light flowers
        self.flowers = self.ctx.vertex_array(self.p_flower, [(self._quad(), "2f", "in_corner"), (self._ibuf(inst), "3f 4f/i", "i_pos", "i_p")])
        self.flower_n = len(inst)

    def _build_river_life(self):
        z = rng.uniform(-330, 40, 3200); off = rng.uniform(-7.2, 7.2, 3200)
        pads = np.concatenate([np.stack([river_x(z) + off, np.full_like(z, 0.02), z], 1),
                               np.stack([rng.uniform(0.35, 0.8, len(z)), rng.uniform(0, 6.28, len(z)), rng.random(len(z)), np.zeros(len(z))], 1)], 1)
        self.pads = self.ctx.vertex_array(self.p_pad, [(self._quad(), "2f", "in_corner"), (self._ibuf(pads), "3f 4f/i", "i_pos", "i_p")])
        self.pad_n = len(pads)
        m = 800; z = rng.uniform(-330, 40, m); off = rng.uniform(-6.8, 6.8, m)
        lot = np.concatenate([np.stack([river_x(z) + off, np.zeros(m), z], 1), np.stack([rng.uniform(0.4, 0.75, m), np.zeros(m), rng.random(m), np.zeros(m)], 1)], 1)
        self.lotus, self.lotus_n = self._sprites(lot), len(lot)

    def _build_air_life(self, q, hat):
        n = q["lanterns"]; x, y, z = self._bank_points(n, hat, 3.0, 60.0, z0=20, z1=-420, power=1.2)
        lan = np.concatenate([np.stack([x, y - 4, z], 1), np.stack([rng.uniform(0.45, 0.8, n), np.zeros(n), rng.random(n), np.zeros(n)], 1)], 1)
        self.lanterns, self.lantern_n = self._sprites(lan), n
        n = q["petals"]; x, y, z = self._bank_points(n, hat, 0.0, 25.0, z0=30, z1=-330, power=1.0)
        pet = np.concatenate([np.stack([x, y + 12, z], 1), np.stack([rng.uniform(0.05, 0.09, n), np.zeros(n), rng.random(n), np.zeros(n)], 1)], 1)
        self.petals, self.petal_n = self._sprites(pet), n
        n = q["butterflies"]; x, y, z = self._bank_points(n, hat, 0.0, 7.0, z0=-50, z1=-200, power=1.0)
        b = np.stack([x, np.maximum(y, 0) + rng.uniform(0.9, 2.4, n), z], 1)
        sz = rng.uniform(0.2, 0.34, n); ph = rng.random(n)
        inst = np.concatenate([np.concatenate([b, b]), np.stack([np.concatenate([sz, sz]), np.zeros(2 * n), np.concatenate([ph, ph]), np.concatenate([-np.ones(n), np.ones(n)])], 1)], 1)
        self.bflies = self.ctx.vertex_array(self.p_bfly, [(self._quad(), "2f", "in_corner"), (self._ibuf(inst), "3f 4f/i", "i_pos", "i_p")])
        self.bfly_n = 2 * n
        n = q["fireflies"]; x, y, z = self._bank_points(n, hat, 0.0, 45.0, z0=30, z1=-360, power=1.3)
        ff = np.concatenate([np.stack([x, y + rng.uniform(0.4, 4.0, n), z], 1),
                             np.tile([[1.0, 0.78, 0.4]], (n, 1)) * rng.uniform(0.8, 1.6, (n, 1)),
                             np.stack([rng.uniform(0.05, 0.1, n), rng.random(n), np.zeros(n), np.zeros(n)], 1)], 1)
        self.fireflies = self.ctx.vertex_array(self.p_glow, [(self._ibuf(ff), "3f 3f 4f", "i_pos", "i_col", "i_p")])
        self.firefly_n = n

    def _build_shore(self, q, hat):
        """what grows and stands along the water: rocks, stone landings with rope, oleander, old pines over the river"""
        R = np.random.default_rng(77)                               # its own dice, so the rest of the valley stays as it was
        at = lambda x, z: float(hat(np.float32(x), np.float32(z)))
        solid, stone, rope, fol = [], [], [], []
        tri = lambda out, ps, ns, ex: out.extend((*p, *n_, *e) for p, n_, e in zip(ps, ns, ex))

        def tube(out, pts, r0, r1, extra, sides=7):
            pts = np.array(pts, float); T = np.gradient(pts, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
            ref = np.array([0.31, 0.2, 0.93]); S = np.cross(T, ref); S /= np.linalg.norm(S, axis=1, keepdims=True); U = np.cross(T, S)
            rad = np.linspace(r0, r1, len(pts)); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
            for i in range(len(pts) - 1):
                for j in range(sides):
                    def v(ii, jj):
                        a = jj / sides * 2 * np.pi; n_ = S[ii] * math.cos(a) + U[ii] * math.sin(a)
                        return pts[ii] + n_ * rad[ii], n_, extra(L[ii], jj / sides)
                    q4 = [v(i, j), v(i, j + 1), v(i + 1, j), v(i, j + 1), v(i + 1, j + 1), v(i + 1, j)]
                    tri(out, *zip(*q4))

        # rocks, half in the water
        th, ph = np.meshgrid(np.linspace(0, np.pi, 7), np.linspace(0, 2 * np.pi, 10), indexing="ij")
        ball = np.stack([np.sin(th) * np.cos(ph), np.cos(th), np.sin(th) * np.sin(ph)], -1)
        for z in R.uniform(-330, 30, q["rocks"]):
            side = R.choice([-1, 1]); c, out, _ = bank_frame(z, side); p = c + out * R.uniform(7.0, 8.3)
            size = R.uniform(0.18, 0.42) if R.random() < 0.75 else R.uniform(0.5, 0.95)
            f = R.normal(0, 1, (3, 3)); lump = 1 + 0.16 * np.sin(ball @ f[0] * 2.4) + 0.12 * np.sin(ball @ f[1] * 4.0 + 1)
            B = ball * lump[..., None] * size * np.array([1.25, 0.72, 1.0]) + np.array([p[0], max(at(p[0], p[2]), -0.15) + size * 0.12, p[2]])
            col = np.array([0.36, 0.31, 0.33]) * R.uniform(0.7, 1.15)
            for i in range(6):
                for j in range(9):
                    for k in ((i, j), (i, j + 1), (i + 1, j)), ((i, j + 1), (i + 1, j + 1), (i + 1, j)):
                        t = [B[a] for a in k]; n_ = np.cross(t[1] - t[0], t[2] - t[0]); l = np.linalg.norm(n_)
                        if l < 1e-9: continue
                        n_ = n_ / l; n_ = n_ if n_ @ (t[0] - B.mean((0, 1))) > 0 else -n_
                        moss = np.clip((n_[1] - 0.55) * 2.2, 0, 0.8)
                        tri(solid, t, [n_] * 3, [col * (1 - moss) + np.array([0.24, 0.30, 0.10]) * moss] * 3)

        # stone landings: four steps down into the river, two ropes on each side
        for z, side in LANDINGS:
            c, out, along = bank_frame(z, side); up = np.array([0, 1.0, 0])
            P = lambda a, y, b: c + out * a + up * y + along * b
            for a0, a1, top in ((5.5, 6.5, 0.10), (6.5, 7.4, 0.34), (7.4, 8.3, 0.60), (8.3, 11.6, 0.88)):
                lo, w = -1.6, 1.7
                faces = [((a0, top, -w), (a1 - a0, 0, 0), (0, 0, 2 * w), up), ((a0, lo, -w), (0, top - lo, 0), (0, 0, 2 * w), -out), ((a1, lo, -w), (0, top - lo, 0), (0, 0, 2 * w), out),
                         ((a0, lo, -w), (a1 - a0, 0, 0), (0, top - lo, 0), -along), ((a0, lo, w), (a1 - a0, 0, 0), (0, top - lo, 0), along)]
                for o, e1, e2, n_ in faces:
                    V = lambda s_, t_: (P(*(np.array(o) + np.array(e1) * s_ + np.array(e2) * t_)), n_, (np.linalg.norm(e1) * s_ * 0.45 + a0, np.linalg.norm(e2) * t_ * 0.45))
                    tri(stone, *zip(V(0, 0), V(1, 0), V(0, 1), V(1, 0), V(1, 1), V(0, 1)))
            for b in (-1.55, 1.55):
                posts = [(6.0, 0.10), (7.9, 0.60), (9.7, 0.88), (11.4, 0.88)]
                for a, y in posts: tube(solid, [P(a, y - 0.05, b), P(a, y + 0.5, b), P(a, y + 1.05, b)], 0.045, 0.038, lambda l, j: (0.20, 0.14, 0.12))
                for hgt in (0.55, 0.95):
                    for (a0, y0), (a1, y1) in zip(posts, posts[1:]):
                        t = np.linspace(0, 1, 9)
                        tube(rope, [P(a0 + (a1 - a0) * k, y0 + (y1 - y0) * k + hgt - 0.16 * 4 * k * (1 - k), b) for k in t], 0.026, 0.026, lambda l, j: (l * 5.0, j), 6)

        # oleander bushes
        sprig = lambda p, size, ang, phase, sway, tile, light: fol.append((*p, size, ang, phase, sway, tile, light))
        for i in range(q["oleanders"]):
            z = -20 - 290 * (i + R.uniform(0.1, 0.9)) / q["oleanders"]; side = 1 if i % 2 else -1
            c, out, _ = bank_frame(z, side); p = c + out * R.uniform(9.2, 11.5)
            if not off_landings(np.array([p[0], p[0] - 1.2, p[0] + 1.2]), np.array([p[2], p[2] - 1.2, p[2] + 1.2])).all() or not story.keep_clear(p[0], p[2], river_x, 2.4): continue
            size = R.uniform(1.25, 1.95); y0 = at(p[0], p[2]); self.blocks.append((p[0], p[2], 1.15 * size + 0.4, 1.7 * size))
            for k in range(int(150 * size)):
                flower = k % 5 < 2; d = R.normal(0, 1, 3); d /= np.linalg.norm(d); d[1] = abs(d[1])
                rad = R.uniform(0.75, 1.05) if flower else R.uniform(0.2, 1.0) ** 0.6
                w = np.array([p[0], y0 + 0.15, p[2]]) + d * rad * np.array([1.25, 1.55, 1.25]) * size
                light = (0.45 + 0.5 * d[1] * rad + 0.2 * rad) * R.uniform(0.85, 1.12)
                sprig(w, R.uniform(0.75, 1.05) if flower else R.uniform(0.9, 1.3), R.uniform(-0.5, 0.5) if flower else R.uniform(0, 6.28), w[0] * 0.8 + R.uniform(0, 0.8),
                      0.03 + 0.05 * d[1], (6 if flower else 4) + R.integers(0, 2), light * (1.2 if flower else 0.95))

        # old pines: a leaning trunk, boughs reaching over the river, needles hanging from them
        for z, side, reach, rust in OLD_PINES:
            c, out, along = bank_frame(z, side); base = c + out * 12.0; self.blocks.append((base[0], base[2], 0.8, 12.0)); base[1] = at(base[0], base[2]) - 0.4
            trunk = [base + np.array([0, 13.5 * k, 0]) - out * (2.6 * k ** 1.6) for k in np.linspace(0, 1, 12)]
            bark = lambda l, j: (0.21 + 0.03 * math.sin(l * 9 + j * 12), 0.13, 0.11)
            tube(solid, trunk, 0.42, 0.12, bark, 9)
            for lvl, (k, length, swing) in enumerate(((0.99, reach, 0.10), (0.93, reach * 0.86, -0.32), (0.86, reach * 0.72, 0.42), (0.78, reach * 0.5, -0.1), (0.97, -3.6, 0.3), (0.82, -4.2, -0.4))):
                root = trunk[int(round(k * 11))]; dirn = -out + along * swing
                bough = [root + dirn * length * t + np.array([0, 1.1 * math.sin(t * 2.2) - 1.7 * t * t, 0]) for t in np.linspace(0, 1, 12)]
                tube(solid, bough, 0.13, 0.025, bark, 6)
                for m in range(int(abs(length) * 13)):
                    t = R.uniform(0.12, 1.0); f = t * 11; i = min(10, int(f)); q0 = np.array(bough[i]) * (1 - f + i) + np.array(bough[i + 1]) * (f - i)
                    sz = R.uniform(1.0, 1.7); spread = R.normal(0, 0.42, 3) * np.array([1, 0.35, 1])
                    tile = 2 if R.random() < rust * t * 1.6 else R.choice([0, 0, 1, 3] if rust > 0.3 else [0, 0, 0, 1])
                    sprig(q0 + spread - np.array([0, sz * 0.32, 0]), sz, math.pi + R.normal(0, 0.55), q0[0] * 0.7 + R.uniform(0, 0.6), 0.03 + 0.08 * t, tile, R.uniform(0.6, 1.0))

        va = lambda prog, data, *names: self.ctx.vertex_array(prog, [(self._ibuf(np.array(data)), "3f 3f %df" % (len(data[0]) - 6), "in_pos", "in_nrm", names[0])])
        self.shore, self.stones, self.ropes = va(self.p_solid, solid, "in_col"), va(self.p_tex, stone, "in_uv"), va(self.p_tex, rope, "in_uv")
        self.foliage = self.ctx.vertex_array(self.p_fol, [(self._quad(), "2f", "in_corner"), (self._ibuf(np.array(fol)), "3f 4f 2f/i", "i_pos", "i_p", "i_q")])
        self.foliage_n = len(fol)

    def _build_fairy_flowers(self, hat):
        """the floating flower garden, spread along both banks"""
        R = np.random.default_rng(14)
        rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]) ** 1.25
        colours = np.array([rgb(h) for h in FLOWER_COLOURS])

        def patch(n, lo, hi, power, height, size, kind, colour=None):
            z = R.uniform(-330, 38, n); x = river_x(z) + (lo + (hi - lo) * R.random(n) ** power) * R.choice([-1, 1], n)
            keep = off_landings(x, z); x, z = x[keep].astype("f4"), z[keep].astype("f4"); n = len(x)
            # colours grow in loose drifts, the way they do in a meadow
            pick = (np.floor(3 + 2.2 * np.sin(x * 0.55 + 1.3 * np.sin(z * 0.31)) + 2.2 * np.sin(z * 0.43 + x * 0.2)) + (R.random(n) < 0.45) * R.integers(0, 6, n)).astype(int) % len(colours)
            col = colours[pick] if colour is None else np.tile(rgb(colour), (n, 1))
            return np.concatenate([np.stack([x, hat(x, z) + R.uniform(*height, n), z], 1), col, np.stack([R.uniform(*size, n), R.integers(0, 4, n), R.random(n), np.full(n, kind)], 1)], 1)
        rim = patch(RIM, 8.0, 8.9, 1.0, (0.30, 0.55), (0.17, 0.25), 1.0, RIM_COLOUR)
        near = patch(FLOWERS, 8.7, 20.0, 1.5, (0.45, 0.95), (0.15, 0.27), 0.0)
        far = patch(MEADOW, 18.0, 36.0, 1.3, (0.40, 0.85), (0.16, 0.27), -1.0)
        fly = patch(BUTTERFLIES, 8.5, 18.0, 1.0, (1.1, 2.0), (0.11, 0.17), 2.0)
        V = np.concatenate([rim, near, far, fly]); self.fairy_n, self.rim_n, self.fairy_stems = len(V), len(rim), len(V) - len(fly)
        g = np.linspace(-1, 1, 6); grid = [(g[i + a], g[j + b]) for i in range(5) for j in range(5) for a, b in ((0, 0), (1, 0), (0, 1), (1, 0), (1, 1), (0, 1))]
        inst = self._ibuf(V); layout = (inst, "3f 3f 4f/i", "i_pos", "i_col", "i_p")
        self.fairy = self.ctx.vertex_array(self.p_fairy, [(self._ibuf(np.array(grid)), "2f", "in_corner"), layout])
        self.fairy_stem = self.ctx.vertex_array(self.p_fairy, [(self._quad(), "2f", "in_corner"), layout])
        seeds = R.random((90, 4)).astype("f4"); self.burst_n = len(seeds); self.palette = [tuple(float(k) for k in c) for c in colours]
        self.burst = self.ctx.vertex_array(self.p_burst, [(self._ibuf(seeds), "4f", "i_seed")])

    def _build_targets(self):
        ctx, W, H = self.ctx, self.W, self.H

        def tex(w, h):
            t = ctx.texture((w, h), 4, dtype="f2"); t.filter = (moderngl.LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = False; return t
        self.ms = ctx.framebuffer(color_attachments=[ctx.renderbuffer((W, H), 4, samples=4, dtype="f2")], depth_attachment=ctx.depth_renderbuffer((W, H), samples=4))
        self.scene_t = tex(W, H); self.scene = ctx.framebuffer(color_attachments=[self.scene_t])
        self.refl_t = tex(W // 2, H // 2); self.refl = ctx.framebuffer(color_attachments=[self.refl_t], depth_attachment=ctx.depth_renderbuffer((W // 2, H // 2)))
        self.q1 = [tex(W // 4, H // 4) for _ in range(2)]; self.q1f = [ctx.framebuffer(color_attachments=[t]) for t in self.q1]
        self.q2 = [tex(W // 8, H // 8) for _ in range(2)]; self.q2f = [ctx.framebuffer(color_attachments=[t]) for t in self.q2]
        self.rt = tex(W // 4, H // 4); self.rf = ctx.framebuffer(color_attachments=[self.rt])
        quad = self._ibuf(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4"))
        self.quads = {p: ctx.vertex_array(p, [(quad, "2f", "in_pos")]) for p in [self.p_sky, self.p_bright, self.p_blur, self.p_rays, self.p_final]}

    # ── drawing ──
    def _uniforms(self, vp, cam, t, clip):
        for p in self.world_progs:
            for k, v in (("vp", vp.T.tobytes()), ("time", t), ("cam_pos", tuple(cam)), 
                         ("dusk", dusk_at(self.journey)), ("clip_below", clip), ("sky_tex", 7), *self.light.items()):
                if k in p:
                    if k == "vp": p[k].write(v)
                    else: p[k].value = v

    def _draw_world(self, vp, view, cam, t, reflection=False):
        ctx = self.ctx
        self._uniforms(vp, cam, t, 1.0 if reflection else 0.0)
        self.tex["sky"].use(7)
        ctx.disable(moderngl.DEPTH_TEST); self.p_sky["inv_vp"].write(np.linalg.inv(vp).T.tobytes()); self.quads[self.p_sky].render(moderngl.TRIANGLE_STRIP)
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND); ctx.depth_func = "<"
        R = view[0, :3].copy(); U = view[1, :3].copy()
        if reflection: U = -U
        self.terrain.render(); self.pines.render(); self.trunks.render(); self.shore.render()
        self.p_tex["tex"].value = 0
        self.tex["stone"].use(0); self.stones.render()
        self.tex["rope"].use(0); self.ropes.render()
        self.p_fol["cam_right"].value = tuple(R); self.p_fol["cam_up"].value = tuple(U); self.p_fol["tex"].value = 0
        self.tex["foliage"].use(0); self.foliage.render(moderngl.TRIANGLE_STRIP, instances=self.foliage_n)
        self.p_sprite["cam_right"].value = tuple(R); self.p_sprite["cam_up"].value = tuple(U)
        self.p_sprite["kind"].value = 1; self.tex["cherry"].use(0); self.p_sprite["tex"].value = 0
        self.blossoms.render(moderngl.TRIANGLE_STRIP, instances=self.blossom_n)
        f = self.p_fairy; f["cam_right"].value = tuple(R); f["cam_up"].value = tuple(U); f["blink"].value = BLINK_SPEED; f["tex"].value = 0; f["stem"].value = 0.0
        self.tex["fairy"].use(0); self.fairy.render(moderngl.TRIANGLES, instances=self.rim_n if reflection else self.fairy_n)
        if reflection: self.story.draw_solid(True)
        if not reflection:
            self.story.draw_solid(False)
            f["stem"].value = 1.0; self.fairy_stem.render(moderngl.TRIANGLE_STRIP, instances=self.fairy_stems)
            self.grass.render(moderngl.TRIANGLES, vertices=3, instances=self.grass_n)
            self.tex["cosmos"].use(0); self.p_flower["tex"].value = 0
            self.p_flower["stem"].value = 1.0; self.flowers.render(moderngl.TRIANGLE_STRIP, instances=self.flower_n)
            self.p_flower["stem"].value = 0.0; self.flowers.render(moderngl.TRIANGLE_STRIP, instances=self.flower_n)
            # the river, mirroring everything above it
            ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            drops = [(float(p[0]), float(p[2]), self.now - s) for p, s, wet, _ in self.touches if wet and self.now >= s]
            self.p_water["drops"].value = (drops + [(0.0, 0.0, -1.0)] * 6)[:6]
            self.refl_t.use(1); self.p_water["refl"].value = 1; self.p_water["res"].value = (self.W, self.H)
            self.water.render(moderngl.TRIANGLE_STRIP)
            ctx.disable(moderngl.BLEND)
            self.pads.render(moderngl.TRIANGLE_STRIP, instances=self.pad_n)
            self.p_sprite["kind"].value = 0; self.tex["lotus"].use(0); self.lotus.render(moderngl.TRIANGLE_STRIP, instances=self.lotus_n)
            self.p_sprite["kind"].value = 3; self.tex["cherry"].use(0); self.petals.render(moderngl.TRIANGLE_STRIP, instances=self.petal_n)
            self.tex["butterfly"].use(0); self.p_bfly["tex"].value = 0; self.bflies.render(moderngl.TRIANGLE_STRIP, instances=self.bfly_n)
        # glowing things
        ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        self.p_sprite["kind"].value = 2; self.tex["lantern"].use(0); self.lanterns.render(moderngl.TRIANGLE_STRIP, instances=self.lantern_n)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        ctx.enable(moderngl.PROGRAM_POINT_SIZE)
        px = (self.H * (0.5 if reflection else 1.0)) / (2 * math.tan(math.radians(self.fov / 2)))
        self.p_glow["px_scale"].value = px
        self.fireflies.render(moderngl.POINTS, vertices=self.firefly_n)
        self.story.draw_light(reflection, cam, px)
        # flowers that jumped out of the water where it was touched
        ctx.disable(moderngl.BLEND); self.tex["fairy"].use(0)
        for p, s, _, flowers in self.touches:
            if flowers and 0 <= self.now - s < 3.6:
                b = self.p_burst; b["origin"].value = tuple(float(k) for k in p); b["age"].value = self.now - s
                b["px_scale"].value = px; b["tex"].value = 0; b["palette"].value = self.palette
                self.burst.render(moderngl.POINTS, vertices=self.burst_n)
        ctx.enable(moderngl.BLEND)
        # clouds while we fall through them
        if cam[1] > 40 and not reflection:
            ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
            for ly, sd in ((84.0, 0.0), (90.0, 1.0), (96.0, 2.0)):
                self.p_cloud["layer_y"].value = ly; self.p_cloud["seed"].value = sd; self.p_cloud["fade"].value = smooth(40, 70, cam[1])
                self.cloud.render(moderngl.TRIANGLE_STRIP)
        ctx.disable(moderngl.BLEND)

    def floor(self, x, z):
        """what is under our feet at x, z: the ground, the steps of a stone landing, or the surface of the river"""
        y = max(0.0, float(self.hat(np.float32(x), np.float32(z))))
        for lz, side in LANDINGS:
            c, out, along = bank_frame(lz, side); dx, dz = x - c[0], z - c[2]
            a, b = dx * out[0] + dz * out[2], dx * along[0] + dz * along[2]
            if abs(b) < 1.7 and 5.5 < a < 11.6: y = max(y, 0.10 if a < 6.5 else 0.34 if a < 7.4 else 0.60 if a < 8.3 else 0.88)
        return y

    def on_water(self, x, z): return self.floor(x, z) < 0.02

    def free_spot(self, x, z, height):
        """slide around trees, bushes and rocks instead of going through them; height = eyes above the ground"""
        x, z = inside_valley(x, z); B = self.solid[self.solid[:, 3] > height - 0.9]
        for _ in range(4):
            if not len(B): break
            dx, dz = x - B[:, 0], z - B[:, 1]; d = np.hypot(dx, dz); deep = B[:, 2] - d; i = int(np.argmax(deep))
            if deep[i] <= 0: break
            k = (B[i, 2] + 0.01) / max(d[i], 0.01); x, z = B[i, 0] + dx[i] * k, B[i, 1] + dz[i] * k
        return inside_valley(float(x), float(z))

    def ripple(self, x, z):
        """a ring on the water, without flowers: the wake we leave behind"""
        self.touches = ([(np.array([x, 0.0, z]), self.now, True, False)] + self.touches)[:6]

    def ray(self, x, y):
        """the line of sight through x, y (-1..1 across the picture, y up): where it starts and which way it goes"""
        cam, inv = self.last
        a, b = inv @ np.array([x, y, -1, 1]), inv @ np.array([x, y, 1, 1]); d = b[:3] / b[3] - a[:3] / a[3]
        return cam, d / np.linalg.norm(d)

    def click(self, x, y):
        """touch the world at x, y (-1..1 across the picture, y up). Returns what was touched (water, ground or air) and where"""
        if self.last is None: return None, None
        cam, d = self.ray(x, y)
        k = np.arange(0.6, 160, 0.25)[:, None]; ray = cam + d * k; g = self.hat(ray[:, 0].astype("f4"), ray[:, 2].astype("f4"))
        under = np.nonzero(ray[:, 1] < np.where(g > 0.1, g + 0.7, 0))[0]          # the bank is as high as its flowers
        i = under[0] if len(under) else 85                                      # nothing there: about 20 metres away in the air
        wet = bool(len(under) and g[i] < 0); p = ray[i].copy()
        if len(under): p[1] = max(float(g[i]), 0) + 0.1
        if len(under) and not wet: return "ground", p
        self.touches = ([(p, self.now, wet, True)] + self.touches)[:6]
        return ("water" if wet else "air"), p

    def render(self, t, out_fbo, clock=None, look=0.0, yaw=0.0, pitch=0.0, fov=FOV, hour=None, walk=None):
        """t: how far along the journey the camera is.  clock: time for wind, water and lanterns (same as t if not given).
        look: turn the head, -1 = left, +1 = right.  yaw, pitch: turn further, in degrees.  fov: smaller = closer.
        hour: time of day, 0-24.  walk: (x, y, z, heading, pitch, k) = our own eyes; k 0..1 blends from the journey to them"""
        ctx = self.ctx
        cam, tgt, roll = camera_at(t)
        self.journey = t
        if pitch:
            d = tgt - cam; h = math.hypot(d[0], d[2]); el = math.atan2(d[1], h); el2 = max(-1.4, min(1.4, el + math.radians(pitch))); L = math.hypot(h, d[1])
            tgt = cam + np.array([d[0] / h * L * math.cos(el2), L * math.sin(el2), d[2] / h * L * math.cos(el2)], "f4")
        if look or yaw:
            a = math.radians(LOOK_ANGLE * look + yaw); d = tgt - cam
            tgt = cam + np.array([d[0] * math.cos(a) - d[2] * math.sin(a), d[1], d[0] * math.sin(a) + d[2] * math.cos(a)], "f4")
        if walk is not None and walk[5] > 0:
            x, y, z, head, tilt, k = walk; k = k * k * (3 - 2 * k)
            d = tgt - cam; az, el = math.atan2(d[0], -d[2]), math.atan2(d[1], math.hypot(d[0], d[2]))
            turn = (math.radians(head) - az + math.pi) % (2 * math.pi) - math.pi
            az += turn * k; el += (math.radians(tilt) - el) * k; roll *= 1 - k
            spot = np.array([x, y, z], "f4"); arc = 1.8 * min(1.0, float(np.linalg.norm(spot - cam)) / 12)
            cam = (cam * (1 - k) + spot * k + np.array([0, arc * math.sin(math.pi * k), 0])).astype("f4")
            cam[1] = max(cam[1], self.floor(cam[0], cam[2]) + 0.45)
            tgt = cam + np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)], "f4") * 10
        self.light = self.story.uniforms(light_at(HOUR if hour is None else hour)); key_dir = np.array(self.light["sun_dir"], "f4")
        if clock is not None: t = clock
        self.now, self.fov = t, fov; self.proj = perspective(fov, self.W / self.H, 0.1, 1400.0)
        view = look_at(cam, tgt, roll); vp = self.proj @ view; self.last = (cam, np.linalg.inv(vp.astype("f8")))
        # 1. the world upside down, for the river's reflection
        rview = view @ np.diag([1, -1, 1, 1]).astype("f4"); rvp = self.proj @ rview
        self.refl.use(); self.refl.clear(0, 0, 0, 1)
        ctx.front_face = "cw"
        self._draw_world(rvp, rview, cam * np.array([1, -1, 1], "f4"), t, reflection=True)
        ctx.front_face = "ccw"
        # 2. the world
        self.ms.use(); self.ms.clear(0, 0, 0, 1)
        self._draw_world(vp, view, cam, t)
        ctx.copy_framebuffer(self.scene, self.ms)
        # 3. glow, sun rays, finish
        ctx.disable(moderngl.DEPTH_TEST)
        self.q1f[0].use(); self.scene_t.use(0); self.p_bright["src"].value = 0; self.p_bright["thr"].value = 1.05; self.quads[self.p_bright].render(moderngl.TRIANGLE_STRIP)
        for fb, src, d in ((self.q1f[1], self.q1[0], (1.4 / (self.W / 4), 0)), (self.q1f[0], self.q1[1], (0, 1.4 / (self.H / 4)))):
            fb.use(); src.use(0); self.p_blur["src"].value = 0; self.p_blur["dir"].value = d; self.quads[self.p_blur].render(moderngl.TRIANGLE_STRIP)
        self.q2f[0].use(); self.q1[0].use(0); self.p_blur["dir"].value = (1.0 / (self.W / 4), 0); self.quads[self.p_blur].render(moderngl.TRIANGLE_STRIP)
        for fb, src, d in ((self.q2f[1], self.q2[0], (2.5 / (self.W / 8), 0)), (self.q2f[0], self.q2[1], (0, 2.5 / (self.H / 8)))):
            fb.use(); src.use(0); self.p_blur["dir"].value = d; self.quads[self.p_blur].render(moderngl.TRIANGLE_STRIP)
        sp = vp @ np.array([*(cam + key_dir * 500), 1.0], "f4"); ray_amt = 0.0; light = (0.5, 1.2)
        if sp[3] > 0:
            light = (sp[0] / sp[3] * 0.5 + 0.5, sp[1] / sp[3] * 0.5 + 0.5)
            ray_amt = 0.35 * (1 - 0.6 * self.light["day"] - 0.35 * self.light["night"]) * max(0.0, 1 - max(abs(light[0] - 0.5), abs(light[1] - 0.5) * 0.8) * 1.1)
        self.rf.use(); self.q1[0].use(0); self.p_rays["src"].value = 0; self.p_rays["light"].value = light; self.quads[self.p_rays].render(moderngl.TRIANGLE_STRIP)
        out_fbo.use()
        self.scene_t.use(0); self.q1[0].use(1); self.q2[0].use(2); self.rt.use(3)
        f = self.p_final
        f["scene"].value, f["bloom1"].value, f["bloom2"].value, f["rays"].value = 0, 1, 2, 3
        f["time"].value = t; f["ray_amt"].value = ray_amt; f["flash"].value = self.story.flash
        f["cloud_in"].value = 0.85 * max(0.0, 1 - abs(cam[1] - 90) / 9) ** 1.5 if cam[1] > 78 else 0.0
        f["cloud_col"].value = tuple(a * min(b, 1.15) for a, b in zip((1.0, 0.8, 0.78), self.light["tint"]))
        f["fade_in"].value = min(1.0, 0.55 + t / 0.5)
        self.quads[self.p_final].render(moderngl.TRIANGLE_STRIP)
