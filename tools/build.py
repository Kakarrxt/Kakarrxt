"""Build the profile SVGs (light + dark) from one palette; fonts are subset and embedded per file."""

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
    bg="#F5F1E1", paper="#FFFDF7", ink="#0F3A28", ink2="#3E6B4F", muted="#7A9183", line="#0F3A28",
    clover="#9FBE72", clover_d="#6E8F45", clover_t="#E6EED5",
    pine="#9CC3A4", pine_d="#5E8F6C", pine_t="#E0ECE2",
    butter="#DFC079", butter_d="#B08A35", butter_t="#F5EBCD",
    sky="#93BAD0", sky_d="#5B8AA5", sky_t="#E0ECF3",
    lilac="#B295C4", lilac_d="#7E5E96", lilac_t="#ECE3F1",
    koi="#FBF7EA", grain=0.06, dark=False,
)
DARK = dict(
    bg="#101D16", paper="#182920", ink="#EEF3E6", ink2="#C6DFCB", muted="#A6BBAC", line="#EEF3E6",
    clover="#B2CE86", clover_d="#A9C97E", clover_t="#243A23",
    pine="#B4D6BA", pine_d="#98C4A2", pine_t="#20372B",
    butter="#EAD592", butter_d="#E2C66E", butter_t="#3A331E",
    sky="#AECFE1", sky_d="#92BFD6", sky_t="#1D3341",
    lilac="#C6ABD6", lilac_d="#BFA2D3", lilac_t="#31293D",
    koi="#EFE8D4", grain=0.04, dark=True,
)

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
        '<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7"/>'
        '<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1.2 -0.25"/></filter>')
    return (f'<rect width="{svg.w}" height="{svg.h}" filter="url(#{fid})" opacity="{p["grain"]}" '
            f'style="mix-blend-mode:{"screen" if p["dark"] else "multiply"}" pointer-events="none"/>')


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
    leaves = "".join(
        f'<g transform="rotate({a})"><path d="{heart_leaf(s)}" fill="{p["clover"]}" '
        f'stroke="{p["clover_d"]}" stroke-width="1"/>'
        f'<path d="M0,{-s*.12} L0,{-s*.64}" stroke="{p["clover_d"]}" stroke-width=".8" '
        f'stroke-linecap="round" opacity=".6"/></g>'
        for a in (45, 135, 225, 315))
    stem = (f'<path d="M0,0 C{s*.15},{s*.7} {s*.45},{s*1.1} {s*.9},{s*1.45}" fill="none" '
            f'stroke="{p["clover_d"]}" stroke-width="1.6" stroke-linecap="round"/>')
    return stem + leaves + f'<circle r="{s*.08}" fill="{p["clover_d"]}"/>'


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


def koi(p):
    body = ("M56,0 C53,-12 31,-17 6,-15.5 C-14,-14 -31,-8 -42,-2.5 L-42,2.5 "
            "C-31,8 -14,14 6,15.5 C31,17 53,12 56,0 Z")
    tail = "M-40,0 C-52,-6 -60,-15 -68,-21 C-63,-8 -63,8 -68,21 C-60,15 -52,6 -40,0 Z"
    ink = "#0F3A28"
    return (
        f'<g class="tail"><path d="{tail}" fill="{p["butter"]}" opacity=".7" stroke="{ink}" '
        f'stroke-opacity=".3" stroke-width=".8"/></g>'
        f'<ellipse cx="22" cy="-16" rx="11" ry="4.5" transform="rotate(-28 22 -16)" fill="{p["butter"]}" opacity=".65"/>'
        f'<ellipse cx="22" cy="16" rx="11" ry="4.5" transform="rotate(28 22 16)" fill="{p["butter"]}" opacity=".65"/>'
        f'<clipPath id="koibody"><path d="{body}"/></clipPath>'
        f'<path d="{body}" fill="{p["koi"]}" stroke="{ink}" stroke-opacity=".35" stroke-width=".9"/>'
        f'<g clip-path="url(#koibody)"><ellipse cx="34" cy="-8" rx="16" ry="10" fill="{p["butter"]}"/>'
        f'<ellipse cx="2" cy="6" rx="14" ry="9" fill="{p["butter_d"]}" opacity=".8"/>'
        f'<ellipse cx="-26" cy="-3" rx="9" ry="6" fill="{p["butter"]}"/></g>'
        f'<circle cx="46" cy="-5" r="1.9" fill="{ink}"/>'
        f'<path d="M55,3 C58,6 60,9 63,10" fill="none" stroke="{ink}" stroke-opacity=".4" stroke-width=".8"/>'
    )


