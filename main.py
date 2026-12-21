#!/usr/bin/env python3
"""The Rain Waited for the Laundry.

One 1024x1024 frame, no words: a big white shirt and bright socks have
just gone onto a diagonal clothesline under a cheerful sun -- except for
one small, dark, suspiciously well-aimed cloud parked directly over the
laundry, dropping its first fat raindrops onto the shirt while the owner
stares at it, clothespin still in hand, realizing the sky waited for
exactly this moment.

Stdlib only (zlib + struct PNG encoder), fully deterministic: the scene
is rasterised at 2x and box-downsampled, so two runs are byte-identical.
Writes /output/entry.png (falls back to ./entry.png locally).
"""

import math
import os
import struct
import zlib

SS = 2                 # supersampling factor for smooth edges
W = H = 1024
CW, CH = W * SS, H * SS

# Palette: bright, saturated, high contrast (thumbnail-first).
SKY_TOP = (64, 170, 240)
SKY_MID = (130, 212, 250)
SKY_LOW = (205, 240, 252)
SUN = (255, 205, 40)
SUN_CORE = (255, 228, 110)
CLOUD_DARK = (52, 62, 92)
CLOUD_MID = (68, 80, 112)
CLOUD_RIM = (110, 124, 160)
RAIN = (30, 110, 235)
RAIN_LIGHT = (110, 190, 255)
GRASS = (74, 190, 84)
GRASS_DARK = (46, 150, 62)
POLE = (120, 74, 40)
ROPE = (60, 48, 40)
SHIRT = (255, 255, 255)
SHIRT_SHADE = (214, 230, 245)
SHIRT_LINE = (70, 96, 130)
WET = (150, 205, 250)
SKIN = (255, 196, 150)
SKIN_SHADE = (240, 168, 118)
HAIR = (70, 42, 28)
INK = (38, 32, 40)
OWNER_TOP = (238, 84, 70)
OWNER_TOP_DARK = (205, 58, 48)
PIN = (255, 170, 30)


