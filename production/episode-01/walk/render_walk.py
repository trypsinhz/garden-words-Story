#!/usr/bin/env python3
"""Render shot 1.01 (opening walk) from the refs. See README.md for usage.

The child is a cut-out rig: every part is a region of refs/kid.png (body) or
refs/kid-surprise.png (head). timeline.py supplies the pose for each frame.
"""
import argparse
import json
import random
import shutil
import subprocess
import sys
from math import atan2, cos, degrees, hypot, pi, sin
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features

import timeline as tl

HERE = Path(__file__).resolve().parent
REFS = HERE / "refs"
SS = 2                      # the rig is drawn at 2x, then reduced
K = tl.SCALE * SS           # ref px -> rig px
LOCAL_W, LOCAL_H = 300, 420  # child canvas, frame px
LOCAL_X, LOCAL_Y = 150, 390  # pelvis x / ground y inside that canvas
INK = (38, 24, 18)

BICUBIC, BILINEAR, LANCZOS = (Image.Resampling.BICUBIC, Image.Resampling.BILINEAR,
                              Image.Resampling.LANCZOS)
AFFINE, MESH = Image.Transform.AFFINE, Image.Transform.MESH

# --- Cut regions -----------------------------------------------------------
# Coordinates are ref pixels. Tune them here; check with --parts.
# kid.png
TORSO = [(168, 276), (182, 268), (250, 266), (266, 262), (286, 286), (306, 297), (319, 330),
         (319, 400), (307, 465), (317, 540), (324, 582), (308, 607), (262, 617), (207, 607),
         (150, 617), (112, 607), (97, 582), (104, 540), (115, 465), (111, 400), (111, 330),
         (127, 295), (150, 283)]
TORSO_X, PELVIS_Y = 212, 592
NECK = (212, 276)
SHOULDERS = {"near": (116, 338), "far": (306, 338)}
HAND_ZONES = [(84, 460, 156, 540), (256, 460, 340, 540)]   # hands resting on the hips
DENIM_TILE = (166, 460, 194, 540)                          # clean belt + denim to cover them
LEG = [(205, 552), (322, 540), (337, 620), (368, 712), (368, 745), (396, 800), (402, 838),
       (415, 843), (415, 880), (370, 893), (330, 903), (284, 903), (277, 850), (260, 800),
       (244, 770), (248, 740), (214, 640), (207, 608)]
BOOT = [(306, 895), (318, 880), (388, 876), (398, 920), (442, 950), (463, 985), (463, 1023),
        (380, 1023), (303, 995), (303, 960)]
BOOT_ANKLE = (350, 905)
SHOULDER, ELBOW, HAND = (112, 335), (52, 428), (122, 500)
SLEEVE = [(128, 288), (100, 295), (60, 324), (20, 360), (0, 394), (0, 425), (40, 442),
          (95, 451), (108, 430), (112, 400), (126, 372), (140, 350), (144, 320)]
FOREARM = [(10, 413), (50, 430), (90, 440), (101, 467), (130, 465), (156, 477), (157, 502),
           (141, 536), (105, 537), (68, 517), (28, 467), (10, 437)]
# kid-surprise.png
HEAD = [(60, 105), (88, 140), (112, 165), (134, 176), (150, 178), (158, 196), (164, 222),
        (178, 246), (198, 262), (222, 273), (256, 274), (282, 262), (296, 254), (306, 264),
        (330, 262), (356, 248), (385, 258), (430, 245), (460, 215), (456, 175), (406, 105),
        (391, 40), (340, 0), (200, 0), (60, 30)]
CHIN = (245, 270)
MOUTH = (213, 219, 249, 259)
EYES = [(176, 158, 225, 211), (245, 160, 301, 216)]
FACE_SKIN = (232, 168, 242, 180)


# --- Masks -----------------------------------------------------------------
def polygon(size, points):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return mask


def disc(size, centre, r):
    mask = Image.new("L", size, 0)
    x, y = centre
    ImageDraw.Draw(mask).ellipse((x - r, y - r, x + r, y + r), fill=255)
    return mask


