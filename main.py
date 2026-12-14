#!/usr/bin/env python3
"""
A tiny earnest kitchen robot that lost a fight with a bag of flour,
proudly hoisting a hilariously lopsided sourdough loaf.

Standard library only. The PNG is encoded by hand with zlib/struct and
every shape is drawn with a small software rasteriser written below:
rounded rectangles, ellipses, rotated ellipses, polygons, thick
polylines, arcs, gradients, speckles and soft shadows.
"""

import math
import os
import random
import struct
import zlib
from pathlib import Path

W = 1024
H = 1024

# --------------------------------------------------------------------------
# Palette: warm inviting kitchen, teal robot, golden loaf, white flour.
# --------------------------------------------------------------------------
CREAM_TOP = (255, 238, 205)
PEACH_MID = (252, 205, 150)
PEACH_LOW = (244, 170, 118)
WOOD_DARK = (146, 90, 52)
WOOD_MID = (182, 118, 68)
WOOD_LIGHT = (214, 154, 92)
SHELF = (160, 102, 62)
JAR_A = (196, 96, 74)
JAR_B = (104, 152, 138)
JAR_C = (226, 176, 92)
JAR_D = (150, 118, 168)
LEAF = (96, 150, 92)
LEAF_DARK = (70, 122, 72)
ROBOT_BODY = (84, 178, 170)
ROBOT_DARK = (52, 128, 126)
ROBOT_LIGHT = (150, 222, 210)
METAL = (210, 220, 218)
METAL_DARK = (140, 156, 154)
FACE = (38, 52, 64)
FACE_SOFT = (56, 76, 90)
EYE_GLOW = (255, 214, 92)
EYE_CORE = (255, 244, 190)
BLUSH = (248, 150, 138)
APRON = (252, 248, 238)
APRON_SHADE = (232, 222, 202)
APRON_TRIM = (232, 110, 96)
FLOUR = (255, 255, 252)
FLOUR_SHADE = (238, 236, 226)
LOAF = (206, 134, 62)
LOAF_DARK = (168, 96, 40)
LOAF_LIGHT = (238, 178, 96)
LOAF_SCORE = (250, 226, 178)
BOARD = (196, 140, 84)
BOARD_DARK = (156, 104, 58)
BAG = (240, 224, 192)
BAG_SHADE = (214, 192, 150)
OUTLINE = (74, 54, 44)
SHADOW = (120, 70, 40)


