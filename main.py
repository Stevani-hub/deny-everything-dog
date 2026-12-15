"""Entry for make.fun: Deny Everything - golden retriever sofa cartoon.

Draws an editorial-style cartoon with the Python standard library
only (a tiny rasteriser plus a PNG encoder) and writes entry.png to
the output directory (MAKEFUN_OUTPUT_DIR when set, otherwise
/output). The scene: a golden retriever sits proudly in the middle
of a sofa cushion that has exploded, white fluff everywhere, wearing
the calm of a dog who is certain nothing happened.
"""

import math
import os
import struct
import zlib

W, H = 1024, 768
SS = 2  # supersampling factor, downscaled for smooth edges

INK = (74, 48, 32)
WALL = (243, 226, 199)
FLOOR = (176, 122, 79)
FLOOR_DARK = (150, 100, 62)
SOFA = (46, 127, 134)
SOFA_DARK = (35, 102, 110)
SOFA_LIGHT = (88, 165, 170)
CUSHION = (224, 120, 86)
CUSHION_DARK = (196, 94, 64)
FLUFF = (255, 252, 245)
FLUFF_SHADE = (232, 222, 205)
GOLD = (224, 164, 88)
GOLD_DARK = (196, 127, 58)
CREAM = (250, 231, 199)
NOSE = (60, 40, 34)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self, w, h, colour):
        self.w, self.h = w, h
        self.rows = [bytearray(colour * w) for _ in range(h)]

    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        row = self.rows[y]
        row[x0 * 3:(x1 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(int(y0), int(y1) + 1):
            self._span(y, int(x0), int(x1), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(y, int(cx - dx), int(cx + dx), colour)

    def outlined_ellipse(self, cx, cy, rx, ry, colour, width=4):
        self.ellipse(cx, cy, rx + width, ry + width, INK)
        self.ellipse(cx, cy, rx, ry, colour)

    def polygon(self, points, colour):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), colour)

    def outlined_polygon(self, points, colour, width=4):
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        grown = []
        for x, y in points:
            d = math.hypot(x - cx, y - cy) or 1
            grown.append((x + (x - cx) / d * width, y + (y - cy) / d * width))
        self.polygon(grown, INK)
        self.polygon(points, colour)

    def line(self, x0, y0, x1, y1, colour, width=5):
        r = width / 2
        for y in range(int(min(y0, y1) - r - 1), int(max(y0, y1) + r + 2)):
            for x in range(int(min(x0, x1) - r - 1), int(max(x0, x1) + r + 2)):
                if not (0 <= x < self.w and 0 <= y < self.h):
                    continue
                dx, dy = x1 - x0, y1 - y0
                t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy)
                                 / (dx * dx + dy * dy or 1)))
                if math.hypot(x - (x0 + t * dx), y - (y0 + t * dy)) <= r:
                    self._span(y, x, x, colour)

    def rounded_rect(self, x0, y0, x1, y1, radius, colour):
        self.rect(x0 + radius, y0, x1 - radius, y1, colour)
        self.rect(x0, y0 + radius, x1, y1 - radius, colour)
        for cx, cy in ((x0 + radius, y0 + radius), (x1 - radius, y0 + radius),
                       (x0 + radius, y1 - radius), (x1 - radius, y1 - radius)):
            self.ellipse(cx, cy, radius, radius, colour)

    def outlined_rounded_rect(self, x0, y0, x1, y1, radius, colour, width=4):
        self.rounded_rect(x0 - width, y0 - width, x1 + width, y1 + width,
                          radius + width, INK)
        self.rounded_rect(x0, y0, x1, y1, radius, colour)

    def fluff(self, cx, cy, r):
        """A cloud of cushion stuffing: overlapping shaded circles."""
        for dx, dy, rr in ((0, 0, 1.0), (-0.7, 0.25, 0.65), (0.7, 0.25, 0.65),
                           (-0.35, -0.4, 0.6), (0.4, -0.35, 0.55)):
            self.ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.8,
                         FLUFF_SHADE)
        for dx, dy, rr in ((0, -0.08, 0.92), (-0.65, 0.18, 0.55),
                           (0.65, 0.18, 0.55), (-0.3, -0.45, 0.5),
                           (0.38, -0.4, 0.45)):
            self.ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.8, FLUFF)


