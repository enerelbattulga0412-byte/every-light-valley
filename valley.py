"""
Every Light Was Waiting For You  —  a glowing sunset valley, made entirely in code
crafted by @arpita_techai

Python + ModernGL (OpenGL 3.3).  Everything you see is built here:
the land, the winding river with its reflection, the mountains, a sky lit by the real scattering of sunlight in air,
sun shadows, and 3D models from Blender for everything that grows, floats and flies (tools/build_nature.py).

main.py opens it in a window.  render.py saves it as a video.
"""
import math, os
import numpy as np
import moderngl
from PIL import Image
import models, story

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
rng = np.random.default_rng(2027)

# how heavy the world is: lower these on a slow laptop
QUALITY = dict(grass=120_000, cosmos=16_000, garden=22_000, rim=2_600, sprigs=820, pines=4200, fireflies=1600,
               petals=1800, lanterns=300, butterflies=210, oleanders=46, rocks=230, shadow=2048)

DURATION = 14.0
# stone landings with a rope railing: (distance down the valley z, side of the river)
LANDINGS = [(-62.0, 1), (-128.0, -1), (-212.0, 1)]
# the flowers of the floating flower garden, now growing along both banks of the river (same names as in floating-flower-garden)
BLINK_SPEED = 1.2                   # fairy-light blinks per second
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
    (11.5, -150.0, 1.0, 5.6, 40.0, 0.5),         # over the wooden bridge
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


def sunlight(up):
    """the colour of the sun after its way through the air: white from above, deep orange near the horizon"""
    up = max(up, -0.02); way = 1.0 / (max(up, 0.0) + 0.15 * (math.degrees(math.asin(max(0.0, min(1.0, up)))) + 3.885) ** -1.253); fade = smooth(-0.02, 0.05, up)
    return tuple(3.4 * fade * math.exp(-t * min(way, 14.0)) for t in (0.075, 0.150, 0.300))


def light_at(h):
    """everything the shaders need to know about the hour"""
    h = h % 24; sun, moon = sun_at(h), moon_at(h)
    night = smooth(19.4, 20.9, h) if h > 12 else 1 - smooth(4.6, 6.2, h)
    day = smooth(6.4, 8.6, h) * (1 - smooth(17.0, 18.6, h))
    k = smooth(19.7, 20.5, h) if h > 12 else 1 - smooth(5.0, 5.9, h)
    glow, moonlight = sunlight(sun[1]), 0.34 * smooth(0.0, 0.25, moon[1]) * k
    colour = tuple(float(a * (1 - k) + b * moonlight) for a, b in zip(glow, (0.50, 0.70, 1.0)))
    main = sun * (1 - k) + moon * k + np.array([0, 0.6 * k * (1 - k), 0]); main /= np.linalg.norm(main)
    mix3 = lambda evening, noon, dark: tuple(float(e + (n - e) * day + (d - e) * night) for e, n, d in zip(evening, noon, dark))
    low = math.degrees(math.asin(max(-1.0, min(1.0, sun[1]))))
    expo = 0.74 - 0.10 * (1 - smooth(0.02, 0.35, sun[1])) + 1.15 * max(night, smooth(0.03, -0.09, sun[1]))
    return dict(sun_col=colour, exposure=expo, sun_dir=tuple(float(v) for v in main), sun_at=tuple(float(v) for v in sun), moon_at=tuple(float(v) for v in moon), night=night, day=day,
                tint=mix3((1, 1, 1), (1.30, 1.40, 1.28), (0.27, 0.36, 0.62)), key=mix3((1, 1, 1), (0.45, 0.6, 0.8), (0.30, 0.48, 0.95)),
                sky_shift=math.radians(max(-26.0, min(11.0, 4.4 - low))), morning=1.0 if h < 12 else 0.0)


# ───────────────────────────── shaders ─────────────────────────────
COMMON = """
#version 330
uniform sampler2D sky_map; uniform sampler2DShadow shade_near, shade_far; uniform mat4 shade_m0, shade_m1;
uniform vec3 sun_dir, sun_col; uniform float dusk; uniform float time; uniform vec3 cam_pos;
uniform vec3 tint, key, sun_at, moon_at; uniform float night, day, morning;      // the time of day
uniform vec3 air, water_tint;
// the season: weights of spring, summer, autumn, winter.  A new one spreads from its gate as a wave of light
uniform vec4 season_a, season_b; uniform vec2 wave_at; uniform float wave_r; uniform vec3 wave_col;
uniform float haze, gloom, rain, murk;                                             // the weather
vec4 season_at(vec3 p){ return mix(season_a, season_b, 1.0 - smoothstep(wave_r - 9.0, wave_r, distance(p.xz, wave_at))); }
#define summer (season_at(wp).y)
#define autumn (season_at(wp).z)
#define snow (season_at(wp).w)
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float s = 0.0, a = 0.5; for(int i=0;i<5;i++){ s += a*noise(p); p = p*2.03 + 7.1; a *= 0.5; } return s; }
float hash3(vec3 p){ p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float vnoise(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); vec2 e = vec2(0.0, 1.0);
  return mix(mix(mix(hash3(i), hash3(i+e.yxx), f.x), mix(hash3(i+e.xyx), hash3(i+e.yyx), f.x), f.y), mix(mix(hash3(i+e.xxy), hash3(i+e.yxy), f.x), mix(hash3(i+e.xyy), hash3(i+e.yyy), f.x), f.y), f.z); }
// the whole sky as one picture around us (SKYMAP_FS paints it every frame)
vec2 sky_uv(vec3 d){ return vec2(atan(d.x, -d.z) / 6.2831853 + 0.5, sqrt(asin(clamp(d.y, 0.0, 1.0)) / 1.5707963)); }
vec3 sky_soft(vec3 d, float lod){ return textureLod(sky_map, sky_uv(d), lod).rgb; }
vec3 horizon(vec3 d){ return sky_soft(normalize(vec3(d.x, 0.05, d.z)), 3.0); }
vec3 fog(vec3 c, vec3 wp){
  vec3 v = wp - cam_pos; float dist = length(v); vec3 d = v / dist; float low = max(1.0 - day, 0.0);
  float f = 1.0 - exp(-dist * 0.00085 * (1.0 + 0.8 * low) * (1.0 + max(haze, -0.6) * 3.5));
  float mist = exp(-max(wp.y - 0.5, 0.0) * 0.14) * (1.0 - exp(-dist * 0.010)) * (0.20 * low + 0.02 + 0.45 * max(haze, 0.0));
  float s = max(dot(d, sun_dir), 0.0); vec3 fc = horizon(d) * (0.88 + 0.12 * s) + sun_col * pow(s, 14.0) * 0.10 * low;
  return mix(c, fc, clamp(f + mist * (1.0 - f), 0.0, 1.0));
}
vec3 finish(vec3 c, vec3 wp){ float w = distance(wp.xz, wave_at) - wave_r + 4.0; return fog(c, wp) + wave_col * exp(-w * w * 0.10) * 0.55; }      // the bright edge of a new season
// what is green follows the season
vec3 seasoned(vec3 a, vec3 wp, float ever){
  float k = clamp((a.g - max(a.r * 0.95, a.b)) / max(a.g, 0.01) * 2.6, 0.0, 1.0) * (1.0 - ever); vec4 s = season_at(wp); float r = noise(wp.xz * 0.35);
  vec3 gold = a.g * mix(vec3(2.1, 1.35, 0.35), vec3(1.9, 0.90, 0.25), r), frost = a.g * vec3(1.25, 1.20, 1.10) + 0.10, deep = a * vec3(0.78, 0.96, 0.72);
  return mix(a, s.x * a + s.y * deep + s.z * gold + s.w * frost, k * 0.9);
}
// is the sun hidden behind something?
float shadow_at(vec3 wp, vec3 n){
  vec3 q = (shade_m0 * vec4(wp + n * 0.035, 1.0)).xyz; vec2 e = abs(q.xy - 0.5);
  if (max(e.x, e.y) < 0.485 && q.z < 1.0) {
    float a = hash(gl_FragCoord.xy) * 6.2832, s = 0.0; mat2 m = mat2(cos(a), sin(a), -sin(a), cos(a)) * (1.5 / 2048.0);
    s += texture(shade_near, vec3(q.xy + m * vec2(0.9, 0.1), q.z)); s += texture(shade_near, vec3(q.xy + m * vec2(-0.5, 0.8), q.z)); s += texture(shade_near, vec3(q.xy + m * vec2(-0.6, -0.8), q.z)); s += texture(shade_near, vec3(q.xy + m * vec2(0.4, -0.5), q.z));
    return s * 0.25;
  }
  q = (shade_m1 * vec4(wp + n * 0.25, 1.0)).xyz; e = abs(q.xy - 0.5); if (max(e.x, e.y) > 0.495 || q.z > 1.0) return 1.0;
  return mix(texture(shade_far, vec3(q.xy, q.z)), 1.0, smoothstep(0.40, 0.495, max(e.x, e.y)));
}
// light on a surface: the sun with its shadow, the sky from above, a little from the ground, light shining through leaves, a soft gloss
vec3 shade(vec3 alb, vec3 n, vec3 wp, float rough, float trans){
  vec3 v = normalize(cam_pos - wp), l = sun_dir, h = normalize(l + v); float nl = dot(n, l), s = shadow_at(wp, n); s = mix(s, 1.0, 0.12);
  vec3 above = sky_soft(normalize(vec3(n.x, max(n.y, 0.0) + 0.35, n.z)), 7.0), under = sky_soft(vec3(0.0, 1.0, 0.0), 8.0) * vec3(0.30, 0.29, 0.20) + sun_col * max(l.y, 0.0) * 0.045;
  above *= vec3(1.08, 1.0, 0.86); vec3 c = alb * (mix(under, above, n.y * 0.5 + 0.5) * 1.35 + sun_col * max(nl, 0.0) * s);
  if (trans > 0.0) c += alb * (alb * 0.6 + 0.4) * sun_col * trans * s * (0.75 * max(-nl, 0.0) + 0.55 * pow(max(dot(-v, l), 0.0), 5.0));
  float p = 2.0 / (rough * rough * rough * rough + 0.002), fr = 0.04 + 0.5 * pow(1.0 - max(dot(n, v), 0.0), 5.0) * (1.0 - rough);
  c += sun_col * s * step(0.0, nl) * pow(max(dot(n, h), 0.0), p) * (p + 2.0) * 0.012 * (1.0 - 0.6 * rough) + above * fr * 0.6;
  return c;
}
// small bumps from a height in metres
vec3 bumped(vec3 n, vec3 wp, float h){
  vec3 dx = dFdx(wp), dy = dFdy(wp), a = cross(dy, n), b = cross(n, dx); float det = dot(dx, a);
  return normalize(abs(det) * n - sign(det) * (dFdx(h) * a + dFdy(h) * b) + n * 1e-9);
}
// 1 = stone, 2 = bark and wood, 3 = skin of leaves and petals
void textured(inout vec3 alb, inout vec3 n, inout float rough, vec3 wp, int grain){
  float dist = distance(wp, cam_pos); if (grain == 0 || dist > 45.0) return; float near = 1.0 - smoothstep(18.0, 45.0, dist);
  if (grain == 1) {
    float a = vnoise(wp * 5.0), b = vnoise(wp * 19.0), c = vnoise(wp * 67.0); float h = a * 0.012 + b * 0.006 + c * 0.0018;
    alb *= mix(1.0, (0.62 + 0.36 * a + 0.28 * b + 0.16 * c), near); alb = mix(alb, alb * vec3(1.10, 1.0, 0.85), smoothstep(0.55, 0.8, a) * near); n = normalize(mix(n, bumped(n, wp, h), near)); rough = 0.75 + 0.2 * b;
    float wet = max(1.0 - smoothstep(0.0, 0.35, wp.y + 0.1 * a), rain * 0.7); alb *= 1.0 - 0.45 * wet; rough = mix(rough, 0.32, wet);
  } else if (grain == 2) {
    float a = vnoise(wp * vec3(26.0, 3.2, 26.0)), b = vnoise(wp * vec3(70.0, 9.0, 70.0)), r = abs(a * 2.0 - 1.0); float h = r * 0.010 + b * 0.0025;
    alb *= mix(1.0, 0.45 + 0.75 * r + 0.25 * b, near); n = normalize(mix(n, bumped(n, wp, h), near)); rough = 0.9;
  }
}
"""