# --------------------------------------------------------------------------
# Tiny rasteriser over an RGB bytearray.
# --------------------------------------------------------------------------
class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def blend(self, x, y, colour, alpha=1.0):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        if alpha >= 1.0:
            self.px[i] = colour[0]
            self.px[i + 1] = colour[1]
            self.px[i + 2] = colour[2]
        elif alpha > 0.0:
            inv = 1.0 - alpha
            self.px[i] = int(self.px[i] * inv + colour[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * inv + colour[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * inv + colour[2] * alpha)

    def fill_rect(self, x0, y0, x1, y1, colour, alpha=1.0):
        x0 = max(0, int(x0))
        y0 = max(0, int(y0))
        x1 = min(self.w - 1, int(x1))
        y1 = min(self.h - 1, int(y1))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.blend(x, y, colour, alpha)

    def vertical_gradient(self, y0, y1, stops):
        """stops: list of (fraction, colour) sorted by fraction."""
        for y in range(max(0, y0), min(self.h, y1)):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            colour = stops[-1][1]
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                    colour = tuple(
                        int(c0[k] + (c1[k] - c0[k]) * f) for k in range(3)
                    )
                    break
            row = y * self.w * 3
            for x in range(self.w):
                i = row + x * 3
                self.px[i] = colour[0]
                self.px[i + 1] = colour[1]
                self.px[i + 2] = colour[2]

    def ellipse(self, cx, cy, rx, ry, colour, alpha=1.0):
        x0 = max(0, int(cx - rx - 1))
        x1 = min(self.w - 1, int(cx + rx + 1))
        y0 = max(0, int(cy - ry - 1))
        y1 = min(self.h - 1, int(cy + ry + 1))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            for x in range(x0, x1 + 1):
                dx = (x - cx) / rx
                if dx * dx + dy * dy <= 1.0:
                    self.blend(x, y, colour, alpha)

    def rotated_ellipse(self, cx, cy, rx, ry, angle_deg, colour, alpha=1.0):
        ang = math.radians(angle_deg)
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        reach = math.hypot(rx, ry) + 2
        x0 = max(0, int(cx - reach))
        x1 = min(self.w - 1, int(cx + reach))
        y0 = max(0, int(cy - reach))
        y1 = min(self.h - 1, int(cy + reach))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                dx = x - cx
                dy = y - cy
                local_x = dx * cos_a + dy * sin_a
                local_y = -dx * sin_a + dy * cos_a
                if (local_x / rx) ** 2 + (local_y / ry) ** 2 <= 1.0:
                    self.blend(x, y, colour, alpha)

    def circle(self, cx, cy, r, colour, alpha=1.0):
        self.ellipse(cx, cy, r, r, colour, alpha)

    def ring(self, cx, cy, r, thickness, colour, alpha=1.0):
        outer = r + thickness / 2.0
        inner = r - thickness / 2.0
        x0 = max(0, int(cx - outer - 1))
        x1 = min(self.w - 1, int(cx + outer + 1))
        y0 = max(0, int(cy - outer - 1))
        y1 = min(self.h - 1, int(cy + outer + 1))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = math.hypot(x - cx, y - cy)
                if inner <= d <= outer:
                    self.blend(x, y, colour, alpha)

    def rounded_rect(self, x0, y0, x1, y1, radius, colour, alpha=1.0):
        radius = min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        for y in range(max(0, int(y0)), min(self.h - 1, int(y1)) + 1):
            for x in range(max(0, int(x0)), min(self.w - 1, int(x1)) + 1):
                # Distance to the inner rectangle decides the corners.
                nx = min(max(x, x0 + radius), x1 - radius)
                ny = min(max(y, y0 + radius), y1 - radius)
                if math.hypot(x - nx, y - ny) <= radius:
                    self.blend(x, y, colour, alpha)

    def polygon(self, points, colour, alpha=1.0):
        ys = [p[1] for p in points]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)))
        n = len(points)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x_a, y_a = points[i]
                x_b, y_b = points[(i + 1) % n]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    t = (y - y_a) / (y_b - y_a)
                    nodes.append(x_a + t * (x_b - x_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                xa = max(0, int(nodes[i]))
                xb = min(self.w - 1, int(nodes[i + 1]))
                for x in range(xa, xb + 1):
                    self.blend(x, y, colour, alpha)

    def thick_line(self, x0, y0, x1, y1, thickness, colour, alpha=1.0):
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(length * 1.6))
        r = thickness / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, colour, alpha)

    def polyline(self, points, thickness, colour, alpha=1.0):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            self.thick_line(x0, y0, x1, y1, thickness, colour, alpha)

    def arc(self, cx, cy, r, start_deg, end_deg, thickness, colour, alpha=1.0):
        sweep = end_deg - start_deg
        steps = max(4, int(abs(sweep) * r / 40.0) + 4)
        prev = None
        for i in range(steps + 1):
            ang = math.radians(start_deg + sweep * i / steps)
            point = (cx + r * math.cos(ang), cy + r * math.sin(ang))
            if prev is not None:
                self.thick_line(prev[0], prev[1], point[0], point[1],
                                thickness, colour, alpha)
            prev = point

    def soft_ellipse(self, cx, cy, rx, ry, colour, max_alpha):
        """Concentric ellipses fading outward, for shadows and glows."""
        layers = 14
        for i in range(layers, 0, -1):
            f = i / layers
            alpha = max_alpha * (1.0 - f) ** 1.5 + max_alpha * 0.08
            self.ellipse(cx, cy, rx * f, ry * f, colour, min(alpha, 1.0))


def speckle(canvas, rng, cx, cy, spread_x, spread_y, count,
            colour, r_min=2, r_max=7, alpha=0.9):
    """Random flour-dust dots clustered around a centre."""
    for _ in range(count):
        # Gaussian-ish cluster so the dust hugs the middle.
        x = cx + (rng.random() + rng.random() - 1.0) * spread_x
        y = cy + (rng.random() + rng.random() - 1.0) * spread_y
        r = rng.uniform(r_min, r_max)
        canvas.circle(x, y, r, colour, alpha * rng.uniform(0.55, 1.0))