def draw():
    c = Canvas(W * SS, H * SS, WALL)
    s = SS

    def R(x0, y0, x1, y1, col):
        c.rect(x0 * s, y0 * s, x1 * s, y1 * s, col)

    def E(cx, cy, rx, ry, col, outline=False):
        if outline:
            c.outlined_ellipse(cx * s, cy * s, rx * s, ry * s, col, 3 * s)
        else:
            c.ellipse(cx * s, cy * s, rx * s, ry * s, col)

    def RR(x0, y0, x1, y1, r, col, outline=False):
        if outline:
            c.outlined_rounded_rect(x0 * s, y0 * s, x1 * s, y1 * s, r * s,
                                    col, 3 * s)
        else:
            c.rounded_rect(x0 * s, y0 * s, x1 * s, y1 * s, r * s, col)

    def P(points, col, outline=False):
        pts = [(x * s, y * s) for x, y in points]
        if outline:
            c.outlined_polygon(pts, col, 3 * s)
        else:
            c.polygon(pts, col)

    def L(x0, y0, x1, y1, col, w=5):
        c.line(x0 * s, y0 * s, x1 * s, y1 * s, col, w * s)

    def F(cx, cy, r):
        c.fluff(cx * s, cy * s, r * s)

    # Room: floor with planks, a crooked picture of a bone.
    R(0, 598, W, H, FLOOR)
    for y in (640, 688, 736):
        L(0, y, W, y, FLOOR_DARK, 3)
    P([(770, 70), (920, 92), (905, 215), (755, 192)], CREAM, outline=True)
    P([(788, 92), (900, 110), (890, 196), (776, 178)], SOFA_LIGHT)
    E(820, 140, 16, 16, WHITE)
    E(820, 162, 16, 16, WHITE)
    E(858, 132, 16, 16, WHITE)
    E(858, 154, 16, 16, WHITE)
    L(824, 150, 854, 143, WHITE, 17)
    # A second, smaller frame knocked fully askew on the left.
    P([(96, 96), (216, 70), (238, 168), (118, 196)], CREAM, outline=True)
    P([(116, 108), (208, 90), (222, 160), (132, 180)], CUSHION)

    # Sofa: back, intact side cushions, arms, base, legs.
    RR(150, 268, 874, 560, 46, SOFA, outline=True)
    RR(196, 306, 356, 520, 30, SOFA_LIGHT, outline=True)
    RR(668, 306, 828, 520, 30, SOFA_LIGHT, outline=True)
    RR(110, 392, 228, 652, 40, SOFA_DARK, outline=True)
    RR(796, 392, 914, 652, 40, SOFA_DARK, outline=True)
    RR(150, 540, 874, 660, 30, SOFA, outline=True)
    R(196, 660, 226, 700, INK)
    R(798, 660, 828, 700, INK)

    # The exploded centre cushion: two torn coral halves flopped apart,
    # jagged burst seam, stuffing erupting between them.
    # Torn scraps of the same coral fabric draped where they landed.
    P([(128, 448), (196, 428), (214, 486), (168, 512), (138, 496)],
      CUSHION, outline=True)
    P([(838, 612), (902, 596), (918, 646), (862, 664), (842, 640)],
      CUSHION, outline=True)
    F(512, 560, 74)
    F(420, 596, 52)
    F(606, 596, 52)

    # Fluff drifts: sofa, arms, floor, still floating in the air.
    for cx, cy, r in ((250, 560, 40), (770, 556, 44), (168, 420, 30),
                      (856, 414, 32), (300, 676, 58), (512, 700, 70),
                      (724, 676, 58), (150, 716, 44), (880, 714, 46),
                      (330, 250, 26), (700, 226, 30), (640, 150, 20),
                      (392, 168, 22), (512, 110, 18)):
        F(cx, cy, r)

    # The dog, planted proudly in the wreckage. Tail first.
    L(620, 560, 706, 500, GOLD_DARK, 34)
    L(620, 560, 700, 506, GOLD, 24)
    F(712, 492, 26)
    # Haunches and body.
    E(414, 540, 66, 84, GOLD, outline=True)
    E(610, 540, 66, 84, GOLD, outline=True)
    E(512, 486, 118, 132, GOLD, outline=True)
    E(512, 516, 72, 96, CREAM)
    # Burst cushion halves flopped against his haunches.
    P([(330, 500), (428, 442), (470, 496), (424, 526), (474, 556),
       (408, 612), (326, 596)], CUSHION, outline=True)
    P([(694, 500), (596, 442), (554, 496), (600, 526), (550, 556),
       (616, 612), (698, 596)], CUSHION, outline=True)
    P([(348, 518), (424, 478), (444, 508), (402, 536), (442, 564),
       (372, 584)], CUSHION_DARK)
    P([(676, 518), (600, 478), (580, 508), (622, 536), (582, 564),
       (652, 584)], CUSHION_DARK)
    # Front legs standing straight in the stuffing, paws buried.
    RR(452, 520, 494, 640, 20, GOLD, outline=True)
    RR(530, 520, 572, 640, 20, GOLD, outline=True)
    E(472, 646, 34, 18, CREAM, outline=True)
    E(552, 646, 34, 18, CREAM, outline=True)
    L(460, 640, 460, 652, INK, 3)
    L(478, 640, 478, 652, INK, 3)
    L(540, 640, 540, 652, INK, 3)
    L(558, 640, 558, 652, INK, 3)

    # Head: floppy ears, calm face, eyes sliding sideways.
    E(404, 318, 44, 96, GOLD_DARK, outline=True)
    E(620, 318, 44, 96, GOLD_DARK, outline=True)
    E(512, 302, 116, 104, GOLD, outline=True)
    E(512, 356, 62, 46, CREAM)
    E(512, 332, 26, 18, NOSE)
    E(503, 326, 8, 5, WHITE)
    L(512, 350, 512, 366, INK, 4)
    L(512, 366, 486, 378, INK, 4)
    L(512, 366, 542, 374, INK, 4)  # the faintest smirk
    # Half-lidded eyes, pupils averted: nothing to see here.
    E(462, 288, 17, 15, WHITE, outline=True)
    E(562, 288, 17, 15, WHITE, outline=True)
    E(452, 290, 8, 9, NOSE)
    E(552, 290, 8, 9, NOSE)
    L(444, 278, 480, 276, GOLD_DARK, 13)
    L(544, 276, 580, 278, GOLD_DARK, 13)
    # Raised innocent brows.
    L(440, 252, 482, 244, INK, 6)
    L(542, 244, 584, 252, INK, 6)
    # A tuft of evidence stuck on his head and one ear.
    F(512, 196, 30)
    F(398, 252, 22)
    F(634, 392, 24)

    # Foreground fluff burying the paws a little more.
    F(452, 664, 34)
    F(580, 668, 36)
    F(512, 682, 40)
    return c


def downscale(c):
    rows = []
    for y in range(H):
        row = bytearray(W * 3)
        top, bottom = c.rows[2 * y], c.rows[2 * y + 1]
        for x in range(W):
            i, j = 6 * x, 3 * x
            for ch in range(3):
                row[j + ch] = (top[i + ch] + top[i + 3 + ch]
                               + bottom[i + ch] + bottom[i + 3 + ch]) // 4
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main() -> None:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(downscale(draw()))
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