def cat(ink):
    return (
        f'<g fill="none" stroke="{ink}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M-7,-15 C-12,-6 -13,3 -10,7 L10,7 C13,3 12,-6 7,-15" fill="#FFFDF7"/>'
        '<path d="M-8,-21 L-9,-31 L-3,-26.5 Q0,-27.5 3,-26.5 L9,-31 L8,-21 '
        'Q8,-13 0,-13 Q-8,-13 -8,-21 Z" fill="#FFFDF7"/>'
        '<g class="cattail"><path d="M10,5 C18,6 22,-2 18,-9"/></g>'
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

    def wave(y, amp, wl, phase):
        pts = [f"M0,{H}"]
        for x in range(0, 2 * W + 1, 20):
            pts.append(f"L{x},{y + amp * math.sin(2 * math.pi * x / wl + phase):.1f}")
        pts.append(f"L{2*W},{H} Z")
        return "".join(pts)

    svg.css.append(".drift{animation:drift 18s linear infinite}.drift2{animation:drift 26s linear infinite reverse}"
                   f"@keyframes drift{{from{{transform:translateX(0)}}to{{transform:translateX(-{W/2}px)}}}}")
    svg.defs.append(f'<clipPath id="card"><rect width="{W}" height="{H}"/></clipPath>')
    svg.add(f'<g clip-path="url(#card)">'
            f'<g class="drift2"><path d="{wave(320, 4, 300, 1.2)}" fill="{"#2B4433" if p["dark"] else p["pine"]}" opacity="{1 if p["dark"] else .18}"/></g>'
            f'<g class="drift"><path d="{wave(327, 3, 200, 0)}" fill="{"#3B5E4C" if p["dark"] else p["sky"]}" opacity="{1 if p["dark"] else .24}"/></g></g>')

    svg.css.append(
        ".swim{animation:swim 30s linear infinite}"
        f"@keyframes swim{{from{{transform:translateX(-140px)}}to{{transform:translateX({W+140}px)}}}}"
        ".bob{animation:bob 3.4s ease-in-out infinite alternate}"
        "@keyframes bob{from{transform:translateY(-4px) rotate(-2deg)}to{transform:translateY(4px) rotate(2deg)}}"
        ".tail{transform-origin:-40px 0;animation:wag .95s ease-in-out infinite alternate}"
        "@keyframes wag{from{transform:rotate(-13deg)}to{transform:rotate(13deg)}}"
        ".rip{transform-box:fill-box;transform-origin:50% 50%;animation:rip 5.5s ease-out infinite}"
        "@keyframes rip{0%{transform:scale(.3);opacity:.6}100%{transform:scale(1.6);opacity:0}}")
    svg.add(f'<g clip-path="url(#card)"><g class="swim"><g transform="translate(0,302)"><g class="bob">'
            f'<g transform="scale(.76)">{koi(p)}</g></g></g></g></g>')
    for cxr, cyr, d in ((470, 320, 0), (1010, 323, 2.6)):
        svg.add(f'<ellipse class="rip" style="animation-delay:{d}s" cx="{cxr}" cy="{cyr}" rx="24" ry="5" '
                f'fill="none" stroke="{p["sky_d"]}" stroke-width="1"/>')

    # the stamp is a paper object: light palette in both modes
    L = LIGHT
    sw, sh = 176, 212
    perforated(svg, "stampmask", sw, sh)
    svg.defs.append(f'<clipPath id="stampin"><rect x="15" y="15" width="{sw-30}" height="{sh-56}"/></clipPath>')
    hills = (f'<path d="M15,150 C50,118 78,112 110,128 C132,138 150,126 163,118 L163,173 L15,173 Z" fill="{L["pine"]}"/>'
             f'<path d="M15,162 C46,142 80,140 104,152 C126,162 146,152 163,146 L163,173 L15,173 Z" fill="{L["clover"]}"/>')
    stamp = (
        f'<rect width="{sw}" height="{sh}" fill="#FFFDF7" mask="url(#stampmask)"/>'
        f'<rect x="15" y="15" width="{sw-30}" height="{sh-56}" fill="{L["clover_t"]}"/>'
        f'<g clip-path="url(#stampin)"><circle cx="118" cy="64" r="28" fill="{L["butter"]}"/>{hills}</g>'
        f'<rect x="15" y="15" width="{sw-30}" height="{sh-56}" fill="none" stroke="{L["ink"]}" stroke-opacity=".45" stroke-width=".9"/>'
        + svg.text(27, 41, "80", "bodyb", 15, L["ink"], track=0.04)
        + svg.text(46, 92, "幸", "jp", 38, L["ink"], anchor="middle")
        + svg.text(46, 134, "運", "jp", 38, L["ink"], anchor="middle")
        + svg.text(sw / 2, sh - 18, "GOOD LUCK", "bodyb", 12, L["ink"], anchor="middle")
    )
    svg.defs.append('<path id="pmring" d="M0,-41 A41,41 0 1,1 -0.1,-41"/>')
    postmark = (
        f'<g fill="none" stroke="{ink}" stroke-width="1.3" opacity=".42">'
        f'<circle r="50"/><circle r="33"/>'
        + "".join(f'<path d="M-160,{y} q20,-9 40,0 t40,0 t40,0 t40,0" />' for y in (-18, -6, 6, 18))
        + "</g>"
        f'<text font-family="k-bodyb" font-size="10.5" fill="{ink}" opacity=".5" textLength="250" lengthAdjust="spacing">'
        f'<textPath href="#pmring">{svg.t("SINGAPORE · 2026 · SINGAPORE · 2026 ·", "bodyb")}</textPath></text>'
        + svg.text(0, 5, "DEC", "bodyb", 12, ink, anchor="middle", extra='opacity=".5"')
    )
    tape = (f'<g transform="translate(150,6) rotate(36)"><path d="M-48,-13 L48,-13 l-5,6.5 l5,6.5 l-5,6.5 l5,6.5 '
            f'L-48,13 l5,-6.5 l-5,-6.5 l5,-6.5 Z" fill="{p["lilac"]}" opacity=".55"/></g>')
    svg.css.append(".cattail{transform-origin:10px 5px;animation:twitch 4s ease-in-out infinite}"
                   "@keyframes twitch{0%,80%,100%{transform:rotate(0)}88%{transform:rotate(-16deg)}94%{transform:rotate(8deg)}}")
    svg.add(f'<g transform="translate(958,64) rotate(-5)">'
            f'<rect x="3" y="5" width="{sw}" height="{sh}" fill="{ink}" opacity=".08" mask="url(#stampmask)"/>'
            f'{stamp}<g transform="translate(36,-1) scale(1.1)">{cat(L["ink"])}</g>{tape}</g>')
    svg.add(f'<g transform="translate(944,258) rotate(-12)">{postmark}</g>')

    svg.css.append(".tw{transform-box:fill-box;transform-origin:50% 50%;animation:tw 4s ease-in-out infinite}"
                   "@keyframes tw{0%,100%{transform:scale(.5) rotate(0);opacity:.3}50%{transform:scale(1) rotate(45deg);opacity:1}}")
    for i, (x, y, r) in enumerate(((640, 74, 11), (830, 124, 8), (900, 300, 6), (1160, 54, 9), (720, 220, 5))):
        svg.add(f'<g transform="translate({x},{y})"><path class="tw" style="animation-delay:{i*0.8:.1f}s" '
                f'd="{sparkle(r)}" fill="{p["butter"]}"/></g>')

    return svg


# ---------------------------------------------------------------- section heading

MID = "#7F9A88"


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
    svg.add(f'<rect x="3" y="5" width="{W}" height="{H}" fill="{p["ink"]}" opacity=".08" mask="url(#cardmask)"/>'
            f'<rect width="{W}" height="{H}" fill="{p["paper"]}" mask="url(#cardmask)"/>'
            f'<rect x="18" y="18" width="{W-36}" height="{H-36}" fill="{p[hue+"_t"]}"/>'
            f'<rect x="18" y="18" width="{W-36}" height="{H-36}" fill="none" stroke="{p[hue+"_d"] if p["dark"] else p["ink"]}" stroke-opacity="{.55 if p["dark"] else .3}" stroke-width="1"/>')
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
    cls = [p["clover_d"], p["butter_d"], p["sky_d"], p["lilac_d"]]
    svg.css.append(".seg{animation:march 3s linear infinite}@keyframes march{to{stroke-dashoffset:-24}}")
    spots = [(92, 98), (140, 78), (190, 104), (246, 82), (300, 104), (118, 148), (170, 152),
             (226, 140), (282, 156), (70, 150), (338, 146)]
    nuc = p["lilac_d"] if not p["dark"] else "#8D6FA6"
    for i, (x, y) in enumerate(spots):
        rx, ry, a = rnd.uniform(13, 18), rnd.uniform(9, 12), rnd.uniform(0, 180)
        svg.add(f'<g transform="translate({x},{y}) rotate({a:.0f})">'
                f'<ellipse rx="{rx:.1f}" ry="{ry:.1f}" fill="{nuc}" opacity=".78"/>'
                f'<ellipse rx="{rx*.32:.1f}" ry="{ry*.3:.1f}" cx="{rx*.2:.1f}" fill="{p["ink"]}" opacity=".25"/>'
                f'<ellipse class="seg" rx="{rx+5:.1f}" ry="{ry+5:.1f}" fill="none" stroke="{cls[i % 4]}" '
                f'stroke-width="2" stroke-dasharray="7 5"/></g>')
    return svg


def card_species(p):
    desc = "Testing whether human pathology foundation models also work on other species."
    svg = Svg(CARD_W, CARD_H, "Across species: " + desc)
    card_frame(svg, p, "sky", "NO. 02", "EMBEDDINGS", "Across species", desc)
    rnd = random.Random(5)
    for (cx, cy, col, n) in ((150, 110, p["sky_d"], 34), (238, 116, p["butter_d"], 30)):
        svg.add(f'<ellipse cx="{cx}" cy="{cy}" rx="66" ry="42" fill="none" stroke="{col}" '
                f'stroke-width="1.5" stroke-dasharray="3 6" stroke-linecap="round"/>')
        for _ in range(n):
            a, r = rnd.uniform(0, 2 * math.pi), abs(rnd.gauss(0, .45))
            x, y = cx + 58 * r * math.cos(a), cy + 36 * r * math.sin(a)
            svg.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.uniform(2.6, 4.4):.1f}" fill="{col}" opacity=".85"/>')
    svg.add(svg.text(92, 177, "human", "bodym", 16, p["sky_d"]))
    svg.add(svg.text(300, 177, "other", "bodym", 16, p["butter_d"], anchor="end"))
    return svg


