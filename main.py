#!/usr/bin/env python3
"""One-page summary of the world's news for Friday 5 December 2026.

Pure Python 3 standard library: no network access, no third-party
packages. Renders a 1024x1024 PNG with a masthead and six story cards,
each with a hand-drawn pictogram, a headline and a one-line deck.

Usage:
    python3 main.py [output-path]     # default: /output/entry.png
"""

import struct
import sys
import zlib

W = 1024
H = 1024
DEFAULT_OUTPUT = "/output/entry.png"

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
PAL = {
    "ink": (20, 33, 61),        # dark navy, headlines
    "body": (74, 85, 104),      # slate grey, deck text
    "paper": (250, 249, 246),   # warm off-white page
    "card": (255, 255, 255),    # story card background
    "line": (203, 213, 225),    # card border / divider
    "header": (16, 35, 63),     # deep navy masthead
    "header_text": (255, 255, 255),
    "gold": (242, 193, 78),     # masthead rule and date line
    "red": (198, 40, 40),       # falling-market accent
}

# ---------------------------------------------------------------------------
# 5x7 bitmap font
#
# Each glyph is one string: seven rows of five cells joined with "/".
# "#" is a filled cell, "." is empty. All copy is rendered in capitals,
# so only capitals, digits and the punctuation the copy needs are here.
# ---------------------------------------------------------------------------
_GLYPHS = {
    "A": "..#../.#.#./#...#/#...#/#####/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".####/#..../#..../#..../#..../#..../.####",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".####/#..../#..../#.###/#...#/#...#/.###.",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": ".###./..#../..#../..#../..#../..#../.###.",
    "J": "..###/...#./...#./...#./...#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "0": ".###./#...#/#..##/#.#.#/##..#/#...#/.###.",
    "1": "..#../.##../..#../..#../..#../..#../.###.",
    "2": ".###./#...#/....#/...#./..#../.#.../#####",
    "3": "####./....#/....#/.###./....#/....#/####.",
    "4": "...#./..##./.#.#./#..#./#####/...#./...#.",
    "5": "#####/#..../####./....#/....#/#...#/.###.",
    "6": ".###./#..../#..../####./#...#/#...#/.###.",
    "7": "#####/....#/...#./..#../..#../..#../..#..",
    "8": ".###./#...#/#...#/.###./#...#/#...#/.###.",
    "9": ".###./#...#/#...#/.####/....#/....#/.###.",
    " ": "...../...../...../...../...../...../.....",
    ":": "...../.##../.##../...../.##../.##../.....",
    ".": "...../...../...../...../...../.##../.##..",
    ",": "...../...../...../...../.##../.##../.#...",
    "'": "..#../..#../.#.../...../...../...../.....",
    "-": "...../...../...../#####/...../...../.....",
    "$": "..#../.####/#.#.#/.###./..#.#/####./..#..",
    "%": "#...#/#..#./...#./..#../.#.../#..#./#...#",
    "!": "..#../..#../..#../..#../..#../...../..#..",
    "?": ".###./#...#/....#/...#./..#../...../..#..",
    "(": "...#./..#../.#.../.#.../.#.../..#../...#.",
    ")": ".#.../..#../...#./...#./...#./..#../.#...",
    "/": "....#/...#./...#./..#../.#.../.#.../#....",
}


def _rows(ch):
    """The seven bitmap rows for one character (blank for unknowns)."""
    return _GLYPHS.get(ch.upper(), _GLYPHS[" "]).split("/")


