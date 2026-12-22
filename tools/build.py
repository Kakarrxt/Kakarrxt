"""Draw the profile from a single snapshot of the GitHub contribution calendar."""

import datetime as dt
import json
import math
import os
import random
import subprocess
import urllib.request
from collections import defaultdict
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

TOOLS = Path(__file__).resolve().parent
OUT = TOOLS.parent / "assets"
MINCHO = "ZenOldMincho-SemiBold"
MARU = "ZenMaruGothic-Bold"
LIGHT = dict(paper="#F6F2E8", ink="#163E31", leaf="#8FAE69", pond="#739C99",
             gold="#C6A15B", red="#BD6048", light="#FFFEF4", pine="#295343")
DARK = dict(paper="#101D18", ink="#E8EDDD", leaf="#B1CC8B", pond="#8DBAB1",
            gold="#DEC181", red="#DA8065", light="#FFFADE", pine="#477460")
SGT = dt.timezone(dt.timedelta(hours=8))


@cache
def font(name):
    return TTFont(TOOLS / "fonts" / "src" / f"{name}.ttf")


@cache
def glyph(face, char):
    f = font(face)
    name = f.getBestCmap()[ord(char)]
    glyphs = f.getGlyphSet()
    pen = SVGPathPen(glyphs)
    glyphs[name].draw(pen)
    return pen.getCommands(), glyphs[name].width, f["head"].unitsPerEm


class Art:
    def __init__(self, width, height, title):
        self.w, self.h, self.title = width, height, title
        self.defs = {}
        self.parts = []

    def add(self, *items):
        self.parts.extend(items)

    def label(self, x, y, text, size, ink, face=MARU, spacing=0, center=False):
        scale = size / font(face)["head"].unitsPerEm
        row, offset = [], 0
        for char in text:
            d, advance, _ = glyph(face, char)
            if d:
                row.append(f'<path transform="translate({offset:.1f})" d="{d}"/>')
            offset += advance + spacing / scale
        if center:
            x -= (offset * scale - spacing) / 2
        self.add(f'<g fill="{ink}" transform="translate({x:.2f} {y}) scale({scale} -{scale})">',
                 *row, "</g>")

    def grid(self, lines, x, y, dx, dy, color):
        layers = defaultdict(list)
        for i, row in enumerate(lines):
            for j, ch in enumerate(row):
                if ch == " ":
                    continue
                ident = f"g{ord(ch)}"
                if ident not in self.defs:
                    d, width, em = glyph(MARU, ch)
                    sx, sy = min(dx / width, dy * 1.28 / em), dy * 1.28 / em
                    self.defs[ident] = (
                        f'<path id="{ident}" transform="scale({sx:.6f} -{sy:.6f}) '
                        f'translate({-width/2} {-em*.36})" d="{d}"/>')
                layers[color(ch)].append(
                    f'<use href="#{ident}" x="{x+j*dx:.1f}" y="{y+i*dy:.1f}"/>')
        for fill, elements in layers.items():
            self.add(f'<g fill="{fill}">', *elements, "</g>")

    def render(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img"><title>{escape(self.title)}</title>\n'
                f'<defs>{"".join(self.defs.values())}</defs>\n' + "\n".join(self.parts) + "\n</svg>\n")


def paper(s, p):
    s.defs["sheet"] = (
        f'<clipPath id="sheet"><rect width="{s.w}" height="{s.h}" rx="16"/></clipPath>'
        '<filter id="grain" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency=".58" numOctaves="3" seed="5"/>'
        '<feColorMatrix type="saturate" values="0"/></filter>')
    s.add(f'<g clip-path="url(#sheet)"><rect width="100%" height="100%" fill="{p["paper"]}"/>')


def finish(s, p):
    s.add('<rect width="100%" height="100%" filter="url(#grain)" opacity=".105"/></g>',
          f'<rect x=".75" y=".75" width="{s.w-1.5}" height="{s.h-1.5}" rx="15" '
          f'fill="none" stroke="{p["ink"]}" stroke-opacity=".16"/>')
    return s.render()


