"""Rebuilds svg/ from sprites/ and icons/. Run after changing a cat, project, text, or color:

    pip install pillow numpy
    python scripts/make_art.py

Each README section is an SVG rendered 800px wide for desktop and 400px wide for phones ("-phone").
An animated yarn thread at the same x in every card connects the whole profile from day to night.
Clickable links live in README.md because GitHub strips <a> tags inside <img> SVGs.
"""
import base64, io, math, pathlib, random, re, textwrap
from html import escape
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "svg"
CATS_DIR = ROOT / "sprites" / "cats"
TAGLINE = "Automation · Research · Scholar · Senior CS Student"

# Palette (aligned with francisadrian.dev solarpunk pixel craft)
GREEN, PINK, DEEP = "#012A23", "#C32777", "#0b4338"
YARN, YARN2 = "#c2417a", "#ffb3d2"
MONO = 'font-family="Consolas,Menlo,monospace"'
DAY = dict(ink=GREEN, title=PINK, soft="#2f5d4e", chip="#fffafc", edge="#f0a9c8")
NIGHT = dict(ink="#ffeaf3", title="#ff9cc6", soft="#d9b8cf", chip="#0b4338", edge="#2c6b5b")
SKIES = dict(about="#ffe3ee", projects="#ffd5e5", stats="#f9bbd4", cats="#8d5a86", night="#012A23")
GAP = 12

# Cats: (sprite file stem, showcase pose, short caption)
CATS = [
    ("Bombolong", "bombolong", "sleep", "sleeps"),
    ("Nailong", "nailong", "wash", "washes"),
    ("Rinbee", "rinbee", "stretch", "stretches"),
    ("Tattoos", "tattoos", "meow", "says hi"),
    ("Bumgit", "bumgit", "sit", "keeps watch"),
    ("Sassy", "sassy", "hiss", "hisses"),
]

# Featured projects (status: built | improving | building | planned)
# PORTFOLIO: switch these to https://francisadrian.dev/projects/<page> once the new portfolio is live
PORTFOLIO = "https://francisadrian.dev/#projects"
PROJECTS = [
    ("portfolio", "francisadrian.dev", "built", "Interactive portfolio, live demos & write-ups", ["Next.js", "TypeScript", "Tailwind"], "https://francisadrian.dev"),
    ("agriova", "Agriova ERP", "built", "Farm records & market for smallholders", ["Best Pitch", "React Native", "SQLite"], PORTFOLIO),
    ("automotif", "AutoMotif v2.1", "built", "DNA & RNA motif matcher with step trace", ["C++", "C", "WinForms"], "https://github.com/AdiFranDev/AutoMotif_v2.1"),
    ("csek", "CSEK Evacuation Model", "improving", "Max-flow flood evacuation bottleneck model", ["C++", "Python", "Leaflet"], "https://github.com/AdiFranDev/Capacity-Scaled-Edmonds-Karp-Algorithm"),
    ("page-fault", "Page Fault Lab", "built", "Interactive FIFO & LRU cache visualizer", ["Python", "Tkinter"], "https://github.com/AdiFranDev/Cache-Algorithm-Visualizer"),
    ("thesis", "Undergraduate Thesis", "building", "Graph theory applied to road networks", ["Graphs", "Algorithms"], PORTFOLIO),
    ("water-sensor", "Water Contaminant Sensor", "built", "Arduino pH probe for drinking water tests", ["Arduino", "C++"], PORTFOLIO),
    ("calc-u-later", "Calc-U-Later", "planned", "Limits, derivatives & integrals solver", ["Calculus", "Rewrite"], PORTFOLIO),
    ("hibi", "Hibi", "planned", "Personal app in early design & planning", ["Planning"], PORTFOLIO),
]

# status: (label, accent_bar, badge_bg, badge_border, badge_text)
STATUS_BADGE = {
    "built":     ("BUILT",     "#1F8A5B", "#ddf5e7", "#7cc9a0", "#115e3b"),
    "improving": ("IMPROVING", "#0E7490", "#dbf2f9", "#74c2d9", "#0b586e"),
    "building":  ("BUILDING",  "#D97706", "#fef0c7", "#eab354", "#8a4b00"),
    "planned":   ("PLANNED",   "#8b6f84", "#f3e6ef", "#cbb0c4", "#5c4657"),
}

