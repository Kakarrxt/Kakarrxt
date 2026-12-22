"""Build the profile sheet as one animated SVG; fonts are subset and embedded."""

import base64
import datetime
import io
import json
import math
import os
import random
import re
import subprocess
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "fonts" / "src"
CACHE = ROOT / "tools" / "fonts" / "build"
ICONS = ROOT / "tools" / "icons"
OUT = ROOT / "assets"

JP_CHARS = "幸運七転び八起き"

FONTS = {
    "disp": ("ZenOldMincho-SemiBold.ttf", {}),
    "body": ("ZenMaruGothic-Regular.ttf", {}),
    "bodym": ("ZenMaruGothic-Medium.ttf", {}),
    "bodyb": ("ZenMaruGothic-Bold.ttf", {}),
    "jp": ("ZenOldMincho-SemiBold.ttf", {}),
}
TRACKED = {"bodyb": 0.14}

LIGHT = dict(
    bg="#F6F2E8", paper="#FFFDF2", ink="#163E31", ink2="#295343", muted="#5F7A6D", line="#163E31",
    clover="#8FAE69", clover_d="#5F7F45", clover_t="#DAE5C9",
    pine="#8DAFA8", pine_d="#396351", pine_t="#D9E4DC",
    butter="#C6A15B", butter_d="#946F2C", butter_t="#F1E5C8",
    sky="#739C99", sky_d="#437370", sky_t="#D3DFDB",
    lilac="#D79263", lilac_d="#B2553E", lilac_t="#F3DFD0",
    koi="#FFFEF4", red="#BD6048", grain=.105, dark=False,
)
DARK = dict(
    bg="#101D18", paper="#1A2B23", ink="#E8EDDD", ink2="#C6D5C3", muted="#98B1A3", line="#E8EDDD",
    clover="#B1CC8B", clover_d="#B1CC8B", clover_t="#21372A",
    pine="#8DBAB1", pine_d="#93BFA3", pine_t="#1F352B",
    butter="#DEC181", butter_d="#DEC181", butter_t="#3B3423",
    sky="#8DBAB1", sky_d="#8DBAB1", sky_t="#1B3334",
    lilac="#DA8065", lilac_d="#E89C83", lilac_t="#3A2922",
    koi="#F6F0DC", red="#C4654B", moon="#FFFADE", stem="#6A987C", hill="#2B5443", grain=.105, dark=True,
)

LAMP, NIGHT = "#F6CF7C", "#0B1511"
SGT = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(SGT)

_fonts = {}


def font(key):
    if key not in _fonts:
        CACHE.mkdir(parents=True, exist_ok=True)
        fname, axes = FONTS[key]
        cached = CACHE / f"{key}.ttf"
        if not cached.exists():
            f = TTFont(SRC / fname)
            if key == "jp":
                opts = subset.Options()
                opts.layout_features = ["*"]
                s = subset.Subsetter(opts)
                s.populate(text=JP_CHARS)
                s.subset(f)
            if "fvar" in f:
                f = instancer.instantiateVariableFont(f, axes)
            f.save(cached)
        _fonts[key] = TTFont(cached)
    return _fonts[key]


def text_width(s, key, size, track=None):
    f = font(key)
    cmap, hmtx = f.getBestCmap(), f["hmtx"]
    upm = f["head"].unitsPerEm
    total = sum(hmtx[cmap[ord(ch)]][0] if ord(ch) in cmap else upm * 0.5 for ch in s)
    track = TRACKED.get(key, 0) if track is None else track
    return total * size / upm + track * size * len(s)


def font_face(key, chars):
    font(key)
    f = TTFont(CACHE / f"{key}.ttf")
    opts = subset.Options()
    opts.flavor = "woff"
    opts.layout_features = ["kern", "liga", "calt"]
    opts.name_IDs = []
    opts.notdef_outline = True
    s = subset.Subsetter(opts)
    s.populate(text="".join(sorted(chars)) + " ")
    s.subset(f)
    buf = io.BytesIO()
    f.flavor = "woff"
    f.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:k-{key};src:url(data:font/woff;base64,{b64}) format('woff');}}"


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.used = {}
        self.css = []
        self.defs = []
        self.body = []

    def t(self, s, key):
        self.used.setdefault(key, set()).update(s)
        return escape(s)

    def text(self, x, y, s, key, size, fill, anchor="start", extra="", track=None):
        track = TRACKED.get(key, 0) if track is None else track
        ls = f' letter-spacing="{track}em"' if track else ""
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="k-{key}" font-size="{size}" '
                f'fill="{fill}" text-anchor="{anchor}"{ls} {extra}>{self.t(s, key)}</text>')

    def add(self, *parts):
        self.body.extend(parts)

    def render(self):
        faces = "".join(font_face(k, v) for k, v in self.used.items())
        css = faces + "".join(self.css) + (
            "@media (prefers-reduced-motion: reduce){*{animation:none!important}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="{self.w}" height="{self.h}" role="img" aria-label="{escape(self.title)}">'
                f"<title>{escape(self.title)}</title><style>{css}</style>"
                f"<defs>{''.join(self.defs)}</defs>{''.join(self.body)}</svg>")


def grain(svg, p, fid="grain"):
    svg.defs.append(
        f'<filter id="{fid}" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency=".58" numOctaves="3" seed="5"/>'
        '<feColorMatrix type="saturate" values="0"/></filter>')
    return f'<rect width="{svg.w}" height="{svg.h}" filter="url(#{fid})" opacity="{p["grain"]}" pointer-events="none"/>'


def sparkle(r):
    k = r * 0.12
    return (f"M0,{-r} C{k},{-k} {k},{-k} {r},0 C{k},{k} {k},{k} 0,{r} "
            f"C{-k},{k} {-k},{k} {-r},0 C{-k},{-k} {-k},{-k} 0,{-r} Z")


def heart_leaf(s):
    return (f"M0,0 C{-s*.18},{-s*.32} {-s*.78},{-s*.42} {-s*.58},{-s*.86} "
            f"C{-s*.42},{-s*1.12} {-s*.06},{-s*1.06} 0,{-s*.78} "
            f"C{s*.06},{-s*1.06} {s*.42},{-s*1.12} {s*.58},{-s*.86} "
            f"C{s*.78},{-s*.42} {s*.18},{-s*.32} 0,0 Z")


def clover(s, p):
    leaf = "M0 0C-5-5-23-16-13-25Q-6-31 0-23Q9-31 14-24C21-14 7-8 0 0Z"
    return (f'<g transform="scale({s/22:.2f}) rotate(20)"><path d="M0 0Q8 26 -10 42" fill="none" stroke="{p["stem"]}" stroke-width="2"/>'
            + "".join(f'<g transform="rotate({a})"><path fill="{p["clover"]}" stroke="{p["stem"]}" stroke-width="1.1" d="{leaf}"/>'
                      f'<path d="M0 0V-20M0-9L7-16M0-13L-6-19" stroke="{p["stem"]}" opacity=".65"/></g>' for a in (0, 90, 180, 270)) + "</g>")


def ascii_fill(svg, chars, x, y, cols, rows, size, seed):
    """Rows of type used as print texture; the caller clips them to a shape."""
    rng = random.Random(seed)
    return "".join(svg.text(x, y + i * size * .92, "".join(rng.choice(chars) for _ in range(cols)), "bodyb", size, "currentColor",
                            track=.02, extra=f'textLength="{cols * size * .66:.0f}" xml:space="preserve"') for i in range(rows))


def glyph_grid(svg, cells, cw, size, key="bodyb"):
    """Place single glyphs on a fixed grid. cells: (row y, [(column, glyph)]) per text element."""
    return "".join(f'<text y="{y:.1f}" x="{" ".join(f"{c * cw:.1f}" for c, _ in row)}" font-family="k-{key}" font-size="{size}">{svg.t("".join(g for _, g in row), key)}</text>'
                   for y, row in cells if row)


