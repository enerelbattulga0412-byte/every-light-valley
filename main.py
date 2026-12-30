"""
Every Light Was Waiting For You  —  open the window and fly through it with the mouse
crafted by @arpita_techai

    pip install -r requirements.txt
    python main.py

The opening flight brings you down to the river, then the valley is yours:
    hold the left button   = go forward; steer with the mouse (hold longer = run)
    hold the right button  = go back
    move the mouse         = look around (near the edge of the window you keep turning)
    wheel                  = rise into the air / come down again
    click a flower         = walk to it by yourself          click the water = rings and flowers
    bar at the bottom      = time of day: sunrise, day, sunset, moon and stars
    round button           = watch the whole flight again

Keys (not needed):  W A S D / arrows = walk    Shift = run    Space = pause    F = fullscreen    Esc = close

Live: save valley.py or a picture in assets/ and the open window updates itself, at the same moment.
"""
import array, glob, math, os, traceback, types
import pygame
import moderngl
import valley

W, H = 600, 750          # window size (the world is drawn at 1080 x 1350 inside it)
INTRO = 6.4              # the opening flight hands over to you at this second of the journey
WALK, RUN = 4.2, 8.5     # metres per second
TURN = 80.0              # how fast you turn, in degrees per second
BAR = 58                 # height of the time bar, in pixels

pygame.init()
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG, True)
pygame.display.set_mode((W, H), pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE)
pygame.display.set_caption("Every Light Was Waiting For You  ·  @arpita_techai")

ctx = moderngl.create_context()
ctx.gc_mode = "auto"     # free the old world's GPU memory after a live reload
world = valley.Valley(ctx, 1080, 1350)

canvas = ctx.texture((1080, 1350), 3); canvas.filter = (moderngl.LINEAR, moderngl.LINEAR)
canvas_fbo = ctx.framebuffer(color_attachments=[canvas])
show = ctx.program(
    vertex_shader="#version 330\nin vec2 p; out vec2 uv; uniform float flip; void main(){ uv = p*0.5+0.5; if (flip > 0.5) uv.y = 1.0 - uv.y; gl_Position = vec4(p,0,1); }",
    fragment_shader="#version 330\nin vec2 uv; uniform sampler2D img; out vec4 f; void main(){ f = texture(img, uv); }")
quad = ctx.vertex_array(show, [(ctx.buffer(array.array('f', [-1, -1, 1, -1, -1, 1, 1, 1]).tobytes()), "2f", "p")])


# ───────────────────────────── live reload ─────────────────────────────
def stamp():
    """when valley.py and the pictures were last saved"""
    out = {}
    for f in [valley.__file__] + glob.glob(os.path.join(valley.ASSETS, "*.png")):
        try: out[f] = os.stat(f).st_mtime_ns
        except OSError: pass
    return out


def reload_world(old):
    """build the world again from the saved files; keep the old one if there is a mistake in them"""
    global valley
    try:
        fresh = types.ModuleType("valley"); fresh.__file__ = valley.__file__     # a separate copy, so a mistake can't break the running one
        with open(valley.__file__, encoding="utf-8") as f: exec(compile(f.read(), valley.__file__, "exec"), fresh.__dict__)
        new = fresh.Valley(ctx, 1080, 1350)
        new.render(min(t, fresh.DURATION), canvas_fbo, wind, hour=hour)
        valley = fresh
        print("live: updated", flush=True)
        return new
    except Exception:
        traceback.print_exc(); print("live: error, still showing the previous version", flush=True)
        return old


# ───────────────────────────── the time bar and the hints ─────────────────────────────
SKY_STOPS = [(0, (16, 20, 52)), (4.6, (22, 28, 70)), (6.2, (236, 138, 120)), (8.5, (120, 178, 232)), (16.5, (112, 172, 232)),
             (18.8, (255, 160, 84)), (19.6, (222, 92, 122)), (21, (30, 32, 84)), (24, (16, 20, 52))]
font = pygame.font.SysFont("helveticaneue,helvetica,arial,dejavusans", 15); small = pygame.font.SysFont("helveticaneue,helvetica,arial,dejavusans", 13)
HINTS = {"tour": "Дарвал удирдлага танд шилжинэ",
         "free": "Дарж барих: явах  ·  Гүйлгэх: нисэх, буух  ·  Цэцэг дээр дарах: очих",
         "paused": "Зогссон  ·  Space: үргэлжлүүлэх"}
overlay = {"tex": None, "key": None}


def bar_x(ww): return 78, ww - 66


