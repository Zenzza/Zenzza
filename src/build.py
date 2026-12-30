"""Draws the pictures in assets and fills README.md and docs/index.html.

python src/build.py            draws everything again
python src/build.py --fetch    reads the contributions and commits from GitHub first; the workflow does this every day

The typeface is Schibsted Grotesk, under the SIL Open Font License 1.1.
"""
import base64
import json
import os
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from math import cos, radians, sin
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SRC = Path(__file__).parent
ROOT = SRC.parent
PAGE = "https://zenzza.github.io/Zenzza/"
COBALT, PAPER, INK, SKY, TOMATO = "#0047ab", "#f5f4f0", "#111111", "#a9c2f5", "#ff5136"


def data_uri(name, mime):
    return f"data:{mime};base64," + base64.b64encode((SRC / name).read_bytes()).decode()


FACE = f"@font-face{{font-family:S;font-weight:400 900;src:url({data_uri('schibsted.woff2', 'font/woff2')})}}"
FONT = (
    FACE + "text{font-family:S,system-ui,sans-serif;font-weight:800;letter-spacing:-.035em}"
)
STILL = "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"


def svg(name, w, h, title, css, body):
    text = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{title}</title><style>{css}{STILL}</style>{body}</svg>"
    )
    (ROOT / "assets" / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"{name:22}{len(text) // 1024:5} KB")


def n(value):
    return f"{value:.1f}".rstrip("0").rstrip(".")


def path(points):
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in points) + "z"


class View:
    """Orthographic camera. x goes right, y up, z towards the viewer."""

    def __init__(self, yaw, pitch, ox, oy, scale=1):
        self.cy, self.sy = cos(radians(yaw)), sin(radians(yaw))
        self.cp, self.sp = cos(radians(pitch)), sin(radians(pitch))
        self.ox, self.oy, self.k = ox, oy, scale

    def at(self, x, y, z):
        depth = -x * self.sy + z * self.cy
        return self.ox + self.k * (x * self.cy + z * self.sy), self.oy + self.k * (depth * self.sp - y * self.cp)


# ---------------------------------------------------------------- hero


def hero():
    """The lanyard is a film of the three.js one in the porto repository, one picture under the other."""
    w, h, left, wide = 846, 460, 516, 330
    film = json.loads((SRC / "lanyard/times.json").read_text())
    pictures = "".join(
        f'<image href="{data_uri(f"lanyard/{i:03}.webp", "image/webp")}" y="{i * h}" width="{wide}" height="{h}"/>' for i in range(len(film["at"]))
    )
    steps = "".join(f"{at}%{{transform:translateY({-i * h}px)}}" for i, at in enumerate(film["at"]))
    css = FONT + (
        f"@keyframes film{{{steps}}}.film{{animation:film {film['seconds']}s step-end infinite}}"
        "@keyframes blink{0%,to{opacity:.55}50%{opacity:.1}}"
        ".b1{animation:blink 7s ease-in-out infinite}.b2{animation:blink 9s ease-in-out -4s infinite}.b3{animation:blink 11s ease-in-out -7s infinite}"
    )
    inner = re.search(r"<svg[^>]*>(.*)</svg>", (SRC / "pattern.svg").read_text(encoding="utf-8"), re.S)[1]
    inner = re.sub(r"<!--.*?-->", "", inner, flags=re.S)
    for number, size in enumerate(("tiny", "middle", "large"), 1):
        inner = inner.replace(f'<path fill="url(#{size})"', f'<path class="b{number}" fill="url(#{size})"')
    logo = re.search(r'<path d="([^"]+)"', (SRC / "icon.svg").read_text(encoding="utf-8"))[1]
    body = f"""<rect width="{w}" height="{h}" fill="{COBALT}"/>
<svg width="{w}" height="{h}" viewBox="240 60 {w} {h}" fill="#3f78cc" opacity=".55">{inner}</svg>
<path fill="{INK}" d="M34 0h76v56H34z"/><path fill="{PAPER}" d="M34 56h76l-5 18H39z"/>
<path fill="{PAPER}" transform="translate(45 12) scale(.118)" d="{logo}"/>
<g fill="{PAPER}"><text x="28" y="222" font-size="138">Jordi</text><text x="28" y="347" font-size="138">Venzen</text>
<text x="34" y="414" font-size="31" style="letter-spacing:-.02em;font-weight:700">I build web apps with Next.js</text></g>
<svg x="{left}" width="{wide}" height="{h}"><g class="film">{pictures}</g></svg>"""
    svg("hero.svg", w, h, "Jordi Venzen. I build web apps with Next.js.", css, body)


