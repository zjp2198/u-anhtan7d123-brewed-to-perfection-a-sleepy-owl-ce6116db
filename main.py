#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Stdlib-only deterministic drawing. Renders at 2x and box-downsamples
to a 1024x1024 PNG at /output/entry.png (or argv[1]).
"""
import math
import os
import struct
import sys
import zlib

SS = 2
W = H = 1024
INK = (58, 38, 30)


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x0, y0, x1, y1, c):
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(self.w, int(x1)), min(self.h, int(y1))
        row = bytes(c) * max(0, x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0):
        ca, sa = math.cos(rot), math.sin(rot)
        ext = int(math.hypot(rx, ry)) + 2
        # per-row span: solve ((dx*ca+dy*sa)/rx)^2+((-dx*sa+dy*ca)/ry)^2<=1
        a = (ca / rx) ** 2 + (sa / ry) ** 2
        for y in range(int(cy - ext), int(cy + ext) + 1):
            dy = y - cy
            b = 2 * dy * ca * sa * (1 / rx ** 2 - 1 / ry ** 2)
            cc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1
            disc = b * b - 4 * a * cc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            x0 = cx + (-b - root) / (2 * a)
            x1 = cx + (-b + root) / (2 * a)
            self.rect(x0, y, x1 + 1, y + 1, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.rect(nodes[i], y, nodes[i + 1] + 1, y + 1, c)

    def line(self, x0, y0, x1, y1, width, c):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / max(1.0, width / 3)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, c)

    def path(self, pts, width, c, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, c)

    def arc(self, cx, cy, rx, ry, a0, a1, width, c):
        pts = []
        steps = 60
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.path(pts, width, c)


def S(v):
    return v * SS


def heart_pts(cx, cy, size, skew=0.0, rot=0.0, lopsided=1.0):
    pts = []
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if x < 0:
            x *= lopsided
        x += skew * (-y)
        xr = x * math.cos(rot) - (-y) * math.sin(rot)
        yr = x * math.sin(rot) + (-y) * math.cos(rot)
        pts.append((cx + xr * size / 16.0, cy + yr * size / 16.0))
    return pts


# tiny 5x7 font for the chalkboard and sleepy Z's
FONT = {
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(cv, x, y, s, scale, c):
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + gx * scale, y + gy * scale,
                            x + (gx + 1) * scale, y + (gy + 1) * scale, c)
        x += 6 * scale


def draw():
    cv = Canvas(W * SS, H * SS, (250, 231, 199))
    wall, cream = (250, 231, 199), (255, 246, 226)
    wood, wood_d = (176, 116, 72), (140, 86, 50)
    brown, brown_d = (150, 102, 66), (112, 72, 44)
    belly = (243, 222, 188)
    teal, teal_d = (58, 138, 133), (40, 104, 102)
    coral = (232, 110, 84)
    coffee, foam = (122, 74, 44), (252, 240, 216)
    milk = (255, 252, 244)

    # ---- cafe background ---------------------------------------------
    cv.rect(0, 0, S(W), S(700), wall)
    # arched dawn window, left
    cv.ellipse(S(185), S(300), S(150), S(235), INK)
    cv.ellipse(S(185), S(300), S(138), S(223), (255, 205, 140))
    cv.ellipse(S(185), S(430), S(138), S(95), (255, 170, 110))
    cv.ellipse(S(150), S(360), S(58), S(58), (255, 236, 180))  # sun
    cv.rect(S(178), S(80), S(192), S(520), INK)
    cv.rect(S(50), S(292), S(320), S(306), INK)
    cv.rect(S(28), S(520), S(342), S(545), wood_d)  # sill
    # hanging lamp, right
    cv.line(S(858), 0, S(858), S(120), S(7), INK)
    cv.poly([(S(790), S(205)), (S(926), S(205)), (S(884), S(118)),
             (S(832), S(118))], teal_d)
    cv.path([(S(790), S(205)), (S(926), S(205)), (S(884), S(118)),
             (S(832), S(118))], S(7), INK, close=True)
    cv.ellipse(S(858), S(222), S(30), S(24), (255, 226, 150))
    # shelf with cups, upper right
    cv.rect(S(640), S(330), S(970), S(348), wood)
    cv.rect(S(640), S(330), S(970), S(338), wood_d)
    for i, col in enumerate([coral, teal, (240, 190, 90)]):
        x = 675 + i * 105
        cv.poly([(S(x), S(282)), (S(x + 62), S(282)), (S(x + 54), S(330)),
                 (S(x + 8), S(330))], col)
        cv.arc(S(x + 68), S(306), S(16), S(16), -1.2, 1.2, S(7), col)
    # chalkboard sign
    cv.rect(S(668), S(400), S(962), S(512), INK)
    cv.rect(S(680), S(412), S(950), S(500), (62, 78, 72))
    text(cv, S(712), S(420), "FIRST", S(5), cream)
    text(cv, S(742), S(458), "DAY!", S(5), (255, 214, 140))
    cv.poly(heart_pts(S(905), S(478), S(20)), coral)

    # ---- counter ------------------------------------------------------
    cv.rect(0, S(700), S(W), S(H), wood)
    cv.rect(0, S(700), S(W), S(736), wood_d)
    for x in range(60, W, 170):
        cv.line(S(x), S(760), S(x - 30), S(1024), S(5), (158, 100, 60))

    # ---- owl body (behind counter, centre-left) ----------------------
    ox, oy = 430, 470
    # tail feathers peeking left
    cv.poly([(S(215), S(640)), (S(120), S(700)), (S(230), S(715))], brown_d)
    # body
    cv.ellipse(S(ox), S(oy + 90), S(215), S(255), INK)
    cv.ellipse(S(ox), S(oy + 90), S(203), S(243), brown)
    # ruffled feather tufts hugging the head (short, wide, overlapping)
    for ang, ln in [(-2.75, 34), (-2.3, 46), (-1.9, 38), (-1.5, 52),
                    (-1.1, 40), (-0.7, 48), (-0.3, 36), (0.1, 30)]:
        bx = ox + 168 * math.cos(ang)
        by = oy - 62 + 150 * math.sin(ang)
        tx = ox + (168 + ln) * math.cos(ang + 0.22)
        ty = oy - 62 + (150 + ln) * math.sin(ang + 0.22)
        cv.poly([(S(bx - 34), S(by + 22)), (S(tx), S(ty)),
                 (S(bx + 30), S(by - 16))], brown)
        cv.path([(S(bx - 34), S(by + 22)), (S(tx), S(ty)),
                 (S(bx + 30), S(by - 16))], S(6), INK)
    # belly
    cv.ellipse(S(ox), S(oy + 150), S(138), S(168), belly)
    # face disc
    cv.ellipse(S(ox), S(oy - 62), S(168), S(148), INK)
    cv.ellipse(S(ox), S(oy - 62), S(157), S(137), (238, 214, 178))
    # cheek blush
    cv.ellipse(S(ox - 118), S(oy - 8), S(30), S(17), (244, 168, 140))
    cv.ellipse(S(ox + 122), S(oy - 8), S(30), S(17), (244, 168, 140))

    # left eye: half-shut, heavy lid sliding down
    ex, ey = ox - 72, oy - 92
    cv.ellipse(S(ex), S(ey), S(47), S(52), milk)
    cv.ellipse(S(ex), S(ey), S(47), S(52), INK)
    cv.ellipse(S(ex), S(ey), S(41), S(46), milk)
    cv.ellipse(S(ex + 6), S(ey + 22), S(16), S(18), INK)       # pupil low
    cv.ellipse(S(ex + 12), S(ey + 15), S(6), S(7), milk)
    # heavy drooping lid: brown ellipse sliding down over the eye
    cv.ellipse(S(ex), S(ey - 34), S(46), S(36), brown)
    cv.arc(S(ex), S(ey - 34), S(46), S(36), 0.15, math.pi - 0.15, S(9), INK)
    cv.line(S(ex - 40), S(ey - 6), S(ex - 54), S(ey + 2), S(7), INK)  # lash
    # right eye: wide, staring down at the mug in concentration
    ex2, ey2 = ox + 76, oy - 92
    cv.ellipse(S(ex2), S(ey2), S(47), S(52), INK)
    cv.ellipse(S(ex2), S(ey2), S(41), S(46), milk)
    cv.ellipse(S(ex2 + 14), S(ey2 + 20), S(18), S(21), INK)
    cv.ellipse(S(ex2 + 20), S(ey2 + 12), S(6), S(7), milk)
    cv.arc(S(ex2), S(ey2 - 52), S(44), S(20), math.pi * 1.08,
           math.pi * 1.72, S(10), INK)  # raised brow
    # beak: tiny, open in a yawn
    cv.poly([(S(ox - 24), S(oy - 38)), (S(ox + 26), S(oy - 38)),
             (S(ox + 2), S(oy + 2))], (240, 160, 60))
    cv.path([(S(ox - 24), S(oy - 38)), (S(ox + 26), S(oy - 38)),
             (S(ox + 2), S(oy + 2))], S(6), INK, close=True)
    cv.ellipse(S(ox + 2), S(oy - 22), S(11), S(8), (146, 74, 58))
    # sleepy Z's drifting up-left
    text(cv, S(238), S(118), "Z", S(11), teal_d)
    text(cv, S(322), S(64), "Z", S(7), teal)

    # ---- apron --------------------------------------------------------
    cv.poly([(S(ox - 128), S(oy + 60)), (S(ox + 128), S(oy + 60)),
             (S(ox + 158), S(oy + 338)), (S(ox - 158), S(oy + 338))], teal)
    cv.path([(S(ox - 128), S(oy + 60)), (S(ox + 128), S(oy + 60)),
             (S(ox + 158), S(oy + 338)), (S(ox - 158), S(oy + 338))],
            S(8), INK, close=True)
    cv.line(S(ox - 104), S(oy + 64), S(ox - 86), S(oy + 30), S(13), teal_d)
    cv.line(S(ox + 104), S(oy + 64), S(ox + 86), S(oy + 30), S(13), teal_d)
    # little feet below the apron hem
    for fx in (ox - 78, ox + 78):
        cv.ellipse(S(fx), S(oy + 350), S(42), S(14), INK)
        cv.ellipse(S(fx), S(oy + 348), S(36), S(10), (240, 160, 60))
        for tx in (-16, 0, 16):
            cv.line(S(fx + tx), S(oy + 342), S(fx + tx), S(oy + 354),
                    S(4), INK)
    cv.rect(S(ox - 128), S(oy + 118), S(ox + 128), S(oy + 140), teal_d)
    # pocket with a spoon + crooked-heart pin (foreshadowing)
    cv.rect(S(ox - 62), S(oy + 196), S(ox + 62), S(oy + 282), teal_d)
    cv.rect(S(ox - 62), S(oy + 196), S(ox + 62), S(oy + 214), (32, 86, 84))
    cv.line(S(ox + 30), S(oy + 200), S(ox + 52), S(oy + 150), S(9),
            (205, 210, 215))
    cv.ellipse(S(ox + 56), S(oy + 142), S(14), S(19), (205, 210, 215),
               rot=0.5)
    cv.poly(heart_pts(S(ox - 92), S(oy + 92), S(24), skew=0.35,
                      lopsided=1.5), coral)
    # name tag
    cv.rect(S(ox + 44), S(oy + 74), S(ox + 118), S(oy + 104), cream)
    cv.rect(S(ox + 54), S(oy + 84), S(ox + 108), S(oy + 90), coral)
    cv.rect(S(ox + 54), S(oy + 94), S(ox + 92), S(oy + 99), (170, 150, 130))

    # ---- left wing resting on counter --------------------------------
    cv.ellipse(S(ox - 205), S(oy + 215), S(62), S(120), INK, rot=0.35)
    cv.ellipse(S(ox - 205), S(oy + 215), S(53), S(111), brown_d, rot=0.35)
    for i in range(3):
        cv.arc(S(ox - 212 + i * 6), S(oy + 160 + i * 52), S(34), S(26),
               0.4, 2.4, S(6), brown)

    # ---- the big mug, foreground right --------------------------------
    mx, my = 715, 800
    cv.ellipse(S(mx), S(my + 168), S(215), S(34), (0, 0, 0))  # shadow base
    cv.ellipse(S(mx), S(my + 162), S(205), S(30), wood_d)
    # handle
    cv.arc(S(mx + 168), S(my + 62), S(62), S(74), -1.35, 1.35, S(34), INK)
    cv.arc(S(mx + 168), S(my + 62), S(62), S(74), -1.35, 1.35, S(22), coral)
    # mug body
    cv.poly([(S(mx - 172), S(my - 42)), (S(mx + 172), S(my - 42)),
             (S(mx + 148), S(my + 158)), (S(mx - 148), S(my + 158))], INK)
    cv.poly([(S(mx - 160), S(my - 42)), (S(mx + 160), S(my - 42)),
             (S(mx + 138), S(my + 148)), (S(mx - 138), S(my + 148))], coral)
    cv.poly([(S(mx - 160), S(my + 62)), (S(mx + 160), S(my + 62)),
             (S(mx + 150), S(my + 112)), (S(mx - 150), S(my + 112))],
            (245, 226, 196))
    # coffee surface
    cv.ellipse(S(mx), S(my - 42), S(172), S(56), INK)
    cv.ellipse(S(mx), S(my - 42), S(162), S(49), coffee)
    cv.ellipse(S(mx - 30), S(my - 48), S(120), S(34), (140, 90, 56))
    # THE crooked heart: one huge lobe, one shy lobe, bent tip, drip
    hp = heart_pts(S(mx - 2), S(my - 42), S(92), skew=0.30, rot=-0.20,
                   lopsided=1.38)
    # squash vertically to sit on the latte surface
    hp = [(x, S(my - 42) + (y - S(my - 42)) * 0.58) for x, y in hp]
    cv.poly(hp, foam)
    cv.path(hp, S(5), (255, 250, 236), close=True)
    cv.ellipse(S(mx + 96), S(my - 18), S(15), S(8), foam)   # escaped drip
    cv.ellipse(S(mx - 118), S(my - 62), S(11), S(6), foam)  # stray blob
    cv.ellipse(S(mx + 52), S(my - 70), S(8), S(5), foam)

    # ---- right wing + milk pitcher, pouring ---------------------------
    # pitcher (tilted, spout over the mug)
    px, py = 600, 545
    jug = [(S(px - 78), S(py - 66)), (S(px + 66), S(py - 96)),
           (S(px + 96), S(py - 60)), (S(px + 62), S(py + 66)),
           (S(px - 52), S(py + 78))]
    cv.poly(jug, INK)
    jug2 = [(S(px - 66), S(py - 58)), (S(px + 60), S(py - 86)),
            (S(px + 84), S(py - 56)), (S(px + 54), S(py + 58)),
            (S(px - 44), S(py + 68))]
    cv.poly(jug2, (198, 206, 214))
    cv.poly([(S(px - 66), S(py - 58)), (S(px + 60), S(py - 86)),
             (S(px + 66), S(py - 44)), (S(px - 52), S(py - 18))],
            (228, 234, 240))
    # milk surface inside the tilted jug + pinched spout lip
    cv.ellipse(S(px + 4), S(py - 66), S(58), S(15), milk, rot=-0.22)
    cv.poly([(S(px + 58), S(py - 92)), (S(px + 104), S(py - 66)),
             (S(px + 66), S(py - 46))], (214, 222, 230))
    cv.path([(S(px + 58), S(py - 92)), (S(px + 104), S(py - 66)),
             (S(px + 66), S(py - 46))], S(6), INK)
    cv.arc(S(px - 82), S(py - 2), S(34), S(46), 1.5, 4.6, S(20), INK)
    cv.arc(S(px - 82), S(py - 2), S(34), S(46), 1.5, 4.6, S(11),
           (170, 180, 190))
    # wing gripping the pitcher handle
    cv.ellipse(S(px - 118), S(py + 26), S(58), S(96), INK, rot=-0.5)
    cv.ellipse(S(px - 118), S(py + 26), S(49), S(87), brown_d, rot=-0.5)
    for i in range(3):
        cv.arc(S(px - 126 + i * 8), S(py - 18 + i * 46), S(30), S(24),
               2.6, 5.2, S(6), brown)
    # milk stream: thin, wobbling, landing right on the heart
    stream = []
    for i in range(41):
        t = i / 40
        x = (px + 92) + (mx + 30 - (px + 92)) * t + 7 * math.sin(t * 9)
        y = (py - 58) + ((my - 66) - (py - 58)) * t
        stream.append((S(x), S(y)))
    cv.path(stream, S(13), (238, 232, 218))
    cv.path(stream, S(8), milk)
    cv.ellipse(S(mx + 30), S(my - 64), S(20), S(8), milk)  # splash crown
    for dx, dy in [(-26, -14), (24, -18), (2, -26)]:
        cv.ellipse(S(mx + 30 + dx), S(my - 64 + dy), S(6), S(8), milk)

    # steam curls from the mug
    for sx, ph in [(mx - 90, 0.0), (mx + 105, 2.1)]:
        pts = []
        for i in range(31):
            t = i / 30
            pts.append((S(sx + 20 * math.sin(t * 5 + ph)),
                        S(my - 110 - 120 * t)))
        cv.path(pts, S(9), (255, 248, 232))

    # spilled milk + croissant plate on the counter
    cv.ellipse(S(255), S(905), S(105), S(26), milk)
    cv.ellipse(S(345), S(922), S(46), S(14), milk)
    cv.ellipse(S(180), S(928), S(30), S(10), milk)
    cv.ellipse(S(905), S(950), S(98), S(26), INK)
    cv.ellipse(S(905), S(946), S(90), S(22), cream)
    cv.ellipse(S(905), S(928), S(66), S(30), (222, 158, 84))
    for i in range(4):
        cv.arc(S(862 + i * 30), S(924), S(17), S(24), 3.4, 5.9, S(6),
               (184, 116, 54))
    # coffee beans scattered
    for bx, by, r in [(120, 830, 0.4), (165, 858, -0.7), (470, 955, 0.9),
                      (520, 925, -0.3)]:
        cv.ellipse(S(bx), S(by), S(17), S(12), (96, 58, 36), rot=r)
        cv.line(S(bx - 12 * math.cos(r)), S(by - 12 * math.sin(r)),
                S(bx + 12 * math.cos(r)), S(by + 12 * math.sin(r)),
                S(4), (60, 36, 22))
    return cv


def downsample(cv):
    out = bytearray(W * H * 3)
    src, sw = cv.px, cv.w
    for y in range(H):
        for x in range(W):
            i = ((2 * y) * sw + 2 * x) * 3
            j = (y * W + x) * 3
            for ch in range(3):
                out[j + ch] = (src[i + ch] + src[i + 3 + ch]
                               + src[i + sw * 3 + ch]
                               + src[i + sw * 3 + 3 + ch]) // 4
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    size = write_png(out, downsample(draw()))
    assert 0 < size <= 1024 * 1024, size
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
