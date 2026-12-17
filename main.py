#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Draws one 1024x1024 picture with the Python standard library only:
an orange cat sitting on a big keyboard, caught in the act, one paw
still planted on the red ENTER key, the other raised in denial, while
the monitor behind it glows with the gibberish it just sent to BOSS.
Rendered at 2x and box-downsampled for smooth edges.
"""
import math
import os
import struct
import zlib

S = 2            # supersampling factor
W = H = 1024     # final size
CW = CH = W * S  # canvas size

# palette (r, g, b)
INK = (38, 32, 54)
WALL_TOP = (24, 42, 74)
WALL_BOT = (16, 28, 54)
DESK = (52, 44, 78)
GLOW = (255, 214, 130)
SCREEN = (196, 240, 244)
SCREEN_BAR = (140, 205, 220)
NAVY = (26, 40, 72)
RED = (232, 64, 72)
ORANGE = (246, 150, 54)
ORANGE_D = (214, 108, 32)
CREAM = (255, 240, 214)
PINK = (244, 130, 150)
KEY = (238, 232, 218)
KEY_ALT = (214, 222, 236)
KEY_BASE = (40, 44, 78)
WHITE = (255, 255, 255)
BLUE = (110, 190, 240)


class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CH * 3)

    def _span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0))
        x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[i:i + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            r, g, b = color
            buf = self.buf
            for k in range(i, i + n * 3, 3):
                buf[k] = int(buf[k] * (1 - a) + r * a)
                buf[k + 1] = int(buf[k + 1] * (1 - a) + g * a)
                buf[k + 2] = int(buf[k + 2] * (1 - a) + b * a)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * S), int(y1 * S)):
            self._span(y, x0 * S, x1 * S, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cy2, ry2 = cy * S, ry * S
        for y in range(int(cy2 - ry2), int(cy2 + ry2) + 1):
            t = (y - cy2) / ry2
            if abs(t) > 1:
                continue
            dx = rx * S * math.sqrt(1 - t * t)
            self._span(y, cx * S - dx, cx * S + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(p)):
                x0, y0 = p[i]
                x1, y1 = p[(i + 1) % len(p)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color, alpha)

    def line(self, p0, p1, width, color, alpha=255):
        (x0, y0), (x1, y1) = p0, p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, alpha)
        self.circle(x0, y0, width / 2, color, alpha)
        self.circle(x1, y1, width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=255):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = 40
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=255):
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in [(x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)]:
            self.circle(cx, cy, r, color, alpha)


# 5x7 bitmap font, rows top to bottom
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': ".###./..#../..#../..#../..#../..#../.###.",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    'Z': "#####/....#/...#./..#../.#.../#..../#####",
    '0': ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    '1': "..#../.##../..#../..#../..#../..#../.###.",
    '2': ".###./#...#/....#/...#./..#../.#.../#####",
    '3': "#####/...#./..#../...#./....#/#...#/.###.",
    '4': "...#./..##./.#.#./#..#./#####/...#./...#.",
    '5': "#####/#..../####./....#/....#/#...#/.###.",
    '6': ".###./#..../#..../####./#...#/#...#/.###.",
    '7': "#####/....#/...#./..#../..#../..#../..#..",
    '8': ".###./#...#/#...#/.###./#...#/#...#/.###.",
    '9': ".###./#...#/#...#/.####/....#/....#/.###.",
    ';': "...../..#../..#../...../..#../..#../.#...",
    ':': "...../..#../..#../...../..#../..#../.....",
    "'": "..#../..#../.#.../...../...../...../.....",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    '?': ".###./#...#/....#/...#./..#../...../..#..",
    '.': "...../...../...../...../...../...../..#..",
    ',': "...../...../...../...../..#../..#../.#...",
    '-': "...../...../...../#####/...../...../.....",
    ' ': "...../...../...../...../...../...../.....",
}


def text(cv, x, y, s, scale, color):
    """Draw text; scale = pixels per font cell (in final-image px)."""
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split('/')
        for row, line in enumerate(glyph):
            for col, px in enumerate(line):
                if px == '#':
                    cv.rect(cx + col * scale, y + row * scale,
                            cx + (col + 1) * scale,
                            y + (row + 1) * scale, color)
        cx += 6 * scale
    return cx - x


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def outlined_ellipse(cv, cx, cy, rx, ry, fill, outline=INK, ow=7):
    cv.ellipse(cx, cy, rx + ow, ry + ow, outline)
    cv.ellipse(cx, cy, rx, ry, fill)


def draw():
    cv = Canvas()
    # wall gradient
    for y in range(H):
        t = y / H
        color = tuple(int(WALL_TOP[i] * (1 - t) + WALL_BOT[i] * t)
                      for i in range(3))
        cv.rect(0, y, W, y + 1, color)
    # warm spotlight behind the cat
    cv.ellipse(400, 430, 430, 400, GLOW, alpha=26)
    cv.ellipse(400, 430, 300, 280, GLOW, alpha=22)
    # desk
    cv.polygon([(0, 700), (1024, 640), (1024, 1024), (0, 1024)], DESK)

    # ---- monitor (behind, right) ----
    cv.ellipse(770, 270, 300, 250, SCREEN, alpha=36)  # screen glow
    cv.rect(735, 470, 800, 545, INK)                    # stand neck
    cv.rounded_rect(660, 535, 875, 565, 12, INK)        # stand foot
    cv.rounded_rect(540, 50, 990, 480, 26, INK)
    cv.rounded_rect(562, 72, 968, 428, 16, SCREEN)
    cv.rect(562, 72, 968, 112, SCREEN_BAR)
    for i, c in enumerate([RED, (250, 200, 80), (90, 205, 130)]):
        cv.circle(592 + i * 34, 92, 10, c)
    text(cv, 648, 128, "TO: BOSS", 6, NAVY)
    cv.rect(648, 182, 934, 188, SCREEN_BAR)
    text(cv, 648, 206, "ASDFGHJKL;;;", 4, NAVY)
    text(cv, 648, 254, "QWERTYUIOP;;", 4, NAVY)
    text(cv, 648, 302, "ZXCVBNM;;;;;", 4, NAVY)
    # SENT pill
    cv.rounded_rect(648, 354, 862, 408, 27, RED)
    text(cv, 684, 366, "SENT!", 5, WHITE)
    cv.polyline([(812, 382), (826, 396), (850, 368)], 9, WHITE)

    # ---- keyboard (foreground) ----
    cv.polygon([(36, 742), (988, 678), (1024, 1024), (0, 1024)], INK)
    cv.polygon([(48, 736), (978, 674), (1012, 1012), (12, 1012)], KEY_BASE)
    # bilinear key grid
    TL, TR, BR, BL = (92, 758), (936, 702), (992, 992), (40, 992)

    def bp(u, v):
        top = (TL[0] + (TR[0] - TL[0]) * u, TL[1] + (TR[1] - TL[1]) * u)
        bot = (BL[0] + (BR[0] - BL[0]) * u, BL[1] + (BR[1] - BL[1]) * u)
        return (top[0] + (bot[0] - top[0]) * v,
                top[1] + (bot[1] - top[1]) * v)

    cols, rows = 12, 4
    for r in range(rows):
        for c in range(cols):
            if r == 1 and c >= 8:
                continue  # ENTER key drawn separately
            if r == 3 and 3 <= c <= 8:
                continue  # spacebar drawn separately
            u0, u1 = c / cols, (c + 1) / cols
            v0, v1 = r / rows, (r + 1) / rows
            du, dv = 0.16 / cols, 0.16 / rows
            pts = [bp(u0 + du, v0 + dv), bp(u1 - du, v0 + dv),
                   bp(u1 - du, v1 - dv), bp(u0 + du, v1 - dv)]
            shadow = [(x, y + 7) for x, y in pts]
            cv.polygon(shadow, INK)
            cv.polygon(pts, KEY if (r + c) % 2 == 0 else KEY_ALT)
    # wide spacebar along the bottom row
    su0, su1, sv0, sv1 = 3 / cols, 9 / cols, 3 / rows, 1.0
    sdu, sdv = 0.16 / cols, 0.16 / rows
    spts = [bp(su0 + sdu, sv0 + sdv), bp(su1 - sdu, sv0 + sdv),
            bp(su1 - sdu, sv1 - sdv), bp(su0 + sdu, sv1 - sdv)]
    cv.polygon([(x, y + 7) for x, y in spts], INK)
    cv.polygon(spts, KEY)
    # big red ENTER key, right side, second row
    u0, u1, v0, v1 = 8 / cols, 1.0, 1 / rows, 2 / rows
    du, dv = 0.16 / cols, 0.16 / rows
    pts = [bp(u0 + du, v0 + dv), bp(u1 - du, v0 + dv),
           bp(u1 - du, v1 - dv), bp(u0 + du, v1 - dv)]
    cv.polygon([(x, y + 8) for x, y in pts], INK)
    cv.polygon(pts, RED)
    ex = sum(p[0] for p in pts) / 4
    ey = sum(p[1] for p in pts) / 4
    tw = text_width("ENTER", 5)
    text(cv, ex - tw / 2 - 88, ey - 16, "ENTER", 5, WHITE)

    # ---- cat ----
    # tail curling on the keyboard
    tail = [(566, 726), (700, 712), (828, 656), (892, 566), (896, 486)]
    cv.polyline(tail, 64, INK)
    cv.polyline(tail, 48, ORANGE)
    for p in [(716, 706), (834, 646), (894, 548)]:
        cv.line((p[0] - 12, p[1] - 20), (p[0] + 12, p[1] + 20), 13, ORANGE_D)
    # body
    outlined_ellipse(cv, 392, 648, 212, 186, ORANGE)
    cv.ellipse(392, 700, 126, 122, CREAM)  # belly
    # hind paws
    for px in (238, 548):
        outlined_ellipse(cv, px, 826, 74, 42, CREAM, ow=6)
        for dx in (-30, 0, 30):
            cv.line((px + dx, 806), (px + dx, 828), 6, INK)
    # raised denying arm (viewer left)
    cv.line((258, 612), (152, 448), 92, INK)
    cv.line((258, 612), (152, 448), 74, ORANGE)
    outlined_ellipse(cv, 140, 402, 60, 72, ORANGE, ow=6)
    cv.ellipse(140, 416, 34, 40, PINK)  # paw pad
    for dx, dy in [(-38, -34), (0, -48), (38, -34)]:
        cv.ellipse(140 + dx, 402 + dy, 13, 16, PINK)
    # denial motion arcs by the raised paw
    cv.arc(140, 402, 104, 112, math.radians(150), math.radians(215), 9, WHITE, alpha=200)
    cv.arc(140, 402, 132, 140, math.radians(155), math.radians(210), 9, WHITE, alpha=130)
    # arm down to the ENTER key
    cv.line((536, 616), (742, 796), 92, INK)
    cv.line((536, 616), (742, 796), 74, ORANGE)
    # ears
    for ear, inner in [([(228, 352), (252, 138), (408, 246)],
                        [(262, 318), (278, 196), (366, 256)]),
                       ([(566, 352), (542, 138), (388, 246)],
                        [(532, 318), (516, 196), (428, 256)])]:
        cx = sum(p[0] for p in ear) / 3
        cy = sum(p[1] for p in ear) / 3
        big = [(cx + (x - cx) * 1.09, cy + (y - cy) * 1.09) for x, y in ear]
        cv.polygon(big, INK)
        cv.polygon(ear, ORANGE)
        cv.polygon(inner, PINK)
    # head
    outlined_ellipse(cv, 397, 382, 218, 190, ORANGE)
    # forehead + cheek stripes
    for dx in (-56, 0, 56):
        cv.line((397 + dx, 206), (397 + dx, 252), 15, ORANGE_D)
    for sx, sy, exx, eyy in [(196, 400, 246, 414), (200, 448, 250, 452),
                              (598, 400, 548, 414), (594, 448, 544, 452)]:
        cv.line((sx, sy), (exx, eyy), 13, ORANGE_D)
    # muzzle
    cv.ellipse(397, 468, 118, 78, CREAM)
    # innocent wide eyes, glancing up at the screen
    for exx in (316, 478):
        outlined_ellipse(cv, exx, 372, 54, 64, WHITE, ow=6)
        cv.circle(exx + 16, 354, 27, INK)
        cv.circle(exx + 25, 343, 10, WHITE)
        cv.circle(exx + 6, 366, 5, WHITE)
    # raised eyebrows
    cv.arc(316, 322, 58, 30, math.radians(205), math.radians(335), 10, INK)
    cv.arc(478, 322, 58, 30, math.radians(205), math.radians(335), 10, INK)
    # nose + small "o" mouth
    cv.polygon([(372, 442), (422, 442), (397, 470)], PINK)
    cv.ellipse(397, 502, 17, 22, INK)
    cv.ellipse(397, 512, 11, 10, PINK)
    # whiskers
    for (x0, y0, x1, y1) in [(268, 452, 150, 428), (268, 478, 156, 486),
                              (526, 452, 644, 428), (526, 478, 638, 486)]:
        cv.line((x0, y0), (x1, y1), 6, WHITE, alpha=220)
    # blush
    cv.ellipse(252, 466, 34, 20, PINK, alpha=120)
    cv.ellipse(542, 466, 34, 20, PINK, alpha=120)
    # sweat drop of guilt, clear of the screen text
    cv.polygon([(118, 232), (94, 286), (142, 286)], BLUE)
    cv.circle(118, 288, 25, BLUE)
    cv.circle(109, 280, 8, WHITE)
    # paw planted on ENTER (drawn last, on top of the key)
    cv.ellipse(806, 842, 96, 30, GLOW, alpha=90)  # pressed-key glow
    outlined_ellipse(cv, 806, 822, 76, 48, CREAM, ow=6)
    for dx in (-38, -12, 14, 40):
        cv.line((806 + dx, 794), (806 + dx, 820), 6, INK)
    return cv


def to_png(cv):
    # box downsample CW x CH -> W x H
    src = cv.buf
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i = r0 + 6 * x
            j = r1 + 6 * x
            raw.append((src[i] + src[i + 3] + src[j] + src[j + 3]) // 4)
            raw.append((src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) // 4)
            raw.append((src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    png = to_png(draw())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    candidates = []
    if out_dir:
        candidates.append(os.path.join(out_dir, "entry.png"))
    candidates += ["/output/entry.png", "entry.png"]
    for path in candidates:
        try:
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(path, "wb") as f:
                f.write(png)
            print(f"wrote {path} ({len(png)} bytes)")
            return
        except OSError:
            continue
    raise SystemExit("no writable output path")


if __name__ == "__main__":
    main()