# ---------------------------------------------------------------- work

# Label, name, repository, two lines about it, technologies.
WORK = (
    ("Campus portal", "HIMASI Portal", "himasiv2", ("News, voting, letters and attendance for", "my campus student association."), ("Next.js", "TypeScript", "Supabase")),
    ("Design tool", "zmock-up", "zmock-up", ("Drop in one design and get twelve 3D", "mockups, all in the browser."), ("Next.js", "TypeScript", "Tailwind CSS")),
    ("Portfolio", "Portfolio Site", "porto", ("My own site, with a 3D lanyard you can", "pull around."), ("Next.js", "TypeScript", "three.js")),
    ("Coursework", "Online Store", "2422500054-PWB-SI5J-2627", ("Cart, orders, payment, shipping and an", "admin panel."), ("PHP", "CodeIgniter", "MySQL")),
    ("Coursework", "Course Registration", "2422500054-PBF-SI5J-2627", ("Sign-up, payment history, receipts and", "reports."), ("PHP", "CodeIgniter", "MySQL")),
    ("Coursework", "Student Records", "PBOL_2422500054", ("Courses, enrolment and grades, run from", "the terminal."), ("Python", "MySQL")),
)
LABELS = {"Campus portal": (TOMATO, "#b93420", INK), "Design tool": (COBALT, "#002e70", PAPER), "Portfolio": (COBALT, "#002e70", PAPER), "Coursework": (SKY, "#7391cf", INK)}
# Text widths at 15px, measured in a browser. A new label or technology needs its width here.
WIDTH = {
    "Campus portal": 109, "Design tool": 82, "Portfolio": 64, "Coursework": 91, "Next.js": 51, "TypeScript": 80, "Supabase": 72,
    "Tailwind CSS": 95, "three.js": 55, "PHP": 31, "CodeIgniter": 86, "MySQL": 52, "Python": 52,
}  # fmt: skip


# Windows in which half a README column is too narrow for the full card. From 768px on, GitHub puts the sidebar beside it.
NARROW = "(max-width: 640px), (min-width: 768px) and (max-width: 940px)"


def tag(label):
    face, lip, ink = LABELS[label]
    w = WIDTH[label] + 24
    return (
        f'<path fill="{face}" d="M22 0h{w}v32H22z"/><path fill="{lip}" d="M22 32h{w}l-4 8H26z"/>'
        f'<text x="34" y="21.5" font-size="15" fill="{ink}" style="font-weight:700;letter-spacing:0">{label}</text>'
    )


def chips(tools, y, room):
    out, x = "", 22
    for tool in tools:
        w = WIDTH[tool] + 22
        if x + w > 22 + room:
            x, y = 22, y + 38
        out += f'<path fill="#2d2d2f" d="M{x} {y}h{w}v30h-{w}z"/><text x="{x + 11}" y="{y + 20.5}" font-size="15" fill="{PAPER}" style="font-weight:600;letter-spacing:0">{tool}</text>'
        x += w + 8
    return out