class Canvas:
    """Tiny RGB framebuffer with scanline-span primitives."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        for yy in range(int(y), int(y + h)):
            self.span(yy, x, x + w - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color)

    def line(self, x0, y0, x1, y1, width, color):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def outline_ellipse(self, cx, cy, rx, ry, width, color):
        steps = 220
        prev = None
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, color)
            prev = p


def s(v):
    """Scale a design coordinate (1024 space) to the supersampled canvas."""
    return v * SS


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_sky(c):
    for y in range(1024):
        if y < 560:
            col = lerp(SKY_TOP, SKY_MID, y / 560)
        else:
            col = lerp(SKY_MID, SKY_LOW, (y - 560) / 464)
        c.rect(0, s(y), s(1024), SS, col)
    # Cheerful sun, top right: the rest of the sky is innocent.
    cx, cy = s(888), s(128)
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.2
        c.line(cx + s(92) * math.cos(a), cy + s(92) * math.sin(a),
               cx + s(138) * math.cos(a), cy + s(138) * math.sin(a),
               s(17), SUN)
    c.circle(cx, cy, s(88), SUN)
    c.circle(cx, cy, s(68), SUN_CORE)
    # Two small innocent white clouds, far from the laundry.
    for (x, y, r) in [(120, 96, 44), (612, 74, 36)]:
        c.ellipse(s(x), s(y), s(r * 1.7), s(r * 0.62), (255, 255, 255))
        c.circle(s(x - r * 0.7), s(y - r * 0.25), s(r * 0.62), (255, 255, 255))
        c.circle(s(x + r * 0.55), s(y - r * 0.4), s(r * 0.78), (255, 255, 255))


def draw_ground(c):
    c.rect(0, s(880), s(1024), s(144), GRASS)
    c.ellipse(s(512), s(905), s(640), s(70), GRASS)
    for (x, y, r) in [(90, 960, 60), (430, 990, 80), (760, 955, 66),
                      (980, 1000, 70)]:
        c.ellipse(s(x), s(y), s(r), s(16), GRASS_DARK)
    # A few fat grass tufts.
    for x in (60, 210, 520, 660, 940):
        for d in (-14, 0, 14):
            c.line(s(x), s(1024), s(x + d), s(968), s(7), GRASS_DARK)


def draw_guilty_cloud(c):
    """One small dark cloud, parked precisely over the laundry."""
    # Soft rim first, then the dark body: a cloud with intent.
    for (x, y, rx, ry) in [(330, 196, 196, 66), (238, 168, 96, 62),
                           (428, 162, 104, 68), (332, 138, 116, 66)]:
        c.ellipse(s(x), s(y + 10), s(rx), s(ry), CLOUD_RIM)
    for (x, y, rx, ry) in [(330, 188, 196, 66), (238, 160, 96, 62),
                           (428, 154, 104, 68), (332, 130, 116, 66)]:
        c.ellipse(s(x), s(y), s(rx), s(ry), CLOUD_DARK)
    # Bumpy underside so it reads as a cloud, not a flying saucer.
    for (x, r) in [(190, 52), (268, 64), (356, 70), (446, 58), (512, 44)]:
        c.circle(s(x), s(216), s(r * 0.62), CLOUD_DARK)
    # A lighter top highlight so the cloud reads as one fat lump.
    c.ellipse(s(300), s(128), s(96), s(30), CLOUD_MID)
    c.ellipse(s(424), s(120), s(54), s(26), CLOUD_MID)


def raindrop(c, x, y, length=64, width=17):
    """One fat first raindrop: teardrop head + motion streak."""
    c.line(s(x + 10), s(y - length), s(x), s(y), s(width * 0.62), RAIN_LIGHT)
    c.polygon([(s(x - width * 0.55), s(y + 6)), (s(x + width * 0.55), s(y + 6)),
               (s(x + 4), s(y - length * 0.62))], RAIN)
    c.ellipse(s(x), s(y + 8), s(width * 0.62), s(width * 0.8), RAIN)
    c.ellipse(s(x - width * 0.2), s(y + 2), s(width * 0.2), s(width * 0.3),
              RAIN_LIGHT)


def draw_rain(c):
    # Rain falls ONLY under the guilty cloud, onto the fresh laundry.
    drops = [(196, 330), (262, 292), (322, 352), (388, 300), (452, 340),
             (232, 430), (356, 452), (486, 268), (168, 262), (512, 392)]
    for (x, y) in drops:
        raindrop(c, x, y)


def clothespin(c, x, y, angle=0.0):
    dx, dy = math.sin(angle), math.cos(angle)
    px, py = math.cos(angle), -math.sin(angle)
    for side in (-1, 1):
        c.polygon([
            (s(x + px * 7 * side), s(y)),
            (s(x + px * 7 * side + dx * 46), s(y + dy * 46)),
            (s(x + px * 1 * side + dx * 46), s(y + dy * 46)),
            (s(x + px * 1 * side), s(y)),
        ], PIN)
    c.circle(s(x + dx * 14), s(y + dy * 14), s(6), INK)


def draw_shirt(c):
    """The star: one huge, just-hung, still-dry white shirt."""
    # Sleeves first, then the body, so seams overlap cleanly.
    c.polygon([(s(222), s(372)), (s(128), s(462)), (s(196), s(536)),
               (s(232), s(472))], SHIRT)
    c.polygon([(s(452), s(424)), (s(548), s(502)), (s(476), s(576)),
               (s(448), s(512))], SHIRT)
    body = [(222, 372), (452, 424), (478, 700), (198, 656)]
    c.polygon([(s(x), s(y)) for x, y in body], SHIRT)
    # Soft shading down one side + hem band, so white reads on sky.
    c.polygon([(s(400), s(414)), (s(452), s(424)), (s(478), s(700)),
               (s(428), s(692))], SHIRT_SHADE)
    c.polygon([(s(198), s(622)), (s(474), s(666)), (s(478), s(700)),
               (s(198), s(656))], SHIRT_SHADE)
    # Bold outlines: the shirt must survive thumbnail size.
    for pts in [[(222, 372), (128, 462), (196, 536), (232, 472)],
                [(452, 424), (548, 502), (476, 576), (448, 512)],
                body + [body[0]]]:
        for i in range(len(pts) - 1):
            c.line(s(pts[i][0]), s(pts[i][1]), s(pts[i + 1][0]),
                   s(pts[i + 1][1]), s(9), SHIRT_LINE)
    # Collar V, button placket, pocket.
    c.polygon([(s(300), s(388)), (s(378), s(406)), (s(338), s(462))],
              SHIRT_SHADE)
    c.line(s(300), s(388), s(338), s(462), s(8), SHIRT_LINE)
    c.line(s(378), s(406), s(338), s(462), s(8), SHIRT_LINE)
    c.line(s(338), s(462), s(348), s(678), s(6), SHIRT_LINE)
    for y in (500, 552, 604, 652):
        c.circle(s(340 + (y - 462) * 0.046), s(y), s(9), (240, 120, 60))
        c.circle(s(340 + (y - 462) * 0.046), s(y), s(4), INK)
    c.polygon([(s(386), s(520)), (s(440), s(532)), (s(442), s(588)),
               (s(388), s(576))], SHIRT_SHADE)
    c.line(s(386), s(520), s(440), s(532), s(6), SHIRT_LINE)
    # First wet spots blooming where the drops just landed.
    for (x, y, rx, ry) in [(268, 452, 34, 22), (398, 470, 28, 18),
                           (322, 560, 22, 15)]:
        c.ellipse(s(x), s(y), s(rx), s(ry), WET)
    # (Splash marks were tried and removed: at thumbnail size they read
    # as decoration. Fat drops + wet spots already say "first rain".)


def sock(c, x, y, color, stripe):
    """One bright sock hanging by its cuff from the line."""
    pts = [(x, y), (x + 44, y + 10), (x + 44, y + 96), (x + 78, y + 128),
           (x + 70, y + 168), (x + 6, y + 150), (x, y + 96)]
    c.polygon([(s(px), s(py)) for px, py in pts], color)
    c.polygon([(s(x), s(y)), (s(x + 44), s(y + 10)), (s(x + 44), s(y + 34)),
               (s(x), s(y + 24))], stripe)
    c.polygon([(s(x + 4), s(y + 128)), (s(x + 74), s(y + 146)),
               (s(x + 70), s(y + 168)), (s(x + 6), s(y + 150))], stripe)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        c.line(s(a[0]), s(a[1]), s(b[0]), s(b[1]), s(7), INK)


def draw_laundry(c):
    # Left pole + diagonal line running down toward the owner's hand.
    c.rect(s(52), s(300), s(26), s(600), POLE)
    c.line(s(28), s(348), s(102), s(348), s(16), POLE)
    c.circle(s(65), s(296), s(20), POLE)
    # Small striped towel at the far end, hung moments ago.
    c.polygon([(s(92), s(332)), (s(188), s(354)), (s(182), s(520)),
               (s(90), s(498))], (255, 214, 64))
    for i, col in enumerate([(238, 84, 70), (46, 180, 200), (238, 84, 70)]):
        yy = 392 + i * 44
        c.polygon([(s(91), s(yy)), (s(186), s(yy + 22)),
                   (s(185), s(yy + 42)), (s(91), s(yy + 20))], col)
    c.line(s(92), s(332), s(90), s(498), s(7), INK)
    c.line(s(188), s(354), s(182), s(520), s(7), INK)
    draw_shirt(c)
    # Bright socks marching toward the owner: freshly hung, in order.
    sock(c, 540, 438, (238, 64, 84), (255, 255, 255))
    sock(c, 626, 458, (46, 190, 200), (255, 214, 64))
    # The rope over everything, pins last so they grip visibly.
    c.line(s(65), s(318), s(714), s(472), s(8), ROPE)
    clothespin(c, 104, 326, 0.22)
    clothespin(c, 176, 344, 0.22)
    clothespin(c, 238, 358, 0.22)
    clothespin(c, 436, 406, 0.22)
    clothespin(c, 560, 434, 0.22)
    clothespin(c, 646, 454, 0.22)


def draw_basket(c):
    """Laundry basket below: proof the load only just went out."""
    for (x, y, rx, ry, col) in [(150, 812, 74, 34, (46, 190, 200)),
                                (248, 806, 70, 36, (255, 150, 190)),
                                (200, 788, 66, 32, (255, 255, 255))]:
        c.ellipse(s(x), s(y), s(rx), s(ry), col)
        c.outline_ellipse(s(x), s(y), s(rx), s(ry), s(6), INK)
    c.polygon([(s(84), s(828)), (s(330), s(828)), (s(302), s(972)),
               (s(112), s(972))], (196, 128, 64))
    c.rect(s(72), s(812), s(270), s(30), (160, 100, 48))
    for x in (140, 190, 240, 290):
        c.line(s(x), s(848), s(x - 12), s(962), s(9), (160, 100, 48))
    c.line(s(96), s(900), s(318), s(900), s(9), (160, 100, 48))
    # Fold lines on the basket clothes so they read as laundry, not eggs.
    c.line(s(150), s(788), s(252), s(788), s(7), SHIRT_LINE)
    c.line(s(120), s(812), s(196), s(812), s(7), (30, 140, 155))
    c.line(s(238), s(812), s(306), s(812), s(7), (225, 110, 155))
    # First small puddle forming under the shirt.
    c.ellipse(s(440), s(968), s(82), s(16), RAIN_LIGHT)
    c.outline_ellipse(s(440), s(968), s(48), s(9), s(5), RAIN)
    c.outline_ellipse(s(440), s(968), s(22), s(5), s(4), RAIN)


def draw_owner(c):
    """Big owner at right: pin still in hand, stare locked on the cloud."""
    # Body in a coral top, cropped by the frame edge.
    c.polygon([(s(712), s(1024)), (s(740), s(700)), (s(820), s(640)),
               (s(960), s(660)), (s(1024), s(740)), (s(1024), s(1024))],
              OWNER_TOP)
    c.polygon([(s(740), s(700)), (s(820), s(640)), (s(862), s(1024)),
               (s(712), s(1024))], OWNER_TOP_DARK)
    # Neck + ears + big head. (Arm drawn last, over the cheek edge, so
    # the hand and its clothespin stay visible against the sky.)
    c.rect(s(822), s(566), s(64), s(96), SKIN_SHADE)
    c.circle(s(700), s(452), s(34), SKIN)
    c.circle(s(1006), s(452), s(34), SKIN)
    c.ellipse(s(854), s(438), s(158), s(172), SKIN)
    # Hair cap with a bun, swept back so the face carries the joke.
    c.ellipse(s(862), s(330), s(162), s(104), HAIR)
    c.circle(s(986), s(300), s(52), HAIR)
    c.ellipse(s(854), s(452), s(146), s(158), SKIN)
    c.ellipse(s(862), s(318), s(150), s(74), HAIR)
    c.ellipse(s(854), s(378), s(140), s(66), SKIN)
    # Raised brows: the exact second of realization.
    c.line(s(726), s(408), s(796), s(386), s(15), INK)
    c.line(s(856), s(386), s(928), s(404), s(15), INK)
    # Wide eyes, pupils slid up-left toward the guilty cloud.
    for cx in (762, 892):
        c.ellipse(s(cx), s(452), s(40), s(46), (255, 255, 255))
        c.outline_ellipse(s(cx), s(452), s(40), s(46), s(7), INK)
        c.circle(s(cx - 16), s(434), s(17), INK)
        c.circle(s(cx - 21), s(428), s(6), (255, 255, 255))
    # Nose, flat stunned mouth, blush, one sweat drop.
    c.line(s(828), s(470), s(814), s(516), s(9), SKIN_SHADE)
    c.line(s(814), s(516), s(834), s(524), s(9), SKIN_SHADE)
    c.line(s(788), s(568), s(872), s(562), s(13), INK)
    c.ellipse(s(740), s(530), s(34), s(18), (255, 160, 150))
    c.ellipse(s(936), s(528), s(34), s(18), (255, 160, 150))
    # Raised arm, frozen mid-hang: the next clothespin never got used.
    c.line(s(800), s(720), s(700), s(580), s(66), OWNER_TOP)
    c.line(s(700), s(580), s(668), s(512), s(48), SKIN)
    c.circle(s(664), s(500), s(36), SKIN)
    c.outline_ellipse(s(664), s(500), s(36), s(36), s(6), INK)
    clothespin(c, 624, 426, -0.55)


def render():
    c = Canvas(CW, CH)
    draw_sky(c)
    draw_ground(c)
    draw_laundry(c)
    draw_basket(c)
    draw_owner(c)
    draw_guilty_cloud(c)
    draw_rain(c)
    return c


def downsample(c):
    """Box-downsample the 2x canvas to 1024x1024 RGB bytes."""
    src, sw = c.px, c.w
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for k in range(3):
                out[o + 3 * x + k] = (src[i0 + k] + src[i0 + 3 + k] +
                                      src[i1 + k] + src[i1 + 3 + k] + 2) // 4
    return bytes(out)


def png_bytes(rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample(render()))
    assert len(data) <= 1024 * 1024, len(data)
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    try:
        with open(out, "wb") as fh:
            fh.write(data)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)
    print(f"wrote {out}: {len(data)} bytes, 1024x1024")


if __name__ == "__main__":
    main()

