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
    click a glowing lotus, a stone lantern or a season gate = go there
    top left corner        = read the Google Sheet again (also R)
    top right corner       = sound on / off (also M)
    move to the bottom     = time of day, and a round button to watch the whole flight again

Keys (not needed):  W A S D / arrows = fly    Shift = faster    R = read the sheet    M = sound    Space = pause    F = fullscreen    Esc = close

    python main.py --demo  = try it with made-up days (R lights the next lantern)

Live: save valley.py or a picture in assets/ and the open window updates itself, at the same moment.
"""
import array, datetime, glob, importlib, math, os, sys, time, traceback, types
import webbrowser
import pygame
import moderngl
import diary, models, story, valley
from sound import Sound

W, H = 600, 750          # window size (the world is drawn at 1080 x 1350 inside it)
INTRO = 6.4              # the opening flight hands over to you at this second of the journey
WALK, RUN = 4.2, 8.5     # metres per second
TURN = 80.0              # how fast you turn, in degrees per second
SHARP = 1.4              # pixels of the world for every pixel of the window; lower = faster
BAR = 58                 # height of the time bar, in pixels

pygame.mixer.pre_init(44100, -16, 2, 1024); pygame.init()
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
pygame.display.gl_set_attribute(pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG, True)
pygame.display.set_mode((W, H), pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE)
pygame.display.set_caption("Every Light Was Waiting For You  ·  @arpita_techai")

ctx = moderngl.create_context()
ctx.gc_mode = "auto"     # free the old world's GPU memory after a live reload
world = valley.Valley(ctx, 1080, 1350)

canvas = canvas_fbo = None


def fit():
    """draw the world only as large as the window needs it: a small window runs faster"""
    global canvas, canvas_fbo
    ww, wh = pygame.display.get_surface().get_size(); h = max(810, min(1350, int(1350 * min(ww / 1080, wh / 1350) * SHARP / 10) * 10)); w = h * 4 // 5
    if canvas is None or canvas.size != (w, h): canvas = ctx.texture((w, h), 3); canvas.filter = (moderngl.LINEAR, moderngl.LINEAR); canvas_fbo = ctx.framebuffer(color_attachments=[canvas])
    if (world.W, world.H) != (w, h): world.resize(w, h)


show = ctx.program(
    vertex_shader="#version 330\nin vec2 p; out vec2 uv; uniform float flip; void main(){ uv = p*0.5+0.5; if (flip > 0.5) uv.y = 1.0 - uv.y; gl_Position = vec4(p,0,1); }",
    fragment_shader="#version 330\nin vec2 uv; uniform sampler2D img; out vec4 f; void main(){ f = texture(img, uv); }")
quad = ctx.vertex_array(show, [(ctx.buffer(array.array('f', [-1, -1, 1, -1, -1, 1, 1, 1]).tobytes()), "2f", "p")])


# ───────────────────────────── live reload ─────────────────────────────
def stamp():
    """when valley.py and the pictures were last saved"""
    out = {}
    for f in [valley.__file__, story.__file__, models.__file__] + glob.glob(os.path.join(models.FOLDER, "*")) + glob.glob(os.path.join(valley.ASSETS, "*.png")):
        try: out[f] = os.stat(f).st_mtime_ns
        except OSError: pass
    return out


def reload_world(old):
    """build the world again from the saved files; keep the old one if there is a mistake in them"""
    global valley
    try:
        importlib.reload(models); importlib.reload(story); fresh = types.ModuleType("valley"); fresh.__file__ = valley.__file__     # a separate copy, so a mistake can't break the running one
        with open(valley.__file__, encoding="utf-8") as f: exec(compile(f.read(), valley.__file__, "exec"), fresh.__dict__)
        new = fresh.Valley(ctx, *canvas.size); new.story.set_save(save, old.story.season); new.story.dim = new.story.dim_goal = old.story.dim_goal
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
note_font = pygame.font.SysFont("georgia,timesnewroman,dejavuserif", 18)
HINTS = {"tour": "Дарвал удирдлага танд шилжинэ",
         "free": "Дарж барих: нисэх  ·  Гүйлгэх: дээш, доош  ·  Гэрэлтэй зүйл дээр дарах: очих",
         "reading": "Google Sheet уншиж байна…", "same": "Шинэ тэмдэглэл алга", "nolink": "Google Sheet холбогдоогүй байна (README-г үзнэ үү)",
         "error": "Google Sheet уншигдсангүй, сүүлийн хуулбарыг харуулж байна", "guide": "Эрвээхэйг дагаарай", "open": "Хөтөч дээр нээлээ", "loud": "Дуу нээлттэй", "mute": "Дуу хаалттай", "nosound": "Дууны төхөөрөмж олдсонгүй",
         "paused": "Зогссон  ·  Space: үргэлжлүүлэх"}
overlay = {"tex": None, "key": None}


def bar_x(ww): return 78, ww - 66


def sky_colour(h):
    for (a, ca), (b, cb) in zip(SKY_STOPS, SKY_STOPS[1:]):
        if a <= h <= b: return tuple(int(x + (y - x) * (h - a) / (b - a)) for x, y in zip(ca, cb))
    return SKY_STOPS[0][1]


def wrap(text, face, width, most=3):
    """break a note into lines that fit"""
    lines, now = [], ""
    for word in text.split():
        while face.size(word)[0] > width: word = word[:-1]
        if now and face.size(now + " " + word)[0] > width: lines.append(now); now = word
        else: now = (now + " " + word).strip()
    lines.append(now)
    if len(lines) > most: lines = lines[:most]; lines[-1] = lines[-1][:-1].rstrip(" .,") + "…"
    return lines


def tale(what):
    """the words that belong to a letter, a lantern or a wish: (small line, big line)"""
    kind, k = what; day = lambda d: f"{d:%Y-%m-%d}"
    if kind == "wish": _, text, note, _ = world.story.wishes[k]; return "Биелсэн хүсэл", text + (". " + note if note else "")
    if kind == "goal": _, text, part, note = world.story.goals[k]; return "Зорилго  ·  " + ("биелсэн" if part >= 1 else f"{part * 100:.0f}%"), text + (". " + note if note else "")
    if kind == "place": return places[k][0], (f"Цагаан дэнлүү: {world.story.chapters}. " if k == 0 else f"Ассан од: {world.story.works}. ") + ("Дахин дарвал сайт нээгдэнэ." if places[k][1] else "")
    if k in world.story.days: d, done, note, mood = world.story.days[k]; note = diary.plain(note); return day(d) + f"  ·  {k + 1} дэх өдөр", note or ("Энэ өдрийн дэнлүү ассан." if done else "Энэ өдрийн сэтгэл санааг тэмдэглэсэн.")
    d = datetime.date(diary.YEAR, world.story.season * 3 + 1, 1) + datetime.timedelta(days=k)
    return day(d) + f"  ·  {k + 1} дэх өдөр", "Энэ дэнлүү өдрөө хүлээж байна." if d >= datetime.date.today() else "Энэ дэнлүү асаагүй ч зам үргэлжилсээр байна."


def draw_story(s, ww, wh):
    """top left: where we are in the year.  Bottom: the note the fairy is reading"""
    if near > 0.5:
        text = f"{diary.YEAR}  •  {diary.ROMAN[world.story.season]} Улирал  •  {int(world.story.lit_goal.sum())}/{diary.LAMPS}"
        for c, o in (((10, 8, 24), 1), ((255, 244, 226), 0)): s.blit(font.render(text, True, c), (44 + o, 20 + o))
        s.blit(icon, (14, 14))
    if story_alpha > 0.02 and told:
        small_line, big = tale_text; w = min(ww - 48, 520); lines = wrap(big, note_font, w - 48); h = 46 + 26 * len(lines); shown = int(told_age * 45)
        box = pygame.Surface((w, h), pygame.SRCALPHA); pygame.draw.rect(box, (14, 10, 30, 178), box.get_rect(), border_radius=18); pygame.draw.rect(box, (255, 214, 150, 90), box.get_rect(), 1, border_radius=18)
        box.blit(small.render(small_line, True, (255, 206, 140)), (24, 12))
        for i, l in enumerate(lines): box.blit(note_font.render(l[:max(0, shown)], True, (255, 248, 238)), (24, 34 + 26 * i)); shown -= len(l)
        box.set_alpha(int(255 * story_alpha)); s.blit(box, ((ww - w) // 2, wh - BAR - 18 - h))


def toggle_sound():
    sound.toggle(); say("nosound" if not sound.on else "mute" if sound.muted else "loud")


def draw_speaker(s, ww):
    """the button in the top right corner: sound on / off"""
    x, y = ww - 32, 30; quiet = not sound.on or sound.muted; c = (255, 244, 226, 150 if quiet else 235)
    pygame.draw.circle(s, (12, 10, 26, 130), (x, y), 18)
    pygame.draw.polygon(s, c, [(x - 10, y - 4), (x - 6, y - 4), (x - 1, y - 9), (x - 1, y + 9), (x - 6, y + 4), (x - 10, y + 4)])
    if quiet: pygame.draw.line(s, c, (x + 4, y - 4), (x + 11, y + 4), 2); pygame.draw.line(s, c, (x + 11, y - 4), (x + 4, y + 4), 2)
    else:
        for r in (6, 11): pygame.draw.lines(s, c, False, [(x + 1 + r * math.cos(a / 10), y + r * math.sin(a / 10)) for a in range(-9, 10, 3)], 2)


def draw_overlay(ww, wh, hint, alpha):
    """what is written on the glass; painted again only when something on it has changed"""
    minutes = int(round(hour * 60)) % 1440
    key = (ww, wh, sound.on and not sound.muted, minutes if bar_alpha > 0.02 else 0, hint, int(alpha * 20), touring, int(bar_alpha * 20), near > 0.5, world.story.season, int(world.story.lit_goal.sum()), told, int(story_alpha * 20), min(int(told_age * 45), 400) if told else 0)
    if key != overlay["key"]:
        glass = pygame.Surface((ww, wh), pygame.SRCALPHA); draw_story(glass, ww, wh); draw_speaker(glass, ww); s = pygame.Surface((ww, wh), pygame.SRCALPHA); y = wh - BAR // 2; x0, x1 = bar_x(ww)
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
        s.set_alpha(int(255 * bar_alpha)); glass.blit(s, (0, 0)); s = glass
        if alpha > 0.02:
            txt = small.render(HINTS[hint], True, (255, 246, 238)); tw, th = txt.get_size()
            box = pygame.Surface((tw + 28, th + 14), pygame.SRCALPHA); pygame.draw.rect(box, (12, 10, 26, 160), box.get_rect(), border_radius=14); box.blit(txt, (14, 7))
            box.set_alpha(int(255 * alpha)); s.blit(box, ((ww - tw - 28) // 2, 52))
        if overlay["tex"] is None or overlay["tex"].size != (ww, wh): overlay["tex"] = ctx.texture((ww, wh), 4)
        overlay["tex"].write(pygame.image.tobytes(s, "RGBA")); overlay["key"] = key
    ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
    overlay["tex"].use(0); show["flip"].value = 1.0; quad.render(moderngl.TRIANGLE_STRIP); show["flip"].value = 0.0
    ctx.disable(moderngl.BLEND)


# ───────────────────────────── state ─────────────────────────────
DEMO = "--demo" in sys.argv
reader, sound = diary.Reader(), Sound()
save = diary.demo() if DEMO else diary.cached()
icon = pygame.transform.smoothscale(pygame.image.load(os.path.join(valley.ASSETS, "lantern.png")).convert_alpha(), (26, 26))
bar_alpha, story_alpha, told, told_age, tale_text = 1.0, 0.0, None, 0.0, ("", "")      # the time bar; the note on the screen
route, next_read, demo_days = [], 0.0, 34
places = diary.places()              # the garden and the observatory: (name, web page)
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


def now_season():
    """the season of today; before the year begins, the first one"""
    d = datetime.date.today(); last = save.last()
    if DEMO: return diary.season_of(last)
    return diary.season_of(d) if d.year == diary.YEAR else 0 if d.year < diary.YEAR else 3


def silence():
    """when nothing has been written for some days, the light of the valley slowly fades"""
    q = 0 if DEMO else save.quiet_days(datetime.date.today())
    world.story.dim_goal = 0.55 * valley.smooth(3, 14, q)


def read_sheet(asked=True):
    global demo_days, save, next_read
    next_read = time.monotonic() + 120
    if DEMO:
        if asked: demo_days += 1; demo_days += {5: 2, 6: 1}.get((demo_days - 1) % 7, 0); arrived(diary.demo(demo_days), True)
    elif diary.link() is None:
        if asked: say("nolink")
    else:
        if asked: say("reading")
        reader.asked = asked; reader.start()


def arrived(fresh, asked):
    """a new save file: light comes down on what is new, and the butterfly shows the way to it"""
    global save, told
    save = fresh; told = None
    lamps, letters = world.story.set_save(save, world.story.season, animate=True); silence()
    if lamps or letters: sound.play("light"); [sound.play(f"lantern{k % 5}") for k in lamps[-2:]]
    if lamps and not touring: world.story.send_guide((pos[0], eye, pos[1])); say("guide")
    elif asked and not letters: say("same")


def enter_season(s):
    if s != world.story.season: world.story.change_season(save, s, s); world.story.guide = None
    sound.play(f"gate{s}")


def set_hour(x):
    global goal_hour
    x0, x1 = bar_x(size()[0]); goal_hour = max(0.0, min(23.98, (x - x0) / (x1 - x0) * 24))


def take_over():
    """the flight ends here: from now on we go where the mouse goes"""
    global touring, pos, eye, lift, goal_lift, heading, turn, tilt, speed, walk_to
    cam, tgt, _ = valley.camera_at(t); d = tgt - cam
    touring, walk_to, speed, turn = False, None, 0.0, 0.0
    z = min(float(cam[2]), -58.0); pos = list(world.free_spot(float(cam[0]) if z == cam[2] else valley.rx(z), z, 1.1)); heading = math.degrees(math.atan2(d[0], -d[2])); tilt = -4.0
    ground = world.floor(*pos); eye = float(cam[1]); lift = goal_lift = max(0.0, min(8.0, eye - ground - valley.EYE)) if t > 12 else 0.6
    say("free")


def start_tour():
    global touring, tour_end, t, walk_to
    touring, tour_end, t, walk_to = True, valley.DURATION, 0.0, None; say("tour")


def click(p):
    global walk_to, goal_lift
    x, y = picture_pos(p)
    if abs(x) <= 1 and abs(y) <= 1:
        if told and told[0] == "place" and world.last and world.story.place_at(*world.ray(x, y)) == told[1] and places[told[1]][1]:
            webbrowser.open(places[told[1]][1]); say("open"); return
        way = world.story.pick(*world.ray(x, y)) if world.last else None
        if world.story.perch is not None: goal_lift = max(goal_lift, world.story.perch[1] - world.floor(*pos) - valley.EYE - 1.0) if world.story.perch[1] - world.floor(world.story.perch[0], world.story.perch[2]) > 3 else goal_lift
        if way: route[:] = way[1:]; walk_to = [*way[0], 0.0]; return
        route.clear(); what, q = world.click(x, y)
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
        if e.pos[1] < 56 and e.pos[0] > ww - 60: toggle_sound()
        elif e.pos[1] < 46 and e.pos[0] < 250 and not touring: read_sheet()
        elif e.pos[1] > wh - BAR:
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
        elif e.key == pygame.K_r: read_sheet()
        elif e.key == pygame.K_m: toggle_sound()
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
    if go or side: walk_to = None; route.clear(); world.story.perch = None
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
        goal = pace * 1.4 * min(1.0, max(0.0, d - (2.5 if world.story.perch is not None else 1.3)) / 2.5)
        if route: goal = pace * 1.4
        if d < (0.8 if route else world.story.stop if world.story.perch is not None else 1.5) or walk_to[2] > 30: walk_to = [*route.pop(0), 0.0] if route else None
    else: goal = pace * go * (1.0 if go > 0 else 0.6)
    speed += (goal - speed) * to(3.5)
    a = math.radians(face); fx, fz, sx, sz = math.sin(a), -math.cos(a), math.cos(a), math.sin(a)
    old = pos; pos = list(world.free_spot(pos[0] + (fx * speed + sx * side * WALK) * dt, pos[1] + (fz * speed + sz * side * WALK) * dt, valley.EYE + lift))
    gone = math.hypot(pos[0] - old[0], pos[1] - old[1])
    if lift < 2.5 and (gate := world.story.passed(old, pos)) is not None: enter_season(gate)
    if walk_to and walk_to[2] > 1.0 and gone < 0.15 * dt: walk_to = None; route.clear()          # something is in the way: this is close enough
    # height: follow the ground, bob a little with every step, rock gently on the water
    lift += (goal_lift - lift) * to(3.0); wet = world.on_water(*pos); low = max(0.0, 1 - lift / 1.5); steps += gone
    bob = low * (0.035 * math.sin(wind * 1.3) if wet else 0.035 * math.sin(steps * 3.4) * min(1.0, abs(speed) / 2))
    eye += (world.floor(*pos) + valley.EYE + lift + bob - eye) * to(7.0); eye = max(eye, world.floor(*pos) + 0.5)
    wake = wake + gone if wet and lift < 1.5 else 0.0
    if wake > 1.4: wake = 0.0; world.ripple(pos[0], pos[1])


def live(dt):
    """the fairy, the notes, the butterfly and the sheet"""
    global told, told_age, story_alpha, bar_alpha, tale_text
    to = lambda rate: 1 - math.exp(-rate * dt)
    if near > 0.6 and not touring:
        a, b = math.radians(heading + turn), math.radians(tilt)
        if world.story.update(dt, (pos[0], eye, pos[1]), (math.sin(a) * math.cos(b), math.sin(b), -math.cos(a) * math.cos(b))) == "found": sound.play("lamp")
        what = world.story.near()
    else: world.story.update(dt); what = None
    if what and what != told and story_alpha < 0.25:
        told, told_age, tale_text = what, 0.0, tale(what); sound.play("lamp" if what[0] in ("wish", "goal", "place") else f"{'lantern' if what[0] == 'lamp' else 'bell'}{what[1] % 5}")
    # the weather is the mood of the newest day; while the fairy reads a day, it is the mood of that day
    mood = save.mood(); day = world.story.days.get(told[1]) if told and told[0] in ("lamp", "letter") else None
    if day and day[3]: mood = day[3]
    world.story.weather_goal = {1: -1.0, 2: -0.6, 4: 0.5, 5: 1.0}.get(mood, 0.0); sound.rain(world.story.rain() * (0.12 if world.story.season == 3 else 1.0))
    told_age += dt; story_alpha += ((1.0 if what and what == told else 0.0) - story_alpha) * to(7.0)
    if story_alpha < 0.02 and not what: told = None
    bar_alpha += ((1.0 if on_bar or mouse[1] > size()[1] - BAR * 1.8 or (hint == "free" and hint_age < 6) else 0.0) - bar_alpha) * to(6.0)
    if time.monotonic() > next_read: read_sheet(asked=False)
    if got := reader.take():
        if got[0] == "ok": arrived(got[1], reader.asked)
        else:
            print("Google Sheet:", got[1], flush=True)
            if reader.asked: say("error")


world.story.set_save(save, now_season()); silence()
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

        live(dt)

    fov = valley.FOV + 7 * max(0.0, min(1.0, (abs(speed) - WALK) / 6)) * near
    fov_now += (fov - fov_now) * (1 - math.exp(-4 * dt))                      # running opens the view a little
    fit(); world.render(t, canvas_fbo, wind, fov=fov_now, hour=hour, walk=(pos[0], eye, pos[1], heading + turn, tilt, near) if near > 0 else None)

    ww, wh = size()
    s = min(ww / 1080, wh / 1350); vw, vh = int(1080 * s), int(1350 * s)
    ctx.screen.use(); ctx.screen.clear(0, 0, 0)
    ctx.viewport = ((ww - vw) // 2, (wh - vh) // 2, vw, vh)
    canvas.use(0); quad.render(moderngl.TRIANGLE_STRIP)
    ctx.viewport = (0, 0, ww, wh)
    draw_overlay(ww, wh, hint, 1.0 if paused else max(0.0, min(1.0, hint_age * 2, 11.0 - hint_age)))
    pygame.display.flip()

pygame.quit()