def sparkle(canvas, cx, cy, size, colour):
    """Four-point star sparkle."""
    canvas.polygon(
        [(cx, cy - size), (cx + size * 0.22, cy - size * 0.22),
         (cx + size, cy), (cx + size * 0.22, cy + size * 0.22),
         (cx, cy + size), (cx - size * 0.22, cy + size * 0.22),
         (cx - size, cy), (cx - size * 0.22, cy - size * 0.22)],
        colour, 0.95)


# --------------------------------------------------------------------------
# Scene pieces
# --------------------------------------------------------------------------
def draw_kitchen(canvas, rng):
    # Warm wall gradient.
    canvas.vertical_gradient(0, 800, [
        (0.0, CREAM_TOP), (0.45, PEACH_MID), (1.0, PEACH_LOW)])

    # Big soft window light, upper left.
    canvas.soft_ellipse(215, 205, 300, 250, (255, 250, 225), 0.55)
    canvas.rounded_rect(72, 66, 360, 352, 26, (255, 246, 220), 0.9)
    canvas.rounded_rect(92, 86, 340, 332, 18, (255, 224, 168), 0.95)
    canvas.fill_rect(206, 86, 226, 332, (196, 140, 96))
    canvas.fill_rect(92, 198, 340, 218, (196, 140, 96))
    # Sun blob and distant hill silhouettes in the window.
    canvas.circle(150, 140, 34, (255, 196, 92))
    canvas.ellipse(180, 345, 190, 62, (240, 178, 116))
    canvas.ellipse(330, 350, 150, 52, (232, 162, 104))

    # Hanging pans / utensils, upper right silhouettes.
    for hx, hr, tone in ((872, 52, JAR_A), (958, 40, JAR_B)):
        canvas.thick_line(hx, 0, hx, 92, 7, WOOD_DARK)
        canvas.circle(hx, 92 + hr, hr, tone, 0.92)
        canvas.circle(hx, 92 + hr, hr - 13, (255, 240, 214), 0.35)
        canvas.circle(hx, 92 + hr, 9, WOOD_DARK)

    # Wall shelf with jars, right side.
    canvas.fill_rect(700, 392, 992, 414, SHELF)
    canvas.fill_rect(700, 414, 992, 424, WOOD_DARK, 0.55)
    canvas.polygon([(724, 424), (760, 424), (724, 462)], WOOD_DARK)
    canvas.polygon([(928, 424), (964, 424), (964, 462)], WOOD_DARK)
    jars = [
        (742, 300, 52, 92, JAR_A),
        (812, 278, 58, 114, JAR_B),
        (884, 312, 48, 80, JAR_C),
        (946, 292, 44, 100, JAR_D),
    ]
    for jx, jy, jw, jh, tone in jars:
        canvas.rounded_rect(jx - jw / 2, jy, jx + jw / 2, jy + jh, 12, tone)
        canvas.rounded_rect(jx - jw / 2 - 4, jy - 16, jx + jw / 2 + 4, jy + 2,
                            7, WOOD_DARK)
        canvas.rounded_rect(jx - jw / 2 + 8, jy + 14, jx - jw / 2 + 18,
                            jy + jh - 16, 5, (255, 255, 255), 0.35)
        canvas.ellipse(jx, jy + jh * 0.62, jw * 0.30, jh * 0.20,
                       (255, 246, 226), 0.85)

    # Small shelf with a plant, left side.
    canvas.fill_rect(36, 470, 252, 490, SHELF)
    canvas.polygon([(58, 490), (92, 490), (58, 526)], WOOD_DARK)
    canvas.polygon([(196, 490), (230, 490), (230, 526)], WOOD_DARK)
    canvas.polygon([(112, 470), (176, 470), (164, 410), (124, 410)], JAR_A)
    canvas.fill_rect(106, 398, 182, 414, (168, 76, 58))
    for lx, ly, lr, tone in ((118, 372, 30, LEAF), (150, 344, 36, LEAF_DARK),
                             (184, 374, 28, LEAF), (150, 384, 30, LEAF)):
        canvas.circle(lx, ly, lr, tone)
    canvas.circle(138, 356, 10, (150, 196, 130), 0.8)
    # Little cookbook leaning by the plant.
    canvas.polygon([(196, 470), (238, 462), (230, 398), (190, 406)], JAR_B)
    canvas.polygon([(202, 462), (232, 456), (226, 408), (198, 414)],
                   (255, 248, 230))

    # Bunting flags across the top for a cosy, storybook feel.
    flag_tones = [APRON_TRIM, JAR_C, JAR_B, JAR_D, APRON_TRIM, JAR_B, JAR_C]
    pts = []
    for i in range(41):
        t = i / 40.0
        pts.append((330 + 380 * t, 26 + 58 * math.sin(math.pi * t)))
    canvas.polyline(pts, 5, WOOD_DARK, 0.8)
    for i, tone in enumerate(flag_tones):
        t = (i + 0.5) / len(flag_tones)
        fx = 330 + 380 * t
        fy = 26 + 58 * math.sin(math.pi * t)
        canvas.polygon([(fx - 24, fy), (fx + 24, fy), (fx, fy + 46)], tone, 0.95)

    # Wooden counter / table the robot stands behind.
    canvas.fill_rect(0, 792, W, H, WOOD_MID)
    canvas.fill_rect(0, 792, W, 818, WOOD_LIGHT)
    canvas.fill_rect(0, 818, W, 828, WOOD_DARK, 0.6)
    for plank_y in (872, 930, 982):
        canvas.fill_rect(0, plank_y, W, plank_y + 5, WOOD_DARK, 0.45)
    for _ in range(46):
        gx = rng.uniform(0, W)
        gy = rng.uniform(830, 1010)
        glen = rng.uniform(40, 150)
        canvas.thick_line(gx, gy, gx + glen, gy + rng.uniform(-3, 3),
                          3, WOOD_DARK, 0.20)

    # Checked tea towel draped on the counter edge, far left.
    for row in range(4):
        for col in range(3):
            tone = APRON_TRIM if (row + col) % 2 == 0 else (255, 248, 236)
            canvas.fill_rect(28 + col * 34, 800 + row * 34,
                             62 + col * 34, 834 + row * 34, tone, 0.95)