COMMON_VS = COMMON[:COMMON.index("// is the sun hidden")]              # the part a vertex shader can use

# ── the sky ──  1. sunlight scattered by air (small and exact)   2. the same with clouds, for fog, reflections and soft light   3. the sky we look at
AIR_FS = """
#version 330
in vec2 uv; uniform vec3 sun_at, moon_at; uniform float night, haze, gloom; out vec4 frag;
const float RE = 6360e3, RA = 6440e3; const vec3 BR = vec3(5.8, 13.5, 33.1) * 1e-6, BO = vec3(0.65, 1.88, 0.085) * 1.4e-6;
float out_of(vec3 p, vec3 d){ float b = dot(p, d), c = dot(p, p) - RA * RA; return -b + sqrt(max(b * b - c, 0.0)); }
vec3 scatter(vec3 d, vec3 l, float bm){
  vec3 o = vec3(0.0, RE + 60.0, 0.0), r = vec3(0.0), m = vec3(0.0); float t = min(out_of(o, d), 420e3), prev = 0.0; vec3 od = vec3(0.0);
  for (int i = 1; i <= 24; i++) {
    float x = t * pow(float(i) / 24.0, 1.8), dt = x - prev; vec3 p = o + d * (x - dt * 0.5); prev = x; float h = length(p) - RE; vec3 k = vec3(exp(-h / 8000.0), exp(-h / 1200.0), max(0.0, 1.0 - abs(h - 25e3) / 15e3)) * dt; od += k;
    float b = dot(p, l), q = dot(p, p) - b * b; if (b < 0.0 && q < RE * RE) continue;                      // the earth is in the way
    float tl = out_of(p, l), dl = tl / 8.0; vec3 ol = vec3(0.0);
    for (int j = 0; j < 8; j++) { float hh = length(p + l * dl * (float(j) + 0.5)) - RE; ol += vec3(exp(-hh / 8000.0), exp(-hh / 1200.0), max(0.0, 1.0 - abs(hh - 25e3) / 15e3)) * dl; }
    vec3 a = exp(-BR * (od.x + ol.x) - bm * 1.1 * (od.y + ol.y) - BO * (od.z + ol.z)); r += a * k.x; m += a * k.y;
  }
  float u = dot(d, l), g = 0.76, pr = 0.0597 * (1.0 + u * u), pm = 0.1194 * (1.0 - g * g) * (1.0 + u * u) / ((2.0 + g * g) * pow(1.0 + g * g - 2.0 * g * u, 1.5));
  return r * BR * (pr + 0.028) + m * bm * (pm + 0.012);
}
void main(){
  float a = (uv.x - 0.5) * 6.2831853, e = uv.y * uv.y * 1.5707963; vec3 d = vec3(sin(a) * cos(e), sin(e), -cos(a) * cos(e)); float bm = 4.5e-6 * (1.0 + 2.5 * max(haze, 0.0));
  vec3 c = scatter(d, normalize(sun_at), bm) * 21.0;
  float low = exp(-pow((sun_at.y - 0.03) / 0.13, 2.0)); c = mix(c, mix(vec3(dot(c, vec3(0.35, 0.45, 0.2))), c, 0.80) * vec3(1.06, 0.84, 0.88), low);                     // dust in the evening air
  c += scatter(d, normalize(moon_at), bm) * 0.55 * night * smoothstep(-0.05, 0.1, moon_at.y) + mix(vec3(0.030, 0.040, 0.075), vec3(0.010, 0.016, 0.042), sqrt(max(d.y, 0.0))) * night;
  frag = vec4(max(c, 0.0), 1.0);
}
"""
CLOUDS = """
uniform sampler2D air_map; uniform float cover;
float puff(vec2 p){ float s = 0.0, a = 0.5; for (int i = 0; i < 6; i++) { s += a * noise(p); p = mat2(0.8, 0.6, -0.6, 0.8) * p * 2.07 + 3.7; a *= 0.5; } return s; }
vec3 with_clouds(vec3 c, vec3 d){
  if (d.y < 0.004) return c;
  vec3 l = sun_dir; float up = d.y + 0.035, far = exp(-0.16 / up); vec2 q = d.xz / up * 0.62 + vec2(time * 0.004, time * 0.0015), t = l.xz / (abs(l.y) + 0.45) * 0.10;
  vec3 zen = textureLod(air_map, vec2(0.5, 0.92), 0.0).rgb, side = textureLod(air_map, vec2(atan(l.x, -l.z) / 6.2831853 + 0.5, 0.25), 0.0).rgb;
  float s = max(dot(d, l), 0.0), thin = puff(vec2(q.x * 0.55 + q.y * 0.25, q.y * 1.5) + 11.0), high = smoothstep(0.50, 0.95, thin) * 0.55;          // feathers of ice, high up
  c = mix(c, (sun_col * (0.30 + 0.75 * pow(s, 6.0)) + side * 0.55 + zen * 0.5), high * far * 0.75);
  float n = puff(q * 1.25), dens = smoothstep(cover, cover + 0.26, n);
  if (dens > 0.001) {
    float n2_ = puff((q + t) * 1.25), n3_ = puff((q + t * 2.3) * 1.25), thick = smoothstep(cover, cover + 0.45, n), depth = max(n2_ - cover, 0.0) * 2.2 + max(n3_ - cover, 0.0) * 2.0;
    float lit = exp(-depth * 2.0) * 0.85 + 0.15 * exp(-depth * 0.5), edge = pow(s, 10.0) * (1.0 - thick) * 1.6;
    vec3 body = sun_col * (lit * 0.62 + edge) + zen * (0.95 - 0.35 * thick) + side * 0.30; body = mix(body, vec3(dot(body, vec3(0.33))) * vec3(0.55, 0.60, 0.68), gloom * 0.8);
    c = mix(c, body, dens * far * 0.96);
  }
  return mix(c, vec3(dot(c, vec3(0.3, 0.5, 0.2))) * vec3(0.80, 0.90, 1.0), gloom * 0.7);
}
"""
SKYMAP_FS = COMMON + CLOUDS + """
in vec2 uv; out vec4 frag;
void main(){ float a = (uv.x - 0.5) * 6.2831853, e = uv.y * uv.y * 1.5707963; vec3 d = vec3(sin(a) * cos(e), sin(e), -cos(a) * cos(e)); frag = vec4(with_clouds(texture(air_map, uv).rgb, d) * air, 1.0); }
"""
SKY_VS = "#version 330\nin vec2 in_pos; out vec2 ndc; void main(){ ndc = in_pos; gl_Position = vec4(in_pos, 0.99999, 1.0); }"
SKY_FS = COMMON + CLOUDS + """
in vec2 ndc; uniform mat4 inv_vp; uniform float clip_below; out vec4 frag;
// what only the sky itself shows: the stars, the moon, the disc of the sun
vec3 sky_lights(vec3 d){
  vec3 c = vec3(0.0);
  if (night > 0.0) {
    vec3 n = normalize(vec3(0.75, 0.45, 0.48)); float band = exp(-pow(dot(d, n) * 3.2, 2.0));      // the milky way
    float dust = fbm(d.xy * 5.0 + d.z * 3.0);
    vec3 st = vec3(0.10, 0.11, 0.19) * band * smoothstep(0.35, 0.8, dust) * 0.7;
    for (int k = 0; k < 2; k++) {
      vec3 p = d * (k == 0 ? 85.0 : 170.0), i = floor(p), f = fract(p) - 0.5; float h = hash3(i + 100.0 + float(k) * 40.0);
      float lim = (k == 0 ? 0.962 : 0.93) - 0.06 * band;
      if (h > lim) { float tw = 0.75 + 0.25 * sin(time * (1.5 + 3.0 * fract(h * 97.0)) + h * 900.0), big = pow(fract(h * 777.0), 3.0);
        st += mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.86, 0.68), fract(h * 531.0)) * smoothstep(k == 0 ? 0.13 : 0.20, 0.0, length(f)) * tw * (k == 0 ? 0.6 + 2.4 * big : 0.7); }
    }
    float m = dot(d, moon_at), r = acos(clamp(m, -1.0, 1.0)) / radians(1.7), disc = 1.0 - smoothstep(0.97, 1.0, r);
    c += st * smoothstep(0.02, 0.22, d.y) * (1.0 - disc) * night;
    if (r < 1.0) {
      vec3 a = normalize(cross(moon_at, vec3(0.0, 1.0, 0.0))), b = cross(a, moon_at); vec2 q = vec2(dot(d, a), dot(d, b)) / radians(1.7);
      float sea = smoothstep(0.42, 0.62, fbm(q * 1.7 + 5.3)), pit = fbm(q * 7.0 + 2.0);
      c += vec3(1.0, 0.97, 0.90) * (1.15 - 0.45 * sea) * (0.75 + 0.4 * pit) * (0.70 + 0.30 * sqrt(max(1.0 - r * r, 0.0))) * disc * night;
    }
  }
  float s = max(dot(d, sun_at), 0.0); vec3 red = sun_col / max(max(sun_col.r, sun_col.g), 0.05); if (night < 0.99) c += (red * (smoothstep(0.99988, 0.99995, s) * 22.0 + pow(s, 1800.0) * 1.4 + pow(s, 180.0) * 0.22)) * (1.0 - night) * smoothstep(-0.03, 0.0, sun_at.y);
  return c;
}
void main(){
  vec4 a = inv_vp * vec4(ndc, -1.0, 1.0), b = inv_vp * vec4(ndc, 1.0, 1.0); vec3 d = normalize(b.xyz / b.w - a.xyz / a.w);
  vec3 c = clip_below > 0.5 ? textureLod(sky_map, sky_uv(d), 0.0).rgb : with_clouds(texture(air_map, sky_uv(d)).rgb + sky_lights(d) * (1.0 - 0.95 * gloom), d) * air;
  frag = vec4(c, 1.0);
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
  vec3 n = normalize(nrm); float dist = distance(wp, cam_pos), close = 1.0 - smoothstep(12.0, 50.0, dist), high = smoothstep(12.0, 34.0, wp.y);
  float nz = fbm(wp.xz * 0.15), fine = noise(wp.xz * 2.3), tiny = close > 0.0 ? noise(wp.xz * 17.0) * 0.6 + noise(wp.xz * 53.0) * 0.4 : 0.5;
  float crag = fbm(wp.xz * 0.085 + wp.y * 0.05), crag2 = fbm(wp.xz * 0.55 + wp.y * 0.35);
  n = normalize(mix(n, bumped(n, wp, crag * 7.0 + crag2 * 1.1), high * 0.75)); if (close > 0.0) n = normalize(mix(n, bumped(n, wp, tiny * 0.018 + fine * 0.05), close));
  float slope = 1.0 - n.y;
  vec3 grass = mix(vec3(0.075, 0.125, 0.032), vec3(0.20, 0.25, 0.075), nz) * (0.70 + 0.6 * tiny * close + 0.3 * (1.0 - close)), soil = mix(vec3(0.11, 0.075, 0.045), vec3(0.20, 0.145, 0.09), tiny);
  grass = mix(grass, soil, close * smoothstep(0.52, 0.72, fine * 0.6 + tiny * 0.4) * 0.75);
  grass = seasoned(grass, wp, 0.0);
  float flw = smoothstep(0.60, 0.72, noise(wp.xz * 1.7) * 0.6 + nz * 0.5) * smoothstep(45.0, 120.0, dist) * (1.0 - smoothstep(18.0, 40.0, ad)) * (1.0 - snow);
  grass = mix(grass, mix(vec3(0.75, 0.32, 0.48), vec3(0.85, 0.70, 0.76), fine), flw * 0.7);                          // far away the flowers are only colour
  vec3 forest = seasoned(mix(vec3(0.030, 0.062, 0.030), vec3(0.085, 0.125, 0.050), crag2), wp, 0.6);
  vec3 rock = mix(vec3(0.17, 0.155, 0.15), vec3(0.40, 0.375, 0.35), crag2) * (0.75 + 0.5 * noise(vec2(wp.y * 0.55 + crag * 6.0, crag2 * 3.0)));
  vec3 alb = mix(grass, forest, high * (1.0 - smoothstep(40.0, 62.0, wp.y + 14.0 * nz))); alb = mix(alb, rock, max(smoothstep(0.30, 0.48, slope + 0.18 * (nz - 0.5)), smoothstep(44.0, 66.0, wp.y + 18.0 * (crag - 0.5))));
  float cap = smoothstep(66.0, 84.0, wp.y + 26.0 * (crag - 0.5)) * (1.0 - smoothstep(0.42, 0.62, slope));
  cap = max(cap, snow * smoothstep(0.20, 0.42, nz + 0.25 * fine) * (1.0 - smoothstep(0.40, 0.62, slope)) * smoothstep(0.1, 0.5, wp.y) * 0.95); alb = mix(alb, vec3(0.82, 0.86, 0.92), cap);
  float bed = 1.0 - smoothstep(-0.4, 0.25, wp.y + 0.2 * (fine - 0.5)); alb = mix(alb, mix(vec3(0.15, 0.125, 0.085), vec3(0.34, 0.29, 0.21), tiny), bed); alb *= 1.0 - 0.35 * rain;
  frag = vec4(finish(shade(alb, n, wp, mix(0.95, 0.5, max(bed, rain * 0.6)), 0.0), wp), 1.0);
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
  vec3 n = normalize(nrm), alb = col; float rough = 0.9; textured(alb, n, rough, wp, 2);
  alb = mix(alb, vec3(0.80, 0.84, 0.90), snow * smoothstep(0.35, 0.60, n.y + 0.25 * (noise(wp.xz * 2.0 + wp.y) - 0.5)) * 0.85);
  frag = vec4(finish(shade(alb, n, wp, rough, 0.0), wp), 1.0);
}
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
  if (rain > 0.01) for (int i = 0; i < 2; i++) {       // raindrops
    vec2 k = p * (i == 0 ? 1.1 : 1.7) + float(i) * 7.3, cell = floor(k); float h = hash(cell), age = fract(time * 0.9 + h * 7.0);
    vec2 q = fract(k) - 0.5 - 0.25 * vec2(sin(h * 40.0), cos(h * 70.0)); float rr = length(q), w = exp(-pow((rr - age * 0.42) * 26.0, 2.0)) * (1.0 - age) * step(h, 0.75) * rain;
    g += q / max(rr, 0.02) * w * 0.55; ring += w * 0.35 * exp(-dist * 0.05);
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
  vec3 body = bed * exp(-vec3(0.50, 0.11, 0.07) * path * murk);
  body += mix(vec3(0.10, 0.60, 0.58), vec3(0.04, 0.24, 0.36), 1.0 - exp(-0.09 * path)) * (1.0 - exp(-0.20 * path)) * 0.85;
  float hid = shadow_at(wp, vec3(0.0, 1.0, 0.0)); body = mix(body, vec3(dot(body, vec3(0.3, 0.5, 0.2))) * vec3(0.72, 0.95, 0.82), 0.62);
  body *= (sky_soft(vec3(0.0, 1.0, 0.0), 6.0) * 1.5 + sun_col * (0.05 + 0.32 * max(sun_dir.y, 0.0)) * hid) * water_tint;

  // the sunset on top of it
  vec3 r = texture(refl, st + n.xz * 0.6 * vec2(0.6, 1.0)).rgb * 0.96;
  float fres = 0.03 + 0.95 * pow(1.0 - max(-v.y, 0.0), 4.6);
  vec3 c = mix(body, r, fres);
  vec3 ng = normalize(n + vec3(-cg.x, 0.0, -cg.y) * 0.5);
  float spec = pow(max(dot(n, normalize(sun_dir - v)), 0.0), 900.0) * 5.0 + pow(max(dot(reflect(v, n), sun_dir), 0.0), 160.0) * 0.5
             + pow(max(dot(reflect(v, ng), sun_dir), 0.0), 500.0) * 3.0 * near;
  c += sun_col * spec * hid * mix(0.9, 1.6, night);

  vec3 white = sky_soft(vec3(0.0, 1.0, 0.0), 6.0) * 1.3 + sun_col * (0.12 + 0.6 * max(sun_dir.y, 0.0)) * hid; c += white * ring * 0.35;

  // foam: small waves run up both banks, break into lace and drain away
  float shore = 7.75 - ad, wob = fbm(p * 0.5) * 1.6;
  float u = fract(time / 4.0 + shore * 0.55 + wob * 0.8);                    // 0 = the crest just passed
  float brk = 1.0 - smoothstep(0.2, 2.0, shore + (wob - 0.8) * 0.5);
  float bub = fbm(p * 5.0 + vec2(0.0, floor(time / 4.0 + shore * 0.55 + wob * 0.8) * 3.7)), fine = noise(p * 21.0);
  float lace = smoothstep(0.84, 0.97, 1.0 - abs(2.0 * fbm(p * 2.6 + 0.15 * sin(time * 0.6 + p.yx)) - 1.0)) * smoothstep(0.25, 0.6, fine + 0.2);
  float crest = (1.0 - smoothstep(0.0, 0.22, u)) * smoothstep(0.40, 0.56, bub + 0.14 * fine);
  float foam = brk * max(crest, lace * (1.0 - smoothstep(0.25, 1.0, u)));
  foam = max(foam, (1.0 - smoothstep(0.0, 0.22, shore)) * smoothstep(0.38, 0.55, bub + 0.1 * fine) * 0.9);
  c = mix(c, white * (0.75 + 0.3 * fine), clamp(foam, 0.0, 1.0) * 0.6);
  frag = vec4(finish(c, wp), mix(0.6, 1.0, smoothstep(0.0, 0.25, d)));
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
  vec3 n = normalize(nrm), alb = texture(tex, uv).rgb * 0.62; float rough = 0.85; textured(alb, n, rough, wp, 1);
  alb = mix(alb, vec3(0.80, 0.84, 0.90), snow * smoothstep(0.45, 0.7, n.y + 0.3 * (noise(wp.xz * 3.0) - 0.5)) * 0.85);
  frag = vec4(finish(shade(alb, n, wp, rough, 0.0), wp), 1.0);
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
  vec3 lit = sky_soft(vec3(0.0, 1.0, 0.0), 6.0) * 1.3 + sun_col * (0.18 + 0.30 * smoothstep(0.6, 1.1, d)) + sun_col * pow(max(dot(v, sun_dir), 0.0), 5.0) * 0.35;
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
in vec2 uv; uniform sampler2D scene, bloom1, bloom2, rays, occl; uniform float exposure, time, cloud_in, fade_in, ray_amt, flash, mist; uniform vec3 mist_col; uniform vec3 cloud_col; out vec4 frag;
float h2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
void main(){
  vec3 c = texture(scene, uv).rgb; if (any(isnan(c))) c = vec3(0.5, 0.3, 0.35);
  vec2 px = 1.0 / vec2(textureSize(occl, 0)); float o = 0.25 * (texture(occl, uv + px * vec2(1.0, 0.5)).r + texture(occl, uv + px * vec2(-0.5, 1.0)).r + texture(occl, uv + px * vec2(-1.0, -0.5)).r + texture(occl, uv + px * vec2(0.5, -1.0)).r);
  c *= mix(o, 1.0, smoothstep(0.8, 2.0, dot(c, vec3(0.33)) * exposure));                    // corners and gaps are darker
  c += texture(bloom1, uv).rgb * 0.16 + texture(bloom2, uv).rgb * 0.22 + texture(rays, uv).rgb * ray_amt; c *= exposure;
  c = mix(c, cloud_col, cloud_in);
  if (mist > 0.003) {                                               // the glowing mist of a season gate
    vec2 m = (uv - 0.5) * vec2(0.8, 1.0); float r = max(length(m), 0.001); vec2 a = m / r;
    float s = n2(a * 1.6 + vec2(r * 3.0 - time * 1.1, time * 0.4) + 9.0) * 0.6 + n2(a * 3.0 + m * 5.0 + vec2(-time * 0.9, time * 1.3)) * 0.4;
    c = mix(c, mist_col * (0.45 + 0.8 * s) + 0.12, clamp(mist * (0.10 + 1.0 * s + 0.7 * r), 0.0, 0.88));
  }
  c += vec3(1.0, 0.86, 0.62) * flash * (0.35 + 0.65 * uv.y);
  c *= 0.82; c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14);                      // the curve of film: soft highlights, deep shadows
  c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)); c = mix(vec3(dot(c, vec3(0.3, 0.55, 0.15))), c, 1.14);
  vec2 d = uv - 0.5; c *= 1.0 - 0.42 * dot(d * vec2(1.1, 0.85), d * vec2(1.1, 0.85));
  c += (fract(sin(dot(uv * 1000.0 + time, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 0.012;
  frag = vec4(c * fade_in, 1.0);
}
"""

