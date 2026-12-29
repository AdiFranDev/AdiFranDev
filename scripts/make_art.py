"""Rebuilds svg/ from sprites/. Run by hand after changing a cat, name, pose or colour:

    pip install pillow numpy
    python scripts/make_art.py
"""
import base64, io, math, pathlib, random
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

def banner():
    W, H = 800, 200; css = ""; body = R(0, 0, W, H, SKY); V = STRIDE / T
    near = ""
    for x in range(0, 960, 40):
        near += R(x+random.randrange(0, 24, 4), 172+random.randrange(0, 12, 4), 4*random.choice((1, 2)), 4, "#a8835e")
        near += R(x+random.randrange(0, 24, 4), 144, 4, 4, "#2f8a4f") + (flower(x, 188) if x % 120 == 0 else "")
    def scroll(cls, width, speed, shapes):
        nonlocal css, body
        css += f".{cls}{{animation:{cls} {width/speed:.2f}s linear infinite}}@keyframes {cls}{{to{{transform:translateX(-{width}px)}}}}"
        body += f'<g class="{cls}">{shapes}<g transform="translate({width})">{shapes}</g></g>'
    scroll("sk", 800, 6, cloud(440, 40) + cloud(620, 64) + cloud(130, 96))
    scroll("fa", 800, 14, hills(104, 3, 2, "#bfe6c3", W, 150)); scroll("mi", 800, 40, hills(126, 2, 5, "#86cf95", W, 150))
    body += R(0, 148, W, 20, "#4caf6a") + R(0, 164, W, 24, "#c9a27a") + R(0, 184, W, 16, "#3f9a5b")
    scroll("ne", 960, V, near)
    css += ".dr{animation:dr 7s ease-in-out infinite alternate}@keyframes dr{from{transform:translateX(-10px)}to{transform:translateX(12px)}}"
    for i, n in enumerate([4, 6, 1, 5, 2, 3]):
        c, g = sprite(strip(gallop[n]), 0, 182, 1.2, T/6, f"r{n}", (i*0.25) % 1 * T); css += c
        body += f'<g transform="translate({22+i*106})"><g class="dr" style="animation-delay:-{i*2.3:.1f}s">{g}</g></g>'
    css += f".ya{{animation:ya {T}s linear infinite}}@keyframes ya{{to{{transform:rotate(360deg)}}}}"
    body += ('<g transform="translate(735,172)"><g class="ya"><circle r="11" fill="#c2417a"/>'
             '<path d="M-9-3Q0-9 9-2M-10 3Q0-4 9 5M-4 9Q-1 0-5-9" stroke="#ffb3d2" stroke-width="2" fill="none"/></g></g>')
    body += text(32, 46, "Francis Adrian Esteban", 26, GREEN, 700) + text(32, 69, TAGLINE, 14, PINK, 700)
    save("banner.svg", W, H, f"Francis Adrian Esteban. {TAGLINE}. Six pixel cats chase a ball of yarn.", css, body)

def stats_base():                 # signs, meadow and cats; scripts/stats.py writes the numbers at the marker
    W, H = 800, 270
    body = R(0, 0, W, H, SKY) + cloud(250, 24) + cloud(510, 34) + hills(170, 3, 2, "#bfe6c3", W, H) + hills(196, 2, 5, "#86cf95", W, H)
    body += R(0, 226, W, 44, "#4caf6a") + "".join(flower(x, 254) for x in range(14, W, 98))
    B, y0, bh = 240, 20, 170      # three wooden signboards
    for x, t in ((20, "Coding streak"), (280, "Top languages"), (540, "Productive time")):
        body += "".join(R(px, y0+bh, 10, 48, "#8f6034") for px in (x+34, x+B-44))
        body += R(x, y0, B, bh, "#a8733f") + R(x+4, y0+4, B-8, bh-8, "#fffafc") + text(x+16, y0+28, t, 15, GREEN, 700)
    css = ""
    for i, (n, kind, cx) in enumerate(((5, "sleep", 92), (4, "wash", 366), (3, "stretch", 618))):
        fr, s = pose(n, kind); c, g = sprite(strip(fr), cx, 258, 1.6, s, f"s{i}"); css += c; body += g
    save("stats-base.svg", W, H, "GitHub stats", css, body + "<!--STATS-->")

def tiles():
    W, H = 130, 104
    for i, (name, (n, kind)) in enumerate(CATS.items()):
        fr, s = pose(n, kind); st = strip(fr); sc = 1.7
        c, g = sprite(st, (W - st[1]*sc)/2, 92, sc, s, "p", i*0.37)
        body = R(0, 0, W, H, SKY) + cloud((i*37) % 70, 20) + hills(66, 2, 1, "#bfe6c3", W, H) + R(0, 80, W, 24, "#4caf6a") + flower((i*53) % 100+8, 90) + g
        save(f"cat-{name.lower()}.svg", W, H, f"{name} the pixel cat", c, body)

banner(); stats_base(); tiles()