def draw_flour_bag(canvas, rng):
    """Tipped-over flour bag at lower right, spilling its contents."""
    # Spilled flour puddle first, under the bag mouth.
    canvas.ellipse(742, 884, 168, 44, FLOUR_SHADE)
    canvas.ellipse(742, 876, 150, 38, FLOUR)
    canvas.ellipse(668, 862, 74, 26, FLOUR)
    canvas.ellipse(824, 866, 66, 24, FLOUR)
    speckle(canvas, rng, 742, 872, 190, 42, 70, FLOUR, 2, 6, 0.95)

    # Bag body, leaning as if it just toppled.
    canvas.polygon([(792, 866), (958, 850), (982, 700), (900, 652),
                    (812, 690), (778, 786)], BAG)
    canvas.polygon([(900, 652), (982, 700), (958, 850), (906, 858),
                    (892, 740)], BAG_SHADE)
    # Folded-open mouth with flour heaped inside.
    canvas.ellipse(856, 668, 74, 30, BAG_SHADE)
    canvas.ellipse(856, 662, 62, 24, FLOUR)
    canvas.ellipse(830, 650, 34, 18, FLOUR)
    # Label with a wheat-ish mark (three grains on a stem).
    canvas.rounded_rect(824, 736, 930, 824, 12, (255, 250, 238))
    canvas.thick_line(877, 812, 877, 756, 6, JAR_C)
    for side in (-1, 1):
        for k in range(3):
            gy = 766 + k * 15
            canvas.thick_line(877, gy + 10, 877 + side * 20, gy - 6,
                              8, JAR_C)
    canvas.fill_rect(840, 800, 914, 808, BAG_SHADE)
    # Flour dusted all over the bag.
    speckle(canvas, rng, 880, 770, 86, 96, 46, FLOUR, 2, 8, 0.9)
    # A dust cloud still hanging in the air from the fight.
    for cx, cy, r in ((790, 612, 30), (838, 586, 38), (892, 610, 28),
                       (842, 626, 34)):
        canvas.circle(cx, cy, r, FLOUR, 0.55)
    speckle(canvas, rng, 842, 606, 96, 52, 40, FLOUR, 2, 5, 0.8)