def half_plane(size, point, direction):
    """Everything on the side of `point` that `direction` points to."""
    (x, y), (dx, dy) = point, direction
    n = 2000 / hypot(dx, dy)
    dx, dy = dx * n, dy * n
    return polygon(size, [(x - dy, y + dx), (x + dy, y - dx),
                          (x + dy + dx, y - dx + dy), (x - dy + dx, y + dx + dy)])


def exceeds(a, b, margin):
    """255 where channel a is more than `margin` above channel b."""
    return ImageChops.subtract(a, b).point(lambda v: 255 if v > margin else 0)


def cut(src, mask):
    out = src.copy()
    mask = mask.filter(ImageFilter.GaussianBlur(0.7))
    out.putalpha(ImageChops.multiply(src.getchannel("A"), mask))
    return out


def mean_colour(src, box):
    return src.convert("RGB").crop(box).resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))


# --- Rig parts ---------------------------------------------------------------
class Part:
    """A cut region prescaled to rig size that still speaks ref coordinates."""

    def __init__(self, src):
        x0, y0, x1, y1 = src.getchannel("A").getbbox()
        self.ox, self.oy = x0 - 8, y0 - 8
        crop = src.crop((self.ox, self.oy, x1 + 8, y1 + 8))
        self.im = crop.resize((round(crop.width * K), round(crop.height * K)), LANCZOS)

    def _with(self, im):
        part = object.__new__(Part)
        part.ox, part.oy, part.im = self.ox, self.oy, im
        return part

    def shaded(self, f):
        r, g, b, a = self.im.split()
        dark = [c.point(lambda v: int(v * f)) for c in (r, g, b)]
        return self._with(Image.merge("RGBA", (*dark, a)))

    def turned(self, centre, radius, shift):
        """Fake yaw: slide the middle sideways while the silhouette stays put."""
        w, h = self.im.size

        def source(x):
            u = (x / K + self.ox - centre) / radius
            return x - (shift * K * (1 - u * u) if abs(u) < 1 else 0)

        mesh = []
        for x0 in range(0, w, 6):
            x1 = min(w, x0 + 6)
            a, b = source(x0), source(x1)
            mesh.append(((x0, 0, x1, h), (a, 0, a, h, b, h, b, 0)))
        return self._with(self.im.transform((w, h), MESH, mesh, BILINEAR))

    def place(self, size, pivot, at, angle=0.0, sx=1.0, sy=1.0):
        """Draw so ref point `pivot` lands on `at`, scaled, then turned clockwise."""
        c, s = cos(angle * pi / 180), sin(angle * pi / 180)
        a, b, d, e = c / sx, s / sx, -s / sy, c / sy
        px, py = (pivot[0] - self.ox) * K, (pivot[1] - self.oy) * K
        return self.im.transform(size, AFFINE, (a, b, px - a * at[0] - b * at[1],
                                                d, e, py - d * at[0] - e * at[1]), BICUBIC)

    def bone(self, size, joint, end, at, towards):
        """Draw with ref segment joint->end lying along at->towards."""
        rest = atan2(end[1] - joint[1], end[0] - joint[0])
        want = atan2(towards[1] - at[1], towards[0] - at[0])
        return self.place(size, joint, at, degrees(want - rest))


def outline_of(layer):
    ink = Image.new("RGBA", layer.size, INK + (0,))
    ink.putalpha(layer.getchannel("A").filter(ImageFilter.MaxFilter(5)))
    return ink


def outlined(layer):
    ink = outline_of(layer)
    ink.alpha_composite(layer)
    return ink


def build_torso(kid):
    """Trunk without arms; the hands on the hips are replaced by nearby denim."""
    r, _, b, _ = kid.split()
    patched = kid.copy()
    skin = exceeds(r, b, 40)
    tile = kid.crop(DENIM_TILE)
    mirrored = tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    for box in HAND_ZONES:
        width, height = box[2] - box[0], box[3] - box[1]
        strip = Image.new("RGBA", (width, height))
        for i, x in enumerate(range(0, width, tile.width)):
            strip.paste(mirrored if i % 2 else tile, (x, 0))
        cover = skin.crop(box).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1))
        patched.paste(strip, box[:2], cover)
    return Part(cut(patched, polygon(kid.size, TORSO)))