LINKS = [
    ("LinkedIn", "linkedin"),
    ("Scholar", "googlescholar"),
    ("ORCID", "orcid"),
    ("ResearchGate", "researchgate"),
    ("Email", "gmail"),
    ("Facebook", "facebook"),
    ("Instagram", "instagram"),
]

ICONS = {p.stem: re.search(r' d="([^"]+)"', p.read_text(encoding="utf-8"))[1] for p in (ROOT / "icons").glob("*.svg")}
ICONS["linkedin"] = "M2 8h4v14H2zM4 2a2.300 2.300 0 1 1 0 4.600A2.300 2.300 0 0 1 4 2zM9 8h3.800v2c.6-1.100 2-2.300 4.200-2.300 4.300 0 5 2.800 5 6.500V22h-4v-7c0-1.700 0-3.800-2.300-3.800S13 13 13 14.900V22H9z"


# ---------- sprites ----------
_CACHE = {}

def load_rgba(path):
    if path not in _CACHE:
        _CACHE[path] = np.array(Image.open(path).convert("RGBA"))
    return _CACHE[path]

# cats sheets: 400x520 = 4 columns x 10 rows of 100x52, ground line at y=48
# pose: (row, order the 4 drawings play in, seconds per step). Repeats are holds.
POSES = {
    "sit":     (3, [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 1], 0.14),
    "wash":    (4, [3, 3, 0, 0, 1, 2, 1, 2, 0], 0.30),
    "stretch": (5, [0, 0, 3, 2, 2, 2, 3], 0.32),
    "hiss":    (5, [3, 3, 3, 0, 1, 2, 1, 0], 0.24),
    "meow":    (8, [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 1], 0.14),
    "sleep":   (9, [0, 1], 1.10),
}
GALLOP = ["nailong", "sassy", "rinbee", "tattoos", "bumgit", "bombolong"]  # row order in gallop.png
RUN = 0.66  # seconds per gallop cycle
FONT = {"M": "10001 11011 10101 10001 10001", "E": "111 100 110 100 111", "O": "111 101 101 101 111", "W": "10001 10001 10101 11011 10001"}

def steady(frames, slide=5, tol=44):
    """Stop the jitter: line every drawing up on its feet, and reuse earlier pixels where only noise changed."""
    feet = lambda f: f[36:47, :, 3] > 200
    out = []
    for f in frames:
        if out and slide:
            dx = max(range(-slide, slide + 1), key=lambda d: (np.count_nonzero(feet(np.roll(f, d, 1)) & feet(out[0])), -abs(d)))
            f = np.roll(f, dx, 1)
        f = f.copy()
        for o in out:
            same = np.abs(f.astype(int) - o).max(-1) < tol
            f[same] = o[same]
        out.append(f)
    return out

def eyes(f, stem):
    """The drawings disagree on eye color: Rinbee's are always blue, Sassy's always amber."""
    r, g, b = (f[..., i].astype(int) for i in range(3))
    f = f.copy()
    if stem == "rinbee":
        f[(f[..., 3] > 200) & (r > b + 50) & (g > b + 15), :3] = (95, 179, 217)
    if stem == "sassy":
        green = (f[..., 3] > 200) & (g > r + 14) & (g > 60)
        green[30:] = green[:, :50] = False  # the face only
        f[green, :3] = np.outer(np.minimum(g[green] / 130, 1), (236, 150, 50)).astype(np.uint8)
    return f