def draw_robot(canvas, rng):
    cx = 470  # robot centre x; loaf leans right of it

    # Soft shadow on the counter.
    canvas.soft_ellipse(cx, 918, 270, 52, SHADOW, 0.42)

    # ---- Arms first (behind the board, in front of the body sides) ----
    # Upper arms rise steeply; forearms angle in to grip the board.
    # Left arm.
    canvas.thick_line(cx - 168, 668, cx - 252, 470, 54, ROBOT_DARK)
    canvas.thick_line(cx - 168, 668, cx - 252, 470, 40, ROBOT_BODY)
    canvas.thick_line(cx - 252, 470, cx - 218, 330, 46, ROBOT_DARK)
    canvas.thick_line(cx - 252, 470, cx - 218, 330, 34, ROBOT_BODY)
    canvas.circle(cx - 252, 470, 34, METAL_DARK)
    canvas.circle(cx - 252, 470, 24, METAL)
    # Right arm, reaching a little higher because the loaf leans that way.
    canvas.thick_line(cx + 168, 668, cx + 262, 452, 54, ROBOT_DARK)
    canvas.thick_line(cx + 168, 668, cx + 262, 452, 40, ROBOT_BODY)
    canvas.thick_line(cx + 262, 452, cx + 238, 300, 46, ROBOT_DARK)
    canvas.thick_line(cx + 262, 452, cx + 238, 300, 34, ROBOT_BODY)
    canvas.circle(cx + 262, 452, 34, METAL_DARK)
    canvas.circle(cx + 262, 452, 24, METAL)
    # Flour smears down both arms.
    speckle(canvas, rng, cx - 232, 430, 34, 130, 30, FLOUR, 2, 7, 0.9)
    speckle(canvas, rng, cx + 244, 414, 34, 130, 30, FLOUR, 2, 7, 0.9)

    # ---- Body ----
    canvas.rounded_rect(cx - 190, 596, cx + 190, 922, 92, ROBOT_DARK)
    canvas.rounded_rect(cx - 178, 588, cx + 178, 914, 88, ROBOT_BODY)
    canvas.rounded_rect(cx - 178, 588, cx - 96, 914, 80, ROBOT_LIGHT, 0.55)
    # Belly panel peeking above the apron.
    canvas.rounded_rect(cx - 84, 610, cx + 84, 684, 30, ROBOT_DARK)
    canvas.rounded_rect(cx - 74, 618, cx + 74, 676, 24, FACE_SOFT)
    for i, tone in enumerate((APRON_TRIM, EYE_GLOW, JAR_B)):
        canvas.circle(cx - 40 + i * 40, 647, 11, tone)
    # Stubby feet on the counter.
    canvas.ellipse(cx - 104, 922, 74, 26, ROBOT_DARK)
    canvas.ellipse(cx + 104, 922, 74, 26, ROBOT_DARK)
    canvas.ellipse(cx - 104, 914, 66, 20, METAL)
    canvas.ellipse(cx + 104, 914, 66, 20, METAL)

    # ---- Apron, thoroughly dusted with flour ----
    canvas.polygon([(cx - 128, 668), (cx + 128, 668), (cx + 156, 908),
                    (cx - 156, 908)], APRON_SHADE)
    canvas.polygon([(cx - 120, 660), (cx + 120, 660), (cx + 148, 900),
                    (cx - 148, 900)], APRON)
    # Apron bib straps up over the shoulders.
    canvas.thick_line(cx - 104, 668, cx - 142, 588, 26, APRON)
    canvas.thick_line(cx + 104, 668, cx + 142, 588, 26, APRON)
    canvas.circle(cx - 142, 592, 13, APRON_TRIM)
    canvas.circle(cx + 142, 592, 13, APRON_TRIM)
    # Waist ties and a front pocket with a tiny spoon.
    canvas.fill_rect(cx - 132, 742, cx + 132, 762, APRON_TRIM)
    canvas.rounded_rect(cx - 58, 792, cx + 58, 876, 14, APRON_SHADE)
    canvas.rounded_rect(cx - 50, 792, cx + 50, 868, 12, APRON)
    canvas.thick_line(cx + 26, 800, cx + 40, 748, 9, METAL_DARK)
    canvas.ellipse(cx + 44, 736, 15, 21, METAL)
    # A proud little heart stitched on the bib.
    canvas.circle(cx - 17, 706, 17, APRON_TRIM)
    canvas.circle(cx + 17, 706, 17, APRON_TRIM)
    canvas.polygon([(cx - 32, 712), (cx + 32, 712), (cx, 748)], APRON_TRIM)
    # The flour war zone: heavy dusting across the whole apron.
    speckle(canvas, rng, cx, 790, 150, 130, 150, FLOUR, 2, 9, 0.95)
    speckle(canvas, rng, cx - 70, 700, 80, 44, 40, FLOUR, 2, 7, 0.95)
    canvas.ellipse(cx + 78, 842, 52, 30, FLOUR, 0.75)
    canvas.ellipse(cx - 92, 812, 44, 26, FLOUR, 0.7)

    # ---- Head ----
    # Antenna with a glowing tip, bent slightly from the battle.
    canvas.thick_line(cx, 356, cx - 26, 292, 13, METAL_DARK)
    canvas.soft_ellipse(cx - 30, 282, 44, 44, EYE_GLOW, 0.5)
    canvas.circle(cx - 30, 282, 19, EYE_GLOW)
    canvas.circle(cx - 36, 276, 7, EYE_CORE)
    # Ear caps.
    canvas.rounded_rect(cx - 222, 452, cx - 182, 548, 20, ROBOT_DARK)
    canvas.rounded_rect(cx + 182, 452, cx + 222, 548, 20, ROBOT_DARK)
    canvas.circle(cx - 202, 500, 17, EYE_GLOW)
    canvas.circle(cx + 202, 500, 17, EYE_GLOW)
    # Head shell.
    canvas.rounded_rect(cx - 196, 344, cx + 196, 612, 96, ROBOT_DARK)
    canvas.rounded_rect(cx - 186, 334, cx + 186, 602, 92, ROBOT_BODY)
    canvas.rounded_rect(cx - 186, 334, cx - 92, 602, 84, ROBOT_LIGHT, 0.5)
    # Face screen.
    canvas.rounded_rect(cx - 152, 382, cx + 152, 566, 70, FACE)
    canvas.rounded_rect(cx - 152, 382, cx + 152, 470, 70, FACE_SOFT, 0.55)
    canvas.ellipse(cx - 84, 420, 62, 26, (255, 255, 255), 0.13)

    # Left eye: big, round, glowing with hope.
    canvas.soft_ellipse(cx - 72, 466, 58, 58, EYE_GLOW, 0.55)
    canvas.circle(cx - 72, 466, 35, EYE_GLOW)
    canvas.circle(cx - 72, 466, 24, (255, 232, 150))
    canvas.circle(cx - 83, 454, 10, EYE_CORE)
    canvas.circle(cx - 60, 478, 5, EYE_CORE, 0.9)
    # Right eye: squinting shut with pride, a happy glowing arc.
    canvas.soft_ellipse(cx + 74, 468, 54, 40, EYE_GLOW, 0.5)
    canvas.arc(cx + 74, 452, 36, 18, 162, 17, EYE_GLOW)
    canvas.arc(cx + 74, 452, 36, 30, 150, 8, EYE_CORE)
    # Raised proud brow over the squint, hopeful brow over the round eye.
    canvas.arc(cx + 74, 424, 40, 205, 330, 10, ROBOT_LIGHT)
    canvas.arc(cx - 72, 418, 42, 215, 325, 10, ROBOT_LIGHT)

    # Small determined-proud mouth: a wobbly grin.
    canvas.arc(cx + 4, 502, 34, 22, 150, 11, EYE_GLOW)
    canvas.circle(cx - 28, 522, 7, EYE_GLOW)
    canvas.circle(cx + 36, 518, 7, EYE_GLOW)
    # Blush cheeks.
    canvas.ellipse(cx - 118, 516, 30, 17, BLUSH, 0.75)
    canvas.ellipse(cx + 120, 516, 30, 17, BLUSH, 0.75)

    # Flour all over the face: a splat on the forehead, dust everywhere.
    canvas.ellipse(cx + 96, 404, 54, 30, FLOUR, 0.92)
    canvas.ellipse(cx + 58, 392, 34, 20, FLOUR, 0.9)
    canvas.ellipse(cx - 128, 556, 40, 20, FLOUR, 0.85)
    speckle(canvas, rng, cx, 474, 150, 96, 90, FLOUR, 2, 7, 0.95)
    speckle(canvas, rng, cx, 352, 170, 30, 46, FLOUR, 2, 8, 0.95)
    # One heroic flour handprint on the cheek.
    canvas.ellipse(cx - 124, 486, 17, 21, FLOUR, 0.95)
    for fx, fy in ((-140, 458), (-128, 452), (-114, 454), (-104, 464)):
        canvas.ellipse(fx + cx + 124 - 124, fy, 6, 12, FLOUR, 0.95)