def clover(s, p):
    s.add('<g transform="translate(590 102) rotate(20)">',
          f'<path d="M0 0Q8 26 -10 42" fill="none" stroke="{p["pine"]}" stroke-width="2"/>')
    for deg in (0, 90, 180, 270):
        s.add(f'<g transform="rotate({deg})"><path fill="{p["leaf"]}" stroke="{p["pine"]}" '
              'stroke-width=".9" d="M0 0C-5-5-23-16-13-25Q-6-31 0-23Q9-31 14-24C21-14 7-8 0 0Z"/>',
              f'<path d="M0 0V-20M0-9L7-16M0-13L-6-19" stroke="{p["pine"]}" opacity=".65"/></g>')
    s.add("</g>")


def stamp(s, p, date):
    ink = LIGHT["ink"]
    cuts = "".join(f'<circle cx="{x}" cy="{y}" r="3.7"/>' for x, y in
                   [(x, y) for x in (0, 128) for y in range(4, 150, 10)] +
                   [(x, y) for x in range(4, 129, 10) for y in (0, 152)])
    s.defs["edge"] = ('<mask id="edge"><rect width="128" height="152" fill="white"/>'
                      f'<g fill="black">{cuts}</g></mask>')
    s.add('<g transform="translate(1046 34) scale(.9) rotate(6 64 76)">',
          '<path fill="#FFFDF2" mask="url(#edge)" d="M0 0H128V152H0z"/>',
          '<path fill="#DAE5C9" d="M11 11H117V116H11z"/>',
          '<circle cx="84" cy="43" r="22" fill="#D79263"/>',
          '<path d="M11 95L54 81L80 56L90 56L117 83V115H11Z" fill="#739C99"/>',
          '<path d="M59 77L80 56H90L108 74L91 67L88 72L82 65L73 75L75 68Z" fill="#FFFDF2"/>',
          '<path d="M11 93Q36 102 62 88T117 90V116H11Z" fill="#8FAE69"/>',
          '<path d="M11 101Q40 89 77 102T117 101V116H11Z" fill="#396351"/>',
          f'<path stroke="{ink}" opacity=".6" fill="none" d="M11 11H117V116H11z"/>')
    s.label(18, 32, "80", 16, ink)
    s.label(22, 59, "幸", 23, ink, MINCHO)
    s.label(22, 83, "運", 23, ink, MINCHO)
    s.label(64, 136, "GOOD LUCK", 11, ink, spacing=2, center=True)
    s.add(f'<g transform="translate(33 2)" stroke="{ink}" stroke-linejoin="round" stroke-width="1.5" fill="#fffdf2">',
          '<path d="M-10 0L-10 -7Q-13 -9 -11 -24L-5 -19Q0 -21 5 -19L11 -24Q14 -11 10 -7L10 0Z"/>',
          '<path d="M-5-13v3M5-13v3M-2-8q2 2 4 0M10-1Q23-1 19-15" fill="none"/></g></g>')
    ink = p["ink"] if p is LIGHT else p["pond"]
    s.add(f'<g transform="translate(1034 139) scale(.9) rotate(-14)" opacity=".78" fill="none" stroke="{ink}" stroke-width="1.3">',
          '<circle r="43"/><circle r="38"/><path d="M-38-10H38M-38 10H38"/>',
          *[f'<path d="M-39 {y}q-11-6-22 0t-22 0"/>' for y in (-15,-5,5,15)], "</g>",
          f'<g transform="translate(1034 139) scale(.9) rotate(-14)" opacity=".87">')
    s.label(0, -16, "S G P", 11, ink, center=True)
    s.label(0, 4, date.strftime("%d.%m.%y"), 12, ink, center=True)
    s.label(0, 26, "POST", 10, ink, spacing=2, center=True)
    s.add("</g>")