def build_leg(kid):
    size = kid.size
    leg = polygon(size, LEG)
    down = (tl.KNEE[0] - tl.HIP[0], tl.KNEE[1] - tl.HIP[1])
    shin = (tl.ANKLE[0] - tl.KNEE[0], tl.ANKLE[1] - tl.KNEE[1])
    knee = disc(size, tl.KNEE, 53)     # shared round cap keeps the bent knee closed
    top = ImageChops.lighter(half_plane(size, tl.HIP, down), disc(size, tl.HIP, 56))
    bottom = ImageChops.lighter(half_plane(size, tl.KNEE, (-down[0], -down[1])), knee)
    thigh_mask = ImageChops.multiply(leg, ImageChops.multiply(top, bottom))
    shin_mask = ImageChops.multiply(leg, ImageChops.lighter(half_plane(size, tl.KNEE, shin), knee))

    r, _, b, _ = kid.split()
    boot_mask = ImageChops.subtract(polygon(size, BOOT), exceeds(b, r, 6))  # drop the grey cuff
    boot = Image.new("RGBA", size)
    x, y = BOOT_ANKLE
    ImageDraw.Draw(boot).ellipse((x - 28, y - 33, x + 28, y + 23), fill=(104, 62, 36, 255))
    boot.alpha_composite(cut(kid, boot_mask))
    return {"thigh": Part(cut(kid, thigh_mask)), "shin": Part(cut(kid, shin_mask)),
            "boot": Part(boot)}


def build_arm(kid):
    size = kid.size
    r, g, b, _ = kid.split()
    denim = exceeds(b, r, 5)
    sleeve = ImageChops.lighter(polygon(size, SLEEVE), disc(size, SHOULDER, 32))
    for unwanted in (denim, exceeds(r, g, 45)):          # overalls strap, bare forearm
        sleeve = ImageChops.subtract(sleeve, unwanted)
    fore = polygon(size, FOREARM)
    for unwanted in (denim, exceeds(g, r, 4)):           # hip denim, green cuff
        fore = ImageChops.subtract(fore, unwanted)
    clean = ImageFilter.MedianFilter(5)                  # drop specks left by the colour keys
    forearm = Image.new("RGBA", size)
    x, y = ELBOW
    ImageDraw.Draw(forearm).ellipse((x - 29, y - 29, x + 29, y + 29),
                                    fill=mean_colour(kid, (45, 455, 56, 466)) + (255,))
    forearm.alpha_composite(cut(kid, fore.filter(clean)))
    return {"upper": Part(cut(kid, sleeve.filter(clean))), "fore": Part(forearm)}


def build_heads(src):
    """Head sprites by (mouth, blink). Only mouth and eyelids are retouched."""
    skin = mean_colour(src, FACE_SKIN)
    x0, y0, x1, y1 = MOUTH
    closed = src.copy()
    pixels, left, right = closed.load(), skin, skin
    for y in range(y0, y1):      # bridge the open mouth with the cheeks on either side
        a, b = pixels[x0, y][:3], pixels[x1, y][:3]
        left, right = (a if a[0] > 190 else left), (b if b[0] > 190 else right)
        for x in range(x0 + 1, x1):
            u = (x - x0) / (x1 - x0)
            pixels[x, y] = tuple(round(p + (q - p) * u) for p, q in zip(left, right)) + (255,)
    small = closed.copy()
    ImageDraw.Draw(small).ellipse((222, 231, 239, 248), fill=(112, 40, 34), outline=INK, width=3)
    ImageDraw.Draw(closed).line([(221, 243), (227, 240), (236, 240), (242, 243)],
                                fill=(92, 44, 32), width=4, joint="curve")

    heads, region = {}, polygon(src.size, HEAD)
    for mouth, im in (("open", src), ("small", small), ("closed", closed)):
        for blink in (False, True):
            face = im.copy()
            if blink:
                draw = ImageDraw.Draw(face)
                for ex0, ey0, ex1, ey1 in EYES:
                    draw.ellipse((ex0, ey0, ex1, ey1), fill=skin + (255,))
                    draw.arc((ex0 + 3, ey0 + 8, ex1 - 3, ey1 - 8), 20, 160, fill=INK, width=6)
            heads[mouth, blink] = Part(cut(face, region))
    return heads