def card(number, label, name, repo, about, tools):
    w, h = 405, 246
    frame = '<rect x=".75" y=".75" width="{}" height="{}" fill="{}" stroke="#3d3d40" stroke-width="1.5"/>'
    arrow = f'<path d="M{w - 40} 37l16-16M{w - 37} 21h13v13" fill="none" stroke="{PAPER}" stroke-width="3"/>'
    lines = "".join(f'<text x="22" y="{y}" font-size="18" fill="#d3d1ca" style="font-weight:400;letter-spacing:0">{line}</text>' for y, line in zip((146, 170), about))
    body = (
        f"{frame.format(w - 1.5, h - 1.5, INK)}{tag(label)}{arrow}"
        f'<text x="21" y="86" font-size="32" fill="{PAPER}" style="letter-spacing:-.03em">{name}</text>'
        f'<text x="22" y="112" font-size="15" fill="{SKY}" style="font-weight:600;letter-spacing:0">Zenzza/{repo}</text>{lines}{chips(tools, 194, w - 44)}'
    )
    words = f"{name}: {' '.join(about)} {', '.join(tools)}."
    svg(f"work-{number}.svg", w, h + 5, words, FONT, body)  # the empty 5px keeps the rows apart

    # The narrow one says less, in larger type.
    h, zoom = 380, 1.9
    title = "".join(f'<text x="22" y="{y}" font-size="56" fill="{PAPER}" style="letter-spacing:-.035em">{word}</text>' for y, word in zip((138, 192), name.split()))
    body = (
        f'{frame.format(w - 1.5, h - 1.5, INK)}<g transform="translate(-18) scale({zoom})">{tag(label)}{chips(tools, 118, (w - 44) / zoom)}</g>'
        f'<g transform="translate(-228) scale(1.6)">{arrow}</g>{title}'
    )
    svg(f"work-{number}-small.svg", w, h + 11, words, FONT, body)
    return (
        f'<a href="https://github.com/Zenzza/{repo}"><picture><source media="{NARROW}" srcset="assets/work-{number}-small.svg">'
        f'<img src="assets/work-{number}.svg" width="49%" alt="{words}"></picture></a>'
    )


def work():
    cards = "\n".join(card(i, *item) for i, item in enumerate(WORK, 1))
    fill("README.md", "<!-- WORK -->", "<!-- /WORK -->", f"\n{cards}\n")


# ---------------------------------------------------------------- contributions

RAMP = {1: "#4d86df", 2: "#86adf0", 3: "#bcd0f8", 4: PAPER}


def block(view, x, z, tall, colour, size=0.84):
    """The three sides of a block that show when the camera looks from the front left."""
    left = [view.at(x, tall, z), view.at(x, tall, z + size), view.at(x, 0, z + size), view.at(x, 0, z)]
    front = [view.at(x, tall, z + size), view.at(x + size, tall, z + size), view.at(x + size, 0, z + size), view.at(x, 0, z + size)]
    return "".join(f'<path fill="{shade(colour, k)}" d="{path(side)}"/>' for k, side in ((0.84, left), (0.66, front), (1, tile(view, x, z, tall, size))))


def tile(view, x, z, y=0.0, size=0.84):
    return [view.at(x, y, z), view.at(x + size, y, z), view.at(x + size, y, z + size), view.at(x, y, z + size)]


def fill(name, start, end, text):
    """Replaces what stands between two markers in a page."""
    page = (ROOT / name).read_text(encoding="utf-8")
    head, rest = page.split(start, 1)
    (ROOT / name).write_text(head + start + text + end + rest.split(end, 1)[1], encoding="utf-8", newline="\n")


def listing(path):
    """Every item of a list in GitHub's REST API."""
    token = os.environ.get("GITHUB_TOKEN")  # without one, GitHub allows 60 requests an hour
    items, page = [], 1
    while True:
        address = f"https://api.github.com{path}&per_page=100&page={page}"
        with urlopen(Request(address, headers={"Authorization": f"Bearer {token}"} if token else {}), timeout=30) as reply:
            part = json.load(reply)
        items += part
        if len(part) < 100:
            return items
        page += 1


def local_day(moment):
    """The day in Pangkalpinang, UTC+7."""
    return datetime.fromisoformat(moment.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=7))).date().isoformat()


def read_activity(since):
    """Commits, pull requests and new repositories since a day, from my public repositories."""
    found = {"commits": [], "pulls": [], "repos": []}
    for repo in listing("/users/Zenzza/repos?type=owner"):
        name, created = repo["name"], local_day(repo["created_at"])
        if repo["fork"] or repo["private"]:
            continue
        if created >= since:
            found["repos"].append([name, created])
        try:
            commits = listing(f"/repos/Zenzza/{name}/commits?author=Zenzza&since={since}T00:00:00%2B07:00")
        except HTTPError as error:
            if error.code != 409:  # an empty repository
                raise
            continue
        found["commits"] += [[name, local_day(c["commit"]["author"]["date"])] for c in commits]
        for pull in listing(f"/repos/Zenzza/{name}/pulls?state=all"):
            opened, merged = local_day(pull["created_at"]), pull["merged_at"] and local_day(pull["merged_at"])
            if pull["user"]["login"] == "Zenzza" and opened >= since:
                found["pulls"].append([name, pull["number"], pull["title"], opened, merged])
    return found


