"""Rebuilds svg/ from sprites/ and icons/. Run by hand after changing a cat, text, tag or colour:

    pip install pillow numpy
    python scripts/make_art.py

Each README category is one SVG, drawn 800 wide and again 400 wide for phones ("-phone").
A yarn thread at the same x in every card joins them, while day turns to night.
Links live in README.md: an <img> cannot hold them. icons/ is from Simple Icons (CC0).
"""
import base64, io, math, pathlib, random, re, textwrap
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "svg"
random.seed(7)
TAGLINE = "Automation · Research · Scholar · Senior CS Student"
# name: (sprite number, what they do in their tile). 1 white with black tail and side patch, 2 dark tabby-white, 3/5/6 tuxedo blue/yellow/pink-nosed, 4 silver tabby-white
CATS = {"Bombolong": (3, "sleep"), "Nailong": (1, "wash"), "Rinbee": (6, "stretch"),
        "Tattoos": (4, "meow"), "Bumgit": (5, "wake"), "Sassy": (2, "hiss")}
GREEN, PINK, SKY = "#012A23", "#C32777", "#ffe3ee"
MONO = 'font-family="Consolas,Menlo,monospace"'
T, STRIDE = 0.66, 120             # seconds and distance per gallop cycle

# ---------- sprites ----------
def sheet(name, fw, fh):          # one row per cat, one column per frame -> {cat number: frames}
    a = np.array(Image.open(ROOT / "sprites" / name).convert("RGBA"))
    return {n: [a[(n-1)*fh:n*fh, k*fw:(k+1)*fw] for k in range(a.shape[1] // fw)] for n in range(1, 7)}

def best_shift(a, b, rx, ry=0):   # shift of b whose outline best matches a
    A = a[..., 3] > 0
    return max(((np.count_nonzero(A == (np.roll(b, (dy, dx), (0, 1))[..., 3] > 0)), -abs(dx)-abs(dy), dy, dx)
                for dy in range(-ry, ry+1) for dx in range(-rx, rx+1)))[2:]

gallop = sheet("gallop.png", 68, 52)
act = sheet("actions.png", 80, 38)
LICK, GROOM, STRETCH, ARCH, HISS, SWIPE, MEOW, SLEEP = range(8)

FONT = {"M": "10001 11011 10101 10001 10001", "E": "111 100 110 100 111", "O": "111 101 101 101 111", "W": "10001 10001 10101 11011 10001"}
def rebubble(f):                  # redraw MEOW: the letters blurred when the sheet was shrunk
    f = f.copy(); b = f[:14, 46:]
    ys, xs = np.nonzero(b[:10, :, 3]); x0, x1, y0 = xs.min(), xs.max(), ys.min()
    b[y0+1:y0+8, x0+1:x1] = (255, 255, 255, 255)
    x = x0 + (x1 - x0 + 1 - 19) // 2
    for ch in "MEOW":
        for r, row in enumerate(FONT[ch].split()):
            for c, on in enumerate(row):
                if on == "1": b[y0+2+r, x+c] = (195, 39, 119, 255)
        x += len(FONT[ch].split()[0]) + 1
    return f
def body_only(f):                 # drop the bubble / the z's: keep just the biggest connected shape
    todo = set(zip(*map(lambda v: v.tolist(), np.nonzero(f[..., 3])))); best = set()
    while todo:
        q = [todo.pop()]; comp = set(q)
        while q:
            y, x = q.pop()
            for p in [(y+a, x+b) for a in (-1, 0, 1) for b in (-1, 0, 1)]:
                if p in todo: todo.remove(p); comp.add(p); q.append(p)
        best = max(best, comp, key=len)
    g = np.zeros_like(f)
    for y, x in best: g[y, x] = f[y, x]
    return g

def pose(n, kind):                # -> frames, seconds per frame
    a = act[n]
    if kind == "sleep":   return [a[SLEEP], body_only(a[SLEEP])], 1.3
    if kind == "meow":    return [rebubble(a[MEOW]), body_only(a[MEOW])], 1.0
    seq, s = {"wash": ([LICK, GROOM], .55), "stretch": ([STRETCH, ARCH], 1.3), "hiss": ([HISS, SWIPE], .45),
              "wake": ([SLEEP, SLEEP, STRETCH, ARCH, LICK, GROOM, LICK, GROOM], .8)}[kind]
    fr = [a[k] for k in seq]
    if kind == "wake": fr[1] = body_only(fr[1])
    return [fr[0]] + [np.roll(f, best_shift(fr[0], f, 10)[1], 1) for f in fr[1:]], s

def strip(frames):
    m = np.max([f[..., 3] for f in frames], 0); ys, xs = np.nonzero(m)
    fr = [np.pad(f[ys.min():ys.max()+1, xs.min():xs.max()+1], ((0, 0), (1, 1), (0, 0))) for f in frames]  # 1px gap stops bleed
    buf = io.BytesIO(); Image.fromarray(np.concatenate(fr, 1)).quantize(64).save(buf, "PNG", optimize=True)
    h, w = fr[0].shape[:2]
    return base64.b64encode(buf.getvalue()).decode(), w, h, len(fr)

def sprite(st, x, feet, sc, secs, key, delay=0):   # frame strip behind a window; CSS steps() slides it
    b, w, h, n = st
    css = f".{key}{{animation:{key} {secs*n:.2f}s steps({n}) infinite}}@keyframes {key}{{to{{transform:translateX(-{w*n}px)}}}}"
    return css, (f'<svg x="{x:.1f}" y="{feet-h*sc:.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" viewBox="0 0 {w} {h}">'
                 f'<image class="{key}" style="animation-delay:-{delay:.2f}s" width="{w*n}" height="{h}" href="data:image/png;base64,{b}"/></svg>')

# ---------- drawing ----------
R = lambda x, y, w, h, c: f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>'
def text(x, y, s, size, fill, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" {MONO} font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{s}</text>'
def flower(x, y): return R(x+4, y, 4, 4, "#ff7eb3") + R(x, y+4, 12, 4, "#ffc2db") + R(x+4, y+8, 4, 4, "#ff7eb3")
def cloud(x, y): return R(x, y, 56, 8, "#fff7fb") + R(x+12, y-8, 28, 8, "#fff7fb")
def hills(y, amp, waves, c, W, H): return "".join(R(x, y + round(amp*math.sin(x/W*waves*2*math.pi))*4, 4, H-y+20, c) for x in range(0, W, 4))
def save(name, w, h, title, css, body):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" shape-rendering="crispEdges" role="img">'
         f'<title>{title}</title><style>image{{image-rendering:pixelated}}{css}'
         f'@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{body}</svg>')
    (OUT / name).write_text(s, encoding="utf-8"); print(name, len(s)//1024, "KB")

# ---------- cards ----------
YARN, YARN2 = "#c2417a", "#ffb3d2"
DAY = dict(ink=GREEN, title=PINK, soft="#2f5d4e", chip="#fffafc", edge="#f0a9c8")
NIGHT = dict(ink="#ffeaf3", title="#ff9cc6", soft="#d9b8cf", chip="#0b4338", edge="#2c6b5b")
SKIES = dict(about="#ffe3ee", featured="#ffd9e8", stack="#ffcde0", stats="#f9bbd4", cats="#8d5a86", night="#012A23")
GAP = 12
ICONS = {p.stem: re.search(r' d="([^"]+)"', p.read_text(encoding="utf-8"))[1] for p in (ROOT/"icons").glob("*.svg")}
ICONS["linkedin"] = "M2 8h4v14H2zM4 2a2.300 2.300 0 1 1 0 4.600A2.300 2.300 0 0 1 4 2zM9 8h3.800v2c.6-1.100 2-2.300 4.200-2.300 4.300 0 5 2.800 5 6.500V22h-4v-7c0-1.700 0-3.800-2.300-3.800S13 13 13 14.900V22H9z"

def icon(k, x, y, s, c): return f'<path transform="translate({x:g},{y:g}) scale({s/24:g})" fill="{c}" shape-rendering="geometricPrecision" d="{ICONS[k]}"/>'
TCSS = ".ts{animation:ts 1.6s linear infinite}@keyframes ts{to{stroke-dashoffset:-16}}"

def yarn(d): return f'<path d="{d}" fill="none" stroke="{YARN}" stroke-width="5"/><path class="ts" d="{d}" fill="none" stroke="{YARN2}" stroke-width="2" stroke-dasharray="6 10"/>'

def ball(x, y, r=9): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{YARN}"/><path d="M{x-r*.8:g} {y-r*.2:g}Q{x} {y-r*.8:g} {x+r*.8:g} {y-r*.1:g}M{x-r*.8:g} {y+r*.4:g}Q{x} {y-r*.3:g} {x+r*.8:g} {y+r*.5:g}" stroke="{YARN2}" stroke-width="2" fill="none"/>'

def grass(W, H, night=False, g=20):   # g: height of the flat ground
    a, b, f = ("#0b4a35", "#0f5c40", "") if night else ("#86cf95", "#4caf6a", "".join(flower(x, H-15) for x in range(70, W, 132)))
    return f'<svg width="{W}" height="{H}">{hills(H-g-14, 2, 3, a, W, H)}</svg>' + R(0, H-g, W, g, b) + f

def stars(W, H, n, no=(0, 0)):   # none between no[0] and no[1], where the text is
    xs = [x for x in range(8, W-10, 4) if not no[0] <= x <= no[1]]
    return "".join(R(random.choice(xs), random.randrange(6, H, 4), 3, 3, random.choice(("#ffd6e7", "#fff7fb", "#5f9c8b"))) for _ in range(n))

class Card:
    def __init__(s, W, H, sky, gap=0):
        s.W, s.H, s.gap, s.phone, s.css = W, H, gap, W < 600, TCSS; s.tx, s.cx = (16, 36) if s.phone else (30, 60)
        s.pal = NIGHT if sky in ("cats", "night") else DAY; s.body = R(0, 0, W, H, SKIES[sky])
    def add(s, x): s.body += x; return s
    def thread(s, y0=0, y1=None): return s.add(yarn(f"M{s.tx} {y0}V{s.H+s.gap if y1 is None else y1}"))
    def title(s, t, y): return s.add(ball(s.tx, y-6) + text(s.cx, y, t, 20, s.pal["title"], 700))
    def para(s, t, y, size=15, color=None, right=16, weight=400, lead=1.45):
        for ln in textwrap.wrap(t, int((s.W-s.cx-right)/(size*.6))): s.add(text(s.cx, y, ln, size, color or s.pal["ink"], weight)); y += size*lead
        return y
    def cat(s, n, kind, x, feet, sc, key="k", delay=0):
        fr, sec = pose(n, kind); st = strip(fr); c, g = sprite(st, x-st[1]*sc/2, feet, sc, sec, key, delay); s.css += c; return s.add(g)
    def pill(s, t, x, y, size=13):
        w = len(t)*size*.6+22; return s.add(R(x, y, w, size+13, PINK) + text(x+11, y+size+3, t, size, "#fff", 700))
    def save(s, name, alt): save(f"{name}{'-phone' if s.phone else ''}.svg", s.W, s.H+s.gap, alt, s.css, s.body)


def hero(W):
    # the README banner, re-spaced for phones; the ball's thread drops out of the bottom
    p = W < 600; H = 170 if p else 200; c = Card(W, H, "about", GAP); V = STRIDE/T*(.6 if p else 1); g = H-52
    near = "".join(R(x+random.randrange(0, 24, 4), g+24+random.randrange(0, 12, 4), 4*random.choice((1, 2)), 4, "#a8835e") + (flower(x, H-12) if x % 120 == 0 else "") for x in range(0, 960, 40))
    def scroll(k, w, sp, sh):
        c.css += f".{k}{{animation:{k} {w/sp:.2f}s linear infinite}}@keyframes {k}{{to{{transform:translateX(-{w}px)}}}}"; c.add(f'<g class="{k}">{sh}<g transform="translate({w})">{sh}</g></g>')
    scroll("sk", 800, 6, cloud(440, 40)+cloud(620, 64)+cloud(130, 90)); scroll("fa", 800, 14, hills(g-44, 3, 2, "#bfe6c3", 800, g)); scroll("mi", 800, 40, hills(g-22, 2, 5, "#86cf95", 800, g))
    c.add(R(0, g, W, 20, "#4caf6a") + R(0, g+16, W, 24, "#c9a27a") + R(0, g+36, W, 16, "#3f9a5b")); scroll("ne", 960, V, near)
    sc, step, x0, bx = (.62, 56, 8, 368) if p else (1.2, 106, 22, 735)
    c.add(yarn(f"M{bx} {g+24}V{H+GAP}"))
    for i, n in enumerate([4, 6, 1, 5, 2, 3]):
        k, s = sprite(strip(gallop[n]), 0, g+34, sc, T/6, f"r{n}", (i*.25) % 1*T); c.css += k; c.add(f'<g transform="translate({x0+i*step})">{s}</g>')
    c.css += f".ya{{animation:ya {T}s linear infinite}}@keyframes ya{{to{{transform:rotate(360deg)}}}}"
    c.add(f'<g transform="translate({bx},{g+24})"><g class="ya">{ball(0, 0, 8 if p else 11)}</g></g>')
    x = 16 if p else 32
    c.add(text(x, 36 if p else 46, "Francis Adrian Esteban", 24 if p else 26, GREEN, 700))
    for i, t in enumerate(("Automation · Research · Scholar", "Senior CS Student") if p else (TAGLINE,)): c.add(text(x, (57 if p else 69)+i*18, t, 14, PINK, 700))
    c.save("hero", "Francis Adrian Esteban")

def about(W):
    p = W < 600; H = 232 if p else 184; c = Card(W, H, "about", GAP); bx = 368 if p else 735
    c.add(cloud(W-190, 44) + grass(W, H) + yarn(f"M{bx} 0C{bx} 34 {c.tx} 6 {c.tx} 52V{H+GAP}")).title("About", 58)
    y = c.para("Senior Computer Science student at USTP Cagayan de Oro. I build research models, agri-tech systems, and the student programs around them.", 82, 14, right=14 if p else 90)
    c.pill("see my work: francisadrian.dev →", c.cx, y-8, 12 if p else 13); c.cat(5, "wash", W-(52 if p else 78), H-8, 1.15 if p else 1.9); c.save("about", "About")

def featured(W):
    p = W < 600; c = Card(W, 50, "featured", 4).thread().title("Featured", 36); c.save("featured", "Featured")
    def row(name, w, t, d, tag, h, side=False):
        c = Card(W, h, "featured", 4); c.W = w; c.body = R(4 if side else 0, 0, w-(4 if side else 0), h, SKIES["featured"])
        if side: c.cx = 0
        else:
            c.thread().add(R(c.tx-5, 17, 10, 10, YARN2) + R(c.tx-3, 19, 6, 6, YARN)); c.add(text(c.cx, 28, t, 15, c.pal["ink"], 700)); c.para(d, 48, 12.5, c.pal["soft"], 8)
            if tag: c.add(text(w-16, 28, tag, 12, PINK, 700, "end")) if not p else c.add(text(c.cx, h-12, tag, 12, PINK, 700))
        return c
    lw = 320 if p else 640; h = 92 if p else 66
    c = row("csek", lw, "CSEK Evacuation Model →", "Finds where Cagayan de Oro's evacuation routes bottleneck.", "", h); c.save("csek", "CSEK Evacuation Model")
    c = row("paper", W-lw, "", "", "", h, True); c.phone = p; c.add(R((W-lw-70)/2, h/2-13, 74, 26, PINK) + text((W-lw+4)/2, h/2+4, "paper →", 12, "#fff", 700, "middle")); c.save("paper", "Read the paper")
    row("farm", W, "FarmBox ERP →", "AI-powered bookkeeping for smallholder farmers.", "🏆 Best Pitch winner", 88 if p else 66).save("farmbox", "FarmBox ERP")
    row("thesis", W, "Undergraduate Thesis", "Graph theory applied to road networks.", "🚧 Under development", 88 if p else 66).save("thesis", "Undergraduate Thesis")
    H = 122 if p else 104; c = Card(W, H, "featured", GAP).add(grass(W, H)).thread(); c.add(text(c.cx, 26, "These are just the featured ones.", 12.5, c.pal["soft"]))
    for i, t in enumerate(("For further information,", "check my portfolio →") if p else ("For further information, check my portfolio →",)): c.add(text(c.cx, 48+i*20, t, 14, PINK, 700)); c.cat(6, "stretch", W-(60 if p else 92), H-8, 1.1 if p else 1.7); c.save("more", "For further information, check my portfolio")

STACK = {"code": [("Python", "python"), ("C++", "cplusplus"), ("TypeScript", "typescript")], "web": [("React", "react"), ("Next.js", "nextdotjs"), ("Node.js", "nodedotjs")],
         "ai + iot": [("PyTorch", "pytorch"), ("ESP32", "espressif")], "automation": [("Docker", "docker"), ("n8n", "n8n"), ("Zapier", "zapier"), ("Make", "make")]}

def stack(W):
    p = W < 600; H = 330 if p else 218; c = Card(W, H, "stack", GAP).add(cloud(W-150, 30) + grass(W, H)).thread().title("Stack", 36); y = 54
    for k, items in STACK.items():
        x = c.cx if p else c.cx+104; c.add(text(c.cx, y+(12 if p else 18), k, 13, c.pal["soft"], 700))
        if p: y += 18
        for t, i in items:
            w = 36+len(t)*13*.6
            if x+w > W-8: x = c.cx; y += 32
            c.add(R(x, y, w, 26, c.pal["edge"]) + R(x+2, y+2, w-4, 22, c.pal["chip"]) + icon(i, x+8, y+6, 14, PINK) + text(x+27, y+18, t, 13, GREEN)); x += w+7
        y += 38 if p else 34
    c.cat(4, "meow", W-(76 if p else 130), H-8, 1.0 if p else 1.9); c.save("stack", "Stack")

def stats_base(W):                # empty signs; scripts/stats.py writes the numbers at the markers
    p = W < 600; H = 640 if p else 266; c = Card(W, H, "stats", GAP).add(grass(W, H)).thread().title("Coding life", 36)
    for i, (x0, t, mark) in enumerate(((20, "Coding streak", "STREAK"), (280, "Top languages", "LANGUAGES"), (540, "Productive time", "HOURS"))):
        dx, dy = (c.cx+40-x0, 34+i*186) if p else (c.cx+i*246-x0, 34)
        g = (("".join(R(q, 190, 10, 36, "#8f6034") for q in (x0+34, x0+196))) if not p or i == 2 else "") + R(x0, 20, 236, 170, "#a8733f") + R(x0+4, 24, 228, 162, "#fffafc") + text(x0+16, 48, t, 15, GREEN, 700)
        c.add(f'<g transform="translate({dx:g},{dy})">{g}<!--{mark}--></g>')
    c.save("stats-base", "Coding streak, top languages and productive time")

def cats(W):
    p = W < 600; H = 268 if p else 170; c = Card(W, H, "cats", GAP).add("" if p else stars(W, 60, 14, (0, 372))); c.add(grass(W, H, True, 44))
    if p: c.add(R(0, 132, W, 36, "#0f5c40") + R(0, 164, W, 4, "#0b4a35"))
    c.thread().title("The cats behind the commits", 36); n = 3 if p else 6; step = (W-c.cx-8)/n
    for i, (name, (k, kind)) in enumerate(CATS.items()):
        x = c.cx+step*(i % n+.5); y = (142 if i < 3 else H-34) if p else H-36
        c.add(R(x-30, y-5, 60, 4, "#0a4531") + R(x-24, y-1, 48, 3, "#0a4531"))
        c.cat(k, kind, x+18*(kind == "meow"), y, 1.35 if p else 1.45, f"c{i}", i*.37); c.add(text(x, y+(18 if p else 26), name, 13, "#ffeaf3", 700, "middle"))
    c.save("cats", ", ".join(CATS))

LINKS = [("LinkedIn", "linkedin"), ("Scholar", "googlescholar"), ("ORCID", "orcid"), ("ResearchGate", "researchgate"), ("Email", "gmail"), ("Facebook", "facebook"), ("Instagram", "instagram")]

def contact(W):
    p = W < 600; H = 50; c = Card(W, H, "night", 4).add(stars(W, H, 12, (0, 150))).thread(0, 30).title("Say hi", 36); c.save("contact", "Say hi")
    for i, (t, k) in enumerate(LINKS):
        w = W/4 if i < 4 else W/3; h = 58 if p else 48; b = Card(W, h, "night"); l, r = (0 if i in (0, 4) else 2), (0 if i in (3, 6) else 2); b.body = R(l, 0, w-l-r, h-4, "#2c6b5b") + R(l+2, 2, w-l-r-4, h-8, "#0b4338")
        if p: b.add(icon(k, w/2-8, 9, 16, "#ff9cc6") + text(w/2, 41, t, 11.5, "#ffeaf3", 700, "middle"))
        else: tw = len(t)*14*.58+26; b.add(icon(k, (w-tw)/2, 13, 18, "#ff9cc6") + text((w-tw)/2+26, 27, t, 14, "#ffeaf3", 700))
        b.W = w; save(f"link-{t.lower()}{'-phone' if p else ''}.svg", round(w, 2), h, t, "", b.body)
    H = 112; c = Card(W, H, "night").add(stars(W, 60, 16, (W/2-110, W/2+110)) + grass(W, H, True)); c.cat(3, "sleep", W/2, H-8, 1.5); c.add(ball(W/2-62, H-17, 9))
    c.add(text(W/2, 22, "Tres Marias • Tope &amp; Ella", 12, NIGHT["soft"], 400, "middle") + text(W/2, 42, "Chuaya 💝 Adi", 12, NIGHT["soft"], 400, "middle")); c.save("goodnight", "Good night")

for W in (800, 400): random.seed(7); hero(W); about(W); featured(W); stack(W); stats_base(W); cats(W); contact(W)