class Child:
    def __init__(self):
        kid = Image.open(REFS / "kid.png").convert("RGBA")
        self.torso = build_torso(kid)
        leg, arm = build_leg(kid), build_arm(kid)
        far = 0.78                                   # far limbs sit in shade
        self.legs = {"near": leg, "far": {k: p.shaded(far) for k, p in leg.items()}}
        self.arms = {"near": arm, "far": {k: p.shaded(far) for k, p in arm.items()}}
        self.heads = build_heads(Image.open(REFS / "kid-surprise.png").convert("RGBA"))

    def draw(self, pose):
        """Return (graded RGBA image, frame position)."""
        size = (LOCAL_W * SS, LOCAL_H * SS)
        left = round(pose.pelvis[0]) - LOCAL_X
        top = round(tl.ground(pose.pelvis[0])) - LOCAL_Y

        def local(p):
            return (p[0] - left) * SS, (p[1] - top) * SS

        pelvis = local(pose.pelvis)
        wide = 1 - 0.175 * abs(pose.torso_yaw)       # shoulders narrow as the body turns
        tall = 1 + 0.006 * pose.breath - 0.0016 * pose.droop

        def on_torso(p, dy=0.0):
            x, y = tl.rotate((p[0] - TORSO_X) * K * wide, (p[1] - PELVIS_Y) * K * tall,
                             pose.torso_lean)
            return pelvis[0] + x, pelvis[1] + y + dy * SS

        def arm(side):
            upper, bend = pose.arms[side]
            parts, shoulder = self.arms[side], on_torso(SHOULDERS[side], pose.droop)
            reach = K * hypot(ELBOW[0] - SHOULDER[0], ELBOW[1] - SHOULDER[1])
            a, f = (v * pi / 180 for v in (upper, upper + bend))
            elbow = shoulder[0] + reach * sin(a), shoulder[1] + reach * cos(a)
            hand = elbow[0] + 100 * sin(f), elbow[1] + 100 * cos(f)
            layer = parts["fore"].bone(size, ELBOW, HAND, elbow, hand)
            layer.alpha_composite(parts["upper"].bone(size, SHOULDER, ELBOW, shoulder, elbow))
            return outlined(layer)

        def leg(side):
            parts, joints = self.legs[side], pose.legs[side]
            hip, knee, ankle = local(joints.hip), local(joints.knee), local(joints.foot.ankle)
            layer = parts["boot"].place(size, BOOT_ANKLE, ankle, joints.foot.pitch)
            layer.alpha_composite(parts["shin"].bone(size, tl.KNEE, tl.ANKLE, knee, ankle))
            layer.alpha_composite(parts["thigh"].bone(size, tl.HIP, tl.KNEE, hip, knee))
            return outlined(layer)

        torso = self.torso.turned(TORSO_X, 108, 15 * pose.torso_yaw).place(
            size, (TORSO_X, PELVIS_Y), pelvis, pose.torso_lean, wide, tall)

        # The head art looks slightly screen-left. It is mirrored for screen-right,
        # and warped so both versions meet facing the camera at yaw 0 (eyes shut).
        amount, side = abs(pose.head_yaw), 1 if pose.head_yaw >= 0 else -1
        nx, ny = on_torso(NECK, pose.droop * 0.7 + pose.head_dip + 1)
        head = self.heads[pose.mouth, pose.blink].turned(CHIN[0], 120, 10 - 36 * amount).place(
            size, CHIN, (nx + 1.5 * SS * pose.head_yaw, ny),
            pose.torso_lean * 0.4 + pose.head_tilt + side * 6 * (1 - amount), sx=-side)

        out = arm("far")
        for layer in (outline_of(torso), leg("far"), leg("near"), torso, arm("near"),
                      outlined(head)):
            out.alpha_composite(layer)
        return grade(out.reduce(SS)), (left, top)


