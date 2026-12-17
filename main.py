#!/usr/bin/env python3
"""
First Loaf, Nailed It -- a make.fun image entry, drawn from scratch.

A small kitchen robot, dusted head-to-toe in flour, proudly hoists a tray
bearing its first sourdough: gloriously lopsided, scored with optimism,
steaming like it means it. The kitchen behind it tells the rest of the story
-- a tipped flour sack, a rolling pin at rest, one very patient oven.

Everything is programmatic: a tiny software rasterizer (scanline ellipses,
polygons, thick strokes, cubic beziers, alpha blending) paints into an RGB
buffer, which is then written out as a PNG using only zlib + struct.
No third-party libraries, no embedded images, fully deterministic.

Usage:
    python3 main.py                      # writes /output/entry.png
    python3 main.py --output path.png    # writes somewhere else
"""

import argparse
import math
import os
import random
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
WALL_TOP = (253, 238, 214)
WALL_BOTTOM = (247, 220, 182)
TILE_LINE = (233, 205, 166)
FLOOR_TOP = (196, 140, 92)
FLOOR_BOTTOM = (164, 110, 68)
FLOOR_LINE = (134, 88, 52)
WOOD = (146, 96, 56)
WOOD_DARK = (110, 70, 40)
COUNTER = (250, 244, 230)
CABINET = (94, 138, 132)
CABINET_DARK = (70, 112, 106)
CORAL = (231, 111, 81)
CORAL_DARK = (198, 84, 60)
MUSTARD = (233, 176, 76)
TEAL = (64, 145, 140)
TEAL_LIGHT = (96, 176, 168)
TEAL_DARK = (44, 108, 104)
CREAM = (255, 246, 228)
SCREEN = (38, 52, 66)
SCREEN_LIGHT = (58, 78, 96)
EYE = (140, 240, 220)
PINK = (244, 160, 150)
INK = (62, 48, 42)
FLOUR = (255, 252, 246)
FLOUR_SHADE = (238, 228, 210)
BREAD = (214, 144, 74)
BREAD_LIGHT = (238, 182, 104)
BREAD_DARK = (172, 104, 48)
CRUST_SCORE = (250, 226, 182)
STEEL = (176, 190, 198)
STEEL_DARK = (128, 144, 154)
GOLD = (240, 190, 70)
LEAF = (84, 150, 96)
LEAF_DARK = (60, 120, 74)