def draw_loaf_and_board(canvas, rng):
    """The lopsided sourdough, sagging right, on a tilted board."""
    # Board, tilted so the right end dips — the loaf is sliding that way.
    canvas.polygon([(196, 322), (770, 252), (786, 292), (212, 364)], BOARD_DARK)
    canvas.polygon([(196, 310), (770, 240), (786, 280), (212, 352)], BOARD)
    canvas.thick_line(240, 322, 742, 256, 5, BOARD_DARK, 0.5)
    canvas.thick_line(252, 340, 748, 274, 5, BOARD_DARK, 0.4)
    # Board handle hole at the high end.
    canvas.circle(238, 322, 13, BOARD_DARK)
    canvas.circle(238, 322, 8, PEACH_LOW)
    # Flour scattered on the board.
    speckle(canvas, rng, 500, 292, 250, 26, 60, FLOUR, 2, 6, 0.9)

    # Hands gripping the board from underneath (drawn over board edge).
    for hx, hy in ((252, 330), (708, 300)):
        canvas.circle(hx, hy, 34, ROBOT_DARK)
        canvas.circle(hx, hy, 27, ROBOT_BODY)
        for f in range(3):
            canvas.thick_line(hx - 18 + f * 18, hy - 22,
                              hx - 22 + f * 20, hy - 44, 13, ROBOT_BODY)
        speckle(canvas, rng, hx, hy, 26, 26, 14, FLOUR, 2, 5, 0.9)

    # ---- The loaf itself: a big blob leaning and sagging to the right ----
    # Shadow where it meets the board.
    canvas.ellipse(520, 292, 240, 30, SHADOW, 0.35)
    # Main body: tall proud left shoulder, drooping right flank.
    canvas.polygon([
        (292, 292), (286, 218), (330, 148), (424, 106), (540, 104),
        (646, 138), (724, 196), (752, 252), (726, 292), (640, 306),
        (470, 310), (356, 306),
    ], LOAF_DARK)
    canvas.polygon([
        (300, 288), (296, 216), (338, 152), (428, 112), (538, 110),
        (640, 142), (714, 198), (740, 250), (714, 286), (636, 298),
        (472, 302), (362, 298),
    ], LOAF)
    # Golden highlight across the proud top-left.
    canvas.rotated_ellipse(452, 162, 168, 58, -8, LOAF_LIGHT, 0.85)
    canvas.rotated_ellipse(412, 146, 104, 36, -10, (248, 202, 128), 0.8)
    # The sagging right cheek, folding over itself as it slides.
    canvas.rotated_ellipse(700, 248, 78, 52, 24, LOAF_DARK, 0.9)
    canvas.rotated_ellipse(692, 236, 64, 40, 24, LOAF, 0.95)
    canvas.arc(668, 222, 52, 300, 78, 10, LOAF_DARK, 0.75)
    # A drip of dough escaping over the board's low edge.
    canvas.polygon([(716, 272), (756, 262), (758, 318), (740, 344),
                    (724, 318)], LOAF)
    canvas.circle(742, 340, 15, LOAF)
    canvas.circle(742, 340, 9, LOAF_LIGHT)
    # Crust shading low on the loaf.
    canvas.ellipse(500, 292, 196, 26, LOAF_DARK, 0.55)

    # Score marks: pale slashes that wander because the loaf leans.
    scores = [
        [(356, 196), (420, 168), (486, 158)],
        [(392, 238), (466, 208), (540, 196)],
        [(520, 150), (588, 162), (640, 188)],
    ]
    for pts in scores:
        canvas.polyline(pts, 17, LOAF_SCORE, 0.95)
        canvas.polyline([(x, y - 5) for x, y in pts], 7,
                        (255, 240, 206), 0.9)
    # Toasted speckles and a dusting of flour on the crust.
    speckle(canvas, rng, 510, 206, 210, 84, 70, LOAF_DARK, 2, 5, 0.5)
    speckle(canvas, rng, 470, 150, 180, 44, 56, FLOUR, 2, 6, 0.85)
    canvas.ellipse(380, 140, 56, 20, FLOUR, 0.55)

    # Steam curls rising off the fresh loaf.
    for sx, phase in ((392, 0.0), (512, 1.4), (624, 2.6)):
        pts = []
        for i in range(25):
            t = i / 24.0
            pts.append((sx + 22 * math.sin(phase + t * 5.2),
                        96 - t * 74))
        canvas.polyline(pts, 9, (255, 252, 244), 0.65)