def koi(s, p):
    def shade(c):
        if c in "%#$8OX":
            return p["red"]
        if c in "MW&@x=+*":
            return p["ink"]
        return p["pine"] if p is LIGHT else p["pond"]

    s.add('<g transform="translate(0 25) scale(.98 .93) translate(18 0)">',
          f'<path fill="{p["pond"]}" fill-opacity=".26" stroke="{p["pine"]}" stroke-width="1.4" d="'
          'M713 164C695 156 651 151 645 100C680 119 711 94 754 131 '
          'M812 195C827 193 857 223 856 254Q857 270 830 300C830 268 795 280 783 218 '
          'M835 85C897 8 932 77 974 79Q940 93 946 144 '
          'M914 219Q887 233 870 200Q896 206 914 203 '
          'M1032 255C1092 228 1070 202 1162 175C1139 195 1162 232 1103 257'
          'C1152 263 1138 309 1190 315C1100 319 1088 286 1052 269"/>',
          f'<path fill="{p["light"]}" fill-opacity="{.86 if p is LIGHT else .14}" '
          f'stroke="{p["ink"]}" stroke-width="1.6" d="M710 304C688 302 696 260 698 240'
          'C704 143 766 66 853 75C963 84 963 267 1057 241L1060 263C977 307 924 208 882 183'
          'C819 143 805 268 733 299Q720 306 710 304"/>',
          f'<path fill="{p["red"]}" opacity=".30" d="M736 285C686 288 703 231 726 224'
          'C750 215 741 208 769 214C801 222 769 257 758 258Q747 285 736 285 '
          'M711 160C747 167 775 159 773 129C767 100 807 117 810 97C817 59 890 75 855 121'
          'C855 163 813 111 825 178C822 198 784 196 790 163C772 144 783 209 743 196Q695 202 711 160 '
          'M880 81Q884 114 909 128Q932 129 939 136C952 173 944 203 927 170'
          'C915 151 894 192 872 165C851 137 900 128 875 113Z '
          'M920 193Q940 211 966 206C992 192 1004 240 974 252Q963 249 920 193 '
          'M1010 242Q1034 249 1029 270Q1004 278 991 254Z"/>')
    s.add(f'<g fill="none" stroke="{p["ink"]}" opacity=".5" stroke-width="1.2">',
          '<path d="M725 148Q681 137 657 113 M727 138Q681 126 667 115 '
          'M792 222Q834 230 833 284 M798 218Q851 234 838 278 '
          'M879 79Q906 63 953 79 M891 85Q909 75 933 79 '
          'M1059 251Q1118 247 1151 188 M1064 256Q1119 254 1146 209 '
          'M1066 259Q1125 271 1162 309 M1063 263Q1101 292 1139 306"/></g>')
    # The vector eyes and barbels replace the ASCII face at postcard scale.
    lines = (TOOLS / "koi.txt").read_text().replace("(@)", "   ").replace("_   ", "    ")
    lines = lines.replace("\\__.", "    ").replace("\\__,'", "     ")
    s.grid(lines.splitlines(), 642, 53.5, 5.15, 7.25, shade)
    for x, y in [(700, 262), (741, 287)]:
        s.add(f'<circle cx="{x}" cy="{y}" r="6.5" fill="#163E31" stroke="#DEC181" stroke-width="2"/>',
              f'<circle cx="{x-1}" cy="{y-2}" r="2" fill="#FFFEF4"/>')
    s.add(f'<g fill="none" stroke="{p["ink"]}" stroke-width="1.6" stroke-linecap="round">',
          '<path d="M697 286Q675 297 674 283M719 302Q726 330 745 316M706 299Q709 293 716 301"/></g></g>')
    s.add('<style>@media (prefers-reduced-motion:no-preference){'
          '.ring{animation:ripple 8s ease-out infinite;transform-origin:704px 313px}'
          '@keyframes ripple{0%{opacity:0;transform:scale(.45)}16%{opacity:.9}'
          '80%,100%{opacity:0;transform:scale(1.45)}}}</style>',
          f'<ellipse class="ring" cx="704" cy="313" rx="76" ry="11" stroke="{p["pond"]}" '
          'stroke-linecap="round" fill="none" stroke-width="2" stroke-dasharray="1 7"/>')


def sparkle(x, y, r, color):
    return (f'<path transform="translate({x} {y}) scale({r/10})" fill="{color}" '
            'd="M0-10Q1-1 10 0Q1 1 0 10Q-1 1-10 0Q-1-1 0-10Z"/>')