def moon(svg, p, rad):
    """Tonight's moon as type: glyph density is the sunlight on a sphere at the real synodic age."""
    synodic = 29.530588853
    age = (NOW - datetime.datetime(2000, 1, 6, 18, 14, tzinfo=datetime.timezone.utc)).total_seconds() / 86400 % synodic
    phi = 2 * math.pi * age / synodic
    maria = ((-.34, -.42, .26, .55), (.2, -.36, .2, .5), (.42, -.12, .2, .5), (-.5, .02, .3, .5), (-.18, .3, .2, .4), (.72, -.3, .12, .5), (.1, .72, .09, -.5))
    ramp, cw, ch, bands = ".:-=+*x#%@", 5, 6.4, {}
    n, m = int(rad // cw), int(rad // ch)
    for j in range(-m, m + 1):
        for i in range(-n, n + 1):
            x, y = i * cw / rad, j * ch / rad
            if x * x + y * y > 1:
                continue
            z = math.sqrt(1 - x * x - y * y)
            sun = x * math.sin(phi) - z * math.cos(phi)
            shade = sum(k * math.exp(-((x - a) ** 2 + (y - b) ** 2) / (c * c)) for a, b, c, k in maria)
            light = max(0, sun) ** .22 * (1 - .8 * max(-.2, min(.6, shade)))
            band = 0 if sun <= .02 else 1 if light < .56 else 2
            glyph = "." if band == 0 else ramp[min(9, max(1, int(light * 10)))]
            bands.setdefault((band, j), []).append((i, glyph))
    svg.css.append(".row{animation:row .1s steps(1,end) backwards}@keyframes row{from{opacity:0}to{opacity:1}}")
    rows = "".join(f'<g class="row" style="animation-delay:{(j+m)*.11:.2f}s" fill="{(p["sky"], p["butter"], p["moon"])[b]}" fill-opacity="{(.4, .85, 1)[b]}">{glyph_grid(svg, [(j * ch + 2.4, row)], cw, 7.6)}</g>'
                   for (b, j), row in sorted(bands.items()))
    return round((1 - math.cos(phi)) * 50), (f'<circle r="{rad*1.55:.0f}" fill="{p["moon"]}" opacity=".035"/><circle r="{rad*1.22:.0f}" fill="{p["moon"]}" opacity=".045"/>'
                                            f'<circle r="{rad+3}" fill="{NIGHT}" opacity=".55"/><g transform="translate(-2.5 0)">{rows}</g>')


def water(svg, p, y, h, seed, name):
    """A flat band of water with loose printed dashes that drift; the dashes repeat every half sheet."""
    rng = random.Random(seed)
    svg.css.append(".drift{animation:drift 60s linear infinite}.drift2{animation:drift 90s linear infinite reverse}"
                   "@keyframes drift{from{transform:translateX(0)}to{transform:translateX(-600px)}}")
    layers = ["", ""]
    for i in range(int(h * 1.5)):
        x, yy, w = rng.randrange(600), y + rng.uniform(3, h), rng.randrange(8, 100)
        color = rng.choice([p["sky"], p["sky"], p["bg"], p["stem"]])
        layers[i % 2] += (f'<path d="M{x} {yy:.1f}h{w}m{600-w} 0h{w}m{600-w} 0h{w}m{600-w} 0h{w}" stroke="{color}" '
                          f'stroke-width="{rng.choice([1, 1.3, 2])}" opacity="{rng.uniform(.25, .7):.2f}"/>')
    svg.defs.append(f'<clipPath id="{name}"><rect y="{y}" width="1200" height="{h}"/></clipPath>')
    return (f'<rect y="{y}" width="1200" height="{h}" fill="{p["sky"]}" opacity=".17"/><g clip-path="url(#{name})">'
            f'<g class="drift">{layers[0]}</g><g transform="translate(-600 0)"><g class="drift2" >{layers[1]}</g></g></g>'
            f'<path d="M0 {y}H1200" stroke="{p["ink2"]}" stroke-opacity=".35"/>')


def ridge(p, base, start, end, height, color, alpha, seed):
    rng, pts = random.Random(seed), []
    for x in range(start, end + 1, 3):
        t = (x - start) / (end - start)
        amp = 1 - t if start == 0 else t
        h = height * amp * (1.06 + .2 * math.cos(x / 42) + .13 * math.sin(x / 22 + end) + .043 * math.cos(x / 6) + rng.uniform(-.05, .05))
        pts.append(f"{x},{base - h:.1f}")
    return f'<polygon points="{start},{base} {" ".join(pts)} {end},{base}" fill="{color}" opacity="{alpha}"/>'


def perforated(svg, mid, w, h, r=5.5, gap=15):
    holes = []
    n = int(w // gap)
    for i in range(n + 1):
        x = (w - n * gap) / 2 + i * gap
        holes += [f'<circle cx="{x:.1f}" cy="0" r="{r}"/>', f'<circle cx="{x:.1f}" cy="{h}" r="{r}"/>']
    n = int(h // gap)
    for i in range(n + 1):
        y = (h - n * gap) / 2 + i * gap
        holes += [f'<circle cx="0" cy="{y:.1f}" r="{r}"/>', f'<circle cx="{w}" cy="{y:.1f}" r="{r}"/>']
    svg.defs.append(f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="-10" y="-10" '
                    f'width="{w+20}" height="{h+20}"><rect width="{w}" height="{h}" fill="#fff"/>'
                    f'<g fill="#000">{"".join(holes)}</g></mask>')


# ---------------------------------------------------------------- header

PHRASES = ["machine learning engineer", "computational pathology", "GPU pipelines", "data platforms"]


def koi(svg, p):
    body = ("M56,0 C53,-12 31,-17 6,-15.5 C-14,-14 -31,-8 -42,-2.5 L-42,2.5 "
            "C-31,8 -14,14 6,15.5 C31,17 53,12 56,0 Z")
    tail = "M-40,0 C-52,-6 -60,-15 -70,-22 C-62,-8 -62,8 -70,22 C-60,15 -52,6 -40,0 Z"
    ink, fin = LIGHT["ink"], f'fill="{p["sky"]}" stroke="{LIGHT["ink"]}" stroke-width="1.2" stroke-linejoin="round"'
    patches = [(37, -4, 11, 9), (8, 5, 15, 9), (-20, -4, 10, 7)]
    svg.defs.append(f'<clipPath id="koibody"><path d="{body}"/></clipPath><clipPath id="koipatch">'
                    + "".join(f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}"/>' for x, y, a, b in patches) + "</clipPath>")
    fins = "".join(f'<path d="M27,{13*k} C20,{24*k} 8,{31*k} -4,{31*k} C3,{25*k} 8,{19*k} 12,{14*k} Z" {fin}/>'
                   f'<path d="M20,{17*k} Q12,{25*k} 3,{28*k}" fill="none" stroke="{ink}" stroke-width=".7" opacity=".5"/>' for k in (-1, 1))
    return (f'<g class="tail"><path d="{tail}" {fin}/><path d="M-44,-1 Q-56,-8 -64,-15 M-44,1 Q-56,8 -64,15" fill="none" stroke="{ink}" stroke-width=".7" opacity=".5"/></g>'
            f'{fins}<path d="{body}" fill="{p["koi"]}"/><g clip-path="url(#koibody)">'
            f'<g color="{ink}" opacity=".55">{ascii_fill(svg, ".,:. ", -40, -11, 28, 7, 5.2, 3)}</g>'
            + "".join(f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}" fill="#EBC2B2"/>' for x, y, a, b in patches)
            + f'<g clip-path="url(#koipatch)" color="{p["red"]}">{ascii_fill(svg, "#$%8X0", -32, -9, 24, 7, 5.2, 8)}</g></g>'
            f'<path d="{body}" fill="none" stroke="{ink}" stroke-width="1.5"/>'
            + "".join(f'<circle cx="45" cy="{7.5*k}" r="2.6" fill="{ink}" stroke="{p["butter"]}" stroke-width="1"/><circle cx="45.8" cy="{7.5*k-.8}" r=".8" fill="#fff"/>'
                      f'<path d="M54,{4*k} C59,{6*k} 61,{10*k} 65,{10*k}" fill="none" stroke="{p["koi"]}" stroke-width="1"/>' for k in (-1, 1)))


def cat(ink):
    return (
        f'<g fill="none" stroke="{ink}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M-7,-15 C-12,-6 -13,3 -10,7 L10,7 C13,3 12,-6 7,-15" fill="#FFFDF7"/>'
        '<path d="M-8,-21 L-9,-31 L-3,-26.5 Q0,-27.5 3,-26.5 L9,-31 L8,-21 '
        'Q8,-13 0,-13 Q-8,-13 -8,-21 Z" fill="#FFFDF7"/>'
        '<g class="cattail"><path d="M10,5 C18,6 22,-2 18,-9" stroke="#F6F0DC" stroke-width="2.4"/></g>'
        '<path d="M-3.5,-20.5 l0,1.2 M3.5,-20.5 l0,1.2" stroke-width="1.8"/>'
        '<path d="M-1.2,-17 Q0,-16 1.2,-17"/></g>'
    )


def header(p):
    W, H = 1200, 340
    svg = Svg(W, H, "Kanav Gupta - machine learning engineer, computational pathology")
    ink, bg = p["ink"], p["bg"]

    svg.defs.append(f'<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">'
                    f'<circle cx="2" cy="2" r="1" fill="{p["pine_d"]}" opacity=".35"/></pattern>'
                    f'<linearGradient id="dotfade" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                    f'<stop offset=".4" stop-color="#fff" stop-opacity="1"/></linearGradient>'
                    f'<mask id="dotmask"><rect x="760" width="440" height="{H}" fill="url(#dotfade)"/></mask>')
    svg.add(f'<rect x="760" width="440" height="{H}" fill="url(#dots)" mask="url(#dotmask)"/>')

    svg.add(f'<line x1="82" y1="92" x2="112" y2="92" stroke="{p["butter_d"]}" stroke-width="1"/>')
    svg.add(svg.text(124, 98, "COMPUTATIONAL PATHOLOGY · SINGAPORE", "bodyb", 15, p["muted"]))
    nsize = 100
    svg.add(svg.text(74, 196, "Kanav Gupta", "disp", nsize, ink))
    nw = text_width("Kanav Gupta", "disp", nsize)
    cx = 76 + nw + 46
    svg.css.append(".sway{transform-box:fill-box;transform-origin:50% 50%;animation:sway 6s ease-in-out infinite}"
                   "@keyframes sway{0%,100%{transform:rotate(-6deg)}50%{transform:rotate(6deg)}}")
    svg.add(f'<g transform="translate({cx:.1f},124)"><g class="sway">{clover(22, p)}</g></g>')

    # typing line: one group per phrase in its own time slot; a ground-coloured cover slides right
    T, slot = 18.0, 100 / len(PHRASES)
    ty, tsize, tx = 256, 30, 80
    svg.add(f'<line x1="{tx}" y1="{ty-10}" x2="{tx+22}" y2="{ty-10}" stroke="{p["butter_d"]}" stroke-width="1.2"/>')
    px = tx + 36
    svg.css.append(f".ph{{opacity:0;animation:{T}s linear infinite}}.ph0{{opacity:1}}"
                   f".cv{{animation:{T}s linear infinite}}"
                   ".cur{animation:blink 1s steps(1,end) infinite}"
                   "@keyframes blink{50%{opacity:0}}")
    for i, ph in enumerate(PHRASES):
        w = text_width(ph, "body", tsize)
        n = len(ph)
        s, e = i * slot, (i + 1) * slot
        typed, hold_end, erased = s + slot * .34, s + slot * .82, s + slot * .95
        svg.css.append(
            f".ph{i}{{animation-name:ph{i}}}"
            f"@keyframes ph{i}{{0%{{opacity:0}}{max(s-0.01,0):.2f}%{{opacity:0}}{s:.2f}%{{opacity:1}}"
            f"{e-0.01:.2f}%{{opacity:1}}{e:.2f}%{{opacity:0}}100%{{opacity:0}}}}"
            f".cv{i}{{animation-name:cv{i};transform:translateX({w+6:.1f}px)}}"
            f"@keyframes cv{i}{{0%{{transform:translateX(0)}}"
            f"{s:.2f}%{{transform:translateX(0);animation-timing-function:steps({n},end)}}"
            f"{typed:.2f}%{{transform:translateX({w+6:.1f}px)}}"
            f"{hold_end:.2f}%{{transform:translateX({w+6:.1f}px);animation-timing-function:steps({max(n//3,4)},end)}}"
            f"{erased:.2f}%{{transform:translateX(0)}}100%{{transform:translateX(0)}}}}")
        svg.add(f'<g class="ph ph{i}">'
                + svg.text(px, ty, ph, "body", tsize, p["ink2"])
                + f'<g transform="translate({px:.1f},0)"><g class="cv cv{i}">'
                f'<rect x="0" y="{ty-36}" width="{w+40:.1f}" height="52" fill="{bg}"/>'
                f'<rect class="cur" x="1" y="{ty-27}" width="1.4" height="33" fill="{p["clover_d"]}"/>'
                f"</g></g></g>")

    horizon = 292
    svg.defs.append(f'<clipPath id="card"><rect width="{W}" height="{H}"/></clipPath><clipPath id="sky"><rect width="{W}" height="{horizon}"/></clipPath>')
    mx, rng = 846, random.Random(4)
    lit, disc = moon(svg, p, 56)
    svg.add(f'<g transform="translate({mx},104)">{disc}</g>'
            + svg.text(mx, 184, f"MOON {lit}% LIT", "bodyb", 11, p["muted"], anchor="middle"))
    glints = [(horizon + 9 + k * 7, [(c, rng.choice("=~-")) for c in range(-w, w + 1) if rng.random() < .8]) for k, w in enumerate((8, 6, 7, 4, 3))]
    svg.add(ridge(p, horizon, 0, 560, 21, p["sky"], .3, 1) + ridge(p, horizon, 0, 330, 19, p["hill"], 1, 2)
            + ridge(p, horizon, 780, 1200, 30, p["sky"], .3, 3) + ridge(p, horizon, 1010, 1200, 24, p["hill"], 1, 4)
            + water(svg, p, horizon, H - horizon, 12, "headwater")
            + f'<g transform="translate({mx},0)" fill="{p["moon"]}" fill-opacity=".75">{glyph_grid(svg, glints, 5.5, 8)}</g>')

    svg.css.append(
        ".swim{animation:swim 30s linear infinite}"
        f"@keyframes swim{{from{{transform:translateX(-140px)}}to{{transform:translateX({W+140}px)}}}}"
        ".bob{animation:bob 3.4s ease-in-out infinite alternate}"
        "@keyframes bob{from{transform:translateY(-4px) rotate(-2deg)}to{transform:translateY(4px) rotate(2deg)}}"
        ".tail{transform-origin:-40px 0;animation:wag .95s ease-in-out infinite alternate}"
        "@keyframes wag{from{transform:rotate(-13deg)}to{transform:rotate(13deg)}}"
        ".rip{transform-box:fill-box;transform-origin:50% 50%;animation:rip 5.5s ease-out infinite}"
        "@keyframes rip{0%{transform:scale(.3);opacity:.6}100%{transform:scale(1.6);opacity:0}}")
    svg.add(f'<g clip-path="url(#card)"><g class="swim"><g transform="translate(0,316)"><g class="bob">'
            f'<g transform="scale(.84 .62)">{koi(svg, p)}</g></g></g></g></g>')
    for cxr, cyr, d in ((470, 318, 0), (1010, 322, 2.6)):
        svg.add(f'<ellipse class="rip" style="animation-delay:{d}s" cx="{cxr}" cy="{cyr}" rx="24" ry="5" '
                f'fill="none" stroke="{p["sky_d"]}" stroke-width="1"/>')

    # the stamp is a paper object: light palette in both modes
    L = LIGHT
    sw, sh = 176, 212
    perforated(svg, "stampmask", sw, sh)
    svg.defs.append(f'<clipPath id="stampin"><rect x="15" y="15" width="{sw-30}" height="{sh-56}"/></clipPath>')
    hills = (f'<g transform="translate(15 15) scale(1.377 1.505) translate(-11 -11)">'
             f'<path d="M11 95L54 81L80 56L90 56L117 83V115H11Z" fill="{L["sky"]}"/>'
             '<path d="M59 77L80 56H90L108 74L91 67L88 72L82 65L73 75L75 68Z" fill="#FFFDF2"/>'
             f'<path d="M11 93Q36 102 62 88T117 90V116H11Z" fill="{L["clover"]}"/><path d="M11 101Q40 89 77 102T117 101V116H11Z" fill="{L["pine_d"]}"/></g>')
    stamp = (
        f'<rect width="{sw}" height="{sh}" fill="#FFFDF7" mask="url(#stampmask)"/>'
        f'<rect x="15" y="15" width="{sw-30}" height="{sh-56}" fill="{L["clover_t"]}"/>'
        f'<g clip-path="url(#stampin)"><circle cx="116" cy="62" r="30" fill="{L["lilac"]}"/>{hills}</g>'
        f'<rect x="15" y="15" width="{sw-30}" height="{sh-56}" fill="none" stroke="{L["ink"]}" stroke-opacity=".75" stroke-width="1.3"/>'
        + svg.text(27, 41, "80", "bodyb", 15, L["ink"], track=0.04)
        + svg.text(46, 92, "幸", "jp", 38, L["ink"], anchor="middle")
        + svg.text(46, 134, "運", "jp", 38, L["ink"], anchor="middle")
        + svg.text(sw / 2, sh - 18, "GOOD LUCK", "bodyb", 12, L["ink"], anchor="middle")
    )
    svg.defs.append('<path id="pmring" d="M0,-41 A41,41 0 1,1 -0.1,-41"/>')
    mark = "#6F9F95"
    postmark = (
        f'<g fill="none" stroke="{mark}" stroke-width="1.6" opacity=".95">'
        f'<circle r="50"/><circle r="33"/>'
        + "".join(f'<path d="M-160,{y} q20,-9 40,0 t40,0 t40,0 t40,0" />' for y in (-18, -6, 6, 18))
        + "</g>"
        f'<text font-family="k-bodyb" font-size="10.5" fill="{mark}" textLength="250" lengthAdjust="spacing">'
        f'<textPath href="#pmring">{svg.t(f"SINGAPORE · {NOW:%Y} · SINGAPORE · {NOW:%Y} ·", "bodyb")}</textPath></text>'
        + svg.text(0, 5, f"{NOW:%d} {NOW:%b}".upper(), "bodyb", 13, mark, anchor="middle", track=.05)
    )
    tape = (f'<g transform="translate(150,6) rotate(36)"><path d="M-48,-13 L48,-13 l-5,6.5 l5,6.5 l-5,6.5 l5,6.5 '
            f'L-48,13 l5,-6.5 l-5,-6.5 l5,-6.5 Z" fill="{p["lilac"]}" opacity=".55"/></g>')
    svg.css.append(".cattail{transform-origin:10px 5px;animation:twitch 4s ease-in-out infinite}"
                   "@keyframes twitch{0%,80%,100%{transform:rotate(0)}88%{transform:rotate(-16deg)}94%{transform:rotate(8deg)}}")
    svg.add(f'<g transform="translate(958,64) rotate(-5)">'
            f'<rect x="3" y="5" width="{sw}" height="{sh}" fill="#000" opacity=".35" mask="url(#stampmask)"/>'
            f'{stamp}<g transform="translate(36,-1) scale(1.1)">{cat(L["ink"])}</g>{tape}</g>')
    svg.add(f'<g transform="translate(936,226) rotate(-12)">{postmark}</g>')

    svg.css.append(".tw{transform-box:fill-box;transform-origin:50% 50%;animation:tw 4s ease-in-out infinite}"
                   "@keyframes tw{0%,100%{transform:scale(.5) rotate(0);opacity:.3}50%{transform:scale(1) rotate(45deg);opacity:1}}")
    for i, (x, y, r) in enumerate(((640, 74, 11), (1160, 54, 9), (740, 226, 6))):
        svg.add(f'<g transform="translate({x},{y})"><path class="tw" style="animation-delay:{i*0.8:.1f}s" '
                f'd="{sparkle(r)}" fill="{p["butter"]}"/></g>')

    return svg


# ---------------------------------------------------------------- section heading

MID = "#8FA99B"


def heading(p, idx, word, note):
    W, H = 1200, 84
    svg = Svg(W, H, f"{idx} {word}")
    iw = text_width(idx, "bodyb", 18, track=0.06)
    ww = text_width(word, "disp", 42)
    tag_w = 26 + iw + 14 + ww + 28
    svg.add(f'<rect x="1" y="12" width="{tag_w:.1f}" height="62" rx="12" fill="{p["paper"]}" '
            f'stroke="{p["ink"]}" stroke-opacity=".14" stroke-width="1"/>')
    svg.add(svg.text(26, 52, idx, "bodyb", 18, p["butter_d"], track=0.06))
    svg.add(svg.text(26 + iw + 14, 57, word, "disp", 42, p["ink"]))
    nw = text_width(note, "bodyb", 16)
    svg.add(f'<line x1="{tag_w + 24:.1f}" y1="43" x2="{W - nw - 26:.1f}" y2="43" stroke="{MID}" '
            f'stroke-opacity=".55" stroke-width="1"/>')
    x0, x1 = tag_w + 24, W - nw - 26
    ticks = "".join(f"M{x0 + k * 12:.1f} 43v{-9 if k % 10 == 0 else -6 if k % 5 == 0 else -3.5}" for k in range(int((x1 - x0) // 12) + 1))
    svg.add(f'<path d="{ticks}" stroke="{MID}" stroke-opacity=".5" stroke-width="1"/>')
    svg.add(svg.text(W - 4, 49, note, "bodyb", 16, MID, anchor="end"))
    return svg


# ---------------------------------------------------------------- now cards

def wrap(s, key, size, width):
    lines, cur = [], ""
    for w in s.split():
        t = f"{cur} {w}".strip()
        if cur and text_width(t, key, size) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


CARD_W, CARD_H = 400, 368


def card_frame(svg, p, hue, no, tag, title, desc):
    W, H = svg.w, svg.h
    perforated(svg, "cardmask", W, H, r=6, gap=17)
    svg.add(f'<rect x="3" y="5" width="{W}" height="{H}" fill="#000" opacity=".35" mask="url(#cardmask)"/>'
            f'<rect width="{W}" height="{H}" fill="{p["paper"]}" mask="url(#cardmask)"/>'
            f'<rect x="18" y="18" width="{W-36}" height="{H-36}" fill="{p[hue+"_t"]}"/>'
            f'<rect x="18" y="18" width="{W-36}" height="{H-36}" fill="none" stroke="{p[hue+"_d"] if p["dark"] else p["ink"]}" stroke-opacity=".7" stroke-width="1.3"/>')
    svg.defs.append(f'<clipPath id="art"><rect x="19" y="62" width="{W-38}" height="124"/></clipPath>')
    svg.add(f'<g clip-path="url(#art)" color="{p[hue+"_d"]}" opacity=".3">{ascii_fill(svg, ". , : + .  ", 26, 72, 44, 12, 12, len(title))}</g>')
    svg.add(svg.text(34, 48, no, "bodyb", 15, p[hue + "_d"], track=0.1))
    svg.add(svg.text(W - 34, 48, tag, "bodyb", 15, p["muted"], anchor="end"))
    svg.add(svg.text(34, 228, title, "disp", 34, p["ink"]))
    for i, line in enumerate(wrap(desc, "body", 21, W - 66)):
        svg.add(svg.text(34, 263 + i * 29, line, "body", 21, p["ink2"]))


def card_cells(p):
    desc = "One fast multi-GPU engine for nucleus segmentation tools, built for gigapixel slides."
    svg = Svg(CARD_W, CARD_H, "Cell engine: " + desc)
    card_frame(svg, p, "clover", "NO. 01", "WSI", "Cell engine", desc)
    rnd = random.Random(11)
    cls = [p["clover"], p["butter_d"], p["sky_d"], p["lilac_d"]]
    svg.css.append(".seg{animation:march 3s linear infinite}@keyframes march{to{stroke-dashoffset:-24}}")
    spots = [(92, 98), (140, 78), (190, 104), (246, 82), (300, 104), (118, 148), (170, 152),
             (226, 140), (282, 156), (70, 150), (338, 146)]
    nuc = p["lilac_d"] if not p["dark"] else "#8A3B28"
    for i, (x, y) in enumerate(spots):
        rx, ry, a = rnd.uniform(13, 18), rnd.uniform(9, 12), rnd.uniform(0, 180)
        svg.add(f'<g transform="translate({x},{y}) rotate({a:.0f})">'
                f'<ellipse rx="{rx:.1f}" ry="{ry:.1f}" fill="#DE8F76" stroke="{p["ink"]}" stroke-width="1.5"/>'
                f'<path d="M{-rx*.55:.1f} {-ry*.2:.1f}q{rx*.4:.1f} {-ry*.45:.1f} {rx*.8:.1f} {-ry*.1:.1f}M{-rx*.3:.1f} {ry*.4:.1f}h{rx*.5:.1f}" fill="none" stroke="{nuc}" stroke-width="1.8" stroke-linecap="round"/>'
                f'<circle r="1.9" cx="{rx*.45:.1f}" cy="{ry*.2:.1f}" fill="{p["bg"]}"/>'
                f'<ellipse class="seg" rx="{rx+5:.1f}" ry="{ry+5:.1f}" fill="none" stroke="{cls[i % 4]}" '
                f'stroke-width="2" stroke-dasharray="7 5"/></g>')
    svg.css.append(".scan{animation:scan 16s steps(1,end) infinite}@keyframes scan{" + "".join(
        f"{i*12.5}%{{transform:translate({(i % 4) * 76}px,{(i // 4) * 60}px)}}" for i in range(8)) + "}")
    svg.add(f'<g class="scan"><rect x="48" y="64" width="76" height="60" fill="{LAMP}" opacity=".08"/>'
            f'<path d="M48 78V64H62M110 64H124V78M124 110V124H110M62 124H48V110" fill="none" stroke="{LAMP}" stroke-width="2"/></g>'
            f'<path d="M291 212H366M291 207V217M366 207V217" stroke="{p["ink2"]}" stroke-width="1.8"/>'
            + svg.text(328, 203, "20 µm", "bodym", 14, p["ink2"], anchor="middle"))
    return svg


def card_species(p):
    desc = "Testing whether human pathology foundation models also work on other species."
    svg = Svg(CARD_W, CARD_H, "Across species: " + desc)
    card_frame(svg, p, "sky", "NO. 02", "EMBEDDINGS", "Across species", desc)
    rnd = random.Random(5)
    groups = []
    for (cx, cy, col, n) in ((150, 110, p["sky_d"], 34), (238, 116, p["butter_d"], 30)):
        svg.add(f'<ellipse cx="{cx}" cy="{cy}" rx="66" ry="42" fill="none" stroke="{col}" '
                f'stroke-width="1.8" stroke-dasharray="3 6" stroke-linecap="round"/>')
        pts = []
        for _ in range(n):
            a, r = rnd.uniform(0, 2 * math.pi), abs(rnd.gauss(0, .45))
            pts.append((cx + 58 * r * math.cos(a), cy + 36 * r * math.sin(a), rnd.uniform(2.6, 4.4), col))
        groups.append(pts)
    query = min(groups[0], key=lambda q: abs(q[0] - 178) + abs(q[1] - 100))
    near = sorted(groups[1], key=lambda q: math.dist(q[:2], query[:2]))[:5]
    svg.css.append(".link{stroke-dasharray:4 4;animation:link 2.4s linear infinite}@keyframes link{to{stroke-dashoffset:-16}}")
    svg.add("".join(f'<path class="link" d="M{query[0]:.1f} {query[1]:.1f}L{x:.1f} {y:.1f}" stroke="{p["ink"]}" stroke-width="1.3" opacity=".8"/>' for x, y, _, _ in near))
    for x, y, rad, col in groups[0] + groups[1]:
        svg.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}" fill="{col}" stroke="{p["bg"]}" stroke-width=".9"/>')
    svg.add(f'<circle cx="{query[0]:.1f}" cy="{query[1]:.1f}" r="4.5" fill="{p["moon"]}" stroke="{p["bg"]}"/><circle cx="{query[0]:.1f}" cy="{query[1]:.1f}" r="9" fill="none" stroke="{p["moon"]}" stroke-width="1.3"/>'
            + svg.text(334, 86, "k = 5", "bodym", 14, p["ink2"], anchor="middle"))
    svg.add(svg.text(92, 177, "human", "bodym", 16, p["sky_d"]))
    svg.add(svg.text(300, 177, "other", "bodym", 16, p["butter_d"], anchor="end"))
    return svg


def card_lake(p):
    desc = "A curated store for slides, embeddings and cell tables: PostgreSQL and LanceDB on S3."
    svg = Svg(CARD_W, CARD_H, "Data lake: " + desc)
    card_frame(svg, p, "lilac", "NO. 03", "PLATFORM", "Data lake", desc)
    tones = [("#CC8459", "bronze"), ("#B4C4C0", "silver"), (p["butter"], "gold")]
    if p["dark"]:
        tones = [("#C97F57", "bronze"), ("#AFC1BC", "silver"), (p["butter_d"], "gold")]
    for i, (col, lab) in enumerate(tones):
        y = 150 - i * 34
        top = f"M200,{y-22} L282,{y} L200,{y+22} L118,{y} Z"
        side = f"M118,{y} L200,{y+22} L282,{y} L282,{y+12} L200,{y+34} L118,{y+12} Z"
        svg.add(f'<path d="{side}" fill="{col}" stroke="{p["bg"]}" stroke-width="1.6" stroke-linejoin="round"/>'
                f'<path d="{top}" fill="{col}" stroke="{p["bg"]}" stroke-width="1.6" stroke-linejoin="round"/>'
                + svg.text(296, y + 6, lab, "bodym", 16, p["ink2"]))
    svg.add(f'<path d="M86,160 L86,74 M80,82 L86,72 L92,82" fill="none" stroke="{p["lilac_d"]}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    return svg


# ---------------------------------------------------------------- PaperBrief

RUN = (1047, 120, 6)  # new papers, passed the filter, worth reading: the 3 Dec 2026 run in the PaperBrief README


def pages(svg, p):
    """A stack of papers whose text is typed; the line worth reading is marked."""
    ink, rng = LIGHT["ink"], random.Random(9)
    svg.defs.append('<clipPath id="leaf"><rect width="136" height="170" rx="3"/></clipPath>')
    out = ""
    for k, (dx, dy, a) in enumerate(((0, 8, -10), (17, 2, -2), (36, -3, 6))):
        shade = "".join(glyph_grid(svg, [(5 + y * 6, [(c, rng.choice(".:")) for c in range(28) if rng.random() < .75]) for y in range(29)], 5, 7)) if k < 2 else ""
        out += (f'<g transform="translate({82+dx},{55+dy}) rotate({a} 68 85)"><rect width="136" height="170" rx="3" fill="{("#CFC8B0", "#DFD8C2", "#F6F0DC")[k]}" stroke="{NIGHT}" stroke-width="1.6"/>'
                f'<g clip-path="url(#leaf)" fill="{ink}" fill-opacity=".45">{shade}</g>')
        if k == 2:
            line = lambda n, chars: [(c, rng.choice(chars)) for c in range(n) if c % 7 != 5 or c == n - 1]
            body = [(56 + y * 12, line(n, "#8X=+x*")) for y, n in enumerate((20, 18, 20, 13, 20, 19, 20, 17, 9)) if y != 4]
            out += (f'<g transform="translate(14 0)"><rect x="-4" y="94" width="116" height="13" fill="{p["butter"]}" opacity=".75"/>'
                    f'<g fill="#A84A33">{glyph_grid(svg, [(24, line(14, "#8X&"))], 7.4, 10.5)}</g><path d="M0 34H108" stroke="{ink}" stroke-width="1.2"/>'
                    f'<g fill="{ink}" fill-opacity=".72">{glyph_grid(svg, body, 5.4, 8)}</g><g fill="{ink}">{glyph_grid(svg, [(104, line(20, "#8X"))], 5.4, 8)}</g></g>')
        out += "</g>"
    return out


def paperbrief(p):
    W, H = 1200, 290
    svg = Svg(W, H, "PaperBrief - daily AI briefs of new research papers")
    perforated(svg, "pbmask", W, H, r=6, gap=18)
    svg.add(f'<rect x="3" y="5" width="{W}" height="{H}" fill="#000" opacity=".35" mask="url(#pbmask)"/>'
            f'<rect width="{W}" height="{H}" fill="{p["paper"]}" mask="url(#pbmask)"/>'
            f'<rect x="20" y="20" width="{W-40}" height="{H-40}" fill="none" stroke="{p["butter_d"]}" stroke-opacity="{.7 if p["dark"] else .6}" stroke-width="1"/>'
            f'<rect x="34" y="34" width="300" height="{H-68}" fill="{p["butter_t"]}"/>')
    svg.add(pages(svg, p))
    svg.css.append(".fly{animation:fly 7s ease-in-out infinite}"
                   "@keyframes fly{0%,100%{transform:translate(0,0) rotate(0)}50%{transform:translate(10px,-8px) rotate(4deg)}}")
    svg.add(f'<g transform="translate(266,40)"><g class="fly" stroke-linejoin="round"><path d="M2 23L61 4L41 52L27 36L17 47L18 30Z" stroke="#0B1511" stroke-width="2" fill="{p["clover"]}"/>'
            f'<path d="M18 30L61 4L25 34L17 47Z" fill="#477460"/><path d="M26 34L58 8L41 50Z" fill="{p["butter"]}"/></g></g>')
    ink = LIGHT["ink"]
    svg.defs.append('<clipPath id="slot"><rect x="-90" y="13" width="180" height="230"/></clipPath>')
    svg.css.append(".feed{animation:feed 18s infinite}@keyframes feed{0%{transform:translateY(-190px);opacity:1;animation-timing-function:steps(9,end)}16%{transform:translateY(0);opacity:1}"
                   "93%{transform:translateY(0);opacity:1}98%{transform:translateY(16px);opacity:0}100%{transform:translateY(16px);opacity:0}}")
    rng = random.Random(7)
    bars, bx = "", -46
    while bx < 44:
        bw = rng.choice((1.5, 2.5, 4))
        bars += f'<rect x="{bx}" y="156" width="{bw}" height="20" fill="{ink}"/>'
        bx += bw + rng.choice((2, 3))
    zig = "M-60 0V190" + "".join(f"l5 {-6 if i % 2 == 0 else 6}" for i in range(24)) + "V0Z"
    rows = (("new", f"{RUN[0]:,}", ink), ("pass filter", f"{RUN[1]}", "#4C7A3A"), ("worth it", f"{RUN[2]}", "#A84A33"))
    svg.add('<g transform="translate(1082,40)"><g clip-path="url(#slot)"><g class="feed">'
            f'<path d="{zig}" fill="#F6F0DC"/>' + svg.text(0, 42, "3 DEC 2026", "bodyb", 13, ink, anchor="middle", track=.08)
            + f'<path d="M-48 54H48M-48 140H48" stroke="{ink}" stroke-width="1.2" stroke-dasharray="3 3"/>'
            + "".join(svg.text(-48, 77 + i * 24, a, "bodym", 14, ink) + svg.text(48, 77 + i * 24, b, "bodyb", 14, c, anchor="end", track=0) for i, (a, b, c) in enumerate(rows))
            + bars + f'</g></g><rect x="-72" y="-6" width="144" height="24" rx="4" fill="#3F7263" stroke="{NIGHT}" stroke-width="1.6"/><path d="M-62 12H62" stroke="{NIGHT}" stroke-width="3" stroke-linecap="round"/></g>')
    x0 = 382
    svg.add(svg.text(x0, 82, "OPEN SOURCE · ON PYPI", "bodyb", 15, p["butter_d"]))
    svg.add(svg.text(x0 - 3, 148, "PaperBrief", "disp", 70, p["ink"]))
    svg.add(svg.text(x0, 192, "Daily AI briefs of new research papers, for any field.", "body", 26, p["ink2"]))
    cmd = "pip install paperbrief"
    cw = text_width(cmd, "bodym", 17) + 44
    svg.add(f'<rect x="{x0}" y="214" width="{cw:.1f}" height="38" rx="19" fill="none" stroke="{p["ink"]}" stroke-opacity=".55" stroke-width="1"/>')
    svg.add(svg.text(x0 + 22, 239, cmd, "bodym", 17, p["ink"]))
    svg.add(svg.text(x0 + cw + 22, 239, "arXiv · bioRxiv · PubMed · journals", "body", 17, p["muted"]))
    return svg


# ---------------------------------------------------------------- stack panel

STACK = [
    ("clover", "ML", [("python", "Python"), ("pytorch", "PyTorch"), ("nvidia", "CUDA"), (None, "timm"),
                      ("huggingface", "Hugging Face"), ("scikitlearn", "scikit-learn"), ("ray", "Ray"),
                      ("weightsandbiases", "W&B")]),
    ("butter", "IMAGING", [(None, "OpenSlide"), (None, "cuCIM"), (None, "TIAToolbox"), ("opencv", "OpenCV"),
                           (None, "scikit-image"), (None, "Shapely"), (None, "DICOM")]),
    ("sky", "DATA", [("postgresql", "PostgreSQL"), (None, "LanceDB"), ("duckdb", "DuckDB"),
                     ("apachearrow", "Arrow"), ("apacheparquet", "Parquet"), (None, "Zarr"), (None, "HDF5"),
                     ("pandas", "pandas")]),
    ("pine", "INFRA", [("docker", "Docker"), ("linux", "Linux"), (None, "SeaweedFS · S3"),
                       ("prometheus", "Prometheus"), ("grafana", "Grafana"),
                       ("githubactions", "GitHub Actions"), ("tmux", "tmux")]),
    ("lilac", "BUILD · AI", [("fastapi", "FastAPI"), ("typescript", "TypeScript"), ("nextdotjs", "Next.js"),
                             ("jupyter", "Jupyter"), ("pytest", "pytest"), ("pypi", "PyPI"), ("claude", "Claude Code"),
                             (None, "Codex")]),
]


def icon_path(slug):
    raw = (ICONS / f"{slug}.svg").read_text()
    return raw.split(' d="', 1)[1].split('"', 1)[0]


def stack(p):
    W, pad = 1200, 30
    label_w, x_max, chip_h, gap, fs, tr = pad + 124, W - pad, 42, 8, 17, 0
    rows, y = [], 28
    for hue, label, items in STACK:
        x, line_y = label_w, y
        chips = []
        for slug, name in items:
            slug = slug if slug and (ICONS / f"{slug}.svg").exists() else None
            cw = text_width(name, "bodym", fs, track=tr) + (54 if slug else 40)
            if x + cw > x_max:
                x, line_y = label_w, line_y + chip_h + 9
            chips.append((x, line_y, cw, slug, name))
            x += cw + gap
        rows.append((hue, label, y, chips))
        y = line_y + chip_h + 18
    H = y + 10
    svg = Svg(W, H, "Tech stack: " + ", ".join(n for _, _, it in STACK for _, n in it))
    for i, (hue, label, ry, chips) in enumerate(rows):
        svg.add(svg.text(pad + 4, ry + 27, label, "bodyb", 15, p[hue + "_d"]))
        for x, cy, cw, slug, name in chips:
            svg.add(f'<rect x="{x+.5:.1f}" y="{cy+.5}" width="{cw-1:.1f}" height="{chip_h-1}" rx="{chip_h/2-.5}" '
                    f'fill="{p["paper"]}" stroke="{p[hue+"_d"]}" stroke-opacity=".6" stroke-width="1"/>')
            if slug:
                svg.add(f'<g transform="translate({x+17:.1f},{cy+12}) scale(0.75)" fill="{p["ink"]}" opacity=".85">'
                        f'<path d="{icon_path(slug)}"/></g>')
                tx = x + 40
            else:
                svg.add(f'<g transform="translate({x+19:.1f},{cy+chip_h/2})"><path d="{sparkle(5)}" fill="{p[hue+"_d"]}"/></g>')
                tx = x + 30
            svg.add(svg.text(tx, cy + 27, name, "bodym", fs, p["ink"], track=tr))
    return svg


# ---------------------------------------------------------------- footer

def frog(p):
    ink = LIGHT["ink"]
    return (f'<ellipse rx="50" ry="6" fill="#477460"/><g class="hop">'
            f'<path d="M-24-3Q-26-15-18-23C-27-40-5-40-4-28H4C6-41 27-38 18-23Q26-15 24-3Z" fill="#B1CC8B" stroke="{ink}" stroke-width="2"/>'
            f'<path d="M-12-30v3M12-30v3M-8-17q8 6 16 0M-14-3l2-7M14-3l-2-7" stroke="{ink}" stroke-width="2.6" stroke-linecap="round" fill="none"/></g>')


def dipper(svg, p):
    """The Big Dipper from its real coordinates: seven stars, and faint Alcor as the eighth, which rises."""
    stars = {"Dubhe": (11.062, 61.75), "Merak": (11.031, 56.38), "Phecda": (11.897, 53.69), "Megrez": (12.257, 57.03),
             "Alioth": (12.900, 55.96), "Mizar": (13.399, 54.93), "Alkaid": (13.792, 49.31)}
    at = [((12.4 - ra) * 15 * .56 * 8, (55.5 - dec) * 8) for ra, dec in stars.values()]
    line = "M" + "L".join(f"{at[i][0]:.1f} {at[i][1]:.1f}" for i in (6, 5, 4, 3, 0, 1, 2, 3))
    svg.css.append(".st{transform-box:fill-box;transform-origin:50% 50%;animation:st 12s ease-in-out infinite}@keyframes st{0%,14%,100%{transform:scale(1)}5%{transform:scale(1.9)}}"
                   ".eighth{animation:eighth 12s ease-in-out infinite}@keyframes eighth{0%,52%{transform:translateY(14px);opacity:0}66%,94%{transform:translateY(0);opacity:1}100%{transform:translateY(0);opacity:0}}")
    return (f'<path d="{line}" fill="none" stroke="{p["sky"]}" stroke-width="1.1" stroke-dasharray="2 5" stroke-linecap="round" opacity=".8"/>'
            + "".join(f'<g transform="translate({x:.1f},{y:.1f})"><circle class="st" style="animation-delay:{(6-i)*.8:.1f}s" r="3" fill="{p["moon"]}"/></g>' for i, (x, y) in enumerate(at))
            + f'<g transform="translate({at[5][0]+5:.1f},{at[5][1]-15:.1f})"><g class="eighth"><path d="{sparkle(9)}" fill="{LAMP}"/></g></g>'
            + f'<path d="M{at[0][0]+7:.1f} {at[0][1]:.1f}h16" stroke="{p["muted"]}" stroke-width="1"/>' + svg.text(at[0][0] + 28, at[0][1] + 4, "11h 04m  +61.8°", "bodym", 12, p["muted"], extra='xml:space="preserve"'))


def footer(p, cal):
    W, H, shore = 1200, 336, 236
    svg = Svg(W, H, "七転び八起き - fall seven times, rise eight")
    far, near = "M0 85Q94 75 186 120T423 180", "M0 105Q102 112 184 145T366 180"
    far2, near2 = "M1200 71Q1071 85 985 135T744 180", "M1200 108Q1110 115 1000 160L908 180"
    lines = "".join(f'<path transform="translate(0 {k*13})" d="{near}{near2}"/>' for k in range(1, 6))
    svg.defs.append('<clipPath id="land"><path d="M0 105Q102 112 184 145T366 180H0ZM1200 108Q1110 115 1000 160L908 180H1200Z"/></clipPath>')
    svg.add(f'<g transform="translate(190,72) rotate(-4)">{dipper(svg, p)}</g>'
            f'<g transform="translate(0 {shore-180})"><path fill="#24403A" d="{far}H0Z{far2}H1200Z"/><path fill="{p["hill"]}" d="{near}H0Z{near2}H1200Z"/>'
            f'<g fill="none" stroke="{p["clover"]}" stroke-width="1" stroke-opacity=".38"><path d="{near}{near2}"/><g clip-path="url(#land)">{lines}</g></g></g>')
    svg.add(svg.text(W / 2, 92, "七転び八起き", "jp", 46, p["ink"], anchor="middle", track=0.14))
    svg.add(svg.text(W / 2, 138, "fall seven times, rise eight", "body", 24, p["ink2"], anchor="middle"))
    for i, (x, y, r) in enumerate(((878, 137, 6), (1012, 109, 9))):
        svg.add(f'<g transform="translate({x},{y})"><path class="tw" style="animation-delay:{i*.7:.1f}s" d="{sparkle(r)}" fill="{p["butter"]}"/></g>')
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"][-52:]]
    peak = max(totals) or 1
    svg.css.append(".reed{animation:reed 6s ease-in-out infinite alternate}@keyframes reed{from{transform:skewX(-1.5deg)}to{transform:skewX(2deg)}}"
                   ".hop{animation:hop 4.5s ease-in-out infinite}@keyframes hop{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}")
    reeds = ""
    for i, value in enumerate(totals):
        n, x = math.ceil(7 * math.sqrt(value / peak)), 45 + i * 22
        if not n:
            continue
        reeds += f'<path d="M{x} 0V{-n*9}M{x-5} -8L{x} -1L{x+5} -8" stroke="{p["ink"]}"/>'
        reeds += "".join(f'<path d="M{x} {-k*9+2}l{5 if (i+k) % 2 else -5} -7" stroke="{p["clover"]}"/>' for k in range(1, n))
        reeds += f'<path d="M{x} {-n*9-1}v-6" stroke="{p["butter"]}" stroke-width="2.6"/>'
    svg.add(f'<g transform="translate(0 {shore})"><g class="reed" fill="none" stroke-width="1.5" stroke-linecap="round">{reeds}</g></g>')
    svg.add(water(svg, p, shore, 58, 42, "footwater"))
    svg.add(svg.text(W / 2, H - 13, f"1 REED = 1 WEEK   ·   REDRAWN {NOW:%d.%m.%y} BY BUILD.PY", "bodyb", 12, p["muted"], anchor="middle", track=.12, extra='xml:space="preserve"'))
    svg.add(f'<g transform="translate(291 {shore+25})">{frog(p)}</g>')
    return svg


def intro(p):
    svg = Svg(1200, 112, "intro")
    svg.add(svg.text(600, 46, "Machine learning and data systems for pathology.", "body", 30, p["ink2"], anchor="middle"))
    svg.add(svg.text(600, 90, "SINGAPORE · NUS · KANAV@NUS.EDU.SG", "bodyb", 15, p["muted"], anchor="middle"))
    return svg


CAL_QUERY = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{"
             "totalContributions weeks{contributionDays{date contributionCount contributionLevel weekday}}}}}}")


def fetch_calendar(login="Kakarrxt"):
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": CAL_QUERY, "variables": {"login": login}}).encode(),
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
        data = json.load(urllib.request.urlopen(req, timeout=30))
    else:
        out = subprocess.run(["gh", "api", "graphql", "-f", f"query={CAL_QUERY}", "-f", f"login={login}"],
                             check=True, capture_output=True, text=True).stdout
        data = json.loads(out)
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


LEVELS = {"NONE": "#22342B", "FIRST_QUARTILE": "#3B5C43", "SECOND_QUARTILE": "#5F8553",
          "THIRD_QUARTILE": "#A9C678", "FOURTH_QUARTILE": "#F6CF7C"}


def calendar(p, cal):
    W, cell, gap = 1200, 18, 4.2
    weeks = cal["weeks"]
    x0 = (W - (len(weeks) * (cell + gap) - gap)) / 2
    y0 = 92
    svg = Svg(W, y0 + 7 * (cell + gap) + 24, "contribution calendar")
    svg.add(svg.text(x0, 34, f'{cal["totalContributions"]:,} contributions in the last year', "body", 22, p["ink2"]))
    lx = W - x0 - 50
    for i, col in enumerate(reversed(list(LEVELS.values()))):
        svg.add(f'<rect x="{lx - 14 - i * 20:.1f}" y="20" width="14" height="14" rx="3.5" fill="{col}"/>')
    svg.add(svg.text(lx - 14 - 4 * 20 - 10, 32, "less", "body", 15, p["muted"], anchor="end"))
    svg.add(svg.text(lx + 8, 32, "more", "body", 15, p["muted"]))
    days = [d for w in weeks for d in w["contributionDays"]]
    best = max(days, key=lambda d: d["contributionCount"])
    today = days[-1]["date"]
    when = datetime.date.fromisoformat(best["date"])
    cx = x0 + text_width(f'{cal["totalContributions"]:,} contributions in the last year', "body", 22) + 34
    svg.add(f'<path transform="translate({cx:.1f},27)" d="{sparkle(9)}" fill="#C4654B"/>'
            + svg.text(cx + 18, 34, f'best day {when.day} {when:%b}, {best["contributionCount"]}', "body", 18, p["muted"]))
    svg.css.append(".today{transform-box:fill-box;transform-origin:50% 50%;animation:today 2.4s ease-in-out infinite}"
                   "@keyframes today{0%,100%{transform:scale(1)}50%{transform:scale(1.35)}}")
    last_month = None
    for wi, w in enumerate(weeks):
        x = x0 + wi * (cell + gap)
        first = w["contributionDays"][0]["date"]
        month = datetime.date.fromisoformat(first).strftime("%b")
        if month != last_month and wi < len(weeks) - 2:
            if last_month is not None or datetime.date.fromisoformat(first).day <= 7:
                svg.add(svg.text(x, y0 - 12, month.upper(), "bodyb", 13, p["muted"], track=0.08))
            last_month = month
        for d in w["contributionDays"]:
            y = y0 + d["weekday"] * (cell + gap)
            cls = ' class="today"' if d["date"] == today else ""
            svg.add(f'<rect{cls} x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="4.5" '
                    f'fill="{LEVELS[d["contributionLevel"]]}"><title>{d["date"]}: {d["contributionCount"]}</title></rect>')
            if d is best:
                svg.add(f'<g transform="translate({x + cell / 2:.1f},{y + cell / 2:.1f})">'
                        f'<path d="{sparkle(8)}" fill="#C4654B" stroke="{p["bg"]}" stroke-width=".6"/></g>')
    return svg


def compose(p, rows, title):
    """rows: (svg, x, y, width); ids get a per-piece prefix so pieces cannot clash."""
    W = 1200
    H = max(y + svg.h * w / svg.w for svg, x, y, w in rows) + 0
    sheet = Svg(W, round(H), title)
    sheet.defs.append(f'<clipPath id="sheet"><rect width="{W}" height="{round(H)}" rx="30"/></clipPath>')
    parts = [f'<g clip-path="url(#sheet)"><rect width="{W}" height="{round(H)}" fill="{p["bg"]}"/>']
    css_seen = set()
    for i, (svg, x, y, w) in enumerate(rows):
        pre = f"p{i}-"
        inner = "<defs>" + "".join(svg.defs) + "</defs>" + "".join(svg.body)
        for ident in set(re.findall(r'id="([^"]+)"', inner)):
            inner = (inner.replace(f'id="{ident}"', f'id="{pre}{ident}"')
                     .replace(f"url(#{ident})", f"url(#{pre}{ident})")
                     .replace(f'href="#{ident}"', f'href="#{pre}{ident}"'))
        h = svg.h * w / svg.w
        parts.append(f'<svg x="{x}" y="{y:.1f}" width="{w}" height="{h:.1f}" viewBox="0 0 {svg.w} {svg.h}">{inner}</svg>')
        for k, v in svg.used.items():
            sheet.used.setdefault(k, set()).update(v)
        for c in svg.css:
            if c not in css_seen:
                css_seen.add(c)
                sheet.css.append(c)
    parts.append(grain(sheet, p) + "</g>")
    parts.append(f'<rect x=".5" y=".5" width="{W-1}" height="{round(H)-1}" rx="29.5" fill="none" '
                 f'stroke="{p["ink"]}" stroke-opacity=".12" stroke-width="1"/>')
    sheet.add(*parts)
    return sheet


def main():
    p = DARK
    M, IW = 44, 1112
    rows, y = [], 0

    def put(svg, x=M, w=IW, gap=0):
        nonlocal y
        rows.append((svg, x, y, w))
        y += svg.h * w / svg.w + gap

    put(header(p), 0, 1200)
    put(intro(p), gap=18)
    put(heading(p, "01", "now", "WHAT I AM BUILDING"), gap=10)
    cw, cg = (IW - 2 * 30) / 3, 30
    cards = [card_cells(p), card_species(p), card_lake(p)]
    for i, c in enumerate(cards):
        rows.append((c, M + i * (cw + cg), y, cw))
    y += CARD_H * cw / CARD_W + 44
    put(heading(p, "02", "featured", "OPEN SOURCE"), gap=10)
    put(paperbrief(p), gap=44)
    put(heading(p, "03", "stack", "TOOLS I USE"), gap=4)
    put(stack(p), gap=30)
    put(heading(p, "04", "activity", "DRAWN DAILY"), gap=6)
    cal = fetch_calendar()
    put(calendar(p, cal), gap=10)
    put(footer(p, cal), 0, 1200)
    sheet = compose(p, rows, "Kanav Gupta: machine learning and data systems for pathology")
    OUT.mkdir(exist_ok=True)
    data = sheet.render()
    (OUT / "profile.svg").write_text(data, encoding="utf-8")
    print(f"profile.svg {len(data)/1024:.1f} KB, {sheet.w}x{sheet.h}")


if __name__ == "__main__":
    main()