def sky_colour(h):
    for (a, ca), (b, cb) in zip(SKY_STOPS, SKY_STOPS[1:]):
        if a <= h <= b: return tuple(int(x + (y - x) * (h - a) / (b - a)) for x, y in zip(ca, cb))
    return SKY_STOPS[0][1]


def draw_overlay(ww, wh, hint, alpha):
    """time bar + hint; painted again only when something on it has changed"""
    minutes = int(round(hour * 60)) % 1440; key = (ww, wh, minutes, hint, int(alpha * 20), touring)
    if key != overlay["key"]:
        s = pygame.Surface((ww, wh), pygame.SRCALPHA); y = wh - BAR // 2; x0, x1 = bar_x(ww)
        pygame.draw.rect(s, (12, 10, 26, 150), (8, wh - BAR + 6, ww - 16, BAR - 12), border_radius=16)
        s.blit(font.render(f"{minutes // 60:02d}:{minutes % 60:02d}", True, (255, 244, 232)), (24, y - 9))
        for x in range(x0, x1): pygame.draw.line(s, (*sky_colour((x - x0) / (x1 - x0) * 24), 255), (x, y - 5), (x, y + 5))
        for h in (6, 12, 18): pygame.draw.line(s, (255, 255, 255, 110), (x0 + (x1 - x0) * h / 24, y - 5), (x0 + (x1 - x0) * h / 24, y + 5))
        kx = int(x0 + (x1 - x0) * minutes / 1440); is_day = 6 <= minutes / 60 < 19.6
        pygame.draw.circle(s, (12, 10, 26, 200), (kx, y), 14)
        if is_day:
            pygame.draw.circle(s, (255, 214, 92, 255), (kx, y), 8)
            for i in range(8):
                a = i * math.pi / 4; pygame.draw.line(s, (255, 214, 92, 255), (kx + math.cos(a) * 10, y + math.sin(a) * 10), (kx + math.cos(a) * 13, y + math.sin(a) * 13), 2)
        else:
            pygame.draw.circle(s, (236, 238, 255, 255), (kx, y), 10); pygame.draw.circle(s, (12, 10, 26, 255), (kx + 5, y - 3), 8)
        bx = ww - 34; pygame.draw.circle(s, (255, 255, 255, 46), (bx, y), 15)                      # watch the flight / stop it
        if touring: pygame.draw.rect(s, (255, 244, 232), (bx - 5, y - 5, 11, 11), border_radius=2)
        else: pygame.draw.polygon(s, (255, 244, 232), [(bx - 4, y - 7), (bx - 4, y + 7), (bx + 8, y)])
        if alpha > 0.02:
            txt = small.render(HINTS[hint], True, (255, 246, 238)); tw, th = txt.get_size()
            box = pygame.Surface((tw + 28, th + 14), pygame.SRCALPHA); pygame.draw.rect(box, (12, 10, 26, 160), box.get_rect(), border_radius=14); box.blit(txt, (14, 7))
            box.set_alpha(int(255 * alpha)); s.blit(box, ((ww - tw - 28) // 2, 14))
        if overlay["tex"] is None or overlay["tex"].size != (ww, wh): overlay["tex"] = ctx.texture((ww, wh), 4)
        overlay["tex"].write(pygame.image.tobytes(s, "RGBA")); overlay["key"] = key
    ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
    overlay["tex"].use(0); show["flip"].value = 1.0; quad.render(moderngl.TRIANGLE_STRIP); show["flip"].value = 0.0
    ctx.disable(moderngl.BLEND)


# ───────────────────────────── state ─────────────────────────────
clock = pygame.time.Clock()
seen, changed, next_check = stamp(), False, 0
t, paused, running = 0.0, False, True
wind = 0.0                           # time for everything that moves by itself
hour = goal_hour = valley.HOUR
touring, tour_end = True, INTRO      # the camera flies by itself until tour_end
near = 0.0                           # 0 = the flight, 1 = our own eyes
pos, eye, lift, goal_lift = [0.0, 0.0], 2.0, 0.0, 0.0        # where we are (x, z), height of the eyes, how high we fly above the ground
heading, turn, tilt = 0.0, 0.0, 0.0  # which way we go, and where the eyes look from there
speed, held, steps, wake = 0.0, 0.0, 0.0, 0.0
walk_to = None                       # a flower that was clicked: (x, z, how long we have been trying)
mouse, press, on_bar = (W // 2, H // 2), None, False       # press: (button, when)
hint, hint_age = "tour", 0.0
fov_now = valley.FOV


def size(): return pygame.display.get_surface().get_size()


def say(what):
    global hint, hint_age
    hint, hint_age = what, 0.0


def picture_pos(p):
    """window position -> -1..1 across the picture, y up"""
    ww, wh = size(); s = min(ww / 1080, wh / 1350)
    return (p[0] - ww / 2) / (540 * s), -(p[1] - wh / 2) / (675 * s)


def set_hour(x):
    global goal_hour
    x0, x1 = bar_x(size()[0]); goal_hour = max(0.0, min(23.98, (x - x0) / (x1 - x0) * 24))


def take_over():
    """the flight ends here: from now on we go where the mouse goes"""
    global touring, pos, eye, lift, goal_lift, heading, turn, tilt, speed, walk_to
    cam, tgt, _ = valley.camera_at(t); d = tgt - cam
    touring, walk_to, speed, turn = False, None, 0.0, 0.0
    pos = list(world.free_spot(float(cam[0]), float(cam[2]), 1.1)); heading = math.degrees(math.atan2(d[0], -d[2])); tilt = -4.0
    ground = world.floor(*pos); eye = float(cam[1]); lift = goal_lift = max(0.0, min(8.0, eye - ground - valley.EYE)) if t > 12 else 0.0
    say("free")


def start_tour():
    global touring, tour_end, t, walk_to
    touring, tour_end, t, walk_to = True, valley.DURATION, 0.0, None; say("tour")


def click(p):
    global walk_to
    x, y = picture_pos(p)
    if abs(x) <= 1 and abs(y) <= 1:
        what, q = world.click(x, y)
        if what == "ground": walk_to = [float(q[0]), float(q[2]), 0.0]


def handle(e):
    global running, paused, mouse, press, on_bar, goal_hour, goal_lift, walk_to
    ww, wh = size()
    if e.type == pygame.QUIT: running = False
    elif e.type == pygame.MOUSEMOTION:
        mouse = e.pos
        if on_bar: set_hour(e.pos[0])
    elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
        mouse = e.pos
        if e.pos[1] > wh - BAR:
            if e.button == 1 and e.pos[0] > ww - 54:
                if touring: take_over()
                else: start_tour()
            elif e.button == 1: on_bar = True; set_hour(e.pos[0])
        elif touring:
            if near <= 0.0: take_over()
        else: press = (e.button, pygame.time.get_ticks())
    elif e.type == pygame.MOUSEBUTTONUP and e.button in (1, 3):
        if press and press[0] == e.button:
            if e.button == 1 and pygame.time.get_ticks() - press[1] < 220: click(e.pos)
            press = None
        if e.button == 1: on_bar = False
    elif e.type == pygame.MOUSEWHEEL:
        n = e.precise_y or e.y
        if mouse[1] > wh - BAR: goal_hour = (goal_hour + n * 0.2) % 24
        elif not touring: goal_lift = max(0.0, min(70.0, goal_lift + n * (0.35 + goal_lift * 0.10)))
    elif e.type == pygame.KEYDOWN:
        if e.key == pygame.K_ESCAPE: running = False
        elif e.key == pygame.K_SPACE: paused = not paused; say("paused" if paused else "tour" if touring else "free")
        elif e.key == pygame.K_f: pygame.display.toggle_fullscreen()


def travel(dt):
    """one step of our own journey: steer, walk, float, fly"""
    global heading, turn, tilt, speed, held, steps, wake, pos, eye, lift, walk_to
    to = lambda rate: 1 - math.exp(-rate * dt)
    ww, wh = size(); keys = pygame.key.get_pressed(); down = lambda *ks: any(keys[k] for k in ks)
    resting = mouse[1] > wh - BAR or on_bar                                    # over the time bar the mouse does not steer
    mx = 0.0 if resting else max(-1.0, min(1.0, mouse[0] / ww * 2 - 1)); my = 0.5 if resting else max(0.0, min(1.0, mouse[1] / (wh - BAR)))
    pressed = press and pygame.time.get_ticks() - press[1] >= 220 and press[0]
    go = (1 if pressed == 1 or down(pygame.K_w, pygame.K_UP) else 0) - (1 if pressed == 3 or down(pygame.K_s, pygame.K_DOWN) else 0)
    side = down(pygame.K_d, pygame.K_RIGHT) - down(pygame.K_a, pygame.K_LEFT)
    if go or side: walk_to = None
    held = held + dt if go > 0 else 0.0
    # steering: while going, the mouse is a wheel; while standing, it is where the eyes look, and the edges keep turning
    bend = lambda v, free: math.copysign(max(0.0, abs(v) - free) / (1 - free), v)
    if go: heading += TURN * bend(mx, 0.12) * (1 if go > 0 else 0.6) * dt; look = mx * 14
    elif walk_to: look = 0.0
    else: heading += TURN * 0.9 * bend(mx, 0.72) * dt; look = mx * 55
    turn += (look - turn) * to(4.0)
    tilt += ((24 - 62 * my if lift < 6 else 14 - 62 * my) - tilt) * to(4.0) if not walk_to else (-16 - tilt) * to(3.0)
    pace = (RUN if held > 1.6 or down(pygame.K_LSHIFT, pygame.K_RSHIFT) else WALK) * (1 + lift * 0.09)
    face = heading + turn * (0.0 if walk_to else 1.0)
    if walk_to:
        dx, dz = walk_to[0] - pos[0], walk_to[1] - pos[1]; d = math.hypot(dx, dz); walk_to[2] += dt
        want = math.degrees(math.atan2(dx, -dz)); heading += ((want - heading + 180) % 360 - 180) * to(4.0); face = heading
        goal = pace * 1.4 * min(1.0, max(0.0, d - 1.3) / 2.5)
        if d < 1.5 or walk_to[2] > 20: walk_to = None
    else: goal = pace * go * (1.0 if go > 0 else 0.6)
    speed += (goal - speed) * to(3.5)
    a = math.radians(face); fx, fz, sx, sz = math.sin(a), -math.cos(a), math.cos(a), math.sin(a)
    old = pos; pos = list(world.free_spot(pos[0] + (fx * speed + sx * side * WALK) * dt, pos[1] + (fz * speed + sz * side * WALK) * dt, valley.EYE + lift))
    gone = math.hypot(pos[0] - old[0], pos[1] - old[1])
    if walk_to and walk_to[2] > 1.0 and gone < 0.15 * dt: walk_to = None          # something is in the way: this is close enough
    # height: follow the ground, bob a little with every step, rock gently on the water
    lift += (goal_lift - lift) * to(3.0); wet = world.on_water(*pos); low = max(0.0, 1 - lift / 1.5); steps += gone
    bob = low * (0.035 * math.sin(wind * 1.3) if wet else 0.035 * math.sin(steps * 3.4) * min(1.0, abs(speed) / 2))
    eye += (world.floor(*pos) + valley.EYE + lift + bob - eye) * to(7.0); eye = max(eye, world.floor(*pos) + 0.5)
    wake = wake + gone if wet and lift < 1.5 else 0.0
    if wake > 1.4: wake = 0.0; world.ripple(pos[0], pos[1])


# ───────────────────────────── the loop ─────────────────────────────
while running:
    for e in pygame.event.get(): handle(e)
    if pygame.time.get_ticks() >= next_check:
        next_check = pygame.time.get_ticks() + 400
        now = stamp()
        if now != seen: seen, changed = now, True      # wait until the file has stopped changing
        elif changed:
            changed = False; world = reload_world(world); clock.tick()
    dt = min(clock.tick(60) / 1000.0, 0.1)
    hint_age += dt
    gap = (goal_hour - hour + 12) % 24 - 12 if not on_bar else goal_hour - hour
    hour = (hour + gap * (1 - math.exp(-5.0 * dt))) % 24
    if not paused:
        wind += dt
        near = max(0.0, min(1.0, near + (-dt if touring else dt) / 2.2))
        if touring:
            if near <= 0.0: t += dt
            if t >= tour_end: t = tour_end; take_over()
        else: travel(dt)

    fov = valley.FOV + 7 * max(0.0, min(1.0, (abs(speed) - WALK) / 6)) * near
    fov_now += (fov - fov_now) * (1 - math.exp(-4 * dt))                      # running opens the view a little
    world.render(t, canvas_fbo, wind, fov=fov_now, hour=hour, walk=(pos[0], eye, pos[1], heading + turn, tilt, near) if near > 0 else None)

    ww, wh = size()
    s = min(ww / 1080, wh / 1350); vw, vh = int(1080 * s), int(1350 * s)
    ctx.screen.use(); ctx.screen.clear(0, 0, 0)
    ctx.viewport = ((ww - vw) // 2, (wh - vh) // 2, vw, vh)
    canvas.use(0); quad.render(moderngl.TRIANGLE_STRIP)
    ctx.viewport = (0, 0, ww, wh)
    draw_overlay(ww, wh, hint, 1.0 if paused else max(0.0, min(1.0, hint_age * 2, 11.0 - hint_age)))
    pygame.display.flip()

pygame.quit()
