#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- the secret 3 a.m. gym.

One procedurally drawn PNG (stdlib only, own PNG encoder): inside a dark
fridge lit by its bulb, a pickle in a red headband strains to press a
barbell loaded with giant olives, while an egg planks, a broccoli does
yoga, a tomato curls pea dumbbells and the milk carton coaches them all.
The wall clock says 3:00. Deterministic: same bytes every run.
"""

import os
import struct
import zlib

W = H = 768

# Flat palette: few colours, big shapes -> readable thumbnail, small PNG.
INK = (24, 32, 48)
NIGHT = (10, 16, 34)
WALL = (43, 74, 99)
WALL_D = (34, 60, 82)
SHELF = (205, 226, 236)
GLOW = (255, 214, 110)
PICKLE = (94, 168, 62)
PICKLE_D = (58, 116, 40)
PICKLE_L = (150, 205, 105)
OLIVE = (66, 92, 44)
OLIVE_D = (44, 66, 30)
RED = (214, 58, 58)
CREAM = (252, 246, 226)
YOLK = (250, 176, 44)
CARROT = (240, 128, 40)
BROCCOLI = (52, 140, 74)
BROCCOLI_D = (36, 104, 54)
TOMATO = (226, 66, 52)
MILK_BLUE = (70, 130, 200)
PURPLE = (128, 92, 190)
PINK = (244, 150, 170)
BROWN = (146, 96, 58)
GREY = (150, 164, 176)
WHITE = (255, 255, 255)
BLACK = (18, 20, 26)


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def put(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def blend(self, x, y, c, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - a) + c[k] * a)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        row = bytes(c) * max(0, x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rrect(self, x, y, w, h, r, c):
        self.rect(x + r, y, w - 2 * r, h, c)
        self.rect(x, y + r, w, h - 2 * r, c)
        for cx, cy in ((x + r, y + r), (x + w - r - 1, y + r),
                       (x + r, y + h - r - 1), (x + w - r - 1, y + h - r - 1)):
            self.circle(cx, cy, r, c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            t = (yy - cy) / ry if ry else 0
            if abs(t) > 1:
                continue
            dx = int(rx * (1 - t * t) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def glow_circle(self, cx, cy, r, c, a):
        for yy in range(cy - r, cy + r + 1):
            t = (yy - cy) / r if r else 0
            if abs(t) > 1:
                continue
            dx = int(r * (1 - t * t) ** 0.5)
            for xx in range(cx - dx, cx + dx + 1):
                self.blend(xx, yy, c, a)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for yy in range(min(ys), max(ys) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if y1 == y2:
                    continue
                if min(y1, y2) <= yy < max(y1, y2):
                    xs.append(int(x1 + (yy - y1) * (x2 - x1) / (y2 - y1)))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(xs[i], yy, xs[i + 1] - xs[i] + 1, 1, c)

    def line(self, x1, y1, x2, y2, wdt, c):
        steps = max(abs(x2 - x1), abs(y2 - y1), 1)
        r = max(1, wdt // 2)
        for i in range(steps + 1):
            x = int(x1 + (x2 - x1) * i / steps)
            y = int(y1 + (y2 - y1) * i / steps)
            self.circle(x, y, r, c)

    def ring(self, cx, cy, r, wdt, c):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5
                if r - wdt <= d <= r:
                    self.put(xx, yy, c)

    def text(self, x, y, s, scale, c):
        for ch in s.upper():
            glyph = FONT.get(ch, FONT[" "])
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "#":
                        self.rect(x + gx * scale, y + gy * scale, scale, scale, c)
            x += 6 * scale

    def text_w(self, s, scale):
        return len(s) * 6 * scale - scale

    def png_bytes(self):
        raw = bytearray()
        stride = self.w * 3
        for yy in range(self.h):
            raw.append(0)
            raw += self.px[yy * stride:(yy + 1) * stride]

        def chunk(tag, data):
            body = tag + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# Tiny 5x7 bitmap font, only the glyphs the labels need.
FONT = {
    " ": ["....."] * 7,
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
}


def eyes(c, x, y, gap=16, r=5):
    c.circle(x - gap, y, r, BLACK)
    c.circle(x + gap, y, r, BLACK)
    c.circle(x - gap + 2, y - 2, 2, WHITE)
    c.circle(x + gap + 2, y - 2, 2, WHITE)


def smile(c, x, y, wdt=22):
    for i in range(wdt + 1):
        t = i / wdt
        xx = int(x - wdt // 2 + i)
        yy = int(y + 8 * (1 - (2 * t - 1) ** 2))
        c.circle(xx, yy, 3, BLACK)


def draw():
    c = Canvas(W, H, NIGHT)

    # Fridge shell and interior, dark room around it.
    c.rrect(34, 26, 700, 716, 30, (196, 216, 228))
    c.rrect(52, 44, 664, 680, 22, WALL)
    for x in range(120, 700, 96):          # back-panel grooves
        c.rect(x, 56, 4, 656, WALL_D)
    # Bulb glow: the one light source, top centre.
    c.glow_circle(384, 160, 340, GLOW, 0.10)
    c.glow_circle(384, 150, 250, GLOW, 0.11)
    c.glow_circle(384, 140, 165, GLOW, 0.13)
    c.glow_circle(384, 130, 95, GLOW, 0.16)
    c.rrect(356, 52, 56, 20, 8, GREY)
    c.circle(384, 88, 21, (255, 232, 160))
    c.circle(384, 88, 13, (255, 248, 205))

    # Sign and clock: it is 3 a.m.
    c.rrect(70, 62, 196, 48, 10, CREAM)
    c.text(88, 75, "3 AM GYM", 3, RED)
    c.circle(540, 92, 36, CREAM)
    c.ring(540, 92, 36, 6, INK)
    for ang in range(0, 12):
        import math
        x = int(540 + 27 * math.sin(ang * math.pi / 6))
        y = int(92 - 27 * math.cos(ang * math.pi / 6))
        c.circle(x, y, 3, INK)
    c.line(540, 92, 540, 68, 6, INK)       # minute hand on 12
    c.line(540, 92, 558, 104, 7, RED)      # hour hand on 3
    c.circle(540, 92, 6, INK)
    c.text(512, 134, "3:00", 2, CREAM)
    # Fridge fan spinning in the top corner.
    c.ring(668, 92, 30, 5, GREY)
    for ang in range(3):
        import math
        x = int(668 + 24 * math.cos(ang * 2.1))
        y = int(92 + 24 * math.sin(ang * 2.1))
        c.line(668, 92, x, y, 11, SHELF)
    c.circle(668, 92, 8, GREY)

    # Poster on the left wall.
    c.rrect(70, 236, 108, 96, 6, (238, 226, 196))
    c.text(84, 246, "NO PAIN", 2, RED)
    c.text(84, 272, "NO GAIN", 2, INK)
    c.circle(124, 308, 13, OLIVE)          # little olive on the poster
    c.circle(124, 308, 5, RED)

    # Main shelf the gym stands on, plus the sleepy bottom shelf.
    c.rect(52, 626, 664, 14, SHELF)
    c.rect(52, 640, 664, 6, GREY)

    # ---- Barbell: bar, olive plates, pimento centres, "50" labels.
    c.rect(128, 158, 512, 13, (90, 100, 112))
    for side in (-1, 1):
        base = 384 + side * 238
        for i, r in enumerate((52, 44, 36)):
            x = base + side * i * 34
            c.circle(x, 164, r, OLIVE_D)
            c.circle(x, 164, r - 7, OLIVE)
            c.circle(x, 164, 12, RED)
            c.circle(x - 4, 160, 4, PINK)
        lx = base + side * 68
        c.text(lx - c.text_w("50", 2) // 2, 184, "50", 2, CREAM)

    # ---- The pickle weightlifter, centre stage.
    c.line(326, 386, 292, 176, 30, PICKLE_D)   # arms up to the bar
    c.line(442, 386, 476, 176, 30, PICKLE_D)
    c.line(326, 386, 292, 176, 20, PICKLE)
    c.line(442, 386, 476, 176, 20, PICKLE)
    c.circle(290, 168, 17, PICKLE)             # hands gripping
    c.circle(478, 168, 17, PICKLE)
    c.line(352, 566, 338, 612, 24, PICKLE_D)   # legs
    c.line(416, 566, 430, 612, 24, PICKLE_D)
    c.rrect(306, 606, 62, 22, 10, RED)         # trainers
    c.rrect(400, 606, 62, 22, 10, RED)
    c.rect(306, 622, 62, 6, WHITE)
    c.rect(400, 622, 62, 6, WHITE)
    c.ellipse(384, 430, 86, 156, PICKLE_D)     # body
    c.ellipse(384, 430, 78, 148, PICKLE)
    c.ellipse(356, 430, 26, 118, PICKLE_L)     # highlight flank
    for bx, by in ((330, 350), (438, 380), (340, 500), (430, 520),
                   (384, 556), (322, 440), (446, 462)):
        c.circle(bx, by, 7, PICKLE_L)          # pickle bumps
        c.circle(bx, by, 3, PICKLE_D)
    c.rect(308, 306, 152, 26, RED)             # headband
    c.poly([(456, 308), (496, 294), (490, 330), (456, 330)], RED)
    c.circle(384, 319, 9, CREAM)
    # Straining face: squeezed eyes, gritted teeth, sweat flying.
    c.line(336, 356, 358, 368, 7, BLACK)
    c.line(336, 380, 358, 368, 7, BLACK)
    c.line(432, 356, 410, 368, 7, BLACK)
    c.line(432, 380, 410, 368, 7, BLACK)
    c.rrect(350, 404, 68, 30, 8, WHITE)
    c.rrect(350, 404, 68, 30, 8, WHITE)
    for x in range(362, 418, 14):
        c.rect(x, 406, 3, 26, GREY)
    c.rect(352, 417, 64, 3, GREY)
    c.ellipse(326, 402, 14, 9, PINK)
    c.ellipse(442, 402, 14, 9, PINK)
    for sx, sy in ((292, 300), (476, 292), (310, 252), (462, 244)):
        c.poly([(sx, sy - 16), (sx - 9, sy + 8), (sx + 9, sy + 8)],
               (120, 200, 240))
        c.circle(sx, sy + 8, 9, (120, 200, 240))

    # ---- Broccoli yoga, left.
    c.rrect(84, 486, 150, 16, 8, PURPLE)       # yoga mat
    c.poly([(146, 486), (172, 486), (166, 420), (152, 420)], (170, 205, 140))
    c.line(156, 440, 116, 396, 13, BROCCOLI_D)  # arms raised
    c.line(164, 440, 204, 396, 13, BROCCOLI_D)
    for bx, by, r in ((128, 392, 30), (162, 372, 36), (196, 392, 30),
                      (146, 402, 28), (180, 402, 28)):
        c.circle(bx, by, r, BROCCOLI_D)
        c.circle(bx - 4, by - 5, r - 9, BROCCOLI)
    eyes(c, 162, 398, 13, 5)
    smile(c, 162, 412, 18)
    c.ellipse(140, 488, 16, 7, BROCCOLI_D)  # feet planted on the mat
    c.ellipse(186, 488, 16, 7, BROCCOLI_D)

    # ---- Egg planking on a mat, lower left.
    c.rrect(76, 600, 176, 16, 8, MILK_BLUE)
    c.ellipse(164, 552, 62, 44, CREAM)
    c.ellipse(164, 552, 62, 44, CREAM)
    c.circle(164, 552, 27, YOLK)
    eyes(c, 164, 544, 11, 4)
    c.rrect(150, 560, 28, 12, 5, WHITE)        # gritted mini teeth
    c.rect(162, 560, 3, 12, GREY)
    c.line(126, 578, 112, 600, 11, CREAM)      # forearms down
    c.line(202, 578, 216, 600, 11, CREAM)
    c.line(110, 566, 84, 592, 11, CREAM)       # legs stretched back
    c.circle(80, 594, 9, RED)
    c.poly([(226, 512), (218, 532), (234, 532)], (120, 200, 240))
    c.circle(226, 532, 8, (120, 200, 240))     # one sweat drop

    # ---- Milk carton coach, right: cap, whistle, clipboard.
    c.poly([(586, 372), (622, 330), (658, 372)], MILK_BLUE)  # gable top
    c.rrect(586, 372, 72, 118, 6, CREAM)
    c.rect(586, 372, 72, 26, MILK_BLUE)
    c.text(596, 440, "MILK", 2, MILK_BLUE)
    c.rect(592, 352, 60, 18, RED)          # coach's cap band on the gable
    c.rect(646, 360, 36, 10, RED)          # cap brim, attached
    eyes(c, 622, 412, 13, 5)
    c.circle(622, 430, 7, BLACK)               # shouting mouth
    c.line(586, 420, 548, 452, 13, CREAM)      # pointing arm
    c.circle(544, 456, 10, CREAM)
    c.line(658, 420, 686, 462, 13, CREAM)
    c.rrect(668, 452, 46, 58, 5, BROWN)        # clipboard
    c.rrect(674, 460, 34, 42, 3, WHITE)
    for i in range(3):
        c.rect(679, 468 + i * 11, 24, 4, GREY)
    c.line(622, 438, 636, 458, 4, INK)         # whistle on a string
    c.circle(640, 464, 8, YOLK)
    c.line(606, 490, 600, 516, 13, CREAM)      # legs
    c.line(640, 490, 646, 516, 13, CREAM)
    c.rrect(578, 512, 42, 16, 7, INK)
    c.rrect(628, 512, 42, 16, 7, INK)

    # ---- Tomato curling pea dumbbells, lower right.
    c.circle(622, 566, 42, TOMATO)
    c.circle(608, 550, 14, (240, 120, 100))
    c.poly([(622, 524), (606, 506), (630, 514), (640, 502), (640, 526)],
           BROCCOLI)
    eyes(c, 622, 560, 13, 5)
    smile(c, 622, 576, 20)
    for side in (-1, 1):
        hx = 622 + side * 56
        c.line(622 + side * 34, 586, hx, 564, 12, TOMATO)
        c.rect(hx - 20, 556, 40, 7, GREY)      # dumbbell bar
        c.circle(hx - 20, 559, 12, BROCCOLI)   # peas as plates
        c.circle(hx + 20, 559, 12, BROCCOLI)
        c.circle(hx, 559, 10, TOMATO)          # hand
    c.rrect(592, 604, 26, 14, 6, INK)
    c.rrect(628, 604, 26, 14, 6, INK)

    # ---- Props: water bottle, towel, pea dumbbell rack, carrot fan.
    c.rrect(486, 566, 26, 58, 9, (120, 200, 240))
    c.rect(493, 552, 12, 16, MILK_BLUE)
    c.rect(486, 588, 26, 16, WHITE)
    c.rrect(258, 584, 44, 42, 6, PINK)         # folded towel
    c.rect(258, 598, 44, 5, WHITE)
    c.rect(258, 612, 44, 5, WHITE)
    for i in range(3):                         # spare pea dumbbells
        x = 96 + i * 8
        c.circle(520 + i * 26, 612, 10, BROCCOLI)
    c.rect(510, 620, 72, 6, GREY)

    # ---- Bottom shelf: the ones still asleep.
    c.rrect(84, 664, 52, 52, 8, (238, 170, 60))    # jam jar
    c.rect(84, 656, 52, 12, RED)
    c.rrect(92, 682, 36, 22, 4, CREAM)
    c.text(96, 686, "JAM", 2, RED)
    eyes(c, 110, 676, 10, 3)
    # Cake slice asleep under a blanket of icing, Zzz.
    c.poly([(196, 716), (196, 676), (268, 716)], (250, 214, 160))
    c.poly([(196, 676), (268, 716), (252, 716), (196, 690)], PINK)
    c.circle(212, 672, 11, RED)
    c.text(272, 676, "Z", 2, CREAM)
    c.text(290, 656, "Z", 3, CREAM)
    # Cheese wedge with holes, ketchup bottle, egg carton.
    c.poly([(330, 716), (330, 672), (410, 716)], YOLK)
    for hx, hy, r in ((352, 700, 9), (378, 708, 7), (344, 684, 6)):
        c.circle(hx, hy, r, (226, 148, 30))
    c.rrect(452, 668, 34, 48, 9, RED)
    c.poly([(458, 668), (480, 668), (474, 646), (464, 646)], RED)
    c.rrect(458, 684, 22, 20, 3, CREAM)
    c.rrect(530, 684, 120, 32, 8, (196, 170, 140))
    for i in range(4):
        c.ellipse(552 + i * 28, 684, 12, 15, CREAM)
    # Carrot leaning asleep against the carton.
    c.poly([(668, 716), (692, 716), (680, 664)], CARROT)
    c.line(680, 664, 668, 640, 7, BROCCOLI)
    c.line(680, 664, 684, 638, 7, BROCCOLI)
    c.line(680, 664, 696, 644, 7, BROCCOLI)

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = draw().png_bytes()
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
