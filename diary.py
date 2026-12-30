"""
The save file of the game: what was written in the Google Sheet «2027 Өөрийгөө туршиж үзэх жил».

sheet_link.txt  the address of your own Apps Script (see sheet_link.gs). Whoever has it can read the notes: keep it to yourself
save.json       the last copy that was read, so the valley also opens without internet
places.txt      the names and web pages of the garden and the observatory
They stay on this computer (.gitignore).
"""
import datetime as dt
import json, os, re, threading, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LINK, CACHE, PLACES = (os.path.join(HERE, f) for f in ("sheet_link.txt", "save.json", "places.txt"))
YEAR, LAMPS = 2027, 90
SEASONS = ["Англи хэл", "Нойр", "Арьс, үс", "Хооллолт"]
ROMAN = ["I", "II", "III", "IV"]


def season_of(d): return (d.month - 1) // 3


def day_of(d): return (d - dt.date(d.year, season_of(d) * 3 + 1, 1)).days          # 0 = the first day of the season


def number(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0


# words in a note that send the day to a place of its own.  A #зохиол note is also what the script of the sheet lets other people read
TAGS = {"story": "#зохиол", "code": "#код"}


def plain(note):
    """the note without its tags"""
    for tag in TAGS.values(): note = re.sub(re.escape(tag) + r"(?!\w)", "", note, flags=re.I)
    return " ".join(note.split())


class Save:
    """days: {date: (done, note, mood 1-5 or 0)}   wishes: [(text, done, note)]   goals: [(text, 0..1, note)]"""
    def __init__(self, days=None, wishes=None, goals=None):
        self.days, self.wishes, self.goals = days or {}, wishes or [], goals or []

    @classmethod
    def read(cls, raw):
        days = {}
        for d, done, note, *more in raw.get("days", []):
            mood = number(more[0]) if more else 0; mood = int(round(mood)) if 1 <= mood <= 5 else 0
            d = dt.date.fromisoformat(str(d)[:10])
            if d.year == YEAR and (done is True or str(note).strip() or mood): days[d] = (done is True, " ".join(str(note).split()), mood)
        return cls(days, [(str(w[0]).strip(), w[1] is True, " ".join(str(w[2]).split())) for w in raw.get("wishes", []) if str(w[0]).strip()],
                   [(str(g[0]).strip(), max(0.0, min(1.0, number(g[1]) / (100 if number(g[1]) > 1 else 1))), " ".join(str(g[2]).split())) for g in raw.get("goals", []) if str(g[0]).strip()])

    def mood(self):
        """how the newest day that has a score felt: 1-5, or 0 when there is none"""
        return next((self.days[d][2] for d in sorted(self.days, reverse=True) if self.days[d][2]), 0)

    def tagged(self, what):
        """the days of the whole year whose note has this tag"""
        return [d for d in sorted(self.days) if re.search(re.escape(TAGS[what]) + r"(?!\w)", self.days[d][1], re.I)]

    def raw(self):
        return {"days": [[d.isoformat(), *v] for d, v in sorted(self.days.items())], "wishes": [list(w) for w in self.wishes], "goals": [list(g) for g in self.goals]}

    def season(self, s):
        """{day of the season: (date, done, note)}"""
        return {day_of(d): (d, *v) for d, v in self.days.items() if season_of(d) == s}

    def lit(self, s): return sorted(k for k, v in self.season(s).items() if v[1] and k < LAMPS)

    def last(self):
        """the newest day with a tick or a note"""
        return max(self.days, default=None)

    def quiet_days(self, today):
        """how many days nothing has been written; 0 before the year begins"""
        start = dt.date(YEAR, 1, 1) - dt.timedelta(days=1)
        return max(0, (min(today, dt.date(YEAR, 12, 31)) - max(self.last() or start, start)).days)


def cached():
    try:
        with open(CACHE, encoding="utf-8") as f: return Save.read(json.load(f))
    except FileNotFoundError: return Save()
    except Exception as e: print("save.json уншигдсангүй:", e, flush=True); return Save()


def link():
    try:
        with open(LINK, encoding="utf-8") as f: u = f.read().strip()
    except OSError: return None
    return u if u.startswith("https://script.google.com/") else None


def places():
    """places.txt: the names and web pages of the garden and the observatory, one line each:   garden = My stories | https://..."""
    out = {"garden": ("Цагаан сарнайн цэцэрлэг", ""), "observatory": ("Одон орны цамхаг", "")}
    try:
        with open(PLACES, encoding="utf-8") as f: lines = f.read().splitlines()
    except OSError: lines = []
    for line in lines:
        key, _, rest = line.partition("="); name, _, page = rest.partition("|"); key, name, page = key.strip(), name.strip(), page.strip()
        if key in out: out[key] = (name or out[key][0], page if page.startswith("https://") else "")
    return [out["garden"], out["observatory"]]


def fetch():
    """read the sheet now; raises if it can not be read"""
    with urllib.request.urlopen(link(), timeout=20) as r: body = r.read(4_000_000).decode("utf-8")
    try: raw = json.loads(body)
    except ValueError: raise RuntimeError("хариу нь өгөгдөл биш байна: Apps Script-ийн «Who has access» тохиргоог шалгана уу") from None
    if not isinstance(raw, dict) or "days" not in raw: raise RuntimeError("хаягийн төгсгөл дэх түлхүүр (?k=...) дутуу эсвэл буруу байна")
    save = Save.read(raw)
    with open(CACHE + ".new", "w", encoding="utf-8") as f: json.dump(save.raw(), f, ensure_ascii=False, indent=1)
    os.replace(CACHE + ".new", CACHE)
    return save


class Reader:
    """reads the sheet in the background, so the valley never stops moving"""
    def __init__(self): self.busy, self.result = False, None

    def start(self):
        if self.busy: return
        self.busy = True

        def work():
            try: self.result = ("ok", fetch())
            except Exception as e: self.result = ("error", e)
            self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def take(self):
        r, self.result = self.result, None
        return r


def demo(n=34):
    """made-up days for trying the game: python main.py --demo.  Never saved."""
    notes = ["Жишээ: гэртээ харихдаа англиар 15 минут ярьсан.", "Жишээ: шинэ бүлгийн эхний хуудсыг бичсэн. #зохиол", "Жишээ: жижиг программ бичиж дуусгасан. #код"]
    days = {}
    for i in range(n):
        d = dt.date(YEAR, 1, 1) + dt.timedelta(days=i)
        if i % 7 not in (5, 6): days[d] = (True, notes[i % 3] if i % 2 == 0 else "", 1 if i % 6 == 2 and i < 30 else (4, 5, 3, 5)[i % 4])
    return Save(days, [("Жишээ хүсэл: далай харах", True, ""), ("Жишээ хүсэл: дуртай үнэртэй ус", True, ""), ("Жишээ хүсэл: биелээгүй", False, "")],
                [("Жишээ зорилго: биелсэн", 1.0, ""), ("Жишээ зорилго: талдаа орсон", 0.55, ""), ("Жишээ зорилго: бас биелсэн", 1.0, ""), ("Жишээ зорилго: дөнгөж эхэлсэн", 0.1, ""), ("Жишээ зорилго: ойртсон", 0.8, "")])