def rebubble(f):
    """Redraw MEOW: the letters in the sheet are blurred."""
    f = f.copy()
    ys, xs = np.nonzero(f[:24, 66:, :3].min(-1) * (f[:24, 66:, 3] > 200) > 200)
    y0, x0, x1 = ys.min(), xs.min() + 66, xs.max() + 67
    f[:24, x1 - 2:] = f[:24, x1 - 3:-1].copy()  # one pixel wider, so the W fits
    f[y0:y0 + 8, x0 + 1:x1] = (255, 255, 255, 255)
    x = x0 + (x1 - x0 + 1 - 19) // 2
    for ch in "MEOW":
        rows = FONT[ch].split()
        for r, row in enumerate(rows):
            for c, on in enumerate(row):
                if on == "1":
                    f[y0 + 1 + r, x + c] = (1, 42, 35, 255)
        x += len(rows[0]) + 1
    return f

def breathe(f):
    """Breathing out: everything above the cat's middle sinks one pixel."""
    g = f.copy()
    g[1:34] = f[:33]
    return g

def cat_frames(stem, pose):
    a = load_rgba(CATS_DIR / f"{stem}.png")
    row, order, sec = POSES[pose]
    fr = [eyes(a[row * 52:(row + 1) * 52, c * 100:(c + 1) * 100], stem) for c in range(4)]
    fr = [fr[0], breathe(fr[0])] if pose == "sleep" else steady(fr)
    if pose == "meow":
        fr = [rebubble(f) for f in fr]
    return [fr[i] for i in order], sec

def gallop_frames(stem):
    """Six real running drawings, recolored to the cats sheets, with no white tail tips."""
    i = GALLOP.index(stem)
    a = load_rgba(ROOT / "sprites" / "gallop.png")
    ref = load_rgba(CATS_DIR / f"{stem}.png")[:52].reshape(-1, 4).astype(int)
    gray = lambda p: (p[..., 3] > 200) & (p[..., :3].max(-1) - p[..., :3].min(-1) < 48)
    ref = ref[gray(ref)][:, :3]
    lum = ref.mean(-1)
    levels = [(v, ref[abs(lum - v) < 14].mean(0)) for v in range(20, 256, 12) if (abs(lum - v) < 14).sum() > 8]
    at, col = [v for v, _ in levels], np.array([c for _, c in levels])
    out = []
    for k in range(6):
        f = a[i * 52:(i + 1) * 52, k * 68:(k + 1) * 68].copy()
        v = f[..., :3].astype(int).mean(-1)
        white = 140
        if stem == "tattoos":  # drawn lighter in this sheet than in his own
            v, white = np.interp(v, [0, 90, 195, 225, 255], [0, 62, 140, 205, 255]), 190
        if stem != "nailong":
            tip = np.zeros(v.shape, bool)
            tip[:38, :20] = v[:38, :20] > white
            v[tip] = 70
        m = gray(f.astype(int))
        f[m, :3] = np.stack([np.interp(v[m], at, col[:, c]) for c in range(3)], -1).round()
        out.append(f)
    return out, RUN / 6

