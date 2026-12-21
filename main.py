#!/usr/bin/env python3
"""It Rained Only on the Laundry.

One square picture, drawn entirely with the Python standard library:
the exact second rain starts on laundry that was just hung out.

The angle, chosen to be unmistakable at thumbnail size:
  * The weather has a ruler-straight edge. The left of the frame is a
    dry, sunny yard -- blue sky, a grinning sun, green grass, a cat
    watching safely from the porch. From one vertical line rightward
    it is pouring: grey sky, dark wet grass, puddles, splashes.
  * That line falls exactly on the clothesline. The owner stands in
    sunshine on a stool, frozen mid-reach, pinning the very last sock
    onto the line -- and the sock, his hand and every garment already
    hung on the far side are inside the rain, while he and the dry
    clothes behind him stay in the sun.
  * Deliberately absent: the saturated angle of a single dark cloud
    parked over the laundry. There is no cloud blob at all; the rain
    falls out of a straight-edged grey half-sky, which is the joke --
    the sky is not unlucky, it is aiming.
  * Dry clothes on the sunny side flutter bright and stiff; the same
    line's far-side clothes hang dark, heavy and dripping. The owner's
    shocked face, the clothespin still in his other hand and the full
    laundry basket at his feet tell the timing without any label.

Rendering: shapes are rasterised on a 2048x2048 supersampled buffer
(scanline spans, standard library only), box-downsampled to 1024x1024,
and encoded as PNG by a small hand-rolled encoder. The rain pattern is
placed by fixed arithmetic, so the output is fully deterministic:
no randomness, no clock, no files read, no third-party imports.
"""

import binascii
import math
import os
import struct
import zlib

SS = 2
SIZE = 1024
W = SIZE * SS
H = SIZE * SS
BUF = bytearray(W * H * 3)


def _span(y, x0, x1, rgb):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    BUF[base:base + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def rect(x, y, w, h, rgb):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS - 1, rgb)


def vgrad(x, y, w, h, top, bottom):
    rows = int(h * SS)
    for i in range(rows):
        t = i / max(1, rows - 1)
        rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
        _span(int(y * SS) + i, x * SS, (x + w) * SS - 1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) <= 1:
            dx = rx * math.sqrt(1.0 - t * t)
            _span(yy, cx - dx, cx + dx, rgb)


def circle(cx, cy, r, rgb):
    ellipse(cx, cy, r, r, rgb)


def poly(points, rgb):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if y1 != y2 and min(y1, y2) <= yy < max(y1, y2):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, nodes[i], nodes[i + 1], rgb)


def thick_line(x1, y1, x2, y2, width, rgb):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], rgb)
    circle(x1, y1, width / 2, rgb)
    circle(x2, y2, width / 2, rgb)


def polyline(points, width, rgb):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, rgb)


def rrect(x, y, w, h, r, rgb):
    rect(x + r, y, w - 2 * r, h, rgb)
    rect(x, y + r, w, h - 2 * r, rgb)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, rgb)


def blend_ellipse(cx, cy, rx, ry, rgb, alpha):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        if yy < 0 or yy >= H:
            continue
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        x0, x1 = max(0, int(cx - dx)), min(W - 1, int(cx + dx))
        base = (yy * W + x0) * 3
        for xx in range(x0, x1 + 1):
            i = base + (xx - x0) * 3
            BUF[i] = int(BUF[i] * (1 - alpha) + rgb[0] * alpha)
            BUF[i + 1] = int(BUF[i + 1] * (1 - alpha) + rgb[1] * alpha)
            BUF[i + 2] = int(BUF[i + 2] * (1 - alpha) + rgb[2] * alpha)