def carry_on(stored, dates, activity):
    """The calendar of a private profile. GitHub shows it empty, so the days it gave before stay and later ones are counted here."""
    given = {d["date"]: d for d in stored if "own" not in d}
    last = max(given, default="")
    counts = Counter([day for _, day in activity["commits"]] + [p[3] for p in activity["pulls"]] + [day for _, day in activity["repos"]])
    best = max([d["count"] for d in given.values()] + [counts[day] for day in dates] + [1])
    days = []
    for day in dates:
        counted = {"date": day, "count": counts[day], "level": -(-4 * counts[day] // best), "own": 1}
        if day > last:
            days.append(counted)
        elif day in given:
            # The last day GitHub gave was not over yet.
            more = day == last and counts[day] > given[day]["count"]
            days.append({**given[day], "count": counts[day], "level": counted["level"]} if more else given[day])
    return days


def fetch():
    """Saves the contribution calendar as contrib.json and the work in public repositories as activity.json."""
    with urlopen("https://github.com/users/Zenzza/contributions", timeout=30) as reply:
        page = reply.read().decode()
    cells = re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="([^"]+)" data-level="(\d)"', page)
    tips = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>\s*(No|[\d,]+) contribution', page))
    days = [{"date": day, "count": int(tips[key].replace("No", "0").replace(",", "")), "level": int(level)} for day, key, level in sorted(cells)]
    if len(days) < 360:
        sys.exit(f"GitHub's calendar gave {len(days)} days. Its markup may have changed; nothing was written.")
    activity = read_activity(days[0]["date"])
    if not any(d["count"] for d in days):
        days = carry_on(json.loads((SRC / "contrib.json").read_text()), [d["date"] for d in days], activity)
    (SRC / "activity.json").write_text(json.dumps(activity), encoding="utf-8")
    (SRC / "contrib.json").write_text(json.dumps(days), encoding="utf-8")


def last_months(days):
    """The days of the last twelve calendar months, by month."""
    months = {}
    for d in days:
        months.setdefault(d["date"][:7], []).append(d)
    return dict(list(months.items())[-12:])