# ---------------------------------------------------------------------------
# Canvas — one flat RGB bytearray plus the drawing verbs used below
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.pixels = bytearray(width * height * 3)
        self.fill(0, 0, width, height, background)

    def put(self, x, y, rgb):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            self.pixels[i:i + 3] = bytes(rgb)

    def fill(self, x, y, w, h, rgb):
        """Solid rectangle, clipped to the canvas."""
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.width), min(y + h, self.height)
        for yy in range(y0, y1):
            base = (yy * self.width + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.pixels[i], self.pixels[i + 1], self.pixels[i + 2] = rgb

    def frame(self, x, y, w, h, rgb, thick=2):
        """Rectangle outline of the given thickness."""
        self.fill(x, y, w, thick, rgb)
        self.fill(x, y + h - thick, w, thick, rgb)
        self.fill(x, y, thick, h, rgb)
        self.fill(x + w - thick, y, thick, h, rgb)

    def stroke(self, x0, y0, x1, y1, rgb, thick=3):
        """Bresenham line with a square brush of the given thickness."""
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        half = thick // 2
        while True:
            self.fill(x0 - half, y0 - half, thick, thick, rgb)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def disc(self, cx, cy, r, rgb):
        """Filled circle, scanline by scanline."""
        for yy in range(cy - r, cy + r + 1):
            half_w = int((r * r - (yy - cy) ** 2) ** 0.5)
            self.fill(cx - half_w, yy, half_w * 2 + 1, 1, rgb)

    def ring(self, cx, cy, r, rgb, thick=4):
        """Circle outline via the midpoint algorithm."""
        x, y, d = 0, r, 3 - 2 * r
        while x <= y:
            for px_, py_ in (
                (cx + x, cy + y), (cx - x, cy + y),
                (cx + x, cy - y), (cx - x, cy - y),
                (cx + y, cy + x), (cx - y, cy + x),
                (cx + y, cy - x), (cx - y, cy - x),
            ):
                self.fill(px_ - thick // 2, py_ - thick // 2,
                          thick, thick, rgb)
            if d < 0:
                d += 4 * x + 6
            else:
                d += 4 * (x - y) + 10
                y -= 1
            x += 1

    def glyph(self, x, y, ch, scale, rgb):
        """One bitmap character with its top-left corner at (x, y)."""
        for row_i, row in enumerate(_rows(ch)):
            for col_i, cell in enumerate(row):
                if cell == "#":
                    self.fill(x + col_i * scale, y + row_i * scale,
                              scale, scale, rgb)

    def text(self, x, y, s, scale, rgb):
        """Upper-cased string; returns the x just past its last glyph."""
        cx = x
        for ch in s.upper():
            self.glyph(cx, y, ch, scale, rgb)
            cx += 6 * scale
        return cx

    @staticmethod
    def measure(s, scale):
        """Pixel width of a string at the given scale (no trailing gap)."""
        if not s:
            return 0
        return len(s) * 6 * scale - scale

    def wrap(self, s, max_width, scale):
        """Greedy word wrap; returns the lines that fit max_width."""
        lines = []
        for paragraph in s.split("\n"):
            words = paragraph.split()
            current = ""
            for word in words:
                trial = word if not current else current + " " + word
                if self.measure(trial, scale) <= max_width or not current:
                    current = trial
                else:
                    lines.append(current)
                    current = word
            if current:
                lines.append(current)
        return lines


# ---------------------------------------------------------------------------
# Pictograms — one simple hand-drawn icon per story.
# Each takes the canvas, the centre of its icon box, a size and a colour.
# ---------------------------------------------------------------------------
def draw_jet(cv, cx, cy, s, rgb):
    """An F-16 flying right: fuselage, swept wings, tail fin."""
    cv.stroke(cx - s // 2, cy, cx + s // 2, cy - s // 8, rgb, 6)
    cv.stroke(cx - s // 8, cy - s // 8, cx - s // 4, cy - s // 2, rgb, 5)
    cv.stroke(cx - s // 8, cy + s // 12, cx - s // 4, cy + s // 3, rgb, 5)
    cv.stroke(cx - s // 2, cy - s // 8, cx - s // 2 - 8, cy - s // 3, rgb, 5)
    cv.stroke(cx + s // 4, cy + s // 3, cx + s // 2, cy + s // 3, rgb, 5)
    cv.stroke(cx + s // 2, cy + s // 3, cx + s // 2 + 12, cy + s // 6, rgb, 5)


def draw_bitcoin(cv, cx, cy, s, rgb):
    """Bitcoin coin with a falling chart arrow beside it."""
    cv.disc(cx - s // 6, cy, s // 3, rgb)
    cv.text(cx - s // 6 - 9, cy - 14, "B", 4, PAL["card"])
    cv.stroke(cx + s // 6, cy - s // 4, cx + s // 3, cy, PAL["red"], 5)
    cv.stroke(cx + s // 3, cy, cx + s // 2, cy + s // 4, PAL["red"], 5)
    # Arrowhead at the end of the falling line, pointing down-right.
    tip_x, tip_y = cx + s // 2, cy + s // 4
    cv.stroke(tip_x - 14, tip_y - 2, tip_x, tip_y, PAL["red"], 5)
    cv.stroke(tip_x - 2, tip_y - 14, tip_x, tip_y, PAL["red"], 5)


def draw_gavel(cv, cx, cy, s, rgb):
    """A judge's gavel: angled head, handle, sounding block."""
    hx, hy = cx - s // 6, cy - s // 4
    cv.stroke(hx - s // 4, hy - s // 6, hx + s // 4, hy + s // 6, rgb, 12)
    cv.stroke(hx - s // 4, hy - s // 6 - 8, hx + s // 4, hy + s // 6 - 8,
              rgb, 6)
    cv.stroke(hx - s // 4, hy - s // 6 + 8, hx + s // 4, hy + s // 6 + 8,
              rgb, 6)
    cv.stroke(hx, hy, cx + s // 6, cy + s // 3, rgb, 6)
    cv.stroke(cx - s // 3, cy + s // 2, cx + s // 3, cy + s // 2, rgb, 6)


def draw_blast(cv, cx, cy, s, rgb):
    """An explosion burst: radiating spikes around a filled core."""
    cv.disc(cx, cy, s // 6, rgb)
    for dx, dy in ((-1, -1), (0, -1), (1, -1), (-1, 0),
                   (1, 0), (-1, 1), (0, 1), (1, 1)):
        cv.stroke(cx + dx * s // 5, cy + dy * s // 5,
                  cx + dx * s // 2, cy + dy * s // 2, rgb, 5)
    cv.ring(cx, cy, s // 3, rgb, 4)


def draw_warning(cv, cx, cy, s, rgb):
    """A warning triangle with an exclamation mark: unrest toll."""
    half = s // 2
    cv.stroke(cx, cy - half, cx - half, cy + half, rgb, 5)
    cv.stroke(cx, cy - half, cx + half, cy + half, rgb, 5)
    cv.stroke(cx - half, cy + half, cx + half, cy + half, rgb, 5)
    cv.text(cx - 7, cy - 18, "!", 5, rgb)


def draw_chip(cv, cx, cy, s, rgb):
    """A microchip: square body, inner die, pins on all four sides."""
    half = s // 3
    cv.frame(cx - half, cy - half, half * 2, half * 2, rgb, 5)
    cv.frame(cx - half // 2, cy - half // 2, half, half, rgb, 4)
    for k in range(-1, 2):
        off = k * half // 2
        cv.stroke(cx + off, cy - half, cx + off, cy - half - 12, rgb, 4)
        cv.stroke(cx + off, cy + half, cx + off, cy + half + 12, rgb, 4)
        cv.stroke(cx - half, cy + off, cx - half - 12, cy + off, rgb, 4)
        cv.stroke(cx + half, cy + off, cx + half + 12, cy + off, rgb, 4)


ICONS = {
    "jet": draw_jet,
    "bitcoin": draw_bitcoin,
    "gavel": draw_gavel,
    "blast": draw_blast,
    "warning": draw_warning,
    "chip": draw_chip,
}


# ---------------------------------------------------------------------------
# The six stories of Friday 5 December 2026
#
# Sources (all first reported overnight 4-5 December 2026, i.e. 5 December
# in Asia-Pacific time zones and early 5 December UTC):
#   1. F-16 down - Wall Street Journal / CNN / Reuters
#   2. Bitcoin - Wall Street Journal
#   3. Bolton - BBC / CNN / Wall Street Journal
#   4. Lebanon - Al Jazeera
#   5. Papua - Japan Today (AP)
#   6. TSMC - South China Morning Post
# ---------------------------------------------------------------------------
STORIES = [
    {"title": "F-16 DOWN IN HORMUZ",
     "deck": "US jet goes down near Iran, pilot rescued by drone boat",
     "icon": "jet", "colour": (13, 110, 139)},
    {"title": "BITCOIN BELOW $50,000",
     "deck": "Bitcoin falls under $50,000 for first time since 2024",
     "icon": "bitcoin", "colour": (221, 120, 31)},
    {"title": "BOLTON JAILED",
     "deck": "Ex-Trump adviser gets six months over classified notes",
     "icon": "gavel", "colour": (180, 38, 38)},
    {"title": "LEBANON GRENADE ATTACK",
     "deck": "Three soldiers hurt amid Hezbollah protests in Beirut",
     "icon": "blast", "colour": (106, 27, 154)},
    {"title": "PAPUA UNREST TOLL 62",
     "deck": "Death toll rises to 62 after independence anniversary",
     "icon": "warning", "colour": (180, 120, 20)},
    {"title": "TSMC PLEDGES $100BN",
     "deck": "Chip giant adds $100 billion to its US investment",
     "icon": "chip", "colour": (46, 125, 50)},
]

TITLE = "THE WORLD IN ONE DAY"
DATE_LINE = "SATURDAY, 5 DECEMBER 2026"
HEADER_H = 132


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
def draw_masthead(cv):
    cv.fill(0, 0, W, HEADER_H, PAL["header"])
    tx = (W - cv.measure(TITLE, 5)) // 2
    cv.text(tx, 26, TITLE, 5, PAL["header_text"])
    dx = (W - cv.measure(DATE_LINE, 3)) // 2
    cv.text(dx, 84, DATE_LINE, 3, PAL["gold"])
    cv.fill(0, HEADER_H - 4, W, 4, PAL["gold"])


def draw_story(cv, x, y, w, h, story):
    cv.fill(x, y, w, h, PAL["card"])
    cv.frame(x, y, w, h, PAL["line"], 2)
    cv.fill(x, y, 10, h, story["colour"])

    # Icon on the left, centred in its box.
    icon_cx, icon_cy = x + 72, y + h // 2
    ICONS[story["icon"]](cv, icon_cx, icon_cy, 96, story["colour"])
    cv.stroke(x + 132, y + 28, x + 132, y + h - 28, PAL["line"], 2)

    # Headline (scale 3) then deck (scale 2), wrapped to the text column.
    tx = x + 152
    text_w = x + w - 20 - tx
    ty = y + 26
    for line in cv.wrap(story["title"], text_w, 3):
        cv.text(tx, ty, line, 3, PAL["ink"])
        ty += 3 * 7 + 8
    ty += 8
    for line in cv.wrap(story["deck"], text_w, 2):
        cv.text(tx, ty, line, 2, PAL["body"])
        ty += 2 * 7 + 6


def render():
    cv = Canvas(W, H, PAL["paper"])
    draw_masthead(cv)
    margin, gap = 16, 16
    panel_w = (W - 2 * margin - gap) // 2
    panel_h = (H - HEADER_H - 2 * margin - 2 * gap) // 3
    for i, story in enumerate(STORIES):
        col, row = i % 2, i // 2
        draw_story(cv,
                   margin + col * (panel_w + gap),
                   HEADER_H + margin + row * (panel_h + gap),
                   panel_w, panel_h, story)
    return cv


# ---------------------------------------------------------------------------
# PNG encoder — zlib + struct only, deterministic output
# ---------------------------------------------------------------------------
def _png_chunk(kind, data):
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def encode_png(cv):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        start = y * W * 3
        raw += cv.pixels[start:start + W * 3]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _png_chunk(b"IEND", b"")
    )


def main(argv):
    out_path = argv[1] if len(argv) > 1 else DEFAULT_OUTPUT
    data = encode_png(render())
    with open(out_path, "wb") as fh:
        fh.write(data)
    print("wrote %s (%dx%d, %d bytes)" % (out_path, W, H, len(data)))


if __name__ == "__main__":
    main(sys.argv)