def draw_foreground(canvas, rng):
    # Rolling pin abandoned on the counter, left.
    canvas.rotated_ellipse(168, 912, 118, 30, -6, BOARD)
    canvas.rotated_ellipse(168, 906, 118, 26, -6, (222, 172, 116))
    canvas.thick_line(52, 924, 96, 918, 20, BOARD_DARK)
    canvas.thick_line(244, 894, 288, 888, 20, BOARD_DARK)
    speckle(canvas, rng, 168, 904, 104, 22, 34, FLOUR, 2, 6, 0.9)
    # Small bowl of flour near the robot's feet.
    canvas.polygon([(196, 852), (300, 852), (278, 902), (218, 902)], JAR_B)
    canvas.ellipse(248, 852, 54, 15, (84, 128, 116))
    canvas.ellipse(248, 848, 46, 13, FLOUR)
    canvas.ellipse(232, 840, 24, 10, FLOUR)
    # Scattered flour footprints / dust across the counter.
    speckle(canvas, rng, 470, 924, 300, 46, 90, FLOUR, 2, 7, 0.85)
    speckle(canvas, rng, 180, 856, 130, 30, 36, FLOUR, 2, 5, 0.8)
    # Floating flour motes catching the light.
    speckle(canvas, rng, 512, 470, 460, 420, 110, FLOUR, 1, 4, 0.55)
    # Crumbs tumbling off the loaf's sagging edge sell the slow slide.
    for crumb_x, crumb_y, crumb_r in ((758, 382, 9), (782, 424, 7),
                                      (744, 452, 6), (796, 478, 5),
                                      (724, 402, 5)):
        canvas.circle(crumb_x, crumb_y, crumb_r, LOAF_DARK, 0.9)
        canvas.circle(crumb_x - 2, crumb_y - 2, crumb_r * 0.55,
                      LOAF_LIGHT, 0.9)
    canvas.arc(756, 356, 30, 40, 120, 6, LOAF_DARK, 0.45)
    # Pride sparkles around the loaf and the robot's face.
    for sx, sy, ss in ((252, 128, 30), (806, 168, 34), (764, 84, 22),
                       (196, 430, 24), (812, 420, 26), (330, 66, 20)):
        sparkle(canvas, sx, sy, ss, (255, 226, 140))
    # Gentle vignette to keep the eye on robot + loaf.
    for i in range(26):
        alpha = 0.012 * (26 - i)
        inset = i * 7
        canvas.ring(W / 2, H / 2, 700 - inset, 8, (120, 66, 36), alpha)


def render():
    rng = random.Random(20261214)
    canvas = Canvas(W, H)
    draw_kitchen(canvas, rng)
    draw_flour_bag(canvas, rng)
    draw_robot(canvas, rng)
    draw_loaf_and_board(canvas, rng)
    draw_foreground(canvas, rng)
    return canvas


# --------------------------------------------------------------------------
# Hand-rolled PNG encoder (zlib + struct, filter type 0 per scanline).
# --------------------------------------------------------------------------
def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw.extend(canvas.px[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def main():
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    canvas = render()
    write_png(canvas, out_dir / "entry.png")
    print(f"wrote {out_dir / 'entry.png'} ({canvas.w}x{canvas.h})")


if __name__ == "__main__":
    main()