def month_key(number, name, days, best):
    """One key of the year: a month as blocks, all twelve on the same height scale."""
    view = View(36, 34, 100, 128, 19)
    first = date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7
    weeks = (lead + len(days) + 6) // 7
    cells = [((i + lead) // 7 - weeks / 2, (i + lead) % 7 - 3.5, d) for i, d in enumerate(days)]
    ground = "".join(path(tile(view, x, z)) for x, z, _ in cells)
    blocks = "".join(
        block(view, x, z, 0.4 + d["count"] * 3.2 / max(best["count"], 16), TOMATO if d is best else RAMP[d["level"]])
        for x, z, d in sorted((c for c in cells if c[2]["count"]), key=lambda c: c[1] - c[0])
    )
    total = sum(d["count"] for d in days)
    css = (
        f"@font-face{{font-family:S;font-weight:400 900;src:url({data_uri('months.woff2', 'font/woff2')})}}"
        f"text{{font-family:S,system-ui,sans-serif;font-weight:800;letter-spacing:-.03em;font-size:32px;fill:{PAPER}}}"
        "@keyframes hop{0%,7%,to{transform:none}3%{transform:translateY(-9px)}}"
        f".hop{{animation:hop 12s ease-in-out {number * 0.28:.2f}s infinite}}"
    )
    body = (
        f'<path fill="{COBALT}" d="M0 0h200v184H0z"/><path fill="#002e70" d="M0 184h200l-8 16H8z"/>'
        f'<path fill="#0a3d8c" d="{ground}"/><g class="hop">{blocks}</g>'
        f'<text x="13" y="36">{first:%b}</text><text x="187" y="36" text-anchor="end">{total}</text>'
    )
    svg(f"month-{number:02}.svg", 200, 200, f"{first:%B %Y}: {total} contributions", css, body)
    active = sum(d["count"] > 0 for d in days)
    return name, f"{first:%B}: {total} contribution{'s' * (total != 1)} on {active} day{'s' * (active != 1)}"


LEFT_OUT = {"DPW-dasar", "REKWEB-wordpress"}  # old coursework
NAMES = {repo: name for _, name, repo, *_ in WORK} | {"Zenzza": "This profile"}


def history(activity):
    """The work of each day in public repositories: commits by repository, merged pull requests, new repositories."""
    days = {}
    for (repo, day), count in Counter(map(tuple, activity["commits"])).items():
        days.setdefault(day, []).append(("commits", repo, count))
    for repo, number, title, _, merged in sorted(activity["pulls"], key=lambda p: p[1]):
        if merged:
            days.setdefault(merged, []).append(("merged", repo, number, " ".join(title.split())))
    for repo, day in activity["repos"]:
        days.setdefault(day, []).append(("repos", repo))
    return {
        day: {
            "commits": [list(rest) for kind, *rest in done if kind == "commits" and rest[0] not in LEFT_OUT],
            "merged": [list(rest) for kind, *rest in done if kind == "merged" and rest[0] not in LEFT_OUT],
            "repos": [repo for kind, repo, *_ in done if kind == "repos" and repo not in LEFT_OUT],
        }
        for day, done in sorted(days.items())
    }


def year(days, work_by_day):
    months = last_months(days)
    days = [d for month in months.values() for d in month]
    best = max(days, key=lambda d: d["count"])
    keys = [month_key(i, name, month, best) for i, (name, month) in enumerate(months.items(), 1)]
    rows = [[d["date"], d["count"], d["level"]] for d in days]
    fill("docs/index.html", "/* FONT */", "/* /FONT */", FACE)
    fill("docs/index.html", "/* DAYS */", "/* /DAYS */", f"const DAYS = {json.dumps(rows, separators=(',', ':'))};")
    script = json.dumps(work_by_day, separators=(",", ":")).replace("<", "\\u003c")  # a title must not end the script
    fill("docs/index.html", "/* HISTORY */", "/* /HISTORY */", f"const NAMES = {json.dumps(NAMES)}, HISTORY = {script};")
    links = "\n".join(
        f'<a href="{PAGE}#{name}" title="{tip}"><img src="assets/month-{i:02}.svg" width="23%" alt="{tip}"></a>' for i, (name, tip) in enumerate(keys, 1)
    )
    fill("README.md", "<!-- YEAR -->", "<!-- /YEAR -->", f"\n{links}\n")


def short(text, room):
    return text if len(text) <= room else text[: room - 3].rstrip() + "..."


def film(days, work_by_day):
    """The year as it grew, with the work of each month under it. It opens from the play button in README.md."""
    w, h, hold = 846, 580, 5
    months = last_months(days)
    days = [d for month in months.values() for d in month]
    best = max(days, key=lambda d: d["count"])
    view = View(24, 34, 423, 318, 14.4)
    lead = (date.fromisoformat(days[0]["date"]).weekday() + 1) % 7
    weeks = (lead + len(days) + 6) // 7
    place = {d["date"]: ((i + lead) // 7 - weeks / 2, (i + lead) % 7 - 3.5) for i, d in enumerate(days)}

    # When each month starts and each block rises, in seconds. A busy month takes longer.
    clock, begins, rises = 0.4, [], {}
    for month in months.values():
        long = 1.1 + 0.13 * sum(d["count"] > 0 for d in month)
        begins.append(clock)
        rises |= {d["date"]: clock + long * i / len(month) for i, d in enumerate(month) if d["count"]}
        clock += long
    whole = clock + hold
    at = lambda seconds: f"{100 * seconds / whole:.2f}%"

    ground = "".join(path(tile(view, x, z)) for x, z in place.values())
    blocks, css, total, sums = "", "", 0, [(0, 0)]
    for d in sorted((d for d in days if d["count"]), key=lambda d: (-place[d["date"]][0], place[d["date"]][1])):
        begin, name = rises[d["date"]], "d" + d["date"][5:].replace("-", "")
        css += f"@keyframes {name}{{0%,{at(begin)}{{transform:scaleY(0)}}{at(begin + 0.45)},to{{transform:none}}}}"
        shape = block(view, *place[d["date"]], 0.5 + d["count"] * 8 / max(best["count"], 16), TOMATO if d is best else RAMP[d["level"]])
        blocks += f'<g class="d" style="animation-name:{name}">{shape}</g>'
    for d in days:
        if d["count"]:
            total += d["count"]
            sums.append((rises[d["date"]], total))
    counter = "".join(f'<text x="0" y="{i * 120 + 92}" font-size="110" fill="{PAPER}">{value}</text>' for i, (_, value) in enumerate(sums))
    css += "@keyframes n{" + "".join(f"{at(begin)}{{transform:translateY({-i * 120}px)}}" for i, (begin, _) in enumerate(sums)) + "}"

    captions, told = "", []
    for i, (key, month) in enumerate(months.items()):
        done = [work_by_day[d["date"]] for d in month if d["date"] in work_by_day]
        ranking = Counter()
        for day in done:
            ranking.update(dict(day["commits"]))
        lines = []
        if ranking:
            count, (top, _) = sum(ranking.values()), ranking.most_common(1)[0]
            lines.append(f"{count} public commit{'s' * (count != 1)}, " + ("all in " if len(ranking) == 1 else "most in ") + NAMES.get(top, short(top, 24)))
        merged, made = [pull for day in done for pull in day["merged"]], [repo for day in done for repo in day["repos"]]
        if merged:
            lines.append(f"{len(merged)} merged: {short(merged[-1][2], 40)}")
        elif made:
            lines.append(f"New repo{'s' * (len(made) > 1)}: {short(', '.join(NAMES.get(repo, repo) for repo in made), 42)}")
        name = f"{date.fromisoformat(key + '-01'):%B %Y}"
        captions += f'<text x="0" y="{i * 130 + 34}" font-size="38" fill="{PAPER}">{name}</text>' + "".join(
            f'<text x="0" y="{i * 130 + y}" font-size="28" fill="#d9e4f8" style="font-weight:600;letter-spacing:-.015em">{escape(line)}</text>' for y, line in zip((74, 110), lines)
        )
        told.append(f"{name} {sum(d['count'] for d in month)}")
    css += "@keyframes m{" + "".join(f"{at(0 if i == 0 else begin)}{{transform:translateY({-i * 130}px)}}" for i, begin in enumerate(begins)) + "}"
    css += "@keyframes t{" + "".join(f"{at(begin)}{{transform:scaleX({i / len(months):.4f})}}" for i, begin in enumerate(begins + [clock])) + "to{transform:none}}"
    # Without the animation, every part stands where the film ends.
    css = FONT + css + (
        f".d,.n,.m,.t{{animation:{whole:.2f}s infinite}}.d{{transform-box:fill-box;transform-origin:50% 100%;animation-timing-function:cubic-bezier(.2,.8,.3,1)}}"
        f".n{{animation-name:n;transform:translateY({-(len(sums) - 1) * 120}px)}}.m{{animation-name:m;transform:translateY({-(len(months) - 1) * 130}px)}}.n,.m{{animation-timing-function:step-end}}"
        ".t{animation-name:t;animation-timing-function:linear}"
        # A browser runs the clock from the moment the file loads, also while it is folded away. --go is set in the first
        # frame somebody sees, and the film waits for it. Browsers without style queries play it from the load.
        "@keyframes go{to{--go:1}}@media(prefers-reduced-motion:no-preference){svg{animation:go .01s step-end forwards}"
        "@container not style(--go:1){.d,.n,.m,.t{animation:none!important}}}"
    )
    body = (
        f'<rect width="{w}" height="{h}" fill="{COBALT}"/><path fill="#0a3d8c" d="{ground}"/>{blocks}'
        f'<svg x="34" y="22" width="400" height="118"><g class="n">{counter}</g></svg><text x="38" y="168" font-size="28" fill="#d9e4f8" style="font-weight:600;letter-spacing:-.015em">contributions</text>'
        f'<svg x="38" y="444" width="780" height="124"><g class="m">{captions}</g></svg>'
        f'<path fill="#002e70" d="M0 572h{w}v8H0z"/><path class="t" fill="{TOMATO}" d="M0 572h{w}v8H0z"/>'
    )
    words = f"The year as it grew, {total} contributions: {', '.join(told)}."
    svg("film.svg", w, h, words, css, body)
    fill(
        "README.md", "<!-- PLAY -->", "<!-- /PLAY -->",
        '\n<details>\n<summary><picture><img src="assets/link-play.svg" height="38" alt="Play my year"></picture></summary>\n<br>\n'
        f'<picture><img src="assets/film.svg" width="100%" alt="{words}"></picture>\n'
        f'<p>To pause it, drag through time and see the work of each day, <a href="{PAGE}#play">open the 3D player</a>.</p>\n</details>\n',
    )  # fmt: skip


# Repositories that use each one, read from their package.json, composer.json and source. Forks and the WordPress install are left out.
STACK = (("Next.js", 4), ("TypeScript", 4), ("Tailwind CSS", 4), ("PHP", 4), ("CodeIgniter", 2), ("Python", 2))


def stats(days):
    w, h = 846, 372
    total, active, run, longest = sum(d["count"] for d in days), 0, 0, 0
    for d in days:
        run = run + 1 if d["count"] else 0
        active, longest = active + (d["count"] > 0), max(longest, run)
    view = View(30, 32, 0, 0, 30)
    rows = ""
    for i, (name, count) in enumerate(STACK):
        y = 104 + i * 48
        rows += f'<text x="428" y="{y}" font-size="28" fill="{INK}" style="font-weight:700;letter-spacing:-.02em">{name}</text>'
        cubes = "".join(f'<g transform="translate({644 + k * 42} {y - 3})">{block(view, -0.42, -0.42, 0.62, COBALT)}</g>' for k in range(count))
        rows += f'<g class="hop" style="animation-delay:{i * 0.22:.2f}s">{cubes}</g>'
    facts = "".join(
        f'<text x="36" y="{y}" font-size="28" fill="{INK}" style="font-weight:500;letter-spacing:-.02em"><tspan style="font-weight:800">{value}</tspan> {label}</text>'
        for y, value, label in ((244, active, "active days"), (288, longest, "days in a row at most"), (332, max(d["count"] for d in days), "on the busiest day"))
    )
    css = FONT + "@keyframes hop{0%,8%,to{transform:none}3.5%{transform:translateY(-9px)}}.hop{animation:hop 12s ease-in-out infinite}"
    body = (
        f'<rect width="{w}" height="{h}" fill="{PAPER}"/><text x="31" y="126" font-size="124" fill="{INK}">{total}</text>'
        f'<text x="36" y="172" font-size="28" fill="{INK}" style="font-weight:700;letter-spacing:-.02em">contributions in a year</text>{facts}'
        f'<text x="428" y="52" font-size="28" fill="#4a4945" style="font-weight:500;letter-spacing:-.02em">One block, one of my 10 repos</text>{rows}'
    )
    listed = ", ".join(f"{name} in {count}" for name, count in STACK)
    words = f"{total} contributions in a year on {active} days, {longest} days in a row at most. My 10 repositories, without forks and a WordPress install: {listed}."
    svg("stats.svg", w, h, words, css, body)
    fill("README.md", "<!-- STATS -->", "<!-- /STATS -->", f'\n<img src="assets/stats.svg" width="100%" alt="{words}">\n')


def latest(activity):
    """The 30 days up to my last commit, so a new month or a quiet one never leaves it empty."""
    commits, pulls, repos = ([item for item in activity[kind] if item[0] not in LEFT_OUT] for kind in ("commits", "pulls", "repos"))
    end = date.fromisoformat(max(day for _, day in commits))
    start = end - timedelta(29)
    inside = lambda day: bool(day) and start.isoformat() <= day <= end.isoformat()
    ranking = Counter(name for name, day in commits if inside(day)).most_common()
    merged = sorted((p for p in pulls if inside(p[4])), key=lambda p: (p[4], p[1]), reverse=True)
    made = sum(inside(day) for _, day in repos)
    total = sum(count for _, count in ranking)
    rows = [(NAMES.get(repo, repo if len(repo) < 20 else repo[:18] + "..."), count) for repo, count in ranking]
    if len(rows) > 6:
        rows[5:] = [(f"{len(rows) - 5} other repos", sum(count for _, count in rows[5:]))]

    w, h = 846, 392 + 46 * len(rows)
    small = 'font-size="28" style="font-weight:{};letter-spacing:-.02em"'
    said = ((31, total, "commit"), (262, len(merged), "merged pull request"), (598, made, "new repo"))
    numbers = "".join(
        f'<text x="{x}" y="146" font-size="100" fill="{INK}">{value}</text><text x="{x + 4}" y="188" {small.format(700)} fill="{INK}">{what}{"s" * (value != 1)}</text>'
        for x, value, what in said
    )
    bars = ""
    for i, (name, count) in enumerate(rows):
        y, long = 258 + i * 46, max(6, round(400 * count / max(c for _, c in rows)))
        bars += (
            f'<text x="35" y="{y}" {small.format(700)} fill="{INK}">{name}</text><g class="hop" style="animation-delay:{i * 0.22:.2f}s">'
            f'<path fill="{COBALT}" d="M340 {y - 21}h{long}v20H340z"/><path fill="#002e70" d="M340 {y - 1}h{long}v6H340z"/></g>'
            f'<text x="{352 + long}" y="{y}" {small.format(800)} fill="{INK}">{count}</text>'
        )
    # The whole year, in the same public repositories.
    share = round(100 * len(commits) / (len(commits) + len(pulls)))
    y, cut = h - 88, round(776 * share / 100)
    mix = (
        f'<text x="35" y="{y - 20}" {small.format(500)} fill="#4a4945">My whole year in public repos</text>'
        f'<path fill="{COBALT}" d="M35 {y}h{cut - 2}v22H35z"/><path fill="#002e70" d="M35 {y + 22}h{cut - 2}v6H35z"/>'
        f'<path fill="{TOMATO}" d="M{35 + cut + 2} {y}H811v22H{35 + cut + 2}z"/><path fill="#b93420" d="M{35 + cut + 2} {y + 22}H811v6H{35 + cut + 2}z"/>'
        f'<text x="35" y="{y + 62}" {small.format(700)} fill="{INK}">{share}% commits</text>'
        f'<text x="811" y="{y + 62}" text-anchor="end" {small.format(700)} fill="{INK}">{100 - share}% pull requests</text>'
    )
    when = f"{start.day} {start:%B} to {end.day} {end:%B} {end.year}"
    css = FONT + "@keyframes hop{0%,8%,to{transform:none}3.5%{transform:translateY(-9px)}}.hop{animation:hop 12s ease-in-out infinite}"
    body = f'<rect width="{w}" height="{h}" fill="{PAPER}"/><text x="35" y="50" {small.format(500)} fill="#4a4945">{when}, public repos</text>{numbers}{bars}{mix}'
    words = (
        f"{when}, public repositories: " + ", ".join(f"{value} {what}{'s' * (value != 1)}" for _, value, what in said) + ". Commits by repository: "
        + ", ".join(f"{name} {count}" for name, count in rows) + f". My whole year: {share}% commits, {100 - share}% pull requests."
    )  # fmt: skip
    svg("latest.svg", w, h, words, css, body)
    links = "".join(
        f'<br>\n<a href="https://github.com/Zenzza/{repo}/pull/{number}">{escape(" ".join(title.split()))}</a> in {NAMES.get(repo, repo)}, {date.fromisoformat(day).day} {date.fromisoformat(day):%B}'
        for repo, number, title, _, day in merged[:3]
    )
    links = links and f"\n\n<p>\n<b>Last merged</b>{links}\n</p>"
    fill("README.md", "<!-- LATEST -->", "<!-- /LATEST -->", f'\n<p><a href="{PAGE}#{end:%Y-%m}"><img src="assets/latest.svg" width="100%" alt="{words}"></a></p>{links}\n')


def shade(colour, k):
    return "#" + "".join(f"{round(int(colour[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


# ---------------------------------------------------------------- small parts


def button(slug, word, w, face, lip, ink, sign=""):
    body = f'<path fill="{face}" d="M0 0h{w}v50H0z"/><path fill="{lip}" d="M0 50h{w}l-6 14H6z"/>{sign}<text x="{w / 2 + 14 * bool(sign)}" y="34" text-anchor="middle" font-size="24" fill="{ink}" style="font-weight:700;letter-spacing:-.02em">{word}</text>'
    svg(f"link-{slug}.svg", w, 64, word, FONT, body)


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch()
    hero()
    work()
    calendar = json.loads((SRC / "contrib.json").read_text())
    activity = json.loads((SRC / "activity.json").read_text(encoding="utf-8"))
    year(calendar, history(activity))
    film(calendar, history(activity))
    latest(activity)
    stats(calendar)  # every day GitHub counts, so the total is the one on the profile
    button("portfolio", "Portfolio", 168, TOMATO, "#b93420", INK)
    button("linkedin", "LinkedIn", 158, COBALT, "#002e70", PAPER)
    button("email", "Email", 126, COBALT, "#002e70", PAPER)
    button("play", "Play my year", 232, TOMATO, "#b93420", INK, f'<path fill="{INK}" d="M26 14v23l19-11.5z"/>')