def grade(im):
    """Pull the bright daytime art toward the valley's cool dusk."""
    r, g, b, a = im.split()
    r, g, b = (c.point(lambda v, f=f: int(v * f + 4)) for c, f in ((r, .82), (g, .85), (b, .89)))
    return Image.merge("RGBA", (r, g, b, a))


# --- Set: fog, sign, shadow, caption -------------------------------------------
class Fog:
    COLOUR = (178, 193, 201)

    def __init__(self, seed, top, height, opacity, speed, across):
        rng = random.Random(seed)
        self.top, self.speed, width = top, speed, tl.WIDTH + 120

        def octave(cols, rows):
            small = Image.frombytes("L", (cols, rows), rng.randbytes(cols * rows))
            return small.resize((width, height), BICUBIC)

        noise = Image.blend(octave(11, 4), octave(26, 7), 0.4)
        self.noise = noise.point(lambda v: int(tl.clamp((v - 70) / 130) * 255))
        # The static envelope keeps fog off foreground plants and the big tree.
        row = bytes(int(255 * opacity * tl.keyed(x, across)) for x in range(tl.WIDTH))
        col = bytes(int(255 * sin(pi * (y + .5) / height) ** 1.3) for y in range(height))
        size = (tl.WIDTH, height)
        self.envelope = ImageChops.multiply(Image.frombytes("L", (tl.WIDTH, 1), row).resize(size),
                                            Image.frombytes("L", (1, height), col).resize(size))

    def draw(self, frame, t):
        drift = 60 + self.speed * (t - tl.DURATION / 2)
        mask = self.noise.transform(self.envelope.size, AFFINE, (1, 0, drift, 0, 1, 0), BILINEAR)
        mask = ImageChops.multiply(mask, self.envelope)
        frame.paste(self.COLOUR, (0, self.top, tl.WIDTH, self.top + mask.height), mask)


LETTERS = {   # stroke lettering on a unit cell, so no Latin font is needed
    "G": [[(1, .2), (.72, 0), (.28, 0), (0, .28), (0, .72), (.28, 1), (.75, 1), (1, .8),
           (1, .54), (.6, .54)]],
    "A": [[(0, 1), (.5, 0), (1, 1)], [(.2, .66), (.8, .66)]],
    "R": [[(0, 1), (0, 0), (.7, 0), (1, .22), (.7, .5), (0, .5)], [(.5, .5), (1, 1)]],
    "D": [[(0, 0), (0, 1), (.6, 1), (1, .7), (1, .3), (.6, 0), (0, 0)]],
    "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.8, .5)]],
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
}
SIGN_FOOT, SIGN_AT = (108, 184), (925, 580)     # post base in sign art / in frame