def card_lake(p):
    desc = "A curated store for slides, embeddings and cell tables: PostgreSQL and LanceDB on S3."
    svg = Svg(CARD_W, CARD_H, "Data lake: " + desc)
    card_frame(svg, p, "lilac", "NO. 03", "PLATFORM", "Data lake", desc)
    tones = [("#C9A27A", "bronze"), ("#B9BEC4", "silver"), (p["butter"], "gold")]
    if p["dark"]:
        tones = [("#A98563", "bronze"), ("#9EA4AA", "silver"), (p["butter_d"], "gold")]
    for i, (col, lab) in enumerate(tones):
        y = 150 - i * 34
        top = f"M200,{y-22} L282,{y} L200,{y+22} L118,{y} Z"
        side = f"M118,{y} L200,{y+22} L282,{y} L282,{y+12} L200,{y+34} L118,{y+12} Z"
        svg.add(f'<path d="{side}" fill="{col}" opacity=".55" stroke="{p["ink"]}" stroke-opacity=".35"/>'
                f'<path d="{top}" fill="{col}" stroke="{p["ink"]}" stroke-opacity=".45" stroke-width="1.2"/>'
                + svg.text(296, y + 6, lab, "bodym", 16, p["ink2"]))
    svg.add(f'<path d="M86,160 L86,74 M80,82 L86,72 L92,82" fill="none" stroke="{p["lilac_d"]}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    return svg


# ---------------------------------------------------------------- PaperBrief

def paperbrief(p):
    W, H = 1200, 290
    svg = Svg(W, H, "PaperBrief - daily AI briefs of new research papers")
    perforated(svg, "pbmask", W, H, r=6, gap=18)
    svg.add(f'<rect x="3" y="5" width="{W}" height="{H}" fill="{p["ink"]}" opacity=".07" mask="url(#pbmask)"/>'
            f'<rect width="{W}" height="{H}" fill="{p["paper"]}" mask="url(#pbmask)"/>'
            f'<rect x="20" y="20" width="{W-40}" height="{H-40}" fill="none" stroke="{p["butter_d"]}" stroke-opacity="{.7 if p["dark"] else .6}" stroke-width="1"/>'
            f'<rect x="34" y="34" width="300" height="{H-68}" fill="{p["butter_t"]}"/>')
    for i, (dx, dy, a) in enumerate(((0, 8, -9), (14, 2, -2), (28, -4, 6))):
        lines = "".join(f'<rect x="18" y="{36+k*16}" width="{[88,70,92,58,80][k]}" height="3" rx="1.5" '
                        f'fill="{p["ink"]}" opacity=".22"/>' for k in range(5)) if i == 2 else ""
        head = f'<rect x="18" y="18" width="66" height="6" rx="3" fill="{p["butter_d"]}" opacity=".8"/>' if i == 2 else ""
        svg.add(f'<g transform="translate({102+dx},{56+dy}) rotate({a} 64 80)">'
                f'<rect width="124" height="156" rx="4" fill="{p["paper"]}" stroke="{p["ink"]}" stroke-opacity=".35" stroke-width="1"/>'
                f'{head}{lines}</g>')
    svg.css.append(".fly{animation:fly 7s ease-in-out infinite}"
                   "@keyframes fly{0%,100%{transform:translate(0,0) rotate(0)}50%{transform:translate(10px,-8px) rotate(4deg)}}")
    svg.add(f'<g transform="translate(266,62)"><g class="fly"><path d="M0,14 L40,0 L22,34 L17,22 Z" fill="{p["paper"]}" '
            f'stroke="{p["ink"]}" stroke-opacity=".5" stroke-width="1" stroke-linejoin="round"/>'
            f'<path d="M17,22 L40,0" stroke="{p["ink"]}" stroke-opacity=".5" stroke-width=".9"/></g></g>')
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
    ink = p["ink"]
    return (f'<g fill="{p["clover_t"]}" stroke="{ink}" stroke-width="1.3" '
            f'stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M-24,4 C-26,-12 -12,-20 0,-20 C12,-20 26,-12 24,4 Z"/>'
            '<circle cx="-11" cy="-20" r="7"/><circle cx="11" cy="-20" r="7"/>'
            f'<circle cx="-11" cy="-20" r="2" fill="{ink}"/><circle cx="11" cy="-20" r="2" fill="{ink}"/>'
            '<path d="M-10,-7 Q0,-1 10,-7" fill="none"/>'
            '<path d="M-24,4 C-30,2 -34,6 -30,8 M24,4 C30,2 34,6 30,8" fill="none"/></g>')


def footer(p):
    W, H = 1200, 290
    svg = Svg(W, H, "七転び八起き - fall seven times, rise eight")
    svg.add(svg.text(W / 2, 92, "七転び八起き", "jp", 46, p["ink"], anchor="middle", track=0.14))
    svg.add(svg.text(W / 2, 138, "fall seven times, rise eight", "body", 24, p["ink2"], anchor="middle"))

    def wave(y, amp, wl, phase):
        pts = [f"M0,{H}"]
        for x in range(0, 2 * W + 1, 16):
            pts.append(f"L{x},{y + amp * math.sin(2 * math.pi * x / wl + phase):.1f}")
        pts.append(f"L{2*W},{H} Z")
        return "".join(pts)

    svg.css.append(".w1{animation:fd 21s linear infinite}.w2{animation:fd 15s linear infinite reverse}"
                   ".w3{animation:fd 10s linear infinite}"
                   f"@keyframes fd{{from{{transform:translateX(0)}}to{{transform:translateX(-{W/2}px)}}}}"
                   ".hop{animation:hop 4.5s ease-in-out infinite}"
                   "@keyframes hop{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}")
    if p["dark"]:
        (c1, o1), (c2, o2), (c3, o3) = ("#2B4433", 1), ("#3F6440", 1), ("#6A9650", 1)
    else:
        (c1, o1), (c2, o2), (c3, o3) = (p["pine"], .4), (p["clover"], .5), (p["clover_d"], .5)
    svg.defs.append(f'<clipPath id="fclip"><rect y="-40" width="{W}" height="{H+40}" rx="30"/></clipPath>')
    svg.add(f'<g clip-path="url(#fclip)">'
            f'<g class="w1"><path d="{wave(198, 8, 300, 0)}" fill="{c1}" opacity="{o1}"/></g>'
            f'<g class="w2"><path d="{wave(224, 7, 240, 1.4)}" fill="{c2}" opacity="{o2}"/></g>'
            f'<g class="w3"><path d="{wave(254, 5, 200, 2.2)}" fill="{c3}" opacity="{o3}"/></g></g>')
    svg.add(f'<g transform="translate(1010,208)"><g class="hop"><g transform="scale(.9)">{frog(p)}</g></g></g>')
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


LEVELS = {"NONE": "#E9E4D2", "FIRST_QUARTILE": "#CFE0B5", "SECOND_QUARTILE": "#B2CE86",
          "THIRD_QUARTILE": "#8FB063", "FOURTH_QUARTILE": "#5E8F45"}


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
                        f'<path d="{sparkle(7)}" fill="{p["butter"]}" stroke="{p["butter_d"]}" stroke-width=".8"/></g>')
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
    p = LIGHT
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
    put(calendar(p, fetch_calendar()), gap=10)
    put(footer(p), 0, 1200)
    sheet = compose(p, rows, "Kanav Gupta: machine learning and data systems for pathology")
    OUT.mkdir(exist_ok=True)
    data = sheet.render()
    (OUT / "profile.svg").write_text(data, encoding="utf-8")
    print(f"profile.svg {len(data)/1024:.1f} KB, {sheet.w}x{sheet.h}")


if __name__ == "__main__":
    main()