def shore(s, p):
    rng = random.Random(55)
    s.add(f'<circle cx="395" cy="334" r="42" fill="{p["gold"] if p is LIGHT else p["light"]}"/>')
    for y in range(326, 376, 7) if p is LIGHT else ():
        s.add(f'<path d="M333 {y}h120" stroke="{p["paper"]}" stroke-width="{(y-320)/14:.1f}"/>')
    for start, end, height, color, alpha in [
            (0, 619, 60, p["pond"], .43), (0, 482, 59, p["leaf"], .63),
            (0, 316, 54, p["pine"], .94), (908, 1200, 34, p["pond"], .52),
            (1053, 1200, 23, p["pine"], .97)]:
        points = []
        for x in range(start, end + 1, 3):
            t = (x-start)/(end-start)
            amp = 1-t if start == 0 else t
            h = height * amp * (1.06 + .2*math.cos(x/42) + .13*math.sin(x/22+end) +
                                .043*math.cos(x/6) + rng.uniform(-.05,.05))
            points.append(f"{x},{365-h:.1f}")
        s.add(f'<polygon points="{start},365 {" ".join(points)} {end},365" fill="{color}" opacity="{alpha}"/>')
    for x in range(4, 190, 6):
        h = rng.randint(32, 86) * (1 - x/244)
        s.add(f'<path transform="translate({x} 365) scale({h/50:.2f})" fill="{p["pine"]}" '
              'd="M0-50L-6-32L-3-34L-10-21L-5-24L-13-8L-5-13L-12 0H12L5-13L13-8L5-24L10-21L3-34L6-32Z"/>')
    s.add(f'<rect y="365" width="1200" height="90" fill="{p["pond"]}" opacity=".19"/>')
    for i in range(210):
        x = rng.randrange(1200)
        y = rng.randrange(366, s.h)
        w = rng.randrange(6, 106)
        color = p["gold"] if abs(x+w/2-395) < 52 else rng.choice([p["pond"],p["paper"],p["pine"]])
        s.add(f'<path d="M{x} {y}h{w}" stroke="{color}" opacity="{rng.uniform(.18,.63):.2f}" stroke-width="{rng.choice([1,1,2])}"/>')
    s.add(f'<path d="M462 291q9 -1 12 6q4-9 13-9 M495 279q6-1 9 4q3-6 9-6 M510 293q5 0 8 4q2-5 8-5" '
          f'fill="none" stroke="{p["ink"]}" stroke-width="1.7"/>')


def postcard(p, date):
    s = Art(1200, 428, "Kanav Gupta · Singapore")
    paper(s, p)
    shore(s, p)
    s.add(f'<path d="M61 72h47" stroke="{p["red"]}" stroke-width="2.5"/>')
    s.label(122, 78, "シンガポール", 19, p["ink"], MINCHO, 1)
    s.label(263, 78, "SINGAPORE", 17, p["ink"], spacing=4)
    s.label(52, 191, "Kanav Gupta", 94, p["ink"], MINCHO)
    s.label(60, 249, "computational pathology", 31, p["ink"], spacing=1)
    clover(s, p)
    for x, y, r in [(545,63,9),(654,218,8),(939,47,6),(920,315,11),(875,330,5),(492,231,5)]:
        s.add(sparkle(x,y,r,p["gold"]))
    koi(s, p)
    stamp(s, p, date)
    return finish(s, p)


def plane(p):
    s = Art(64, 58, "Paper plane")
    s.add(f'<path d="M2 23L61 4L41 52L27 36L17 47L18 30Z" stroke="{p["ink"]}" '
          f'stroke-linejoin="round" stroke-width="2" fill="{p["leaf"]}"/>',
          f'<path d="M18 30L61 4L25 34L17 47Z" fill="{p["ink"]}"/>',
          f'<path d="M26 34L58 8L41 50Z" fill="{p["gold"]}"/>')
    return s.render()


def reeds(s, p, totals):
    peak = max(totals) or 1
    colors = {"!": p["gold"], "|": p["ink"], ",": p["pond"]}
    blade = p["pine"] if p is LIGHT else p["leaf"]
    for i, value in enumerate(totals):
        height = math.ceil(7 * math.sqrt(value / peak))
        stalk = ["  |  "] * height
        if height:
            stalk[0] = "  !  " if height >= 4 else "  '  "
        for j in range(1, height):
            stalk[j] = (" \\|  " if (i+j) % 2 else "  |/ ") if j % 3 else "  |  "
        stalk.append(r" \|/ " if height else "  ,  ")
        s.grid(stalk, 34 + i * 22, 177 - height * 9, 5.4, 9,
               lambda c: colors.get(c, blade))