# ---------------------------------------------------------------------------
# A minimal RGB rasterizer
# ---------------------------------------------------------------------------
class Canvas:
    """An RGB pixel buffer with cartoon-friendly drawing primitives."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.buf = bytearray(width * height * 3)

    def blend_pixel(self, x, y, color, alpha):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            if alpha >= 255:
                self.buf[i:i + 3] = bytes(color)
            elif alpha > 0:
                inv = 255 - alpha
                self.buf[i] = (color[0] * alpha + self.buf[i] * inv) // 255
                self.buf[i + 1] = (color[1] * alpha + self.buf[i + 1] * inv) // 255
                self.buf[i + 2] = (color[2] * alpha + self.buf[i + 2] * inv) // 255

    def hline(self, x0, x1, y, color, alpha=255):
        y = int(round(y))
        if y < 0 or y >= self.height:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.width - 1, int(round(x1)))
        if x1 < x0:
            return
        row = y * self.width * 3
        if alpha >= 255:
            start = row + x0 * 3
            self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        elif alpha > 0:
            inv = 255 - alpha
            r, g, b = color
            buf = self.buf
            for x in range(x0, x1 + 1):
                i = row + x * 3
                buf[i] = (r * alpha + buf[i] * inv) // 255
                buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
                buf[i + 2] = (b * alpha + buf[i + 2] * inv) // 255

    def fill_rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            self.hline(x0, x1, y, color, alpha)

    def vgradient(self, x0, y0, x1, y1, top, bottom):
        span = max(1, y1 - y0)
        for y in range(int(y0), int(y1) + 1):
            t = (y - y0) / span
            color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.hline(x0, x1, y, color)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        if rx <= 0 or ry <= 0:
            return
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if -1.0 <= dy <= 1.0:
                span = rx * math.sqrt(1.0 - dy * dy)
                self.hline(cx - span, cx + span, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rot_ellipse(self, cx, cy, rx, ry, angle_deg, color, alpha=255):
        ang = math.radians(angle_deg)
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        reach = int(max(rx, ry)) + 2
        for y in range(int(cy - reach), int(cy + reach) + 1):
            for x in range(int(cx - reach), int(cx + reach) + 1):
                dx, dy = x - cx, y - cy
                lx = dx * cos_a + dy * sin_a
                ly = -dx * sin_a + dy * cos_a
                if (lx / rx) ** 2 + (ly / ry) ** 2 <= 1.0:
                    self.blend_pixel(x, y, color, alpha)

    def polygon(self, points, color, alpha=255):
        ys = [p[1] for p in points]
        n = len(points)
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.hline(nodes[i], nodes[i + 1], y, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=255):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        self.fill_rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color, alpha)

    def star(self, cx, cy, r, color, alpha=255):
        points = []
        for i in range(8):
            rad = r if i % 2 == 0 else r * 0.32
            ang = math.pi / 2 + i * math.pi / 4
            points.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
        self.polygon(points, color, alpha)

    def thick_line(self, p1, p2, width, color, alpha=255):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(1, int(dist / max(1.0, width * 0.32)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p1[0] + (p2[0] - p1[0]) * t,
                        p1[1] + (p2[1] - p1[1]) * t, width / 2, color, alpha)

    def polyline(self, points, width, color, alpha=255, closed=False):
        pts = list(points) + ([points[0]] if closed else [])
        for a, b in zip(pts, pts[1:]):
            self.thick_line(a, b, width, color, alpha)

    @staticmethod
    def bezier(p0, p1, p2, p3, n=42):
        pts = []
        for i in range(n + 1):
            t = i / n
            u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        return pts

    def bezier_stroke(self, p0, p1, p2, p3, width, color, alpha=255):
        self.polyline(self.bezier(p0, p1, p2, p3), width, color, alpha)

    def ellipse_arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=255):
        sweep = end_deg - start_deg
        steps = max(8, int(abs(sweep) / 4))
        pts = []
        for i in range(steps + 1):
            ang = math.radians(start_deg + sweep * i / steps)
            pts.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang)))
        self.polyline(pts, width, color, alpha)

    def speckle(self, x0, y0, x1, y1, count, color, alpha, rng, rmax=2.6):
        for _ in range(count):
            self.circle(rng.uniform(x0, x1), rng.uniform(y0, y1),
                        rng.uniform(0.8, rmax), color, alpha)


def rot_rect_points(cx, cy, w, h, angle_deg):
    ang = math.radians(angle_deg)
    cos_a, sin_a = math.cos(ang), math.sin(ang)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((cx + dx * cos_a - dy * sin_a, cy + dx * sin_a + dy * cos_a))
    return pts


def flour_puff(c, cx, cy, scale, seed=0, alpha=255):
    """A soft cloud of flour: shaded lobes with a bright top."""
    rng = random.Random(seed)
    lobes = [(-0.55, 0.14, 0.5), (-0.26, -0.26, 0.66), (0.16, -0.36, 0.74),
             (0.56, 0.02, 0.54), (0.26, 0.28, 0.6), (-0.2, 0.3, 0.58), (0.0, 0.0, 0.78)]
    for dx, dy, r in lobes:
        jx, jy = rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05)
        c.circle(cx + (dx + jx) * scale, cy + (dy + jy) * scale + scale * 0.1,
                 r * scale, FLOUR_SHADE, int(alpha * 0.55))
    for dx, dy, r in lobes:
        c.circle(cx + dx * scale, cy + dy * scale, r * scale, FLOUR, alpha)
    c.ellipse(cx - scale * 0.18, cy - scale * 0.42, scale * 0.42, scale * 0.22,
              (255, 255, 255), int(alpha * 0.8))


def flour_splat(c, cx, cy, scale, seed=0):
    """An irregular splat stuck to a surface, with satellite droplets."""
    rng = random.Random(seed)
    for _ in range(7):
        ang = rng.uniform(0, math.tau)
        dist = rng.uniform(0, scale * 0.55)
        c.ellipse(cx + dist * math.cos(ang), cy + dist * math.sin(ang) * 0.8,
                  rng.uniform(scale * 0.3, scale * 0.62),
                  rng.uniform(scale * 0.22, scale * 0.45), FLOUR, 235)
    for _ in range(10):
        ang = rng.uniform(0, math.tau)
        dist = rng.uniform(scale * 0.8, scale * 1.5)
        c.circle(cx + dist * math.cos(ang), cy + dist * math.sin(ang) * 0.8,
                 rng.uniform(1.6, 4.2), FLOUR, 220)


# ---------------------------------------------------------------------------
# The kitchen
# ---------------------------------------------------------------------------
def draw_kitchen(c, rng):
    c.vgradient(0, 0, WIDTH - 1, 700, WALL_TOP, WALL_BOTTOM)
    # Subway-tile grout lines on the back wall.
    for y in range(56, 700, 56):
        c.fill_rect(0, y, WIDTH - 1, y + 3, TILE_LINE)
        offset = 70 if (y // 56) % 2 else 0
        for x in range(offset, WIDTH, 140):
            c.fill_rect(x, y - 56, x + 3, y, TILE_LINE)
    draw_window(c)
    draw_shelf(c)
    draw_clock(c)
    draw_utensils(c)
    # Festive bunting strung under the clock, celebrating bake day.
    c.bezier_stroke((356, 52), (440, 92), (584, 92), (668, 52), 3.5, WOOD_DARK, 210)
    for i, col in enumerate((CORAL, MUSTARD, TEAL, PINK, TEAL_LIGHT, CORAL, MUSTARD)):
        bx = 382 + i * 44
        if abs(bx - 512) < 30:
            continue  # keep the clock face clear
        by = 62 + 16 * math.sin(i / 6 * math.pi)
        c.polygon([(bx - 15, by), (bx + 15, by), (bx, by + 28)], col)
        c.circle(bx, by + 7, 3, CREAM, 220)
    # Counter run with cabinets.
    c.fill_rect(0, 688, WIDTH - 1, 716, COUNTER)
    c.fill_rect(0, 688, WIDTH - 1, 696, (255, 252, 242))
    c.fill_rect(0, 712, WIDTH - 1, 716, (226, 214, 192))
    c.fill_rect(0, 716, WIDTH - 1, 824, CABINET)
    for x in range(24, WIDTH - 150, 168):
        c.rounded_rect(x, 734, x + 140, 806, 10, CABINET_DARK)
        c.rounded_rect(x + 8, 742, x + 132, 798, 8, CABINET)
        c.circle(x + 70, 752, 6, GOLD)
    draw_oven(c)
    # Floor.
    c.vgradient(0, 824, WIDTH - 1, HEIGHT - 1, FLOOR_TOP, FLOOR_BOTTOM)
    for i, y in enumerate((862, 908, 962)):
        c.fill_rect(0, y, WIDTH - 1, y + 4, FLOOR_LINE)
        for x in range((i * 317) % WIDTH, WIDTH, 340):
            c.thick_line((x, y), (x - 24, y + 48), 4, FLOOR_LINE, 160)
    # Cheerful rug under the baker.
    c.ellipse(500, 952, 330, 62, CORAL_DARK)
    c.ellipse(500, 948, 330, 62, CORAL)
    c.ellipse(500, 948, 272, 46, MUSTARD)
    c.ellipse(500, 948, 258, 41, CORAL)
    for i in range(36):
        ang = i * math.pi / 18
        c.circle(500 + 300 * math.cos(ang), 948 + 53 * math.sin(ang), 5, CREAM)


def draw_window(c):
    x0, y0, x1, y1 = 64, 84, 300, 336
    c.rounded_rect(x0 + 8, y0 + 10, x1 + 8, y1 + 10, 14, (220, 196, 158), 150)
    c.rounded_rect(x0, y0, x1, y1, 14, WOOD)
    # Morning sky, hills, sun.
    c.rounded_rect(x0 + 14, y0 + 14, x1 - 14, y1 - 14, 8, (168, 214, 238))
    c.circle(240, 138, 26, MUSTARD)
    c.circle(240, 138, 36, (255, 224, 140), 90)
    c.polygon([(x0 + 14, y1 - 14), (x0 + 14, 286), (120, 252), (196, 282),
               (238, 262), (x1 - 14, 292), (x1 - 14, y1 - 14)], LEAF)
    c.polygon([(150, y1 - 14), (196, 282), (238, 262), (x1 - 14, 292),
               (x1 - 14, y1 - 14)], LEAF_DARK)
    c.ellipse(150, 150, 44, 15, (255, 255, 255), 220)
    c.ellipse(182, 140, 32, 13, (255, 255, 255), 220)
    # Frame cross.
    c.fill_rect(176, y0 + 12, 188, y1 - 12, WOOD)
    c.fill_rect(x0 + 12, 202, x1 - 12, 214, WOOD)
    # Gingham curtains, tied back.
    for side in (0, 1):
        cx = x0 + 34 if side == 0 else x1 - 34
        for i in range(5):
            col = CORAL if i % 2 == 0 else (250, 226, 200)
            c.polygon([(cx - 26 + i * 11, y0 + 12), (cx - 15 + i * 11, y0 + 12),
                       (cx - 8 + i * 8, y0 + 150), (cx - 18 + i * 8, y0 + 150)], col)
        c.ellipse(cx, y0 + 156, 24, 10, CORAL_DARK)
    c.thick_line((x0 - 8, y0 + 6), (x1 + 8, y0 + 6), 8, WOOD_DARK)
    # Herb pots on the sill.
    c.fill_rect(x0 - 6, y1, x1 + 6, y1 + 14, WOOD)
    for px in (110, 182, 254):
        for dx, ang in ((-14, -30), (0, 0), (14, 30)):
            c.rot_ellipse(px + dx, y1 - 26, 9, 24, ang, LEAF)
        c.polygon([(px - 22, y1 - 14), (px + 22, y1 - 14), (px + 16, y1 + 2), (px - 16, y1 + 2)], CORAL_DARK)
        c.rounded_rect(px - 24, y1 - 20, px + 24, y1 - 10, 5, CORAL)


def draw_shelf(c):
    # Two shelves, top right; the hero loaf will partly eclipse them. Fine.
    for sy in (196, 316):
        c.fill_rect(700, sy, 972, sy + 12, WOOD)
        c.fill_rect(700, sy, 972, sy + 4, (172, 122, 78))
        for bx in (724, 928):
            c.polygon([(bx, sy + 12), (bx + 22, sy + 12), (bx, sy + 38)], WOOD_DARK)
    jars = [(724, 196, CORAL), (782, 196, MUSTARD), (840, 196, TEAL), (902, 196, (250, 226, 200)),
            (736, 316, TEAL_LIGHT), (800, 316, (250, 226, 200)), (862, 316, CORAL)]
    for jx, sy, col in jars:
        c.rounded_rect(jx, sy - 58, jx + 44, sy, 9, col)
        c.fill_rect(jx + 8, sy - 50, jx + 15, sy - 10, (255, 255, 255))
        c.rounded_rect(jx + 3, sy - 68, jx + 41, sy - 56, 5, WOOD_DARK)
    # Stacked bowls.
    for i, col in enumerate((CORAL, MUSTARD, TEAL)):
        c.ellipse(938, 306 - i * 17, 34 - i * 3, 13, col)
        c.ellipse(938, 301 - i * 17, 30 - i * 3, 9, (255, 248, 235))


def draw_clock(c):
    c.circle(512, 118, 52, TEAL_DARK)
    c.circle(512, 118, 45, CREAM)
    for i in range(12):
        ang = i * math.pi / 6
        c.circle(512 + 36 * math.cos(ang), 118 + 36 * math.sin(ang), 3, INK)
    c.thick_line((512, 118), (512, 88), 6, INK)          # bread o'clock
    c.thick_line((512, 118), (536, 130), 6, INK)
    c.circle(512, 118, 5.5, CORAL)


def draw_utensils(c):
    # Rail of hanging tools on the left wall, under the window.
    ox, oy = -292, 196
    c.thick_line((356 + ox, 250 + oy), (596 + ox, 250 + oy), 7, STEEL_DARK)
    for ux in (386, 446, 506, 566):
        c.circle(ux + ox, 250 + oy, 6, STEEL_DARK)
    # Ladle.
    c.thick_line((386 + ox, 256 + oy), (386 + ox, 330 + oy), 7, STEEL)
    c.ellipse(386 + ox, 348 + oy, 21, 17, STEEL)
    c.ellipse(386 + ox, 344 + oy, 15, 11, STEEL_DARK)
    # Spatula.
    c.thick_line((446 + ox, 256 + oy), (446 + ox, 322 + oy), 8, WOOD)
    c.rounded_rect(428 + ox, 320 + oy, 464 + ox, 366 + oy, 9, CORAL)
    for sx in (438, 448, 458):
        c.fill_rect(sx + ox, 330 + oy, sx + 4 + ox, 356 + oy, CORAL_DARK)
    # Whisk.
    c.thick_line((506 + ox, 256 + oy), (506 + ox, 300 + oy), 9, WOOD_DARK)
    for dx in (-18, -9, 0, 9, 18):
        c.bezier_stroke((506 + ox, 300 + oy), (506 + dx + ox, 330 + oy), (506 + dx + ox, 352 + oy), (506 + ox, 372 + oy), 3.4, STEEL_DARK)
    # Oven mitt.
    c.rot_ellipse(566 + ox, 322 + oy, 27, 40, 12, MUSTARD)
    c.rot_ellipse(590 + ox, 336 + oy, 13, 20, 42, MUSTARD)
    c.ellipse_arc(566 + ox, 322 + oy, 19, 31, 0, 360, 4, CORAL_DARK, 200)
    c.polygon(rot_rect_points(558 + ox, 366 + oy, 44, 16, 12), CORAL)


def draw_oven(c):
    x0, y0, x1, y1 = 792, 716, 992, 824
    c.rounded_rect(x0, y0, x1, y1, 12, STEEL_DARK)
    c.rounded_rect(x0 + 6, y0 + 6, x1 - 6, y1 - 6, 10, STEEL)
    # Warm window, still glowing from the bake.
    c.rounded_rect(x0 + 26, y0 + 34, x1 - 26, y1 - 18, 12, (74, 44, 34))
    c.rounded_rect(x0 + 34, y0 + 42, x1 - 34, y1 - 26, 9, (216, 116, 52))
    c.ellipse((x0 + x1) / 2, y1 - 34, 62, 17, (255, 176, 84), 200)
    c.ellipse((x0 + x1) / 2, y1 - 30, 40, 11, (255, 214, 130), 220)
    for kx in (x0 + 38, x0 + 84, x0 + 130, x0 + 168):
        c.circle(kx, y0 + 18, 9, INK)
        c.circle(kx - 2, y0 + 15, 3, STEEL)
    c.thick_line((x0 + 18, y0 + 28), (x1 - 18, y0 + 28), 7, STEEL_DARK)


def draw_counter_clutter(c, rng):
    # Tipped flour sack, left, spilling a proud white drift.
    c.ellipse(150, 700, 108, 22, FLOUR_SHADE, 160)
    flour_puff(c, 196, 690, 34, seed=5)
    flour_puff(c, 120, 696, 26, seed=6)
    sack = [(52, 612), (150, 596), (176, 646), (158, 700), (66, 700), (44, 656)]
    c.polygon(sack, (238, 214, 176))
    c.polygon([(52, 612), (150, 596), (158, 622), (60, 638)], (222, 192, 148))
    c.ellipse(104, 652, 34, 26, CORAL, 235)               # label
    c.ellipse(104, 652, 26, 19, CREAM)
    c.star(104, 652, 13, MUSTARD)
    flour_puff(c, 162, 640, 22, seed=7)
    c.speckle(30, 640, 300, 706, 90, FLOUR, 200, rng)
    # Rolling pin at rest.
    c.thick_line((238, 678), (404, 656), 30, (226, 188, 140))
    c.thick_line((238, 678), (404, 656), 30, (226, 188, 140))
    c.thick_line((206, 684), (244, 678), 15, WOOD)
    c.thick_line((398, 657), (436, 651), 15, WOOD)
    flour_splat(c, 320, 664, 20, seed=8)
    # Mixing bowl with a spoon, eggs beside it.
    c.ellipse(676, 676, 74, 20, TEAL_DARK)
    c.polygon([(604, 672), (748, 672), (720, 716), (632, 716)], TEAL)
    c.ellipse(676, 672, 72, 17, CREAM)
    c.ellipse(656, 668, 34, 10, (250, 232, 196))
    c.thick_line((706, 664), (762, 606), 11, WOOD)
    c.rot_ellipse(770, 600, 15, 20, 38, WOOD)
    for ex, ey in ((586, 694), (616, 702), (560, 704)):
        c.ellipse(ex, ey, 15, 19, (250, 240, 222))
        c.ellipse(ex - 4, ey - 6, 5, 7, (255, 255, 255))
    # Butter dish, right of the bowl.
    c.rounded_rect(884, 668, 972, 688, 8, STEEL)
    c.rounded_rect(900, 640, 956, 670, 8, (252, 224, 130))
    c.rounded_rect(900, 640, 956, 652, 8, (255, 238, 168))


# ---------------------------------------------------------------------------
# The baker
# ---------------------------------------------------------------------------
def draw_robot(c, rng):
    cx = 500
    c.ellipse(cx, 946, 196, 30, (90, 56, 36), 90)         # ground shadow
    # Legs and boots, one toe tapping with pride.
    for lx, lift in ((448, 0), (552, 10)):
        c.thick_line((lx, 806), (lx, 884 - lift), 40, TEAL_DARK)
        c.thick_line((lx, 806), (lx, 884 - lift), 30, TEAL)
        c.ellipse(lx + 8, 902 - lift, 52, 24, INK)
        c.ellipse(lx + 8, 894 - lift, 52, 22, CORAL_DARK)
        c.ellipse(lx - 8, 886 - lift, 26, 10, CORAL)
    # Raised arm (viewer right) holding the tray high -- drawn before body
    # so the shoulder tucks behind, hand redrawn with the tray later.
    c.thick_line((624, 584), (726, 452), 52, TEAL_DARK)
    c.thick_line((624, 584), (726, 452), 42, TEAL)
    c.thick_line((726, 452), (798, 348), 48, TEAL_DARK)
    c.thick_line((726, 452), (798, 348), 38, TEAL_LIGHT)
    c.circle(726, 452, 30, TEAL_DARK)
    c.circle(726, 452, 22, MUSTARD)
    # Fist-pump arm (viewer left).
    c.thick_line((378, 584), (282, 512), 52, TEAL_DARK)
    c.thick_line((378, 584), (282, 512), 42, TEAL)
    c.thick_line((282, 512), (262, 412), 48, TEAL_DARK)
    c.thick_line((282, 512), (262, 412), 38, TEAL_LIGHT)
    c.circle(282, 512, 30, TEAL_DARK)
    c.circle(282, 512, 22, MUSTARD)
    # Fist with thumb up.
    c.circle(262, 392, 34, TEAL_DARK)
    c.circle(262, 392, 28, TEAL_LIGHT)
    for fx in (244, 262, 280):
        c.ellipse_arc(fx, 380, 9, 12, 180, 360, 4, TEAL_DARK, 200)
    c.thick_line((290, 382), (306, 336), 24, TEAL_DARK)
    c.thick_line((290, 382), (306, 336), 17, TEAL_LIGHT)
    c.circle(307, 332, 12, TEAL_LIGHT)
    flour_splat(c, 258, 404, 17, seed=21)

    # Body: rounded enamel barrel.
    c.rounded_rect(cx - 158, 500, cx + 158, 824, 78, TEAL_DARK)
    c.rounded_rect(cx - 148, 510, cx + 148, 814, 72, TEAL)
    c.ellipse(cx - 72, 600, 62, 118, TEAL_LIGHT, 170)     # sheen
    # Shoulder caps.
    for sx in (cx - 140, cx + 140):
        c.circle(sx, 578, 44, TEAL_DARK)
        c.circle(sx, 578, 36, TEAL_LIGHT)
        c.circle(sx, 578, 13, MUSTARD)
    # Apron with pocket and a floury handprint.
    c.polygon([(cx - 104, 566), (cx + 104, 566), (cx + 124, 796), (cx - 124, 796)], CREAM)
    c.polygon([(cx - 104, 566), (cx + 104, 566), (cx + 108, 606), (cx - 108, 606)], (246, 232, 204))
    c.thick_line((cx - 104, 566), (cx - 140, 512), 13, CORAL)   # straps
    c.thick_line((cx + 104, 566), (cx + 140, 512), 13, CORAL)
    for i in range(9):                                          # gingham hem
        x = cx - 118 + i * 27
        c.fill_rect(x, 772, x + 13, 792, CORAL, 200)
    c.rounded_rect(cx - 52, 676, cx + 52, 756, 12, (246, 232, 204))
    c.rounded_rect(cx - 52, 676, cx + 52, 756, 12, (246, 232, 204))
    c.polyline([(cx - 52, 688), (cx + 52, 688)], 4, CORAL, 220)
    c.star(cx, 722, 17, MUSTARD)
    flour_splat(c, cx - 72, 640, 26, seed=22)
    flour_splat(c, cx + 84, 716, 20, seed=23)
    # Belly dial peeking above the apron: needle at MAXIMUM PRIDE.
    c.circle(cx, 540, 30, TEAL_DARK)
    c.circle(cx, 540, 24, CREAM)
    for i in range(7):
        ang = math.radians(150 - i * 40)
        c.circle(cx + 17 * math.cos(ang), 540 - 17 * math.sin(ang), 2.6,
                 CORAL if i >= 5 else INK)
    c.thick_line((cx, 540), (cx + 15, 526), 5, CORAL_DARK)
    c.circle(cx, 540, 5, INK)

    draw_head(c, cx)
    draw_tray_and_loaf(c, rng)


def draw_head(c, cx):
    # Neck + ears (side dials).
    c.fill_rect(cx - 34, 470, cx + 34, 516, TEAL_DARK)
    for ex in (cx - 162, cx + 162):
        c.circle(ex, 386, 30, TEAL_DARK)
        c.circle(ex, 386, 22, MUSTARD)
        c.circle(ex, 386, 9, TEAL_DARK)
    # Head shell.
    c.rounded_rect(cx - 156, 252, cx + 156, 492, 76, TEAL_DARK)
    c.rounded_rect(cx - 146, 262, cx + 146, 482, 70, TEAL)
    c.ellipse(cx - 84, 330, 52, 62, TEAL_LIGHT, 170)
    # Face screen.
    c.rounded_rect(cx - 118, 296, cx + 118, 452, 52, SCREEN)
    c.rounded_rect(cx - 108, 306, cx + 108, 442, 46, SCREEN_LIGHT)
    c.rounded_rect(cx - 108, 306, cx + 108, 442, 46, SCREEN)
    c.ellipse(cx - 52, 336, 58, 26, (255, 255, 255), 36)  # glass glint
    # Eyes: huge, shining, gazing up at the loaf (viewer right).
    for ex in (cx - 54, cx + 54):
        c.ellipse(ex, 366, 27, 34, (255, 255, 255))
        c.ellipse(ex + 9, 356, 15, 20, EYE)
        c.ellipse(ex + 10, 357, 8, 11, INK)
        c.circle(ex + 4, 348, 5.5, (255, 255, 255))
        c.circle(ex + 16, 366, 3, (255, 255, 255), 220)
        c.ellipse_arc(ex, 362, 28, 35, 196, 344, 6, INK)  # happy upper lid
    # Raised proud brows.
    c.bezier_stroke((cx - 84, 322), (cx - 60, 306), (cx - 34, 304), (cx - 24, 318), 7, EYE)
    c.bezier_stroke((cx + 24, 318), (cx + 40, 302), (cx + 68, 302), (cx + 84, 318), 7, EYE)
    # Open delighted mouth with a little tongue.
    c.ellipse(cx + 6, 420, 30, 22, INK)
    c.ellipse(cx + 6, 430, 19, 11, PINK)
    c.ellipse(cx + 6, 414, 24, 9, (255, 255, 255))
    # Blush + a flour splat across one cheek, the badge of honour.
    c.ellipse(cx - 88, 408, 20, 12, PINK, 170)
    c.ellipse(cx + 92, 408, 20, 12, PINK, 170)
    flour_splat(c, cx - 96, 372, 24, seed=31)
    flour_splat(c, cx + 118, 300, 15, seed=32)
    # Antenna with a cherry, because presentation matters.
    c.thick_line((cx - 118, 268), (cx - 142, 206), 8, TEAL_DARK)
    c.circle(cx - 144, 198, 15, CORAL_DARK)
    c.circle(cx - 144, 198, 12, CORAL)
    c.circle(cx - 149, 192, 4, (255, 255, 255), 230)
    draw_chef_hat(c, cx)


def draw_chef_hat(c, cx):
    # Tilted at a jaunty angle, dusted with flour.
    hx, hy = cx + 26, 238
    for dx, dy, r in ((-64, 6, 40), (-24, -26, 48), (24, -34, 52), (66, -8, 42), (0, -6, 54)):
        c.circle(hx + dx + 5, hy + dy + 8, r, FLOUR_SHADE, 170)
    for dx, dy, r in ((-64, 6, 40), (-24, -26, 48), (24, -34, 52), (66, -8, 42), (0, -6, 54)):
        c.circle(hx + dx, hy + dy, r, (255, 253, 248))
    c.ellipse(hx - 18, hy - 48, 44, 20, (255, 255, 255))
    # Band, slightly askew.
    c.polygon(rot_rect_points(hx, hy + 34, 196, 44, -5), (255, 253, 248))
    c.polygon(rot_rect_points(hx, hy + 52, 196, 10, -5), FLOUR_SHADE)
    c.polyline(rot_rect_points(hx, hy + 34, 196, 44, -5), 4, FLOUR_SHADE, 200, closed=True)
    flour_splat(c, hx + 58, hy - 18, 16, seed=33)


def draw_tray_and_loaf(c, rng):
    # Hand gripping the tray edge.
    c.circle(798, 340, 30, TEAL_DARK)
    c.circle(798, 340, 24, TEAL_LIGHT)
    for fx in (782, 798, 814):
        c.ellipse_arc(fx, 328, 8, 11, 180, 360, 4, TEAL_DARK, 200)
    flour_splat(c, 806, 352, 14, seed=41)
    # Tray.
    c.ellipse(806, 322, 142, 24, STEEL_DARK)
    c.ellipse(806, 315, 142, 24, STEEL)
    c.ellipse(806, 313, 122, 18, (206, 218, 226))
    # The loaf: magnificently lopsided, leaning like it has opinions.
    # Shadow side first, then the great bulge.
    c.rot_ellipse(812, 256, 118, 66, -7, BREAD_DARK)
    c.rot_ellipse(800, 244, 116, 68, -7, BREAD)
    c.rot_ellipse(742, 226, 62, 50, -18, BREAD)            # the ambitious left lobe
    c.rot_ellipse(768, 214, 74, 40, -12, BREAD_LIGHT, 210)  # golden top light
    c.rot_ellipse(872, 262, 52, 36, 10, BREAD_DARK, 160)    # toasted heel
    # Flour dusting on the crust.
    flour_splat(c, 760, 208, 20, seed=42)
    flour_splat(c, 836, 224, 15, seed=43)
    # Scoring slashes, opened like little smiles.
    for sx, sy, ang in ((716, 238, -24), (776, 222, -18), (838, 230, -10)):
        pts = c.bezier((sx - 26, sy + 8), (sx - 8, sy - 12), (sx + 12, sy - 12), (sx + 28, sy + 4))
        c.polyline(pts, 11, BREAD_DARK)
        c.polyline([(x, y - 3) for x, y in pts], 7, CRUST_SCORE)
    # A crack of escaping crumb on the bulge.
    c.bezier_stroke((706, 262), (724, 252), (738, 258), (752, 248), 5, CRUST_SCORE)
    # Toasted sesame seeds scattered over the crust (fixed, deterministic).
    for sx, sy, ang in ((724, 214, -28), (756, 198, 18), (792, 206, -12),
                        (828, 200, 24), (864, 220, -20), (748, 246, 30),
                        (812, 252, -26), (886, 248, 14), (702, 242, 8)):
        c.rot_ellipse(sx, sy, 6.5, 3.2, ang, CRUST_SCORE, 235)
        c.rot_ellipse(sx - 1, sy - 1, 3.2, 1.4, ang, (255, 242, 205), 220)
    # A little wheat sprig laid on the tray as a garnish.
    c.bezier_stroke((664, 330), (694, 318), (720, 314), (744, 318), 4, (196, 150, 72))
    for wx, wy, ang in ((690, 314, -38), (708, 308, -30), (726, 308, -22),
                        (692, 326, 34), (712, 324, 28), (730, 322, 20)):
        c.rot_ellipse(wx, wy, 13, 5, ang, MUSTARD, 235)
    # Steam curls, still warm.
    for sx, phase in ((736, 0), (806, 14), (872, -8)):
        c.bezier_stroke((sx, 168), (sx - 22, 138), (sx + 24, 116), (sx + phase, 82),
                        9, (255, 255, 255), 165)
        c.bezier_stroke((sx, 168), (sx - 22, 138), (sx + 24, 116), (sx + phase, 82),
                        4.5, (255, 255, 255), 200)
    # Sparkles of triumph.
    for x, y, r in ((668, 168, 22), (946, 196, 18), (908, 120, 15), (700, 96, 14)):
        c.star(x, y, r, GOLD, 240)
        c.circle(x, y, 3.6, (255, 246, 210))
    # A few flour motes drifting in the warm air.
    c.speckle(620, 120, 980, 420, 70, FLOUR, 190, rng, rmax=3.2)


def draw_foreground(c, rng):
    # Flour footprints wandering away from the scene of the bake.
    for fx, fy, s in ((330, 958, 1.0), (262, 978, 0.9), (196, 962, 0.8), (700, 972, 0.95), (772, 954, 0.85)):
        c.ellipse(fx, fy, 17 * s, 10 * s, FLOUR, 200)
        for dx in (-12, -4, 4, 12):
            c.circle(fx + dx * s, fy - 13 * s, 3.6 * s, FLOUR, 200)
    c.ellipse(150, 916, 62, 20, FLOUR, 225)
    c.ellipse(138, 904, 40, 16, FLOUR, 235)
    c.ellipse(896, 928, 68, 21, FLOUR, 225)
    c.ellipse(910, 915, 42, 16, FLOUR, 235)
    c.speckle(60, 840, 964, 1000, 110, FLOUR, 170, rng)
    # Little heart of pride floating by the fist.
    hx, hy = 622, 238
    c.circle(hx - 13, hy, 15, CORAL)
    c.circle(hx + 13, hy, 15, CORAL)
    c.polygon([(hx - 26, hy + 6), (hx + 26, hy + 6), (hx, hy + 38)], CORAL)
    c.circle(hx - 16, hy - 5, 5, (255, 255, 255), 220)


def draw_border(c):
    c.fill_rect(0, 0, WIDTH - 1, 13, (255, 248, 235))
    c.fill_rect(0, HEIGHT - 14, WIDTH - 1, HEIGHT - 1, (255, 248, 235))
    c.fill_rect(0, 0, 13, HEIGHT - 1, (255, 248, 235))
    c.fill_rect(WIDTH - 14, 0, WIDTH - 1, HEIGHT - 1, (255, 248, 235))
    c.polyline([(26, 26), (WIDTH - 27, 26), (WIDTH - 27, HEIGHT - 27),
                (26, HEIGHT - 27)], 4, TEAL_DARK, 190, closed=True)


def render():
    rng = random.Random(20261217)
    c = Canvas(WIDTH, HEIGHT)
    draw_kitchen(c, rng)
    draw_counter_clutter(c, rng)
    draw_robot(c, rng)
    draw_foreground(c, rng)
    draw_border(c)
    return c


# ---------------------------------------------------------------------------
# PNG output (stdlib only)
# ---------------------------------------------------------------------------
def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.width * 3
    for y in range(canvas.height):
        raw.append(0)  # filter type: none
        raw += canvas.buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.width, canvas.height,
                                         8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    parser = argparse.ArgumentParser(description="First Loaf, Nailed It entry")
    parser.add_argument("--output", default="/output/entry.png",
                        help="where to write the PNG (default: /output/entry.png)")
    args = parser.parse_args()
    size = write_png(render(), args.output)
    print(f"wrote {args.output} ({WIDTH}x{HEIGHT}, {size} bytes)")


if __name__ == "__main__":
    main()
