#!/usr/bin/env python3
"""Rebuild assets/stats.svg and assets/contrib.svg from live GitHub data.

Usage: GH_TOKEN=<token> python3 scripts/build_stats.py
Only the Python standard library is needed.
"""
import datetime, json, os, re, time, urllib.error, urllib.request

LOGIN = os.environ.get("PROFILE_LOGIN", "Aryaremani")
TOKEN = os.environ["GH_TOKEN"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
# Generated platform boilerplate (Flutter runners etc.) is not counted as a language.
# Markup and generated boilerplate are not counted as a main language.
SKIP_LANGS = {"HTML", "CSS", "C++", "CMake", "C", "Swift", "Kotlin", "Objective-C", "Shell", "Ruby", "Batchfile"}
SHORT = {"Jupyter Notebook": "Jupyter"}

F = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
M = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
BG, PANEL, LINE, INK, MUTE, ACC, ACC2 = "#0e1014", "#15181d", "#2a2e36", "#f5f6f8", "#8b919c", "#c3c9d3", "#7d8aa0"
S = "Georgia,'Iowan Old Style','Times New Roman',serif"


def api(path, data=None):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        data=json.dumps(data).encode() if data else None,
        headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "User-Agent": "profile-stats"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))


def paged(path):
    out, page = [], 1
    while True:
        try:
            chunk = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        except urllib.error.HTTPError as e:
            if e.code == 409:  # empty repository
                return out
            raise
        out += chunk
        if len(chunk) < 100:
            return out
        page += 1


def wrap(w, h, label, body, defs=""):
    body = re.sub(r'<animate attributeName="opacity" values="1;.2;1"[^>]*/>', "", body)  # no blinking dots
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}"><title>{label}</title>'
        f'<defs><clipPath id="card"><rect width="{w}" height="{h}" rx="14"/></clipPath>{defs}</defs>'
        f'<rect width="{w}" height="{h}" rx="14" fill="{BG}"/><g clip-path="url(#card)">{body}</g>'
        f'<rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="13.25" fill="none" stroke="{LINE}" stroke-width="1"/></svg>'
    )


def mono(x, y, t, size=13, fill=MUTE, anchor="start", ls=2.2):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{M}" font-size="{size}" letter-spacing="{ls}" fill="{fill}">{t}</text>'