def strip_frames(filename, fw, fh, order=None):
    a = load_rgba(CATS_DIR / filename)
    fr = steady([a[:fh, k * fw:(k + 1) * fw] for k in range(a.shape[1] // fw)], 0)
    return [fr[i] for i in order or range(len(fr))]

def pack_strip(frames):
    m = np.max([f[..., 3] for f in frames], 0)
    ys, xs = np.nonzero(m > 0)
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
    fr = [np.pad(f[y0:y1, x0:x1], ((0, 0), (1, 1), (0, 0))) for f in frames]  # 1px gap prevents bleed
    img = Image.fromarray(np.concatenate(fr, 1))
    buf = io.BytesIO()
    img.quantize(64, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(buf, "PNG", optimize=True)
    h, w = fr[0].shape[:2]
    return base64.b64encode(buf.getvalue()).decode(), w, h, len(fr)

def sprite_svg(st, x, feet, sc, secs, key, delay=0):
    b, w, h, n = st
    css = f".{key}{{animation:{key} {secs*n:.2f}s steps({n}) infinite}}@keyframes {key}{{to{{transform:translateX(-{w*n}px)}}}}"
    return css, (
        f'<svg x="{x:.1f}" y="{feet - h*sc:.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" viewBox="0 0 {w} {h}">'
        f'<image class="{key}" style="animation-delay:-{delay:.2f}s" width="{w*n}" height="{h}" href="data:image/png;base64,{b}"/></svg>'
    )


# ---------- drawing ----------
R = lambda x, y, w, h, c: f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{c}"/>'

def text(x, y, s, size, fill, weight=400, anchor="start"):
    return (
        f'<text x="{x:g}" y="{y:g}" {MONO} font-size="{size:g}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>'
    )

def icon(k, x, y, s, c):
    return f'<path transform="translate({x:g},{y:g}) scale({s/24:g})" fill="{c}" shape-rendering="geometricPrecision" d="{ICONS[k]}"/>'

def flower(x, y):
    return R(x + 4, y, 4, 4, "#ff7eb3") + R(x, y + 4, 12, 4, "#ffc2db") + R(x + 4, y + 8, 4, 4, "#ff7eb3") + R(x + 4, y + 4, 4, 4, "#ffe08a")

def cloud(x, y):
    return R(x, y, 60, 8, "#fff7fb") + R(x + 12, y - 8, 32, 8, "#fff7fb") + R(x + 6, y + 8, 48, 4, "#f7dbe8")

def hills(y, amp, waves, c, W, H):
    return "".join(R(x, y + round(amp * math.sin(x / W * waves * 2 * math.pi)) * 4, 4, H - y + 20, c) for x in range(0, W, 4))

TCSS = (
    ".ts{animation:ts 1.6s linear infinite}@keyframes ts{to{stroke-dashoffset:-16}}"
    ".tw{animation:tw 2.8s steps(2) infinite}@keyframes tw{0%,100%{opacity:1}50%{opacity:.28}}"
)

def yarn(d):
    return (
        f'<path d="{d}" fill="none" stroke="{YARN}" stroke-width="5"/>'
        f'<path class="ts" d="{d}" fill="none" stroke="{YARN2}" stroke-width="2" stroke-dasharray="6 10"/>'
    )

def ball(x, y, r=9):
    return (
        f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{YARN}"/>'
        f'<path d="M{x-r*.8:g} {y-r*.2:g}Q{x:g} {y-r*.8:g} {x+r*.8:g} {y-r*.1:g}'
        f'M{x-r*.8:g} {y+r*.4:g}Q{x:g} {y-r*.3:g} {x+r*.8:g} {y+r*.5:g}" stroke="{YARN2}" stroke-width="2" fill="none"/>'
    )

def grass(W, H, night=False, g=20):
    if night:
        a, b, edge, f = "#0b4a35", "#0f5c40", "#17704f", ""
    else:
        a, b, edge = "#86cf95", "#4caf6a", "#65c27b"
        f = "".join(flower(x, H - 15) for x in range(74, W - 20, 136))
    return f'<svg width="{W}" height="{H}">{hills(H - g - 14, 2, 3, a, W, H)}</svg>' + R(0, H - g, W, 4, edge) + R(0, H - g + 4, W, g - 4, b) + f

def stars(W, H, n, no=(0, 0)):
    xs = [x for x in range(8, W - 10, 4) if not no[0] <= x <= no[1]]
    out = []
    for i in range(n):
        sx, sy = random.choice(xs), random.randrange(6, H, 4)
        col = random.choice(("#ffd6e7", "#fff7fb", "#84c7b3", "#ffe08a"))
        sz = 4 if i % 5 == 0 else 3
        cls = ' class="tw"' if i % 2 == 0 else ""
        delay = f' style="animation-delay:-{(i * 0.43) % 2.8:.2f}s"' if cls else ""
        out.append(f'<rect{cls}{delay} x="{sx}" y="{sy}" width="{sz}" height="{sz}" fill="{col}"/>')
    return "".join(out)

def save(name, w, h, title, css, body):
    s = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}" '
        f'shape-rendering="crispEdges" role="img">'
        f'<title>{escape(title)}</title>'
        f'<style>image{{image-rendering:pixelated}}{css}'
        f'@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
        f'{body}</svg>'
    )
    (OUT / name).write_text(s, encoding="utf-8")
    print(f"{name:34} {len(s)/1024:5.1f} KB")


class Card:
    def __init__(s, W, H, sky, gap=0):
        s.W, s.H, s.gap, s.phone, s.css = W, H, gap, W < 600, TCSS
        s.tx, s.cx = (16, 36) if s.phone else (30, 60)
        s.pal = NIGHT if sky in ("cats", "night") else DAY
        s.body = R(0, 0, W, H, SKIES[sky])

    def add(s, x):
        s.body += x
        return s

    def thread(s, y0=0, y1=None):
        return s.add(yarn(f"M{s.tx} {y0}V{s.H + s.gap if y1 is None else y1}"))

    def title(s, t, y):
        return s.add(ball(s.tx, y - 6) + text(s.cx, y, t, 20, s.pal["title"], 700))

    def para(s, t, y, size=15, color=None, right=16, weight=400, lead=1.48):
        for ln in textwrap.wrap(t, int((s.W - s.cx - right) / (size * 0.6))):
            s.add(text(s.cx, y, ln, size, color or s.pal["ink"], weight))
            y += size * lead
        return y

    def cat(s, stem, pose, x, feet, sc, key="k", delay=0):
        fr, sec = cat_frames(stem, pose)
        st = pack_strip(fr)
        c, g = sprite_svg(st, x - st[1] * sc / 2, feet, sc, sec, key, delay)
        s.css += c
        return s.add(g)

    def anim(s, filename, fw, fh, secs, x, feet, sc, key="a", order=None):
        st = pack_strip(strip_frames(filename, fw, fh, order))
        c, g = sprite_svg(st, x - st[1] * sc / 2, feet, sc, secs, key)
        s.css += c
        return s.add(g)

    def pill(s, t, x, y, size=13):
        w = round(len(t) * size * 0.6 + 24)
        h = size + 14
        return s.add(
            R(x + 2, y + 2, w, h, GREEN)
            + R(x, y, w, h, PINK)
            + R(x + 2, y + 2, w - 4, 2, "#e5589b")
            + text(x + 12, y + size + 4, t, size, "#fff", 700)
        )

    def save(s, name, alt):
        save(f"{name}{'-phone' if s.phone else ''}.svg", s.W, s.H + s.gap, alt, s.css, s.body)


# ---------- sections ----------
def hero(W):
    p = W < 600
    H = 174 if p else 212
    c = Card(W, H, "about", GAP)
    g = H - 54
    V = (90 if p else 180) / RUN
    near = "".join(
        R(x + random.randrange(0, 24, 4), g + 24 + random.randrange(0, 12, 4), 4 * random.choice((1, 2)), 4, "#a8835e")
        + (flower(x, H - 12) if x % 120 == 0 else "")
        for x in range(0, 960, 40)
    )

    def scroll(k, w, sp, sh):
        c.css += f".{k}{{animation:{k} {w/sp:.2f}s linear infinite}}@keyframes {k}{{to{{transform:translateX(-{w}px)}}}}"
        c.add(f'<g class="{k}">{sh}<g transform="translate({w})">{sh}</g></g>')

    # Warm stepped sky glow + parallax clouds & hills
    c.add(R(0, 0, W, 42, "#ffd9e8") + R(0, 42, W, 24, "#ffdfec"))
    scroll("sk", 800, 6, cloud(440, 34) + cloud(630, 58) + cloud(150, 78))
    scroll("fa", 800, 14, hills(g - 42, 3, 2, "#bfe6c3", 800, g))
    scroll("mi", 800, 38, hills(g - 20, 2, 5, "#86cf95", 800, g))
    c.add(R(0, g, W, 4, "#65c27b") + R(0, g + 4, W, 14, "#4caf6a") + R(0, g + 16, W, 24, "#c9a27a") + R(0, g + 36, W, 18, "#3f9a5b"))
    scroll("ne", 960, V, near)

    # All 6 cats running after the rolling yarn ball; the ground moves one stride per gallop cycle
    sc, step, x0, bx = (.75, 55, 34, 370) if p else (1.5, 108, 70, 740)
    c.add(yarn(f"M{bx} {g + 24}V{H + GAP}"))
    for i, stem in enumerate(["tattoos", "rinbee", "nailong", "bumgit", "sassy", "bombolong"]):
        x, (fr, sec) = x0 + i * step, gallop_frames(stem)
        css, img = sprite_svg(pack_strip(fr), x - 35 * sc, g + 34, sc, sec, f"w{i}", i * 0.25 % 1 * RUN)
        c.css += css
        c.add(f'<g opacity=".22">{R(x - 22 * sc, g + 32, 46 * sc, 4, GREEN)}</g>' + img)

    c.css += f".ya{{animation:ya {RUN}s linear infinite}}@keyframes ya{{to{{transform:rotate(360deg)}}}}"
    c.add(f'<g transform="translate({bx},{g + 24})"><g class="ya">{ball(0, 0, 8 if p else 11)}</g></g>')

    tx = 16 if p else 32
    c.add(text(tx, 34 if p else 46, "Francis Adrian Esteban", 23 if p else 27, GREEN, 700))
    lines = ("Automation · Research · Scholar", "Senior CS Student") if p else (TAGLINE,)
    for i, ln in enumerate(lines):
        c.add(text(tx, (55 if p else 70) + i * 18, ln, 13.5 if p else 14, PINK, 700))
    c.save("hero", "Francis Adrian Esteban")


def about(W):
    p = W < 600
    H = 228 if p else 188
    c = Card(W, H, "about", GAP)
    bx = 370 if p else 740
    c.add(cloud(W - 220, 38) + grass(W, H) + yarn(f"M{bx} 0C{bx} 34 {c.tx} 6 {c.tx} 52V{H + GAP}"))
    c.title("About", 58)
    y = c.para(
        "Senior Computer Science student at USTP Cagayan de Oro. I build research models, agri-tech systems, and the student programs around them.",
        84, 14, right=18 if p else 210,
    )
    c.pill("see my work: francisadrian.dev →", c.cx, y - 4, 12 if p else 13)
    # Nailong & Bombolong nose-boop with floating pixel heart!
    c.anim("cats-boop.png", 128, 64, 0.30, W - (54 if p else 112), H - 8, 1 if p else 2, "boop", [0, 0, 0, 1, 3, 3, 4, 5, 6, 7])
    c.save("about", "About")


def projects(W):
    """Stitched pixel-art project cards branched off the animated yarn rail."""
    p = W < 600

    # 1. Section header
    hh = 58 if p else 56
    c = Card(W, hh, "projects", 0).add(cloud(W - (120 if p else 430), 26)).thread()
    c.title("Projects", 34)
    if not p:
        c.add(text(W - 18, 33, "just the featured ones · more on my portfolio →", 12, DAY["soft"], 400, "end"))
    else:
        c.add(text(c.cx, 50, "just the featured ones · more on my portfolio →", 11, DAY["soft"], 400))
    c.save("projects-head", "Projects")

    # 2. One stitched warm pixel card per project
    cx = 34 if p else 58
    cw = W - cx - (10 if p else 18)
    rh = 104 if p else 78
    ch = rh - 8

    for slug, title, status, summary, stack, _href in PROJECTS:
        lbl, accent, bbg, bbd, btx = STATUS_BADGE[status]
        row = Card(W, rh, "projects", 0).thread()

        # Yarn branch + pixel knot joining the card to the main yarn rail
        ky = 26 if p else ch // 2 + 4
        row.add(
            R(row.tx, ky - 2, cx - row.tx + 2, 4, YARN)
            + R(row.tx + 4, ky - 1, cx - row.tx - 6, 2, YARN2)
            + R(row.tx - 5, ky - 5, 10, 10, YARN)
            + R(row.tx - 3, ky - 3, 6, 6, YARN2)
        )

        # Tactile pixel card: hard pixel drop shadow + dark green border + cream fill + status accent stripe
        cy = 4
        row.add(
            R(cx + 3, cy + 3, cw, ch, "#d48fb0")
            + R(cx, cy, cw, ch, GREEN)
            + R(cx + 2, cy + 2, cw - 4, ch - 4, "#fffafc")
            + R(cx + 2, cy + 2, 5, ch - 4, accent)
        )

        # Status pixel badge (top-right inside card)
        bsz = 9.5 if p else 10.5
        bw = round(len(lbl) * bsz * 0.62 + 16)
        bh = 18 if p else 20
        bx = cx + cw - bw - (10 if p else 30)
        by = cy + (9 if p else 10)
        badge = (
            R(bx, by, bw, bh, bbd)
            + R(bx + 2, by + 2, bw - 4, bh - 4, bbg)
            + text(bx + bw / 2, by + bh - (5 if p else 6), lbl, bsz, btx, 700, "middle")
        )
        row.add(badge)

        if p:
            row.add(text(cx + 15, cy + 23, title, 13.5, GREEN, 700))
            row.add(text(cx + 15, cy + 44, summary, 11.5, DAY["soft"], 400))
            # Stack chips along bottom-left + pink arrow bottom-right
            tx = cx + 15
            ty = cy + 60
            for tag in stack:
                tw = round(len(tag) * 10.5 * 0.62 + 12)
                row.add(
                    R(tx, ty, tw, 19, "#e6a4c2")
                    + R(tx + 2, ty + 2, tw - 4, 15, "#fff1f7")
                    + text(tx + tw / 2, ty + 13.5, tag, 10.5, GREEN, 700, "middle")
                )
                tx += tw + 6
            row.add(text(cx + cw - 12, ty + 14, "→", 13, PINK, 700, "end"))
        else:
            row.add(text(cx + 18, cy + 25, title, 14.5, GREEN, 700))
            row.add(text(cx + cw - 14, cy + 25, "→", 14, PINK, 700, "end"))
            row.add(text(cx + 18, cy + 51, summary, 12, DAY["soft"], 400))
            # Stack pixel tag chips right-aligned on bottom row
            rx = cx + cw - 14
            ty = cy + 38
            for tag in reversed(stack):
                tw = round(len(tag) * 10.5 * 0.62 + 16)
                rx -= tw
                row.add(
                    R(rx, ty, tw, 21, "#e6a4c2")
                    + R(rx + 2, ty + 2, tw - 4, 17, "#fff1f7")
                    + text(rx + tw / 2, ty + 14.5, tag, 10.5, GREEN, 700, "middle")
                )
                rx -= 6

        row.save(f"proj-{slug}", f"{title} ({lbl}): {summary} [{', '.join(stack)}]")

    # 3. Projects footer (grass meadow + stretching cat)
    fh = 56 if p else 86
    f = Card(W, fh, "projects", GAP).add(grass(W, fh)).thread()
    f.cat("rinbee", "stretch", W - (56 if p else 104), fh - 8, 1 if p else 2, "pcat")
    f.save("projects-foot", "Rinbee stretching in the meadow")


def stats_base(W):
    """Empty wooden signs; scripts/stats.py injects live numbers at the <!--...--> markers."""
    p = W < 600
    H = 640 if p else 266
    c = Card(W, H, "stats", GAP).add(grass(W, H)).thread().title("Coding life", 36)
    if not p:
        # Bumgit sitting happily atop the third wooden sign!
        c.cat("bumgit", "sit", 748, 56, 1, "scat")
    for i, (x0, t, mark) in enumerate(((20, "Coding streak", "STREAK"), (280, "Top languages", "LANGUAGES"), (540, "Productive time", "HOURS"))):
        dx, dy = (c.cx + 40 - x0, 34 + i * 186) if p else (c.cx + i * 246 - x0, 34)
        posts = "".join(R(q, 190, 10, 36, "#8f6034") + R(q + 2, 190, 2, 36, "#b5824c") for q in (x0 + 34, x0 + 196)) if not p or i == 2 else ""
        sign = (
            posts
            + R(x0 + 2, 22, 236, 170, "#754c28")
            + R(x0, 20, 236, 170, "#a8733f")
            + R(x0 + 2, 22, 232, 2, "#c8925a")
            + R(x0 + 4, 24, 228, 162, "#fffafc")
            + text(x0 + 16, 48, t, 15, GREEN, 700)
        )
        c.add(f'<g transform="translate({dx:g},{dy})">{sign}<!--{mark}--></g>')
    c.save("stats-base", "Coding streak, top languages and productive time")


def cats(W):
    p = W < 600
    H = 336 if p else 198
    c = Card(W, H, "cats", GAP)
    # Stepped dusk gradient bands into night grass
    c.add(R(0, 0, W, 56, "#8d5a86") + R(0, 56, W, 48, "#6f4978") + R(0, 104, W, H - 104, "#4b3b65"))
    c.add(stars(W, 64, 8 if p else 18, (0, 380)))
    c.add(grass(W, H, True, 48))
    if p:
        c.add(R(0, 156, W, 4, "#17704f") + R(0, 160, W, 38, "#0f5c40") + R(0, 198, W, 4, "#0b4a35"))
    c.thread().title("The cats behind the commits", 36)

    n = 3 if p else 6
    step = (W - c.cx - 8) / n
    for i, (name, stem, pose, job) in enumerate(CATS):
        x = c.cx + step * (i % n + 0.5)
        y = (164 if i < 3 else H - 40) if p else H - 44
        # Slight horizontal nudge for meow speech bubble so the body stays centered over the name
        ox = 10 if pose == "meow" else 0
        c.cat(stem, pose, x + ox, y, 2, f"c{i}", i * 0.31)
        c.add(text(x, y + (18 if p else 22), name, 13, "#ffeaf3", 700, "middle"))
        c.add(text(x, y + (32 if p else 36), job, 10.5, "#c5e2d5", 400, "middle"))
    c.save("cats", ", ".join(x[0] for x in CATS))


def contact(W):
    p = W < 600
    H = 50
    c = Card(W, H, "night", 4).add(stars(W, H, 12, (0, 150))).thread(0, 30).title("Say hi", 36)
    c.save("contact", "Say hi")

    for i, (t, k) in enumerate(LINKS):
        w = W / 4 if i < 4 else W / 3
        h = 58 if p else 48
        b = Card(W, h, "night")
        l, r = (0 if i in (0, 4) else 2), (0 if i in (3, 6) else 2)
        b.body = R(l, 0, w - l - r, h - 4, "#2c6b5b") + R(l + 2, 2, w - l - r - 4, h - 8, "#0b4338") + R(l + 2, 2, w - l - r - 4, 2, "#195a4c")
        if p:
            b.add(icon(k, w / 2 - 8, 9, 16, "#ff9cc6") + text(w / 2, 41, t, 11.5, "#ffeaf3", 700, "middle"))
        else:
            tw = len(t) * 14 * 0.58 + 26
            b.add(icon(k, (w - tw) / 2, 13, 18, "#ff9cc6") + text((w - tw) / 2 + 26, 27, t, 14, "#ffeaf3", 700))
        save(f"link-{t.lower()}{'-phone' if p else ''}.svg", round(w, 2), h, t, "", b.body)

    # Goodnight footer: Bombolong sleeping beside the yarn ball under the pixel moon
    H = 132
    c = Card(W, H, "night")
    c.add(stars(W, 76, 16 if p else 26, (W / 2 - 125, W / 2 + 125)))
    c.anim("moon.png", 64, 64, 0.35, W - (36 if p else 58), 50, 1, "mn")
    c.add(grass(W, H, True, 22))
    c.cat("bombolong", "sleep", W / 2 + 6, H - 10, 2, "nap")
    c.add(ball(W / 2 - 62, H - 19, 9))
    c.add(
        text(W / 2, 24, "Tres Marias • Tope & Ella", 12, NIGHT["soft"], 400, "middle")
        + text(W / 2, 44, "Chuaya 💝 Adi", 12.5, "#ffd6e7", 700, "middle")
    )
    c.save("goodnight", "Good night")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for W in (800, 400):
        random.seed(7)
        hero(W)
        about(W)
        projects(W)
        stats_base(W)
        cats(W)
        contact(W)
