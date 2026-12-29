"""Fills svg/stats-base.svg and its phone version with current GitHub numbers. Standard library only.

    python scripts/stats.py --check       self-check, no network
    python scripts/stats.py some/folder   needs GITHUB_TOKEN; runs daily from .github/workflows/stats.yml

Any API error stops the run, so the last good images stay published.
"""
import collections, datetime as dt, json, os, pathlib, sys, urllib.request
from html import escape

LOGIN = "AdiFranDev"
MANILA = dt.timezone(dt.timedelta(hours=8))
SVG = pathlib.Path(__file__).resolve().parent.parent / "svg"
LAYOUTS = {"stats.svg": "stats-base.svg", "stats-phone.svg": "stats-base-phone.svg"}   # published name: empty signs
PINK, SOFT, INK = "#C32777", "#eba3c4", "#2f5d4e"


# ---------- numbers ----------
def streaks(days, today):
    """days: {'YYYY-MM-DD': count} -> (current, longest). An empty today does not end the streak."""
    counts = [days[d] for d in sorted(days) if d <= today]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    if counts and not counts[-1] and today in days:
        counts.pop()
    current = 0
    for c in reversed(counts):
        if not c:
            break
        current += 1
    return current, longest


def by_hour(stamps):
    hours = [0] * 24
    for s in stamps:
        hours[dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(MANILA).hour] += 1
    return hours


def api(path, body=None):
    req = urllib.request.Request(
        "https://api.github.com/" + path, data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "readme-stats",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def graphql(fields):
    out = api("graphql", {"query": '{user(login:"%s"){%s}}' % (LOGIN, fields)})
    if out.get("errors"):
        raise RuntimeError(out["errors"])
    return out["data"]["user"]


def fetch():
    now = dt.datetime.now(MANILA)
    # ponytail: first 100 repos and 1000 commits; page the repos and split the search by date past that
    user = graphql("createdAt repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC)"
                   "{nodes{primaryLanguage{name}}}")
    langs = collections.Counter(r["primaryLanguage"]["name"] for r in user["repositories"]["nodes"] if r["primaryLanguage"])
    years = graphql(" ".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
        "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}"
        for y in range(int(user["createdAt"][:4]), now.year + 1)))
    today = now.date().isoformat()
    days = {d["date"]: d["contributionCount"] for y in years.values()
            for w in y["contributionCalendar"]["weeks"] for d in w["contributionDays"] if d["date"] <= today}
    stamps = []
    for page in range(1, 11):
        res = api(f"search/commits?q=author:{LOGIN}+is:public&per_page=100&page={page}")
        if res["incomplete_results"]:
            raise RuntimeError("GitHub returned incomplete commit results")
        stamps += [c["commit"]["author"]["date"] for c in res["items"]]
        if len(res["items"]) < 100:
            break
    if not (days and langs and stamps):
        raise RuntimeError("GitHub returned empty data")
    current, longest = streaks(days, today)
    return {"current": current, "longest": longest, "total": sum(days.values()),
            "languages": sorted(langs.items(), key=lambda kv: (-kv[1], kv[0]))[:6], "hours": by_hour(stamps)}


# ---------- drawing ----------
def rect(x, y, w, h, c):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{c}"/>'


def text(x, y, s, size, fill=INK, weight=400):
    return (f'<text x="{x:g}" y="{y:g}" font-family="Consolas,Menlo,monospace" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}">{escape(str(s))}</text>')


def ampm(h):
    return f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}"


def draw(d, base):
    x = 36                                               # sign 1: streak
    beside = x + 11 + 29 * len(str(d["current"]))        # clear of the big number, however many digits
    streak = [text(x, 112, d["current"], 52, PINK, 700),
              text(beside, 94, "day in" if d["current"] == 1 else "days in", 14), text(beside, 112, "a row", 14),
              text(x, 146, f'{d["longest"]} longest streak', 13), text(x, 166, f'{d["total"]} contributions', 13)]
    x, top, langs = 296, d["languages"][0][1], []        # sign 2: languages
    for i, (name, n) in enumerate(d["languages"]):
        y, w = 58 + i * 17.5, round(96 * n / top)
        short = name if len(name) <= 11 else name[:10] + "…"
        langs += [text(x, y + 11, short, 13), rect(x + 86, y + 2, w, 10, PINK), text(x + 92 + w, y + 11, n, 12)]
    langs.append(text(x, 180, "public repos by main language", 11))
    x, floor, hours = 556, 144, d["hours"]               # sign 3: hours
    peak = hours.index(max(hours))
    bars = [rect(x, floor, 207, 2, INK)]
    for h, n in enumerate(hours):
        if n:
            tall = max(1, round(70 * n / hours[peak]))
            bars.append(rect(x + h * 8.7, floor - tall, 6, tall, PINK if h == peak else SOFT))
    bars += [text(x + h * 8.7, floor + 16, ampm(h), 11) for h in (0, 6, 12, 18)]
    bars.append(text(x, 180, f"most commits around {ampm(peak)}, Manila", 11))
    svg = (SVG / base).read_text(encoding="utf-8")
    for mark, parts in (("STREAK", streak), ("LANGUAGES", langs), ("HOURS", bars)):
        assert svg.count(f"<!--{mark}-->") == 1, f"{mark} marker missing from {base}"
        svg = svg.replace(f"<!--{mark}-->", "".join(parts))
    return svg


def check():
    d = {"2026-01-01": 1, "2026-01-02": 2, "2026-01-03": 0, "2026-01-04": 1, "2026-01-05": 0}
    assert streaks(d, "2026-01-05") == (1, 2)            # nothing yet today: still alive
    assert streaks(d, "2026-01-03") == (2, 2)            # later days are ignored
    assert streaks({**d, "2026-01-06": 0}, "2026-01-06") == (0, 2)   # a missed full day ends it
    assert streaks({}, "2026-01-01") == (0, 0)
    h = by_hour(["2026-01-01T16:30:00Z", "2026-01-02T00:30:00.000+08:00", "2026-01-01T12:00:00Z"])
    assert h[0] == 2 and h[20] == 1 and sum(h) == 3      # UTC and +08:00 stamps agree
    import xml.dom.minidom
    d = {"current": 1234, "longest": 1234, "total": 99999, "hours": h, "languages": [("Jupyter Notebook", 9), ("A&B", 1)]}
    for base in LAYOUTS.values():
        svg = draw(d, base)
        xml.dom.minidom.parseString(svg)
        assert "<!--" not in svg and ">1234<" in svg
    print("check ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) == 2:
        data = fetch()
        for name, base in LAYOUTS.items():
            (pathlib.Path(sys.argv[1]) / name).write_text(draw(data, base), encoding="utf-8")
        print(data)
    else:
        sys.exit(__doc__)