# how much of the open sky reaches a corner, from the depth of the picture
OCCL_FS = """
#version 330
in vec2 uv; uniform sampler2D depth; uniform vec4 lens; out vec4 frag;          // lens: near, far, tangent of half the view x, y
float dist(vec2 p){ float z = texelFetch(depth, ivec2(p * vec2(textureSize(depth, 0))), 0).r * 2.0 - 1.0; return 2.0 * lens.x * lens.y / (lens.y + lens.x - z * (lens.y - lens.x)); }
vec3 at(vec2 p){ vec2 s = vec2(textureSize(depth, 0)); p = (floor(p * s) + 0.5) / s; float d = dist(p); return vec3((p * 2.0 - 1.0) * lens.zw * d, d); }
void main(){
  vec3 p = at(uv); if (p.z > 70.0) { frag = vec4(1.0); return; }
  vec3 n = normalize(cross(dFdy(p), dFdx(p))); if (n.z > 0.0) n = -n; float a = fract(52.9829 * fract(dot(gl_FragCoord.xy, vec2(0.06711, 0.00584)))) * 6.2832, R = 0.10 + 0.016 * p.z, o = 0.0;
  for (int i = 0; i < 9; i++) { float t = (float(i) + 0.5) / 9.0, b = a + float(i) * 2.4; vec2 q = uv + vec2(cos(b), sin(b)) * t * R * 2.2 / (p.z * lens.zw) * 0.5; vec3 e = at(q) - p; float l = length(e); o += max(dot(e / max(l, 1e-4), n) - 0.18, 0.0) * smoothstep(R * 4.0, R, l); }
  frag = vec4(mix(max(1.0 - o / 9.0 * 1.9, 0.25), 1.0, smoothstep(35.0, 70.0, p.z)));
}
"""


