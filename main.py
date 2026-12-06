#!/usr/bin/env python3
"""One-image summary of world news for Saturday 5 December 2026.

Pure Python 3 standard library only: no network, no dependencies.
Builds a 1024x1024 PNG with a header and six story panels, each with a
hand-drawn pictogram, a headline and one line of subtext.

Usage:
    python3 main.py [output-path]     # default: /output/entry.png
"""

import struct
import sys
import zlib

WIDTH = 1024
HEIGHT = 1024
DEFAULT_OUTPUT = "/output/entry.png"

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
INK = (20, 33, 61)          # dark navy, headline text
BODY = (74, 85, 104)        # slate grey, subtext
PAPER = (250, 249, 246)     # warm off-white page background
CARD = (255, 255, 255)      # panel background
LINE = (203, 213, 225)      # panel border
HEADER_BG = (16, 35, 63)    # deep navy header
HEADER_FG = (255, 255, 255)
GOLD = (242, 193, 78)       # accent rule under the header
RED = (198, 40, 40)         # falling-market / danger accent

# ---------------------------------------------------------------------------
# 5x7 bitmap font
#
# Every glyph is 7 rows of 5 cells; '#' is a filled cell, '.' is empty.
# All text in the image is rendered in capitals through this table, so
# only capitals, digits and the punctuation the copy needs are defined.
# ---------------------------------------------------------------------------
FONT = {
    "A": ("..#..", ".#.#.", "#...#", "#...#", "#####", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "$": ("..#..", ".####", "#.#.#", ".###.", "..#.#", "####.", "..#.."),
    "%": ("#...#", "#..#.", "...#.", "..#..", ".#...", "#..#.", "#...#"),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "/": ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
}


def glyph_width(scale):
    """Advance width of one character at the given pixel scale."""
    return 5 * scale + scale


def text_width(text, scale):
    """Pixel width of a string at the given scale (no trailing gap)."""
    if not text:
        return 0
    return len(text) * glyph_width(scale) - scale


def draw_text(pix, x, y, text, scale, colour):
    """Draw upper-cased text with its top-left corner at (x, y)."""
    cx = x
    for ch in text.upper():
        rows = FONT.get(ch, FONT[" "])
        for row_i, row in enumerate(rows):
            for col_i, cell in enumerate(row):
                if cell == "#":
                    fill_rect(
                        pix,
                        cx + col_i * scale,
                        y + row_i * scale,
                        scale,
                        scale,
                        colour,
                    )
        cx += glyph_width(scale)
    return cx


def wrap_text(text, max_width, scale):
    """Greedy word wrap; returns a list of lines fitting max_width."""
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        current = ""
        for word in words:
            trial = word if not current else current + " " + word
            if text_width(trial, scale) <= max_width or not current:
                current = trial
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines

# ---------------------------------------------------------------------------
# Canvas primitives (pixels live in one flat RGB bytearray)
# ---------------------------------------------------------------------------

def new_canvas():
    pix = bytearray(WIDTH * HEIGHT * 3)
    fill_rect(pix, 0, 0, WIDTH, HEIGHT, PAPER)
    return pix


def set_pixel(pix, x, y, colour):
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        i = (y * WIDTH + x) * 3
        pix[i], pix[i + 1], pix[i + 2] = colour


def fill_rect(pix, x, y, w, h, colour):
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, WIDTH), min(y + h, HEIGHT)
    r, g, b = colour
    for yy in range(y0, y1):
        base = (yy * WIDTH + x0) * 3
        for xx in range(x0, x1):
            i = base + (xx - x0) * 3
            pix[i], pix[i + 1], pix[i + 2] = r, g, b


def rect_outline(pix, x, y, w, h, colour, thick=2):
    fill_rect(pix, x, y, w, thick, colour)
    fill_rect(pix, x, y + h - thick, w, thick, colour)
    fill_rect(pix, x, y, thick, h, colour)
    fill_rect(pix, x + w - thick, y, thick, h, colour)


def draw_line(pix, x0, y0, x1, y1, colour, thick=3):
    """Bresenham line with a square brush of the given thickness."""
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    half = thick // 2
    while True:
        fill_rect(pix, x0 - half, y0 - half, thick, thick, colour)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy


def draw_circle(pix, cx, cy, r, colour, thick=4, filled=False):
    if filled:
        for yy in range(cy - r, cy + r + 1):
            half_w = int((r * r - (yy - cy) ** 2) ** 0.5)
            fill_rect(pix, cx - half_w, yy, half_w * 2 + 1, 1, colour)
        return
    x, y, d = 0, r, 3 - 2 * r
    while x <= y:
        for px_, py_ in (
            (cx + x, cy + y), (cx - x, cy + y), (cx + x, cy - y),
            (cx - x, cy - y), (cx + y, cy + x), (cx - y, cy + x),
            (cx + y, cy - x), (cx - y, cy - x),
        ):
            fill_rect(pix, px_ - thick // 2, py_ - thick // 2,
                      thick, thick, colour)
        if d < 0:
            d += 4 * x + 6
        else:
            d += 4 * (x - y) + 10
            y -= 1
        x += 1


# ---------------------------------------------------------------------------
# Pictograms — one simple hand-drawn icon per story.
# Each takes the centre of its icon box, a size, and a colour.
# ---------------------------------------------------------------------------

def icon_jet(pix, cx, cy, s, colour):
    """An F-16 flying right: fuselage, swept wings, tail fin."""
    draw_line(pix, cx - s // 2, cy, cx + s // 2, cy - s // 8, colour, 6)
    draw_line(pix, cx - s // 8, cy - s // 8, cx - s // 4, cy - s // 2, colour, 5)
    draw_line(pix, cx - s // 8, cy + s // 12, cx - s // 4, cy + s // 3, colour, 5)
    draw_line(pix, cx - s // 2, cy - s // 8, cx - s // 2 - 8, cy - s // 3, colour, 5)
    draw_line(pix, cx + s // 4, cy + s // 3, cx + s // 2, cy + s // 3, colour, 5)
    draw_line(pix, cx + s // 2, cy + s // 3, cx + s // 2 + 12, cy + s // 6, colour, 5)


def icon_bitcoin(pix, cx, cy, s, colour):
    """Bitcoin coin with a falling chart arrow beside it."""
    draw_circle(pix, cx - s // 6, cy, s // 3, colour, filled=True)
    draw_text(pix, cx - s // 6 - 9, cy - 14, "B", 4, CARD)
    draw_line(pix, cx + s // 6, cy - s // 4, cx + s // 3, cy, RED, 5)
    draw_line(pix, cx + s // 3, cy, cx + s // 2, cy + s // 4, RED, 5)
    # Arrowhead at the end of the falling line, pointing down-right.
    tip_x, tip_y = cx + s // 2, cy + s // 4
    draw_line(pix, tip_x - 14, tip_y - 2, tip_x, tip_y, RED, 5)
    draw_line(pix, tip_x - 2, tip_y - 14, tip_x, tip_y, RED, 5)


def icon_gavel(pix, cx, cy, s, colour):
    """A judge's gavel: angled head, handle, sounding block."""
    hx, hy = cx - s // 6, cy - s // 4
    draw_line(pix, hx - s // 4, hy - s // 6, hx + s // 4, hy + s // 6, colour, 12)
    draw_line(pix, hx - s // 4, hy - s // 6 - 8, hx + s // 4, hy + s // 6 - 8,
              colour, 6)
    draw_line(pix, hx - s // 4, hy - s // 6 + 8, hx + s // 4, hy + s // 6 + 8,
              colour, 6)
    draw_line(pix, hx, hy, cx + s // 6, cy + s // 3, colour, 6)
    draw_line(pix, cx - s // 3, cy + s // 2, cx + s // 3, cy + s // 2, colour, 6)


def icon_blast(pix, cx, cy, s, colour):
    """An explosion burst: radiating spikes around a filled core."""
    draw_circle(pix, cx, cy, s // 6, colour, filled=True)
    for dx, dy in ((-1, -1), (0, -1), (1, -1), (-1, 0),
                   (1, 0), (-1, 1), (0, 1), (1, 1)):
        draw_line(pix, cx + dx * s // 5, cy + dy * s // 5,
                  cx + dx * s // 2, cy + dy * s // 2, colour, 5)
    draw_circle(pix, cx, cy, s // 3, colour, thick=4)


def icon_warning(pix, cx, cy, s, colour):
    """A warning triangle with an exclamation mark: unrest toll."""
    half = s // 2
    draw_line(pix, cx, cy - half, cx - half, cy + half, colour, 5)
    draw_line(pix, cx, cy - half, cx + half, cy + half, colour, 5)
    draw_line(pix, cx - half, cy + half, cx + half, cy + half, colour, 5)
    draw_text(pix, cx - 7, cy - 18, "!", 5, colour)


def icon_chip(pix, cx, cy, s, colour):
    """A microchip: square body, inner die, pins on all four sides."""
    half = s // 3
    rect_outline(pix, cx - half, cy - half, half * 2, half * 2, colour, 5)
    rect_outline(pix, cx - half // 2, cy - half // 2, half, half, colour, 4)
    for k in range(-1, 2):
        off = k * half // 2
        draw_line(pix, cx + off, cy - half, cx + off, cy - half - 12, colour, 4)
        draw_line(pix, cx + off, cy + half, cx + off, cy + half + 12, colour, 4)
        draw_line(pix, cx - half, cy + off, cx - half - 12, cy + off, colour, 4)
        draw_line(pix, cx + half, cy + off, cx + half + 12, cy + off, colour, 4)


ICONS = {
    "jet": icon_jet,
    "bitcoin": icon_bitcoin,
    "gavel": icon_gavel,
    "blast": icon_blast,
    "warning": icon_warning,
    "chip": icon_chip,
}

# ---------------------------------------------------------------------------
# The six stories of Saturday 5 December 2026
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
    ("F-16 DOWN IN HORMUZ",
     "US jet goes down near Iran, pilot rescued by drone boat",
     "jet", (13, 110, 139)),
    ("BITCOIN BELOW $50,000",
     "Bitcoin falls under $50,000 for first time since 2024",
     "bitcoin", (221, 120, 31)),
    ("BOLTON JAILED",
     "Ex-Trump adviser gets six months over classified notes",
     "gavel", (180, 38, 38)),
    ("LEBANON GRENADE ATTACK",
     "Three soldiers hurt amid Hezbollah protests in Beirut",
     "blast", (106, 27, 154)),
    ("PAPUA UNREST TOLL 62",
     "Death toll rises to 62 after independence anniversary",
     "warning", (180, 120, 20)),
    ("TSMC PLEDGES $100BN",
     "Chip giant adds $100 billion to its US investment",
     "chip", (46, 125, 50)),
]

TITLE = "THE WORLD IN ONE DAY"
DATE_LINE = "SATURDAY, 5 DECEMBER 2026"


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
def draw_header(pix):
    fill_rect(pix, 0, 0, WIDTH, 132, HEADER_BG)
    title_x = (WIDTH - text_width(TITLE, 5)) // 2
    draw_text(pix, title_x, 26, TITLE, 5, HEADER_FG)
    date_x = (WIDTH - text_width(DATE_LINE, 3)) // 2
    draw_text(pix, date_x, 84, DATE_LINE, 3, GOLD)
    fill_rect(pix, 0, 128, WIDTH, 4, GOLD)


def draw_panel(pix, x, y, w, h, headline, subtext, icon_name, accent):
    fill_rect(pix, x, y, w, h, CARD)
    rect_outline(pix, x, y, w, h, LINE, 2)
    fill_rect(pix, x, y, 10, h, accent)

    # Icon on the left, centred in its box.
    icon_cx = x + 72
    icon_cy = y + h // 2
    ICONS[icon_name](pix, icon_cx, icon_cy, 96, accent)
    draw_line(pix, x + 132, y + 28, x + 132, y + h - 28, LINE, 2)

    # Headline (scale 3) then subtext (scale 2), wrapped to the text column.
    tx = x + 152
    text_w = x + w - 20 - tx
    ty = y + 26
    for line in wrap_text(headline, text_w, 3):
        draw_text(pix, tx, ty, line, 3, INK)
        ty += 3 * 7 + 8
    ty += 8
    for line in wrap_text(subtext, text_w, 2):
        draw_text(pix, tx, ty, line, 2, BODY)
        ty += 2 * 7 + 6


def build_image():
    pix = new_canvas()
    draw_header(pix)
    margin, gap = 16, 16
    panel_w = (WIDTH - 2 * margin - gap) // 2
    panel_h = (HEIGHT - 132 - 2 * margin - 2 * gap) // 3
    for i, (headline, subtext, icon_name, accent) in enumerate(STORIES):
        col, row = i % 2, i // 2
        px = margin + col * (panel_w + gap)
        py = 132 + margin + row * (panel_h + gap)
        draw_panel(pix, px, py, panel_w, panel_h,
                   headline, subtext, icon_name, accent)
    return pix


# ---------------------------------------------------------------------------
# PNG encoder — zlib + struct only, deterministic output
# ---------------------------------------------------------------------------
def _chunk(kind, data):
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def encode_png(pix):
    raw = bytearray()
    for y in range(HEIGHT):
        raw.append(0)  # filter: none
        start = y * WIDTH * 3
        raw += pix[start:start + WIDTH * 3]
    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )


def main(argv):
    out_path = argv[1] if len(argv) > 1 else DEFAULT_OUTPUT
    pix = build_image()
    data = encode_png(pix)
    with open(out_path, "wb") as fh:
        fh.write(data)
    print("wrote %s (%dx%d, %d bytes)" % (out_path, WIDTH, HEIGHT, len(data)))


if __name__ == "__main__":
    main(sys.argv)