def write_png(path):
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        top, bot = (2 * y) * W * 3, (2 * y + 1) * W * 3
        for x in range(SIZE):
            i, j = top + 6 * x, bot + 6 * x
            for c in range(3):
                raw.append((BUF[i + c] + BUF[i + c + 3] +
                            BUF[j + c] + BUF[j + c + 3] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---------------------------------------------------------------- scene
B = 640            # the ruler-straight edge of the rain, in design pixels
SKIN = (246, 192, 150)
INK = (38, 40, 52)
CREAM = (252, 246, 230)


def line_y(x):
    """Height of the sagging clothesline at x."""
    return 292 + 30 * math.sin(math.pi * (x - 168) / 790.0)


def pin(x, y, rgb=(240, 176, 64)):
    rrect(x - 6, y - 16, 12, 30, 4, rgb)


def shirt(x, w, rgb, wet=False):
    """A T-shirt on the line; wet ones sag lower and hang limp."""
    y = line_y(x + w / 2)
    drop = 168 if wet else 138
    tilt = 0 if wet else 10
    poly([(x + 18, y), (x - 6, y + 44), (x + 26, y + 74),
          (x + 30, y + drop), (x + w - 30 + tilt, y + drop - tilt),
          (x + w - 26, y + 66), (x + w + 6, y + 40), (x + w - 18, y)],
         rgb)
    ellipse(x + w / 2, y + 4, 24, 13, tuple(max(0, c - 36) for c in rgb))
    pin(x + 24, y)
    pin(x + w - 24, y)
    if wet:
        for dx in (x + 44, x + w / 2, x + w - 44):
            thick_line(dx, y + drop - 4, dx, y + drop + 26, 7,
                       (170, 205, 235))
            ellipse(dx, y + drop + 34, 8, 12, (170, 205, 235))


def pants(x, w, rgb, wet=False):
    y = line_y(x + w / 2)
    drop = 196 if wet else 168
    poly([(x, y), (x + w, y), (x + w - 6, y + drop), (x + w / 2 + 12, y + drop),
          (x + w / 2, y + 74), (x + w / 2 - 12, y + drop), (x + 6, y + drop)],
         rgb)
    rect(x, y, w, 20, tuple(max(0, c - 34) for c in rgb))
    pin(x + 16, y)
    pin(x + w - 16, y)
    if wet:
        for dx in (x + 26, x + w - 26):
            ellipse(dx, y + drop + 20, 8, 13, (170, 205, 235))


def towel(x, w, rgb, stripe):
    y = line_y(x + w / 2)
    poly([(x, y), (x + w, y - 6), (x + w - 8, y + 150), (x + 12, y + 158)],
         rgb)
    poly([(x + 4, y + 108), (x + w - 6, y + 102), (x + w - 8, y + 128),
          (x + 8, y + 134)], stripe)
    pin(x + 14, y)
    pin(x + w - 14, y - 4)


def rain_streaks(count, seed):
    """Rain, strictly right of the boundary -- never one drop left of it."""
    for i in range(count):
        x = B + 8 + ((i * 67 + seed * 131) % (1024 - B - 22))
        y = (i * 149 + seed * 57) % 990
        length = 30 + (i * 37 + seed * 11) % 28
        assert x >= B, "rain must not cross into the sunny half"
        thick_line(x, y, x - 7, y + length, 3.4, (178, 212, 240))


def draw():
    # ---- two skies, one straight edge ---------------------------------
    vgrad(0, 0, B, 660, (86, 178, 240), (196, 234, 252))          # sunny
    vgrad(B, 0, 1024 - B, 660, (84, 102, 124), (138, 158, 176))   # pouring
    # sun, top left, rays stopping well short of the boundary
    for ang in range(0, 360, 30):
        dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        thick_line(118 + dx * 78, 116 + dy * 78, 118 + dx * 112,
                   116 + dy * 112, 13, (252, 196, 56))
    circle(118, 116, 70, (255, 214, 74))
    circle(118, 116, 58, (255, 226, 110))
    circle(96, 106, 7, INK)                    # the sun is enjoying this
    circle(140, 106, 7, INK)
    polyline([(94, 132), (118, 148), (142, 132)], 7, INK)
    blend_ellipse(76, 128, 15, 9, (252, 160, 120), 0.7)
    blend_ellipse(160, 128, 15, 9, (252, 160, 120), 0.7)
    # small white fair-weather clouds, sunny side only (no dark cloud
    # parked over the laundry -- that angle is deliberately absent)
    for cx, cy, s in ((330, 108, 1.0), (492, 168, 0.72)):
        for dx, dy, r in ((-52, 8, 34), (0, -12, 46), (54, 10, 36)):
            ellipse(cx + dx * s, cy + dy * s, r * s, r * 0.62 * s,
                    (255, 255, 255))

    # ---- fence and ground, split by the same edge ----------------------
    rect(0, 622, B, 96, (196, 148, 96))
    rect(B, 622, 1024 - B, 96, (104, 110, 118))
    for fx in range(24, 1024, 64):
        rect(fx, 610, 34, 118, (214, 166, 110) if fx < B else (118, 124, 132))
    rect(0, 648, 1024, 12, (150, 108, 66))
    rect(B, 648, 1024 - B, 12, (84, 90, 100))
    vgrad(0, 718, B, 306, (104, 196, 92), (66, 156, 70))          # dry lawn
    vgrad(B, 718, 1024 - B, 306, (62, 104, 84), (44, 78, 68))     # soaked
    # grass tufts and flowers on the dry side
    for i in range(46):
        gx = 18 + (i * 53) % (B - 40)
        gy = 760 + (i * 97) % 240
        polyline([(gx, gy), (gx - 6, gy - 22)], 5, (52, 140, 60))
        polyline([(gx + 8, gy), (gx + 14, gy - 18)], 5, (76, 168, 76))
    for i, fc in enumerate(((240, 90, 110), (252, 200, 70), (250, 250, 250),
                            (240, 90, 110), (252, 200, 70))):
        fx, fy = (250, 330, 540, 96, 300)[i], (962, 928, 968, 986, 986)[i]
        thick_line(fx, fy + 34, fx, fy, 6, (52, 140, 60))
        for ang in range(0, 360, 72):
            circle(fx + 13 * math.cos(math.radians(ang)),
                   fy + 13 * math.sin(math.radians(ang)), 10, fc)
        circle(fx, fy, 8, (252, 170, 40))
    # puddles and splash rings on the wet side
    for px, py, pr in ((700, 918, 74), (856, 972, 96), (962, 884, 58),
                       (668, 1002, 52)):
        blend_ellipse(px, py, pr, pr * 0.26, (168, 204, 232), 0.85)
        blend_ellipse(px - pr * 0.3, py - 4, pr * 0.4, pr * 0.1,
                      (226, 242, 252), 0.8)
    for i in range(10):
        sx = B + 30 + (i * 83) % (1024 - B - 60)
        sy = 780 + (i * 61) % 220
        ellipse(sx, sy, 17, 6, (196, 226, 250))
        ellipse(sx, sy, 10, 3.5, (54, 92, 76))

    # ---- house wall and porch, far left --------------------------------
    rect(0, 250, 128, 560, (250, 226, 188))
    poly([(-10, 262), (150, 196), (176, 250), (0, 316)], (196, 84, 64))
    rect(28, 356, 72, 96, (150, 206, 238))
    rect(28, 356, 72, 96, (150, 206, 238))
    thick_line(64, 356, 64, 452, 7, CREAM)
    thick_line(28, 404, 100, 404, 7, CREAM)
    rrect(20, 348, 88, 112, 6, (214, 166, 110))
    rect(28, 356, 72, 96, (150, 206, 238))
    thick_line(64, 356, 64, 452, 7, CREAM)
    thick_line(28, 404, 100, 404, 7, CREAM)
    rect(0, 810, 212, 26, (170, 118, 72))      # porch deck
    rect(0, 836, 212, 188, (146, 98, 58))
    for px in range(18, 212, 44):
        rect(px, 836, 5, 188, (122, 80, 46))

    # ---- the dry cat on the porch, watching ----------------------------
    ellipse(102, 756, 46, 56, (196, 102, 64))          # body
    circle(102, 682, 40, (196, 102, 64))               # head
    poly([(70, 660), (78, 618), (100, 648)], (196, 102, 64))
    poly([(134, 660), (126, 618), (104, 648)], (196, 102, 64))
    poly([(76, 652), (81, 630), (94, 646)], (202, 142, 122))
    poly([(128, 652), (123, 630), (110, 646)], (202, 142, 122))
    ellipse(102, 772, 28, 40, (204, 178, 148))         # chest
    circle(86, 680, 6, INK)
    circle(118, 680, 6, INK)
    poly([(96, 694), (108, 694), (102, 702)], (172, 62, 72))
    polyline([(102, 702), (102, 710), (90, 714)], 4, INK)
    polyline([(102, 710), (114, 714)], 4, INK)
    for sx in (-1, 1):                                # whiskers
        thick_line(102 + sx * 18, 696, 102 + sx * 52, 688, 3.5, INK)
        thick_line(102 + sx * 18, 704, 102 + sx * 52, 708, 3.5, INK)
    polyline([(144, 792), (190, 800), (204, 756)], 17, (196, 102, 64))
    thick_line(196, 776, 208, 744, 17, (166, 68, 44))  # tail tip
    ellipse(74, 810, 24, 11, (196, 102, 64))
    ellipse(130, 810, 24, 11, (196, 102, 64))

    # ---- clothesline poles and line ------------------------------------
    for px in (168, 958):
        rect(px - 9, 282, 18, 620, (122, 84, 50) if px < B else (84, 82, 88))
        thick_line(px - 44, 316, px + 44, 316, 13,
                   (122, 84, 50) if px < B else (84, 82, 88))
    rain_streaks(105, 1)                       # background rain layer
    rope = [(168 + i * 20, line_y(168 + i * 20)) for i in range(40)]
    polyline(rope, 6, (250, 250, 246))

    # ---- dry laundry, sunny side: bright and fluttering -----------------
    shirt(196, 118, (232, 62, 72))
    towel(330, 92, (250, 204, 64), (232, 110, 60))
    pants(432, 84, (58, 110, 200))

    # ---- soaked laundry, rain side: dark, heavy, dripping ---------------
    shirt(704, 112, (92, 116, 142), wet=True)
    pants(828, 82, (64, 74, 96), wet=True)
    y = line_y(932)
    poly([(916, y), (954, y - 4), (950, y + 206), (918, y + 198)],
         (168, 184, 200))                       # a grey, sodden sheet
    pin(928, y)
    pin(946, y - 2)
    ellipse(934, y + 228, 8, 13, (170, 205, 235))

    # ---- the owner, frozen on his stool in the sunshine -----------------
    # stool
    rrect(492, 796, 132, 24, 8, (170, 118, 72))
    for lx in (508, 592):
        poly([(lx, 820), (lx + 18, 820), (lx + 26, 918), (lx - 6, 918)],
             (146, 98, 58))
    rect(500, 872, 116, 13, (146, 98, 58))
    # legs in shorts, feet on the stool
    thick_line(528, 690, 522, 792, 34, SKIN)
    thick_line(582, 690, 590, 792, 34, SKIN)
    ellipse(516, 800, 30, 12, (232, 62, 72))
    ellipse(596, 800, 30, 12, (232, 62, 72))
    poly([(496, 618), (614, 618), (606, 706), (562, 706), (554, 656),
          (546, 706), (504, 706)], (44, 92, 140))
    # torso: teal shirt leaning toward the line
    poly([(500, 632), (492, 512), (540, 478), (596, 492), (616, 632)],
         (28, 164, 160))
    poly([(500, 632), (492, 512), (516, 496), (524, 632)], (22, 138, 134))
    # left arm down, still clutching a spare clothespin
    thick_line(508, 522, 452, 628, 32, (28, 164, 160))
    thick_line(452, 628, 438, 690, 26, SKIN)
    circle(436, 700, 17, SKIN)
    pin(436, 724)
    # right arm stretched up to the boundary, hand inside the rain
    thick_line(592, 512, 652, 424, 32, (28, 164, 160))
    thick_line(652, 424, 646, 346, 26, SKIN)
    circle(646, 338, 18, SKIN)
    # head: shocked, staring up at the sock
    circle(552, 446, 60, SKIN)
    ellipse(552, 402, 62, 34, (66, 44, 32))            # hair
    rect(492, 398, 120, 14, (66, 44, 32))
    circle(532, 446, 8, INK)                           # wide eyes, up-right
    circle(576, 442, 8, INK)
    circle(535, 443, 3, (255, 255, 255))
    circle(579, 439, 3, (255, 255, 255))
    polyline([(512, 428), (536, 418), (556, 426)], 8, INK)   # raised brows
    polyline([(562, 424), (586, 416), (600, 426)], 8, INK)
    ellipse(556, 492, 15, 19, (146, 62, 56))           # open O mouth
    ellipse(556, 500, 9, 10, (196, 96, 92))
    blend_ellipse(502, 478, 17, 11, (250, 160, 140), 0.6)
    blend_ellipse(604, 472, 15, 10, (250, 160, 140), 0.6)
    # laundry basket at the stool's foot, still full of dry clothes
    poly([(386, 902), (502, 902), (488, 982), (400, 982)], (240, 240, 246))
    for bx in range(404, 496, 22):
        thick_line(bx, 908, bx - 4, 976, 7, (190, 198, 214))
    rect(380, 892, 128, 18, (58, 110, 200))
    ellipse(424, 892, 36, 20, (250, 204, 64))
    ellipse(468, 890, 32, 18, (232, 62, 72))

    # ---- the last sock, pinned exactly on the edge of the rain ----------
    sy = line_y(B)
    poly([(622, sy), (664, sy), (664, sy + 82), (700, sy + 114),
          (700, sy + 152), (658, sy + 152), (622, sy + 114)], CREAM)
    rect(622, sy, 42, 20, (232, 62, 72))               # red cuff stripes
    rect(622, sy + 30, 42, 13, (232, 62, 72))
    pin(643, sy - 2)
    circle(646, sy + 4, 16, SKIN)                      # hand gripping the pin
    thick_line(634, sy + 14, 626, sy + 30, 9, SKIN)
    thick_line(658, sy + 14, 664, sy + 30, 9, SKIN)
    # first fat drops bursting on the sock and his hand
    for dx, dy in ((688, sy + 128), (646, sy - 36)):
        for ang in range(0, 360, 60):
            thick_line(dx, dy, dx + 14 * math.cos(math.radians(ang)),
                       dy + 14 * math.sin(math.radians(ang)), 4.5,
                       (196, 226, 250))
        circle(dx, dy, 7, (226, 242, 252))

    rain_streaks(150, 2)                       # foreground rain layer
    # the edge itself: a bright seam where sun meets downpour
    rect(B - 2, 0, 4, 1024, (240, 250, 255))


def main():
    draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(out)
    print("wrote %s (%d bytes, %dx%d)" % (out, size, SIZE, SIZE))


if __name__ == "__main__":
    main()