# ───────────────────────────── the world ─────────────────────────────
class Valley:
    def __init__(self, ctx, width=1080, height=1350, quality=None):
        self.ctx, self.W, self.H = ctx, width, height
        q = dict(QUALITY); q.update(quality or {})
        P = lambda vs, fs: ctx.program(vertex_shader=vs, fragment_shader=fs)
        self.p_sky, self.p_ter, self.p_solid = P(SKY_VS, SKY_FS), P(TERRAIN_VS, TERRAIN_FS), P(SOLID_VS, SOLID_FS)
        self.p_nature, self.p_nature_d = P(COMMON_VS + models.NATURE_VS, COMMON + models.NATURE_FS), P(COMMON_VS + models.NATURE_VS, models.DEPTH_FS)
        self.p_air, self.p_skymap, self.p_occl, self.p_plain_d = P(QUAD_VS, AIR_FS), P(QUAD_VS, SKYMAP_FS), P(QUAD_VS, OCCL_FS), P("#version 330\nin vec3 in_pos; uniform mat4 vp; void main(){ gl_Position = vp * vec4(in_pos, 1.0); }", models.DEPTH_FS)
        self.p_water, self.p_glow, self.p_cloud = P(WATER_VS, WATER_FS), P(GLOW_VS, GLOW_FS), P(CLOUD_VS, CLOUD_FS)
        self.p_tex = P(TEXTURED_VS, TEXTURED_FS)
        self.p_bright, self.p_blur, self.p_rays, self.p_final = P(QUAD_VS, BRIGHT_FS), P(QUAD_VS, BLUR_FS), P(QUAD_VS, RAYS_FS), P(QUAD_VS, FINAL_FS)
        self.world_progs = [self.p_sky, self.p_ter, self.p_solid, self.p_water, self.p_cloud, self.p_glow, self.p_tex, self.p_nature, self.p_air, self.p_skymap]
        self.depth_progs = [self.p_nature_d, self.p_plain_d]; self.fields, self.frame, self.quality = [], 0, q
        self.tex = {k: self._load(k) for k in ["stone", "rope"]}
        for k in ("stone", "rope"): self.tex[k].repeat_x = self.tex[k].repeat_y = True

        xs, zs, X, Z, Hh, AD = build_heightfield()
        self.xs, self.zs = xs, zs
        self.touches, self.now, self.fov, self.light = [], 0.0, FOV, light_at(HOUR)      # what the mouse has touched
        hat = lambda x, z: height_at(xs, zs, Hh, x, z)
        self.hat, self.blocks = hat, []                                  # blocks: x, z, radius, height of what one can not walk through
        self._build_terrain(X, Z, Hh, AD)
        v = np.array([[X0, 0, Z0], [X1, 0, Z0], [X0, 0, Z1], [X1, 0, Z1]], "f4")
        self.water = ctx.vertex_array(self.p_water, [(self._ibuf(v), "3f", "in_pos")])
        self.plain = []                                                  # shapes that only throw a shadow the simple way
        self._build_pines(q["pines"], hat)
        self._build_cherry_trees(q["sprigs"], hat)
        self._build_shore(q, hat)
        self._build_meadow(q, hat)
        self._build_river_life()
        self._build_air_life(q, hat)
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

    def field(self, rows, lods, mode, **more):
        f = models.Field(self, rows, lods, mode, **more); self.fields.append(f); return f

    def _build_pines(self, n, hat):
        z = rng.uniform(Z1 + 40, Z0, n * 3); off = rng.uniform(16, 110, n * 3) * rng.choice([-1, 1], n * 3)
        x = river_x(z) + off; y = hat(x, z)
        keep = (y > 1.5) & (y < 70) & story.keep_clear(x, z, river_x, 3.6); x, z, y = x[keep][:n], z[keep][:n], y[keep][:n]; n = len(x)
        tall, tone, kind = rng.uniform(6, 14, n), rng.uniform(0.75, 1.25, n), rng.integers(0, 3, n); self.blocks += [(a, b, 0.23 * h + 0.35, h * 0.9) for a, b, h in zip(x, z, tall)]
        rows = np.stack([x, y - 0.1, z, rng.uniform(0, 6.28, n), tall, rng.random(n), np.zeros(n), tone, tone, tone], 1)
        for k in range(3): m = "pine_" + "abc"[k]; self.field(rows[kind == k], [(m + "_0", 20), (m + "_1", 62), (m + "_2", 900)], 7, reach=7.0, rough=0.85, trans=0.25, shade=1, mirror=2, ever=1.0)

    def _build_cherry_trees(self, per_tree, hat):
        tips = models.points(); rows, trees = [], [[], [], []]
        zz = np.arange(-20, -330, -17.0) + rng.uniform(-5, 5, 19)
        for k, z in enumerate(zz):
            side = 1 if k % 2 else -1
            x = rx(z) + side * rng.uniform(11, 19)
            while not story.keep_clear(x, z, river_x, 1.2): x += side * 0.5             # make room for the path and the gates
            y = float(hat(np.float32(x), np.float32(z))); size, turn, kind = rng.uniform(0.80, 1.05), rng.uniform(0, 6.28), k % 3; self.blocks.append((x, z, 0.75, 5.0))
            trees[kind].append((x, y, z, turn, size, rng.random(), 0.0)); T = np.array(tips["cherry_tree_" + "abc"[kind]]) * size; T = T[rng.integers(0, len(T), per_tree)] + rng.normal(0, 0.17, (per_tree, 3)); c, s_ = math.cos(turn), math.sin(turn)
            rows.append(np.stack([x + c * T[:, 0] + s_ * T[:, 2], y + T[:, 1], z + c * T[:, 2] - s_ * T[:, 0], rng.uniform(0, 6.28, per_tree), rng.uniform(1.0, 1.7, per_tree), rng.random(per_tree), np.zeros(per_tree), np.full(per_tree, 5.0), np.ones(per_tree), np.zeros(per_tree)], 1))
        self.cherry_trees = [("cherry_tree_" + "abc"[k], t) for k, t in enumerate(trees) if t]; self.twigs(np.concatenate(rows))

    def twigs(self, rows, **more):
        """what grows on the twigs of a cherry tree: blossom in spring, leaves in summer and autumn, lumps of snow in winter"""
        self.field(rows, [("cherry_0", 6), ("cherry_1", 19), ("cherry_2", 500)], 5, reach=0.6, rough=0.75, trans=0.75, show=(1, 0, 0, 0.42), shade=1, mirror=2, ever=1.0, **more)
        self.field(rows, [("leaf_0", 9), ("leaf_1", 19), ("leaf_2", 500)], 5, reach=0.6, rough=0.55, trans=0.8, show=(0, 1, 1, 0), shade=1, mirror=2, ever=1.0, **more)

    def _bank_points(self, n, hat, lo=8.3, hi=36.0, z0=40.0, z1=-330.0, power=1.8):
        z = rng.uniform(z1, z0, n)
        d = lo + (hi - lo) * rng.random(n) ** power
        x = river_x(z) + d * rng.choice([-1, 1], n)
        return x.astype("f4"), hat(x, z), z.astype("f4")

    def _build_meadow(self, q, hat):
        """grass and four kinds of flowers, in loose drifts of colour, the way they grow in a meadow"""
        rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]) ** 2.0
        x, y, z = self._bank_points(q["grass"], hat, 7.9, 44.0, power=1.4); keep = off_landings(x, z); x, y, z = x[keep], y[keep], z[keep]; n = len(x); tone = rng.uniform(0.8, 1.2, n)
        self.field(np.stack([x, y - 0.03, z, rng.uniform(0, 6.28, n), rng.uniform(0.42, 0.95, n), rng.random(n), np.zeros(n), tone, tone, tone], 1), [("grass_0", 6), ("grass_1", 22), ("grass_2", 80)], 0, reach=0.6, rough=0.6, trans=0.6, show=(1, 1, 1, 0.6), shade=1)
        colours = np.array([rgb(h) for h in FLOWER_COLOURS]); wild = np.array([rgb(h) for h in ("#f9a8c9", "#ffffff", "#c2307e", "#e7c5ee", "#f36fa6")])

        def patch(n, lo, hi, power, kinds, palette, size, blink):
            x, y, z = self._bank_points(n, hat, lo, hi, z1=-335.0, power=power); keep = off_landings(x, z); x, y, z = x[keep], y[keep], z[keep]; n = len(x)
            drift = lambda a, m, loose: (np.floor(3 + 2.2 * np.sin(x * 0.45 + a + 1.3 * np.sin(z * 0.27 + a)) + 2.2 * np.sin(z * 0.33 + x * 0.2 + a * 2)) + (rng.random(n) < loose) * rng.integers(0, 9, n)).astype(int) % m
            kind, col = drift(1.7, len(kinds), 0.35), palette[drift(0.0, len(palette), 0.30)] * rng.uniform(0.82, 1.10, (n, 1)); rows = np.concatenate([np.stack([x, y - 0.02, z, rng.uniform(0, 6.28, n), rng.uniform(*size, n), rng.random(n), np.zeros(n)], 1), col], 1)
            for i, name in enumerate(kinds): self.field(rows[kind == i], [(name + "_0", 4.5), (name + "_1", 17), (name + "_2", 130)], 0, reach=0.7, rough=0.65, trans=0.75, show=(1, 1, 0.9, 0.30), shade=1, blink=blink)
        patch(q["rim"], 7.9, 8.9, 1.0, ["daisy"], np.ones((1, 3)) * 0.95, (0.45, 0.70), 0.0)
        patch(q["cosmos"], 8.3, 34.0, 1.7, ["cosmos", "cosmos", "daisy"], wild, (0.80, 1.20), 0.0)
        patch(q["garden"], 8.6, 30.0, 1.4, ["anemone", "lupin", "anemone", "cosmos"], colours, (0.75, 1.15), BLINK_SPEED)
        seeds = np.concatenate([rng.random((60, 3)), np.stack([rng.uniform(0, 6.28, 60), rng.uniform(0.10, 0.20, 60), rng.random(60), np.zeros(60)], 1), colours[rng.integers(0, len(colours), 60)]], 1); self.burst = models.Field(self, seeds, [("bloom", 1e6)], 6, trans=0.8); self.burst._put(0, self.burst.rows)

    def _build_river_life(self):
        dry = lambda a: a[np.hypot(a[:, 0] - river_x(a[:, 2]), a[:, 2] - story.TREE_Z) > 4.8]             # not on the island

        def spread(n, wide, gap, size):
            """floating things keep a little distance from each other"""
            out, cells = [], {}
            for z, o, s_ in zip(rng.uniform(-330, 40, n * 2), rng.uniform(-wide, wide, n * 2), rng.uniform(*size, n * 2)):
                x = rx(z) + o; c = (int(x // 1.2), int(z // 1.2)); r_ = s_ * gap
                if any(math.hypot(x - a, z - b) < r_ + k for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b, k in cells.get((c[0] + i, c[1] + j), ())): continue
                cells.setdefault(c, []).append((x, z, r_)); out.append((x, z, s_))
                if len(out) == n: break
            return np.array(out)
        p = spread(2600, 7.2, 0.86, (0.28, 0.62)); n = len(p); tone = rng.uniform(0.75, 1.2, n)
        self.field(dry(np.stack([p[:, 0], rng.uniform(0.022, 0.045, n), p[:, 1], rng.uniform(0, 6.28, n), p[:, 2], rng.random(n), np.zeros(n), tone, tone, tone], 1)), [("pad_0", 7), ("pad_1", 30), ("pad_2", 400)], 1, rough=0.55, trans=0.0)
        p = spread(620, 6.7, 1.5, (0.24, 0.40)); n = len(p); white = rng.random((n, 1)) ** 2; col = np.array([[1.0, 0.88, 0.92]]) * (1 - white) + white * np.array([[1.02, 1.25, 1.12]])
        self.field(dry(np.concatenate([np.stack([p[:, 0], np.full(n, 0.03), p[:, 1], rng.uniform(0, 6.28, n), p[:, 2], rng.random(n), np.zeros(n)], 1), col], 1)), [("lotus_0", 7), ("lotus_1", 28), ("lotus_2", 400)], 1, rough=0.55, trans=0.8, shade=1)

    def _build_air_life(self, q, hat):
        rows = lambda x, y, z, size, col: np.concatenate([np.stack([x, y, z, rng.uniform(0, 6.28, len(x)), size, rng.random(len(x)), np.zeros(len(x))], 1), col], 1)
        n = q["lanterns"]; x, y, z = self._bank_points(n, hat, 3.0, 60.0, z0=20, z1=-420, power=1.2)
        self.field(rows(x, y - 1, z, rng.uniform(0.34, 0.55, n), np.ones((n, 3))), [("sky_lantern_0", 22), ("sky_lantern_1", 900)], 4, reach=44.0, mirror=1)
        n = q["petals"]; x, y, z = self._bank_points(n, hat, 0.0, 25.0, z0=30, z1=-330, power=1.0)
        self.field(rows(x, y + 12, z, rng.uniform(0.020, 0.034, n), np.ones((n, 3))), [("petal", 45)], 3, reach=8.0, trans=0.8)
        n = q["butterflies"]; x, y, z = self._bank_points(n, hat, 0.0, 14.0, z0=0, z1=-330, power=1.0); wings = np.array([(0.90, 0.36, 0.04), (0.10, 0.30, 0.85), (0.92, 0.80, 0.25), (0.90, 0.88, 0.80), (0.75, 0.16, 0.10)])
        self.bflies = self.field(rows(x, np.maximum(y, 0) + rng.uniform(1.0, 2.2, n), z, rng.uniform(0.075, 0.125, n), wings[rng.integers(0, 5, n)]), [("butterfly_0", 9), ("butterfly_1", 70)], 2, reach=4.0, rough=0.6, trans=0.5, show=(1, 1, 0.7, 0.12), shade=0)
        n = q["fireflies"]; x, y, z = self._bank_points(n, hat, 0.0, 45.0, z0=30, z1=-360, power=1.3)
        ff = np.concatenate([np.stack([x, y + rng.uniform(0.4, 3.0, n), z], 1),
                             np.tile([[1.0, 0.80, 0.32]], (n, 1)) * rng.uniform(0.8, 1.6, (n, 1)),
                             np.stack([rng.uniform(0.035, 0.07, n), rng.random(n), np.zeros(n), np.zeros(n)], 1)], 1)
        self.fireflies = self.ctx.vertex_array(self.p_glow, [(self._ibuf(ff), "3f 3f 4f", "i_pos", "i_col", "i_p")])
        self.firefly_n = n

    def _build_shore(self, q, hat):
        """what grows and stands along the water: rocks, stone landings with rope, oleander, old pines over the river"""
        R = np.random.default_rng(77)                               # its own dice, so the rest of the valley stays as it was
        at = lambda x, z: float(hat(np.float32(x), np.float32(z)))
        solid, stone, rope = [], [], []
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
        rocks = [[], [], []]
        for i, z in enumerate(R.uniform(-330, 30, q["rocks"])):
            side = R.choice([-1, 1]); c, out, _ = bank_frame(z, side); p = c + out * R.uniform(7.0, 8.3); size = R.uniform(0.20, 0.42) if R.random() < 0.72 else R.uniform(0.5, 0.95); t = R.uniform(0.7, 1.2)
            rocks[i % 3].append((p[0], max(at(p[0], p[2]), -0.15) + size * 0.10, p[2], R.uniform(0, 6.28), size, R.random(), 0, t, t, t))
        for k in range(3): self.field(rocks[k], [(f"rock_{'abc'[k]}_0", 26), (f"rock_{'abc'[k]}_1", 400)], 7, rough=0.8, trans=0.0, shade=0, mirror=1, grain=1)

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
        leaves, blooms, needles = [], [], []; twig = lambda out, p, turn, size, tilt, t: out.append((*p, turn, size, R.random(), 0, tilt, 0.0, 0.0))
        for i in range(q["oleanders"]):
            z = -20 - 290 * (i + R.uniform(0.1, 0.9)) / q["oleanders"]; side = 1 if i % 2 else -1
            c, out, _ = bank_frame(z, side); p = c + out * R.uniform(9.2, 11.5)
            if not off_landings(np.array([p[0], p[0] - 1.2, p[0] + 1.2]), np.array([p[2], p[2] - 1.2, p[2] + 1.2])).all() or not story.keep_clear(p[0], p[2], river_x, 2.4): continue
            size = R.uniform(1.25, 1.95); y0 = at(p[0], p[2]); self.blocks.append((p[0], p[2], 1.15 * size + 0.4, 1.7 * size))
            for k in range(int(125 * size)):
                flower = k % 5 < 2; d = R.normal(0, 1, 3); d /= np.linalg.norm(d); d[1] = abs(d[1]); rad = R.uniform(0.90, 1.05) if flower else R.uniform(0.25, 1.0) ** 0.6
                w = np.array([p[0], y0 + 0.15, p[2]]) + d * rad * np.array([1.25, 1.55, 1.25]) * size; (blooms if flower else leaves).append((*w, math.atan2(d[0], d[2]), R.uniform(0.9, 1.25) if flower else R.uniform(1.0, 1.5), R.random(), 0, 1.1, 0.0, 0.0))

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
                for m in range(int(abs(length) * 40)):
                    t = R.uniform(0.12, 1.0); f = t * 11; i = min(10, int(f)); q0 = np.array(bough[i]) * (1 - f + i) + np.array(bough[i + 1]) * (f - i)
                    spread = R.normal(0, 0.30, 3) * np.array([1, 0.45, 1]); needles.append((*(q0 + spread), R.uniform(0, 6.28), R.uniform(1.0, 1.6), R.random(), 0, 1.0, 0.0, 0.0))

        va = lambda prog, data, *names: self.ctx.vertex_array(prog, [(self._ibuf(np.array(data)), "3f 3f %df" % (len(data[0]) - 6), "in_pos", "in_nrm", names[0])])
        self.shore, self.stones, self.ropes = va(self.p_solid, solid, "in_col"), va(self.p_tex, stone, "in_uv"), va(self.p_tex, rope, "in_uv")
        self.plain.append(self.ctx.vertex_array(self.p_plain_d, [(self._ibuf(np.array(solid)[:, :3]), "3f", "in_pos")]))
        self.field(leaves, [("oleander_leaf_0", 8), ("oleander_leaf_1", 28), ("oleander_leaf_2", 300)], 5, reach=0.8, rough=0.45, trans=0.4, shade=1, mirror=2, ever=0.8)
        self.field(blooms, [("oleander_0", 8), ("oleander_1", 28), ("oleander_2", 300)], 5, reach=0.6, rough=0.7, trans=0.8, show=(1, 1, 0.55, 0.0), shade=1, mirror=2, ever=1.0)
        self.field(needles, [("needles_0", 10), ("needles_1", 32), ("needles_2", 400)], 5, reach=0.8, rough=0.7, trans=0.3, shade=1, mirror=2, ever=1.0)

    def resize(self, width, height):
        """draw at another size: smaller is faster"""
        self.W, self.H = width, height; self._build_targets()

    def _build_targets(self):
        ctx, W, H = self.ctx, self.W, self.H

        def tex(w, h):
            t = ctx.texture((w, h), 4, dtype="f2"); t.filter = (moderngl.LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = False; return t
        self.ms = ctx.framebuffer(color_attachments=[ctx.renderbuffer((W, H), 4, samples=4, dtype="f2")], depth_attachment=ctx.depth_renderbuffer((W, H), samples=4))
        self.scene_t = tex(W, H); self.scene_z = ctx.depth_texture((W, H)); self.scene_z.compare_func = ""; self.scene_z.filter = (moderngl.NEAREST, moderngl.NEAREST); self.scene = ctx.framebuffer(color_attachments=[self.scene_t], depth_attachment=self.scene_z)
        self.occl_t = tex(W // 2, H // 2); self.occl = ctx.framebuffer(color_attachments=[self.occl_t])
        self.air_t, self.sky_t = tex(192, 128), tex(1024, 384); self.air_t.repeat_x = self.sky_t.repeat_x = True; self.air_f, self.sky_f = (ctx.framebuffer(color_attachments=[t]) for t in (self.air_t, self.sky_t)); self.sky_t.build_mipmaps(); self.sky_t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        n = self.quality["shadow"]; self.shade_t = [ctx.depth_texture((n, n)) for _ in range(2)]; self.shade_f = [ctx.framebuffer(depth_attachment=t) for t in self.shade_t]; self.shade_m = [np.eye(4, dtype="f4")] * 2; self.shade_key = None
        for t in self.shade_t: t.compare_func = "<="; t.filter = (moderngl.LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = False
        self.refl_t = tex(W // 2, H // 2); self.refl = ctx.framebuffer(color_attachments=[self.refl_t], depth_attachment=ctx.depth_renderbuffer((W // 2, H // 2)))
        self.q1 = [tex(W // 4, H // 4) for _ in range(2)]; self.q1f = [ctx.framebuffer(color_attachments=[t]) for t in self.q1]
        self.q2 = [tex(W // 8, H // 8) for _ in range(2)]; self.q2f = [ctx.framebuffer(color_attachments=[t]) for t in self.q2]
        self.rt = tex(W // 4, H // 4); self.rf = ctx.framebuffer(color_attachments=[self.rt])
        quad = self._ibuf(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4"))
        self.quads = {p: ctx.vertex_array(p, [(quad, "2f", "in_pos")]) for p in [self.p_sky, self.p_bright, self.p_blur, self.p_rays, self.p_final, self.p_air, self.p_skymap, self.p_occl]}

    # ── drawing ──
    def _uniforms(self, vp, cam, t, clip, progs=None):
        M = np.diag([0.5, 0.5, 0.5, 1.0]).astype("f4"); M[:3, 3] = 0.5
        values = dict(self.light, vp=vp, time=t, cam_pos=tuple(float(k) for k in cam), dusk=dusk_at(self.journey), clip_below=clip, sky_map=7, shade_near=5, shade_far=6, air_map=4, shade_m0=M @ self.shade_m[0], shade_m1=M @ self.shade_m[1])
        for p in progs or self.world_progs:
            for k, v in values.items():
                if k in p:
                    if isinstance(v, np.ndarray): p[k].write(v.astype("f4").T.tobytes())
                    else: p[k].value = v

    def _draw_shadows(self, cam, fwd, t):
        """the world as the sun sees it: once sharp around us, once wide for the trees (that one only now and then)"""
        ctx = self.ctx; l = np.array(self.light["sun_dir"], "f8"); l[1] = max(l[1], 0.20); l /= np.linalg.norm(l); s = np.cross(l, [0, 1.0, 0]); s = s / np.linalg.norm(s) if np.linalg.norm(s) > 1e-3 else np.array([1.0, 0, 0]); u = np.cross(s, l)
        flat = np.array([fwd[0], 0, fwd[2]]) / max(1e-6, math.hypot(fwd[0], fwd[2])); n = self.quality["shadow"]; ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND); ctx.depth_func = "<"
        for which, (R, ahead, deep) in enumerate(((21.0, 15.0, 90.0), (120.0, 70.0, 260.0))):
            c = np.array([cam[0], 0, cam[2]], "f8") + flat * ahead; key = (np.round(c / 12).tolist(), np.round(l, 2).tolist(), self.story.season, self.story.wave < 900 and self.frame // 20)
            if which and key == self.shade_key: continue
            if which: self.shade_key = key
            step = 2 * R / n; a, b, d = (float(c @ k) for k in (s, u, l)); a, b = round(a / step) * step, round(b / step) * step
            vp = np.array([[*(s / R), -a / R], [*(u / R), -b / R], [*(-l / deep), d / deep], [0, 0, 0, 1]], "f4"); self.shade_m[which] = vp; fb = self.shade_f[which]; fb.use(); fb.clear(depth=1.0)
            self._uniforms(vp, cam, t, 0.0, self.depth_progs); ctx.polygon_offset = (2.0, 4.0) if which == 0 else (2.5, 4.0)
            for f in self.fields:
                if f.shade is not None and (which == 0 or f.set["mode"] in (5, 7)): f.choose_shade(which, c, R * 1.35); f.draw_shade(which)
            for v in self.plain: v.render()
            self.story.draw_shade()
        ctx.polygon_offset = (0.0, 0.0)

    def _draw_world(self, vp, view, cam, t, reflection=False):
        ctx = self.ctx
        self._uniforms(vp, cam, t, 1.0 if reflection else 0.0)
        self.sky_t.use(7); self.air_t.use(4); self.shade_t[0].use(5); self.shade_t[1].use(6)
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND); ctx.depth_func = "<="
        R = view[0, :3].copy(); U = view[1, :3].copy()
        if reflection: U = -U
        self.cam_right, self.cam_up = tuple(float(k) for k in R), tuple(float(k) for k in U)
        self.story.draw_solid(reflection); nature = self.p_nature; nature["front"].value = 1e3 if self.story.wave >= 900 else self.story.climb
        for f in self.fields: f.draw(reflection)
        self.shore.render(); self.p_tex["tex"].value = 0
        self.tex["stone"].use(0); self.stones.render()
        self.tex["rope"].use(0); self.ropes.render()
        self.terrain.render()
        self.p_sky["inv_vp"].write(np.linalg.inv(vp).astype("f4").T.tobytes()); self.quads[self.p_sky].render(moderngl.TRIANGLE_STRIP)
        if not reflection:
            # the river, mirroring everything above it
            ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            drops = [(float(p[0]), float(p[2]), self.now - s) for p, s, wet, _ in self.touches if wet and self.now >= s]
            self.p_water["drops"].value = (drops + [(0.0, 0.0, -1.0)] * 6)[:6]
            self.refl_t.use(1); self.p_water["refl"].value = 1; self.p_water["res"].value = (self.W, self.H)
            self.water.render(moderngl.TRIANGLE_STRIP); ctx.disable(moderngl.BLEND)
        # flowers that jumped out of the water where it was touched
        for p, s, _, flowers in self.touches:
            if flowers and 0 <= self.now - s < 3.6: nature["origin"].value = tuple(float(k) for k in p); nature["age"].value = self.now - s; self.burst.draw()
        # glowing things
        ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE
        ctx.enable(moderngl.PROGRAM_POINT_SIZE); target = self.refl if reflection else self.ms; target.depth_mask = False
        px = (self.H * (0.5 if reflection else 1.0)) / (2 * math.tan(math.radians(self.fov / 2)))
        self.p_glow["px_scale"].value = px
        self.fireflies.render(moderngl.POINTS, vertices=self.firefly_n); target.depth_mask = True
        self.story.draw_light(reflection, cam, px)
        ctx.enable(moderngl.BLEND)
        self.story.draw_weather(reflection, cam, R)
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
        return self.story.deck(x, z, y)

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
        view = look_at(cam, tgt, roll); vp = self.proj @ view; self.last = (cam, np.linalg.inv(vp.astype("f8"))); self.view = view
        # 0. the sky, what can be seen, and the shadows of the sun
        fwd = tgt - cam; fwd = fwd / np.linalg.norm(fwd); self.frame += 1; ctx.disable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND); self.light["cover"] = 0.50 - 0.16 * self.light["gloom"] + 0.06 * max(0.0, -self.light["haze"] * 2)
        self._uniforms(vp, cam, t, 0.0, [self.p_air, self.p_skymap]); self.p_sky["cover"].value = self.light["cover"]
        self.air_f.use(); self.quads[self.p_air].render(moderngl.TRIANGLE_STRIP); self.sky_f.use(); self.air_t.use(4); self.quads[self.p_skymap].render(moderngl.TRIANGLE_STRIP); self.sky_t.build_mipmaps()
        if self.frame % 2 or getattr(self, "seen", None) is None or np.linalg.norm(self.seen[0] - cam) > 0.8 or self.seen[1] @ fwd < 0.9985:
            self.seen = (cam.copy(), fwd)
            for f in self.fields: f.choose(cam, vp)
        self._draw_shadows(cam, fwd, t)
        # 1. the world upside down, for the river's reflection
        rview = view @ np.diag([1, -1, 1, 1]).astype("f4"); rvp = self.proj @ rview
        self.refl.use(); self.refl.clear(0, 0, 0, 1)
        self._draw_world(rvp, rview, cam * np.array([1, -1, 1], "f4"), t, reflection=True)
        # 2. the world
        self.ms.use(); self.ms.clear(0, 0, 0, 1)
        self._draw_world(vp, view, cam, t)
        ctx.copy_framebuffer(self.scene, self.ms)
        # 3. glow, sun rays, finish
        ctx.disable(moderngl.DEPTH_TEST); half = math.tan(math.radians(fov / 2))
        self.occl.use(); self.scene_z.use(0); self.p_occl["depth"].value = 0; self.p_occl["lens"].value = (0.1, 1400.0, half * self.W / self.H, half); self.quads[self.p_occl].render(moderngl.TRIANGLE_STRIP)
        self.q1f[0].use(); self.scene_t.use(0); self.p_bright["src"].value = 0; self.p_bright["thr"].value = 1.5 / self.light["exposure"]; self.quads[self.p_bright].render(moderngl.TRIANGLE_STRIP)
        for fb, src, d in ((self.q1f[1], self.q1[0], (1.4 / (self.W / 4), 0)), (self.q1f[0], self.q1[1], (0, 1.4 / (self.H / 4)))):
            fb.use(); src.use(0); self.p_blur["src"].value = 0; self.p_blur["dir"].value = d; self.quads[self.p_blur].render(moderngl.TRIANGLE_STRIP)
        self.q2f[0].use(); self.q1[0].use(0); self.p_blur["dir"].value = (1.0 / (self.W / 4), 0); self.quads[self.p_blur].render(moderngl.TRIANGLE_STRIP)
        for fb, src, d in ((self.q2f[1], self.q2[0], (2.5 / (self.W / 8), 0)), (self.q2f[0], self.q2[1], (0, 2.5 / (self.H / 8)))):
            fb.use(); src.use(0); self.p_blur["dir"].value = d; self.quads[self.p_blur].render(moderngl.TRIANGLE_STRIP)
        sp = vp @ np.array([*(cam + key_dir * 500), 1.0], "f4"); ray_amt = 0.0; light = (0.5, 1.2)
        if sp[3] > 0:
            light = (sp[0] / sp[3] * 0.5 + 0.5, sp[1] / sp[3] * 0.5 + 0.5)
            ray_amt = 0.22 * (1 - 0.6 * self.light["day"] - 0.35 * self.light["night"]) * max(0.0, 1 - max(abs(light[0] - 0.5), abs(light[1] - 0.5) * 0.8) * 1.1)
        self.rf.use(); self.q1[0].use(0); self.p_rays["src"].value = 0; self.p_rays["light"].value = light; self.quads[self.p_rays].render(moderngl.TRIANGLE_STRIP)
        out_fbo.use()
        self.scene_t.use(0); self.q1[0].use(1); self.q2[0].use(2); self.rt.use(3); self.occl_t.use(4); self.p_final["occl"].value = 4; self.p_final["exposure"].value = float(self.light["exposure"])
        f = self.p_final
        f["scene"].value, f["bloom1"].value, f["bloom2"].value, f["rays"].value = 0, 1, 2, 3
        f["time"].value = t; f["ray_amt"].value = ray_amt; f["flash"].value = self.story.flash; f["mist"].value = self.story.mist; f["mist_col"].value = story.COLOURS[self.story.season]
        f["cloud_in"].value = 0.85 * max(0.0, 1 - abs(cam[1] - 90) / 9) ** 1.5 if cam[1] > 78 else 0.0
        f["cloud_col"].value = tuple(a * min(b, 1.15) for a, b in zip((1.0, 0.8, 0.78), self.light["tint"]))
        f["fade_in"].value = min(1.0, 0.55 + t / 0.5)
        self.quads[self.p_final].render(moderngl.TRIANGLE_STRIP)