def pond(p, totals):
    s = Art(1200, 226, "Weekly contributions · 七転び八起き")
    paper(s, p)
    s.label(600, 59, "七転び八起き", 49, p["ink"], MINCHO, 6, center=True)
    s.label(600, 101, "fall seven times, rise eight", 30, p["ink"], spacing=1, center=True)
    s.add(f'<circle cx="171" cy="86" r="33" fill="{p["gold"] if p is LIGHT else p["light"]}"/>',
          f'<path fill="{p["pond"]}" opacity=".21" d="M0 85Q94 75 186 120T423 179H0Z'
          'M1200 71Q1071 85 985 135T744 179H1200Z"/>',
          f'<path fill="{p["leaf"]}" opacity=".32" d="M0 105Q102 112 184 145T366 179H0Z'
          'M1200 108Q1110 115 1000 160L908 179H1200Z"/>',
          f'<path fill="{p["pond"]}" opacity=".32" d="M0 180H1200V226H0Z"/>')
    for x, y, r in [(78,46,7),(234,59,5),(271,71,9),(878,83,6),(1012,55,10),(1063,44,4)]:
        s.add(sparkle(x, y, r, p["gold"]))
    rng = random.Random(42)
    for _ in range(82):
        x, y, w = rng.randrange(1200), rng.randrange(183,226), rng.randrange(10,67)
        s.add(f'<path d="M{x} {y}h{w}" stroke="{p["pond"]}" opacity=".7" stroke-width="1.35"/>')
    reeds(s, p, totals)
    s.add('<g transform="translate(341 205)">',
          f'<ellipse rx="50" ry="6" fill="{p["pine"]}"/>',
          '<path d="M-24-3Q-26-15-18-23C-27-40-5-40-4-28H4C6-41 27-38 18-23Q26-15 24-3Z" '
          'fill="#B1CC8B" stroke="#163E31" stroke-width="2"/>',
          '<path d="M-12-30v3M12-30v3M-8-17q8 6 16 0M-14-3l2-7M14-3l-2-7" '
          'stroke="#163E31" stroke-width="2.6" stroke-linecap="round" fill="none"/></g>')
    return finish(s, p)


QUERY = """query {
  user(login:"Kakarrxt") {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def fetch_calendar():
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql", data=json.dumps({"query": QUERY}).encode(),
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.load(response)
    else:
        data = json.loads(subprocess.check_output(
            ["gh", "api", "graphql", "-f", f"query={QUERY}"], timeout=30))
    if data.get("errors"):
        raise ValueError("GitHub returned an incomplete calendar")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def weekly_totals(calendar):
    weeks = calendar["weeks"][-52:]
    if len(weeks) != 52:
        raise ValueError("Expected 52 weeks")
    totals = []
    previous = None
    for i, week in enumerate(weeks):
        days = week["contributionDays"]
        if not 1 <= len(days) <= 7 or (i < 51 and len(days) != 7):
            raise ValueError("Missing days in calendar")
        total = 0
        for day in days:
            date = dt.date.fromisoformat(day["date"])
            if previous and (date - previous).days != 1:
                raise ValueError("Nonconsecutive dates in calendar")
            count = day["contributionCount"]
            if not isinstance(count, int) or count < 0:
                raise ValueError("Invalid contribution count")
            total += count
            previous = date
        totals.append(total)
    return totals


def build(calendar, date):
    totals = weekly_totals(calendar)
    files = {}
    for theme, colors in (("light", LIGHT), ("dark", DARK)):
        files["profile" if theme == "light" else "profile-dark"] = postcard(colors, date)
        files[f"pond-{theme}"] = pond(colors, totals)
        files[f"plane-{theme}"] = plane(colors)
    OUT.mkdir(exist_ok=True)
    for name, content in files.items():
        (OUT / f"{name}.svg").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    build(fetch_calendar(), dt.datetime.now(SGT).date())