def build_sign():
    """Small weathered board with a snapped right end, on a leaning post."""
    s, rng = 4, random.Random(101)
    size = (200 * s, 200 * s)

    def up(points):
        return [(x * s, y * s) for x, y in points]

    ink = (44, 37, 31, 255)
    post, board = Image.new("RGBA", size), Image.new("RGBA", size)
    draw = ImageDraw.Draw(post)
    shape = [(101, 44), (107, 41), (113, 46), (115, 186), (101, 186)]
    draw.polygon(up(shape), fill=(88, 74, 59, 255))
    draw.line(up(shape + shape[:1]), fill=ink, width=5, joint="curve")
    draw.line(up([(107, 100), (109, 182)]), fill=(64, 53, 43, 255), width=4)

    draw = ImageDraw.Draw(board)
    shape = [(22, 54), (60, 52), (150, 51), (163, 49), (157, 58), (170, 66), (159, 74),
             (165, 83), (152, 99), (90, 101), (30, 102), (23, 92), (26, 78), (20, 70)]
    draw.polygon(up(shape), fill=(128, 107, 82, 255))
    for _ in range(26):
        x, y = rng.uniform(28, 120), rng.uniform(56, 97)
        end = min(150, x + rng.uniform(12, 50))
        draw.line(up([(x, y), (end, y + rng.uniform(-1, 1))]), width=3,
                  fill=rng.choice([(108, 89, 68, 255), (143, 121, 94, 255), (97, 80, 62, 255)]))
    draw.line(up([(152, 99), (143, 88), (146, 81), (136, 72)]), fill=ink, width=4)   # crack
    draw.line(up(shape + shape[:1]), fill=ink, width=6, joint="curve")
    for i, letter in enumerate("GARDEN"):
        x, y = 33 + i * 19.5, 64 + rng.uniform(-1, 1)
        for stroke in LETTERS[letter]:
            draw.line(up([(x + 13.5 * u, y + 25 * v) for u, v in stroke]),
                      fill=(56, 43, 33, 255), width=11, joint="curve")
    for _ in range(16):      # worn paint
        x, y = rng.uniform(34, 140), rng.uniform(64, 90)
        draw.line(up([(x, y), (x + rng.uniform(4, 10), y + .5)]), fill=(122, 102, 78, 255), width=3)
    for x in (104, 110):     # nails
        draw.ellipse((x * s - 5, 57 * s - 5, x * s + 5, 57 * s + 5), fill=(52, 48, 46, 255))

    post.alpha_composite(board.rotate(4, BICUBIC, center=(96 * s, 76 * s)))
    post = post.rotate(-2, BICUBIC, center=(SIGN_FOOT[0] * s, SIGN_FOOT[1] * s))
    draw = ImageDraw.Draw(post)
    draw.polygon(up([(128, 184), (152, 178), (156, 182), (133, 189)]), fill=(104, 87, 67, 255))
    draw.line(up([(128, 184), (152, 178), (156, 182), (133, 189), (128, 184)]), fill=ink, width=4)
    for _ in range(46):      # grass over the base and the fallen splinter
        x = rng.uniform(84, 162)
        tip = (x + rng.uniform(-6, 6), 189 - rng.uniform(7, 19))
        draw.line(up([(x, 192), tip]), width=rng.choice([4, 6]),
                  fill=rng.choice([(66, 88, 60, 255), (82, 104, 68, 255), (54, 76, 56, 255)]))
    return post.reduce(s)


def draw_shadow(frame, pose):
    width, height = 220, 70
    left, top = round(pose.pelvis[0]) - width // 2, round(tl.ground(pose.pelvis[0])) - height // 2
    mask = Image.new("L", (width, height), 0)

    def blob(x, y, rx, ry, strength):
        spot = Image.new("L", mask.size, 0)
        x, y = x - left, y - top
        ImageDraw.Draw(spot).ellipse((x - rx, y - ry, x + rx, y + ry), fill=int(strength))
        return ImageChops.lighter(mask, spot)

    mask = blob(pose.pelvis[0] + 4, tl.ground(pose.pelvis[0]) + 1, 50, 9, 80)
    for leg in pose.legs.values():
        rise = max(0.0, leg.foot.ground - tl.ANKLE_H - leg.foot.ankle[1])
        mask = blob(leg.foot.x + 10, leg.foot.ground + 3, 25, 6, 150 * (1 - min(.7, rise / 22)))
    frame.paste((16, 22, 20), (left, top, left + width, top + height),
                mask.filter(ImageFilter.GaussianBlur(3)))


THAI_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf",
    "/usr/share/fonts/opentype/tlwg/Loma-Bold.otf",
    "/usr/share/fonts/truetype/tlwg/Loma-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Thonburi.ttc",
    "/System/Library/Fonts/Thonburi.ttc",
    "/System/Library/Fonts/Supplemental/Ayuthaya.ttf",
    "C:/Windows/Fonts/LeelawUI.ttf",
    "C:/Windows/Fonts/tahoma.ttf",
]