def gather():
    try:
        owner = api("/user").get("login", "").lower() == LOGIN.lower()
    except Exception:
        owner = False
    repos = paged("/user/repos?affiliation=owner") if owner else paged(f"/users/{LOGIN}/repos")
    repos = [r for r in repos if not r["fork"]]
    commits, langs = 0, {}
    for r in repos:
        commits += len(paged(f"/repos/{r['full_name']}/commits"))
        if r.get("language") and r["language"] not in SKIP_LANGS:
            langs[r["language"]] = langs.get(r["language"], 0) + 1
    top = sorted(langs.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    q = 'query($l:String!){user(login:$l){createdAt contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}'
    u = api("/graphql", {"query": q, "variables": {"l": LOGIN}})["data"]["user"]
    return {
        "owner": owner,
        "repos": len(repos),
        "commits": commits,
        "langs": top,
        "since": u["createdAt"][:4],
        "cal": u["contributionsCollection"]["contributionCalendar"],
    }


def roll(i, x, y, n):
    """A number that rolls up to its value, repeating every 8 seconds."""
    seq = list(range(max(0, n - 6), n + 1))
    steps = len(seq) - 1
    col = "".join(
        f'<text x="{x+22}" y="{y+56+j*64}" font-family="{S}" font-size="50" letter-spacing="-1" fill="{INK}">{v}</text>'
        for j, v in enumerate(seq)
    )
    anim = (
        f'<animateTransform attributeName="transform" type="translate" values="0 0;0 -{steps*64};0 -{steps*64}" keyTimes="0;.1;1" '
        f'calcMode="spline" keySplines=".2 .8 .2 1;0 0 1 1" dur="16s" begin="{i*.2}s" repeatCount="indefinite"/>' if steps else ""
    )
    return f'<clipPath id="c{i}"><rect x="{x}" y="{y+8}" width="220" height="60"/></clipPath><g clip-path="url(#c{i})"><g>{col}{anim}</g></g>'


def stats_svg(d, stamp):
    W, H = 1200, 330
    tiles = [(d["repos"], "REPOSITORIES"), (d["commits"], "COMMITS"), (d["cal"]["totalContributions"], "CONTRIBUTIONS / YEAR"), (d["since"], "ON GITHUB SINCE")]
    ts = ""
    for i, (n, l) in enumerate(tiles):
        x, y = 56 + (i % 2) * 250, 96 + (i // 2) * 108
        num = roll(i, x, y, n) if isinstance(n, int) else (
            f'<text x="{x+22}" y="{y+56}" font-family="{S}" font-size="50" letter-spacing="-1" fill="{INK}">{n}</text>')
        ts += (f'<rect x="{x}" y="{y}" width="234" height="94" rx="8" fill="{PANEL}" stroke="{LINE}" stroke-width="1"/>'
               f'<rect x="{x}" y="{y+18}" width="4" height="58" fill="{ACC}"/>{num}' + mono(x + 22, y + 80, l, size=11.5, ls=1.8))
    bs, full = "", 330
    top = d["langs"][0][1] if d["langs"] else 1
    for i, ((n, p), c) in enumerate(zip(d["langs"], [INK, ACC, ACC2, MUTE])):
        y, w = 112 + i * 50, round(full * p / top)
        bs += (f'<text x="600" y="{y+5}" font-family="{F}" font-size="17" font-weight="600" fill="{INK}">{SHORT.get(n, n)}</text>'
               f'<rect x="716" y="{y-8}" width="{full}" height="16" rx="3" fill="{PANEL}" stroke="{LINE}"/>'
               f'<rect x="716" y="{y-8}" width="{w}" height="16" rx="3" fill="{c}"><animate attributeName="width" values="0;{w};{w}" keyTimes="0;.1;1" '
               f'calcMode="spline" keySplines=".2 .8 .2 1;0 0 1 1" dur="16s" begin="{i*.2}s" repeatCount="indefinite"/></rect>'
               + mono(1144, y + 5, f"{p} repo{'s' if p != 1 else ''}", size=15, fill=INK, anchor="end", ls=0))
    body = (mono(56, 62, "GITHUB STATS", fill=ACC) + mono(1144, 62, f"UPDATED / {stamp}", anchor="end", size=11.5)
            + f'<circle cx="198" cy="57.5" r="4" fill="{ACC}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>'
            + ts + mono(600, 84, "REPOSITORIES BY MAIN LANGUAGE", size=11.5, ls=1.8) + f'<path d="M560 96V300" stroke="{LINE}" stroke-width="1.5"/>' + bs)
    label = (f"GitHub stats, updated {stamp.title()}: {d['repos']} repositories, {d['commits']} commits, {d['cal']['totalContributions']} contributions in the last year, "
             f"on GitHub since {d['since']}. Repositories by main language: " + ", ".join(f"{n} {p}" for n, p in d["langs"]))
    return wrap(W, H, label, body), label


def contrib_svg(cal, stamp):
    W, H, P, X0, Y0, DUR = 1200, 300, 20, 86, 100, 12
    weeks = cal["weeks"]
    ncol = len(weeks)
    shade = {"NONE": "#181b21", "FIRST_QUARTILE": "#3a3f49", "SECOND_QUARTILE": "#646b78", "THIRD_QUARTILE": "#939aa7", "FOURTH_QUARTILE": "#d5dae2"}
    length = ncol * 120 + (ncol - 1) * P
    cells, months, last = "", "", None
    for c, wk in enumerate(weeks):
        cells += "<g>"
        for day in wk["contributionDays"]:
            r = (datetime.date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday first, as on GitHub
            x, y = X0 + c * P, Y0 + r * P
            col = shade[day["contributionLevel"]]
            eat = ""
            if day["contributionCount"]:
                eat = ""
            cells += f'<rect x="{x}" y="{y}" width="16" height="16" rx="3.5" fill="{col}">{eat}</rect>'
        k = c / ncol * .14
        cells += f'<animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{k:.4f};{k+.03:.4f};1" dur="16s" repeatCount="indefinite"/></g>'
        m = datetime.date.fromisoformat(wk["contributionDays"][0]["date"]).strftime("%b").upper()
        if m != last and c < ncol - 1:
            months += mono(X0 + c * P, Y0 - 12, m, size=10.5, ls=1.5)
            last = m
    days = "".join(mono(X0 - 14, Y0 + r * P + 12, t, size=10.5, anchor="end", ls=1) for r, t in [(1, "MON"), (3, "WED"), (5, "FRI")])
    pts = []
    for c in range(ncol):
        x = X0 + c * P + 8
        a, b = (Y0 + 8, Y0 + 6 * P + 8) if c % 2 == 0 else (Y0 + 6 * P + 8, Y0 + 8)
        pts += [f"{x} {a}", f"{x} {b}"]
    path = "M" + "L".join(pts)
    snake = ""
    legend = mono(972, 268, "LESS", size=10.5, anchor="end", ls=1.5) + "".join(
        f'<rect x="{984 + i * 22}" y="256" width="16" height="16" rx="3.5" fill="{c}"/>' for i, c in enumerate(shade.values())) + mono(1100, 268, "MORE", size=10.5, ls=1.5)
    total = cal["totalContributions"]
    body = (mono(56, 58, "CONTRIBUTIONS", fill=ACC)
            + f'<circle cx="208" cy="53.5" r="4" fill="{ACC}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>'
            + mono(1144, 58, f"{total} IN THE LAST YEAR", anchor="end", size=11.5) + months + days + cells + snake
            + mono(56, 268, f"UPDATED / {stamp}", size=10.5, ls=1.5) + legend)
    label = f"Contribution calendar: {total} contributions in the last year"
    return wrap(W, H, label, body), label


# ---- phone-sized versions (400 units wide) ----

def stats_m(d, stamp):
    W = 400
    tiles = [(d["repos"], "REPOSITORIES"), (d["commits"], "COMMITS"), (d["cal"]["totalContributions"], "CONTRIBUTIONS / YEAR"), (d["since"], "ON GITHUB SINCE")]
    ts = ""
    for i, (n, l) in enumerate(tiles):
        x, y = 20 + (i % 2) * 184, 64 + (i // 2) * 88
        ts += (f'<rect x="{x}" y="{y}" width="176" height="78" rx="8" fill="{PANEL}" stroke="{LINE}" stroke-width="1"/>'
               f'<rect x="{x}" y="{y+16}" width="3" height="46" fill="{ACC}"/>'
               f'<text x="{x+18}" y="{y+44}" font-family="{S}" font-size="34" letter-spacing="-.5" fill="{INK}">{n}</text>'
               + mono(x + 18, y + 63, l, size=8.5, ls=1))
    bs, full, y0 = "", 180, 286
    top = d["langs"][0][1] if d["langs"] else 1
    for i, ((n, p), c) in enumerate(zip(d["langs"], [INK, ACC, ACC2, MUTE])):
        y, w = y0 + i * 34, round(full * p / top)
        bs += (f'<text x="20" y="{y+4.5}" font-family="{F}" font-size="14" font-weight="600" fill="{INK}">{SHORT.get(n, n)}</text>'
               f'<rect x="112" y="{y-6}" width="{full}" height="12" rx="3" fill="{PANEL}" stroke="{LINE}"/>'
               f'<rect x="112" y="{y-6}" width="{w}" height="12" rx="3" fill="{c}"><animate attributeName="width" values="0;{w};{w}" keyTimes="0;.1;1" '
               f'calcMode="spline" keySplines=".2 .8 .2 1;0 0 1 1" dur="16s" begin="{i*.2}s" repeatCount="indefinite"/></rect>'
               + mono(380, y + 4.5, f"{p} repo{'s' if p != 1 else ''}", size=12, fill=INK, anchor="end", ls=0))
    h = y0 + len(d["langs"]) * 34 + 26
    body = (mono(22, 44, "GITHUB STATS", size=10.5, fill=ACC) + ts + mono(20, 262, "REPOSITORIES BY MAIN LANGUAGE", size=8.5, ls=1) + bs
            + mono(380, h - 14, f"UPDATED / {stamp}", size=8, anchor="end", ls=1))
    return wrap(W, h, "GitHub stats: repositories, commits, contributions in the last year, and repositories by main language", body), "mobile"


def contrib_m(cal, stamp):
    W, H, P, X0, Y0 = 400, 232, 13.2, 44, 78
    weeks = cal["weeks"][-26:]
    shade = {"NONE": "#181b21", "FIRST_QUARTILE": "#3a3f49", "SECOND_QUARTILE": "#646b78", "THIRD_QUARTILE": "#939aa7", "FOURTH_QUARTILE": "#d5dae2"}
    cells, months, last = "", "", None
    for c, wk in enumerate(weeks):
        cells += "<g>"
        for day in wk["contributionDays"]:
            r = (datetime.date.fromisoformat(day["date"]).weekday() + 1) % 7
            cells += f'<rect x="{X0+c*P:.1f}" y="{Y0+r*P:.1f}" width="10.6" height="10.6" rx="2.5" fill="{shade[day["contributionLevel"]]}"/>'
        k = c / len(weeks) * .14
        cells += f'<animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{k:.4f};{k+.03:.4f};1" dur="16s" repeatCount="indefinite"/></g>'
        m = datetime.date.fromisoformat(wk["contributionDays"][0]["date"]).strftime("%b").upper()
        if m != last and c < len(weeks) - 1:
            months += mono(X0 + c * P, Y0 - 9, m, size=8, ls=1)
            last = m
    days = "".join(mono(X0 - 8, Y0 + r * P + 9, t, size=8, anchor="end", ls=.5) for r, t in [(1, "MON"), (3, "WED"), (5, "FRI")])
    legend = mono(292, 208, "LESS", size=8, anchor="end", ls=1) + "".join(
        f'<rect x="{298 + i * 13}" y="199" width="10" height="10" rx="2.5" fill="{c}"/>' for i, c in enumerate(shade.values())) + mono(366, 208, "MORE", size=8, ls=1)
    body = (mono(22, 44, "CONTRIBUTIONS", size=10.5, fill=ACC) + mono(380, 44, f"{cal['totalContributions']} IN THE LAST YEAR", anchor="end", size=8.5, ls=1)
            + months + days + cells + mono(22, 208, "LAST 6 MONTHS", size=8, ls=1) + legend)
    return wrap(W, H, f"Contribution calendar: {cal['totalContributions']} contributions in the last year; the last six months are shown", body), "mobile"


if __name__ == "__main__":
    d = gather()
    stamp = datetime.date.today().strftime("%d %b %Y").upper()
    cards = {"contrib": contrib_svg(d["cal"], stamp), "m/contrib": contrib_m(d["cal"], stamp)}
    if d["owner"] or os.environ.get("STATS_PUBLIC_ONLY"):
        cards["stats"] = stats_svg(d, stamp)
        cards["m/stats"] = stats_m(d, stamp)
    else:
        # Without the owner's token only public repositories are visible, which would
        # shrink the numbers, so the stats card is left as it is.
        print("stats -> skipped (no owner token; add a STATS_TOKEN secret to refresh it)")
    for name, (svg, label) in cards.items():
        with open(os.path.join(OUT, name + ".svg"), "w") as fh:
            fh.write(svg)
        print(name, "->", label)