def build_caption(font_path):
    path = font_path or next((p for p in THAI_FONTS if Path(p).exists()), None)
    if not path:
        sys.exit("--caption needs a Thai font: pass --font /path/to/NotoSansThai-Bold.ttf")
    raqm = features.check("raqm")
    if not raqm:
        print("note: Pillow has no Raqm; check the Thai tone marks in the caption", file=sys.stderr)
    engine = ImageFont.Layout.RAQM if raqm else ImageFont.Layout.BASIC
    font = ImageFont.truetype(str(path), 36, layout_engine=engine)
    layer = Image.new("RGBA", (tl.WIDTH, tl.HEIGHT))
    draw = ImageDraw.Draw(layer)
    runs = [(tl.CAPTION, font)]
    if (tl.CAPTION.endswith("?")
            and bytes(font.getmask("?")) == bytes(font.getmask("\u0378"))):
        try:
            punctuation = ImageFont.truetype("DejaVuSans-Bold.ttf", 36)
        except OSError:
            punctuation = ImageFont.truetype(str(path), 36)
        runs = [(tl.CAPTION[:-1], font), ("?", punctuation)]
    x = (tl.WIDTH - sum(draw.textlength(text, font=face) for text, face in runs)) / 2
    for text, face in runs:
        draw.text((x, 676), text, font=face, anchor="ls",
                  fill=(250, 248, 238, 255), stroke_width=3,
                  stroke_fill=(20, 26, 24, 255))
        x += draw.textlength(text, font=face)
    return layer


class Shot:
    def __init__(self, caption=None):
        valley = Image.open(REFS / "valley.jpg").convert("RGB")
        if valley.size != (tl.WIDTH, tl.HEIGHT):
            sys.exit(f"valley.jpg must be {tl.WIDTH}x{tl.HEIGHT}, got {valley.size}")
        self.valley, self.sign, self.child, self.caption = valley, build_sign(), Child(), caption
        self.fogs = [
            Fog(7, 215, 150, .34, 5, [(280, 0), (440, 1), (1040, 1), (1180, 0)]),    # hills
            Fog(11, 385, 130, .42, -8, [(300, 0), (520, 1), (960, 1), (1070, 0)]),   # behind sign
        ]

    def frame(self, n):
        t = n / tl.FPS
        pose = tl.pose_at(t)
        frame = self.valley.copy()
        for fog in self.fogs:
            fog.draw(frame, t)
        at = (SIGN_AT[0] - SIGN_FOOT[0], SIGN_AT[1] - SIGN_FOOT[1])
        frame.paste(self.sign, at, self.sign)
        draw_shadow(frame, pose)
        child, at = self.child.draw(pose)
        frame.paste(child, at, child)
        if self.caption and tl.CAPTION_START <= t < tl.CAPTION_END:
            fade = tl.clamp(min(t - tl.CAPTION_START + 1 / tl.FPS, tl.CAPTION_END - t) / 0.15)
            alpha = self.caption.getchannel("A").point(lambda v: int(v * fade))
            frame.paste(self.caption, (0, 0), alpha)
        return frame


# --- Output --------------------------------------------------------------------
def find_ffmpeg(given):
    if given:
        return given
    found = shutil.which("ffmpeg")
    if not found:
        try:
            import imageio_ffmpeg
            found = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            sys.exit("ffmpeg not found: install it, pass --ffmpeg, or use --frames DIR")
    return found


def encode(shot, out, ffmpeg):
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{tl.WIDTH}x{tl.HEIGHT}", "-r", str(tl.FPS), "-i", "-", "-an",
           "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p",
           "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-colorspace", "bt709",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-movflags", "+faststart", str(out)]
    process = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for n in range(tl.FRAMES):
            process.stdin.write(shot.frame(n).tobytes())
            if n % tl.FPS == 0:
                print(f"frame {n}/{tl.FRAMES}", file=sys.stderr)
        process.stdin.close()
    except BrokenPipeError:
        pass                     # ffmpeg already printed why it stopped
    if process.wait():
        sys.exit("ffmpeg failed")


def verify(path, ffmpeg):
    """Fail unless the file is silent 1280x720, 24 fps, 144 frames, 6.000 s."""
    sibling = Path(ffmpeg).with_name("ffprobe")
    probe = str(sibling) if sibling.exists() else shutil.which("ffprobe")
    if not probe:
        print("ffprobe not found: output NOT verified", file=sys.stderr)
        return
    info = json.loads(subprocess.check_output(
        [probe, "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json",
         str(path)]))
    streams = info["streams"]
    v = streams[0]
    got = (len(streams), v["codec_type"], v["width"], v["height"], v["avg_frame_rate"],
           int(v["nb_read_frames"]), round(float(info["format"]["duration"]), 3))
    want = (1, "video", tl.WIDTH, tl.HEIGHT, f"{tl.FPS}/1", tl.FRAMES, float(tl.DURATION))
    if got != want:
        sys.exit(f"output check failed: got {got}, want {want}")
    print(f"verified {path}: {got}")


def contact_sheet(shot):
    """Every sixth frame (0.25 s), left to right."""
    cell, sheet = (480, 270), Image.new("RGB", (480 * 4, 270 * 6))
    for i, n in enumerate(range(0, tl.FRAMES, 6)):
        small = shot.frame(n).resize(cell, LANCZOS)
        ImageDraw.Draw(small).text((8, 6), f"{n / tl.FPS:.2f}s  f{n}", fill=(255, 255, 255))
        sheet.paste(small, (i % 4 * cell[0], i // 4 * cell[1]))
    return sheet


def parts_sheet(child):
    """Cut lines over the refs, then each finished part, on magenta."""
    sheet = Image.new("RGB", (1500, 1700), (200, 0, 200))
    outlines = {"kid.png": (TORSO, LEG, BOOT, SLEEVE, FOREARM), "kid-surprise.png": (HEAD,)}
    x = 10
    for name, shapes in outlines.items():
        ref = Image.open(REFS / name).convert("RGBA")
        draw = ImageDraw.Draw(ref)
        for shape, colour in zip(shapes, ("red", "cyan", "yellow", "white", "orange")):
            draw.line(shape + shape[:1], fill=colour, width=2)
        if name == "kid-surprise.png":
            for box in EYES + [MOUTH]:
                draw.rectangle(box, outline="cyan")
        sheet.paste(ref, (x, 10), ref)
        x += ref.width + 20
    parts = [child.torso, *child.legs["near"].values(), *child.arms["near"].values()]
    x = 10
    for part in parts:
        sheet.paste(part.im, (x, 1050), part.im)
        x += part.im.width + 10
    x = 10
    for head in child.heads.values():
        small = head.im.resize((240, round(head.im.height * 240 / head.im.width)), LANCZOS)
        sheet.paste(small, (x, 1400), small)
        x += 248
    return sheet


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE / "out" / "shot-1-01-walk.mp4")
    ap.add_argument("--caption", action="store_true", help="burn in the Thai line from 3.75 s")
    ap.add_argument("--font", help="Thai font file for --caption")
    ap.add_argument("--ffmpeg", help="ffmpeg binary (default: PATH, then imageio-ffmpeg)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--still", type=float, metavar="SEC", help="write one PNG frame to --out")
    mode.add_argument("--sheet", action="store_true", help="write a 24-frame contact sheet to --out")
    mode.add_argument("--parts", action="store_true", help="write the rig parts sheet to --out")
    mode.add_argument("--frames", type=Path, metavar="DIR", help="write 144 PNGs, no ffmpeg needed")
    args = ap.parse_args()

    picture = args.still is not None or args.sheet or args.parts
    if picture and args.out.suffix.lower() != ".png":
        name = "parts" if args.parts else "sheet" if args.sheet else f"still-{args.still:.2f}"
        args.out = args.out.with_name(name + ".png")
    video = not picture and not args.frames
    ffmpeg = find_ffmpeg(args.ffmpeg) if video else None
    shot = Shot(build_caption(args.font) if args.caption else None)

    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        for n in range(tl.FRAMES):
            shot.frame(n).save(args.frames / f"{n:04d}.png")
        print(args.frames)
    elif picture:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        if args.parts:
            image = parts_sheet(shot.child)
        elif args.sheet:
            image = contact_sheet(shot)
        else:
            image = shot.frame(min(tl.FRAMES - 1, max(0, round(args.still * tl.FPS))))
        image.save(args.out)
        print(args.out)
    else:
        encode(shot, args.out, ffmpeg)
        verify(args.out, ffmpeg)


if __name__ == "__main__":
    main()
