#!/usr/bin/env python3
"""Render the 8-second Shadow Farmer action test. See README.md for usage.

The kid is walk/render_walk.py's rig, drawn at each camera's zoom so close shots stay
sharp. The Shadow Farmer is a second cut-out rig made from refs/shadow.png.
"""
import argparse
import random
from contextlib import contextmanager
from dataclasses import replace
from math import cos, floor, hypot, pi, radians, sin
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import action as ac              # also puts ../walk on the import path
import render_walk as rw
import timeline as tl

HERE = Path(__file__).resolve().parent
W, H = tl.WIDTH, tl.HEIGHT
GOLD, PALE_GOLD, GHOST = (255, 196, 84), (255, 240, 190), (134, 154, 188)
EYE_LIGHT, DIRT, CRUMB = (214, 232, 255), (156, 132, 102), (74, 56, 40)

# --- Cut regions, refs/shadow.png pixels. Check with --parts. ------------------------
HEAD = [(222, 0), (340, 0), (345, 45), (455, 45), (460, 100), (532, 110), (532, 165), (480, 220),
        (412, 215), (405, 258), (350, 328), (318, 328), (268, 285), (240, 245), (172, 236),
        (172, 165), (235, 120), (240, 75)]
TORSO = [(245, 240), (420, 212), (480, 243), (512, 300), (500, 380), (478, 470), (470, 540),
         (472, 600), (525, 640), (440, 690), (340, 655), (300, 690), (186, 650), (185, 590),
         (215, 480), (212, 380), (205, 300)]
SLEEVE = [(478, 245), (525, 262), (562, 330), (602, 420), (614, 455), (608, 535), (572, 597),
          (548, 565), (482, 512), (478, 480), (500, 430), (490, 370), (478, 300)]
THIGH = [(188, 585), (330, 595), (352, 680), (362, 770), (358, 815), (190, 815), (182, 760),
         (176, 690)]
SHIN = [(186, 730), (360, 730), (362, 800), (350, 872), (340, 912), (238, 912), (232, 862),
        (188, 852)]
BOOT = [(240, 850), (340, 850), (352, 960), (345, 982), (270, 994), (183, 992), (178, 955),
        (200, 935), (245, 925)]
FORK = [(0, 30), (170, 30), (171, 235), (125, 240), (122, 358), (150, 362), (152, 402),
        (145, 450), (127, 470), (183, 997), (146, 1000), (90, 460), (72, 400), (80, 362),
        (92, 358), (80, 240), (0, 225)]
FIST, EYES = (110, 410), [(292, 187), (342, 174)]
CLAW_ELBOW, CLAW_WRIST = (120, 60), (120, 190)      # drawn forearm, its own small canvas

# Raised open hand and bare forearm in walk/refs/kid-surprise.png.
OPEN_HAND = [(78, 186), (100, 176), (128, 172), (146, 181), (155, 200), (160, 224), (170, 245),
             (168, 260), (138, 282), (112, 284), (102, 325), (80, 365), (18, 365), (14, 318),
             (45, 270), (78, 238)]
OPEN_ELBOW, OPEN_PALM = (45, 335), (118, 232)


@contextmanager
def rig_scale(ref_scale, zoom=1.0):
    """Point the walk rig's module-level scale at this camera, then put it back."""
    names = ("K", "LOCAL_W", "LOCAL_H", "LOCAL_X", "LOCAL_Y")
    saved = [getattr(rw, n) for n in names]
    values = (ref_scale, *(round(v * zoom) for v in (440, 420, 220, 390)))
    try:
        for name, value in zip(names, values):
            setattr(rw, name, value)
        yield
    finally:
        for name, value in zip(names, saved):
            setattr(rw, name, value)


class Camera:
    def __init__(self, zoom, cx=W / 2, cy=H / 2):
        self.zoom, self.x0, self.y0 = zoom, cx - W / 2 / zoom, cy - H / 2 / zoom

    def at(self, p):
        return (p[0] - self.x0) * self.zoom, (p[1] - self.y0) * self.zoom

    def view(self, plate):
        if self.zoom == 1:
            return plate
        k = 1 / self.zoom
        return plate.transform((W, H), rw.AFFINE, (k, 0, self.x0, 0, k, self.y0), rw.BICUBIC)


# --- Kid -------------------------------------------------------------------------------
def build_open_hand(kid_size):
    """Open hand re-posed onto kid.png's ELBOW->HAND line, so the walk rig can swing it."""
    src = Image.open(rw.REFS / "kid-surprise.png").convert("RGBA")
    r, g, _, _ = src.split()
    skin = ImageChops.subtract(rw.polygon(src.size, OPEN_HAND), rw.exceeds(g, r, 4))
    art = Image.new("RGBA", src.size)
    x, y = OPEN_ELBOW
    ImageDraw.Draw(art).ellipse((x - 27, y - 27, x + 27, y + 27),
                                fill=rw.mean_colour(src, rw.FACE_SKIN) + (255,))
    art.alpha_composite(rw.cut(src, skin.filter(ImageFilter.MedianFilter(5))))
    turn = (rw.atan2(rw.HAND[1] - rw.ELBOW[1], rw.HAND[0] - rw.ELBOW[0])
            - rw.atan2(OPEN_PALM[1] - y, OPEN_PALM[0] - x))
    c, s = cos(turn), sin(turn)
    ex, ey = rw.ELBOW
    return rw.Part(art.transform(kid_size, rw.AFFINE, (c, s, x - c * ex - s * ey,
                                                       -s, c, y + s * ex - c * ey), rw.BICUBIC))


class Kid:
    def __init__(self, zoom):
        self.zoom = zoom
        with rig_scale(tl.SCALE * rw.SS * zoom, zoom):
            self.rig = rw.Child()
            size = Image.open(rw.REFS / "kid.png").size
            self.fore = {False: self.rig.arms["far"]["fore"],
                         True: build_open_hand(size).shaded(0.9)}

    def draw(self, frame, pose, cam, open_hand):
        # Child.draw works in 1x frame pixels: hand it the pose already zoomed, parked at
        # the walk's stopping place, then paste the result where the camera sees it.
        # The lower foot anchors the canvas so neither boot is cropped mid-step.
        z = self.zoom
        origin = pose.pelvis[0], max(leg.foot.ground for leg in pose.legs.values())
        sx, sy = cam.at(origin)
        fx, fy = sx - floor(sx), sy - floor(sy)

        def move(p):
            return (tl.STOP_X + fx + (p[0] - origin[0]) * z,
                    tl.GROUND_Y + fy + (p[1] - origin[1]) * z)

        legs = {side: tl.Leg(move(leg.hip), move(leg.knee),
                             replace(leg.foot, ankle=move(leg.foot.ankle)))
                for side, leg in pose.legs.items()}
        moved = replace(pose, pelvis=move(pose.pelvis), legs=legs, head_dip=pose.head_dip * z)
        self.rig.arms["far"]["fore"] = self.fore[open_hand]
        with rig_scale(tl.SCALE * rw.SS * z, z):
            image, (left, top) = self.rig.draw(moved)
        at = floor(sx) + left - round(tl.STOP_X), floor(sy) + top - round(tl.GROUND_Y)
        frame.paste(image, at, image)


# --- Shadow Farmer -----------------------------------------------------------------------
def build_claw(with_hand):
    """The ref hides its free hand in a pocket, so the ghostly forearm is drawn."""
    im = Image.new("RGBA", (240, 340))
    draw = ImageDraw.Draw(im)
    shapes = [[(92, 46), (148, 46), (143, 120), (139, 186), (101, 186), (97, 120)]]
    if with_hand:
        shapes += [[(98, 176), (142, 176), (150, 212), (138, 236), (102, 236), (92, 212)],
                   [(93, 205), (110, 226), (92, 268), (84, 312), (78, 262)],
                   [(106, 226), (122, 230), (116, 280), (108, 326), (102, 276)],
                   [(120, 230), (137, 226), (140, 274), (136, 318), (126, 276)],
                   [(134, 224), (150, 206), (160, 250), (164, 292), (148, 260)],
                   [(100, 180), (98, 212), (70, 232), (44, 262), (62, 218)]]
    for shape in shapes:
        draw.line(shape + shape[:1], fill=(118, 138, 170, 255), width=5, joint="curve")
    for shape in shapes:
        draw.polygon(shape, fill=(56, 69, 95, 255))
    return rw.Part(im.filter(ImageFilter.GaussianBlur(0.8)))


class Farmer:
    def __init__(self, zoom):
        self.zoom, self.k = zoom, ac.S_SCALE * zoom
        ref = Image.open(HERE / "refs" / "shadow.png").convert("RGBA")
        with rig_scale(self.k):
            def part(points):
                return rw.Part(rw.cut(ref, rw.polygon(ref.size, points)))

            leg = {"thigh": part(THIGH), "shin": part(SHIN), "boot": part(BOOT)}
            self.legs = {"near": leg, "far": {n: p.shaded(.78) for n, p in leg.items()}}
            self.torso, self.head, self.fork = part(TORSO), part(HEAD), part(FORK)
            self.sleeve, self.claw, self.wrist = part(SLEEVE), build_claw(True), build_claw(False)

    def layer(self, pose, cam, dark=0.0):
        """Return (RGBA image, frame position, eye positions in the frame)."""
        with rig_scale(self.k):                      # Part.place reads the module scale
            return self._layer(pose, cam, dark)

    def _layer(self, pose, cam, dark):
        z, k = self.zoom, self.k
        size = round(680 * z), round(600 * z)
        ox, oy = cam.at((pose.pelvis[0], pose.ground))
        left, top = floor(ox - 360 * z), floor(oy - 530 * z)

        def local(p):
            x, y = cam.at(p)
            return x - left, y - top

        pelvis, narrow = local(pose.pelvis), ac.S_NARROW

        def on_torso(p):
            x, y = tl.rotate((p[0] - ac.S_PELVIS[0]) * k * narrow, (p[1] - ac.S_PELVIS[1]) * k,
                             pose.lean)
            return pelvis[0] + x, pelvis[1] + y

        def arm(side, fore):
            upper, bend = pose.arms[side]
            a, f = radians(upper), radians(upper + bend)
            shoulder = on_torso(ac.S_SHOULDERS[side])
            reach = k * hypot(ac.S_ELBOW[0] - ac.S_SHOULDER[0], ac.S_ELBOW[1] - ac.S_SHOULDER[1])
            elbow = shoulder[0] + reach * sin(a), shoulder[1] + reach * cos(a)
            wrist = elbow[0] + 130 * k * sin(f), elbow[1] + 130 * k * cos(f)
            im = fore.bone(size, CLAW_ELBOW, CLAW_WRIST, elbow, wrist)
            if side == "fork":
                im.alpha_composite(self.fork.place(size, FIST, wrist, pose.fork))
            im.alpha_composite(self.sleeve.bone(size, ac.S_SHOULDER, ac.S_ELBOW, shoulder, elbow))
            return im

        def leg(side):
            parts, joints = self.legs[side], pose.legs[side]
            hip, knee, ankle = local(joints.hip), local(joints.knee), local(joints.foot.ankle)
            im = parts["boot"].place(size, ac.S_ANKLE, ankle, joints.foot.pitch)
            im.alpha_composite(parts["shin"].bone(size, ac.S_KNEE, ac.S_ANKLE, knee, ankle))
            im.alpha_composite(parts["thigh"].bone(size, ac.S_HIP, ac.S_KNEE, hip, knee))
            return im

        neck, tilt = on_torso(ac.S_NECK), pose.lean * 0.4 + pose.head
        out = arm("fork", self.wrist)
        for im in (leg("far"), leg("near"),
                   self.torso.place(size, ac.S_PELVIS, pelvis, pose.lean, narrow),
                   self.head.place(size, ac.S_CHIN, neck, tilt), arm("claw", self.claw)):
            out.alpha_composite(im)

        eyes = []
        for ex, ey in EYES:
            x, y = tl.rotate((ex - ac.S_CHIN[0]) * k, (ey - ac.S_CHIN[1]) * k, tilt)
            eyes.append((left + neck[0] + x, top + neck[1] + y))

        # Feet thin out into the ground mist; the staff's end fades below it.
        fade = [(-70 * z, 1), (0, .55), (26 * z, 0)]
        column = bytes(int(255 * tl.keyed(y + top - oy, fade)) for y in range(size[1]))
        r, g, b, a = out.split()
        a = ImageChops.multiply(a, Image.frombytes("L", (1, size[1]), column).resize(size))
        r, g, b = (c.point(lambda v: int(v * (1 - dark))) for c in (r, g, b))
        return Image.merge("RGBA", (r, g, b, a)), (left, top), eyes


# --- Light and atmosphere -------------------------------------------------------------------
FALLOFF = Image.radial_gradient("L")      # 0 in the middle, 255 at the rim


def glow(frame, centre, radius, colour, strength):
    r = round(radius)
    if r < 1 or strength <= 0:
        return
    disc = FALLOFF.resize((2 * r, 2 * r)).point(
        lambda v: int(255 * min(1.0, strength) * (1 - v / 255) ** 2))
    frame.paste(colour, (round(centre[0]) - r, round(centre[1]) - r), disc)


def scaled(mask, factor):
    return mask.point(lambda v: int(v * factor))


def fog_mask(fog, t, strength):
    """rw.Fog as a whole-plate mask, so the camera can crop it like the valley."""
    drift = 60 + fog.speed * (t - ac.DURATION / 2)
    band = fog.noise.transform(fog.envelope.size, rw.AFFINE, (1, 0, drift, 0, 1, 0), rw.BILINEAR)
    plate = Image.new("L", (W, H), 0)
    plate.paste(scaled(ImageChops.multiply(band, fog.envelope), strength), (0, fog.top))
    return plate


def contact(frame, cam, pose):
    """Soft ground contact under the kid, tightest beneath planted feet."""
    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)

    def blob(x, y, rx, ry, strength):
        (x0, y0), (x1, y1) = cam.at((x - rx, y - ry)), cam.at((x + rx, y + ry))
        draw.ellipse((x0, y0, x1, y1), fill=strength)

    feet = [leg.foot for leg in pose.legs.values()]
    blob(pose.pelvis[0], sum(f.ground for f in feet) / 2, 54, 10, 70)
    for f in feet:
        blob(f.x + 9, f.ground + 2, 25, 6, 140 if f.planted else 60)
    frame.paste((16, 22, 20), (0, 0), mask.filter(ImageFilter.GaussianBlur(3 * cam.zoom)))


def smoke(frame, cam, t, alpha):
    """Wisps shed over the last 0.7 s: they rise when it stands and stream when it rushes."""
    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)
    for k in range(14, 0, -1):
        age = k * .05
        then = ac.shadow_pose(max(0.0, t - age))
        for j, height in enumerate((40, 130, 220, 300)):
            x, y = cam.at((then.pelvis[0] + 22 + 16 * sin(5 * (t - age) + 2.1 * j) + 30 * age,
                           then.ground - height - 60 * age))
            r = (26 + 24 * age) * cam.zoom
            draw.ellipse((x - r, y - r, x + r, y + r), fill=int(120 * (1 - age / .75)))
    blurred = mask.filter(ImageFilter.GaussianBlur(9 * cam.zoom))
    frame.paste((98, 114, 146), (0, 0), scaled(blurred, alpha))


SPARKS = [(random.Random(i).uniform(0, 2 * pi), random.Random(i + 99).uniform(.5, 1),
           random.Random(i + 199).random()) for i in range(30)]


def dust(frame, cam, t):
    """Dirt puffs and a few hopping crumbs from each hard foot plant."""
    mask, crumbs = Image.new("L", (W, H), 0), []
    draw = ImageDraw.Draw(mask)
    for (land, _, x, y), way, size in ac.DUST:
        u = (t - land) / ac.DUST_LIFE
        if not 0 <= u < 1:
            continue
        out = 1 - (1 - u) ** 2                             # bursts, then hangs
        for i, (angle, speed, lift) in enumerate(SPARKS[:18]):
            side = (55 * cos(angle) + 30 * way) * speed * size
            if i % 3:
                px, py = cam.at((x + side * out, y - 34 * lift * out * size))
                r = (6 + 16 * u) * speed * size * cam.zoom
                draw.ellipse((px - r, py - r, px + r, py + r), fill=int(150 * (1 - u)))
            else:
                hop = 170 * u * (1 - u) * speed * size
                crumbs.append((cam.at((x + 1.3 * side * u, y - hop)), 2.2 * (1 - u) * cam.zoom))
    if not crumbs:
        return
    frame.paste(DIRT, (0, 0), mask.filter(ImageFilter.GaussianBlur(4 * cam.zoom)))
    draw = ImageDraw.Draw(frame)
    for (px, py), r in crumbs:
        draw.ellipse((px - r, py - r, px + r, py + r), fill=CRUMB)


def swipe(frame, cam, t):
    """Pale streak behind the claw, so the miss reads at full speed."""
    tips = [cam.at(ac.shadow_claw(ac.shadow_pose(t - k / 48))) for k in range(6)]
    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)
    for k in reversed(range(5)):
        draw.line((tips[k], tips[k + 1]), fill=170 - 32 * k, width=round((10 - 1.6 * k) * cam.zoom))
    frame.paste(EYE_LIGHT, (0, 0), mask.filter(ImageFilter.GaussianBlur(2 * cam.zoom)))


def magic(frame, cam, light, t, level):
    """A small point that grows with level, drifting motes, and one ring from the flash."""
    z, at = cam.zoom, cam.at(light)
    glow(frame, at, 150 * z, GOLD, .42 * level)
    glow(frame, at, 40 * z * (.25 + .75 * level), PALE_GOLD, 2.5 * level)
    draw = ImageDraw.Draw(frame)
    for angle, speed, offset in SPARKS:
        life = (t * .9 * speed + offset) % 1
        reach = (14 + 110 * life * speed) * z
        x, y = at[0] + reach * cos(angle), at[1] + reach * sin(angle) - 26 * life * z
        r = 2.6 * z * level * (1 - life)
        if r > .6:
            draw.ellipse((x - r, y - r, x + r, y + r), fill=PALE_GOLD)
    age = t - ac.BURST
    if 0 <= age < .5:
        arrival = ac.HIT - ac.BURST
        target = ac.shadow_pose(ac.HIT).pelvis
        contact_radius = hypot(target[0] - 45 - light[0], target[1] - 130 - light[1])
        radius = 12 + (contact_radius - 12) * min(age / arrival, 1)
        radius += max(0, age - arrival) * 650
        r, width = radius * z, max(2, round(11 * z * (1 - age / .5)))
        ring = Image.new("L", (W, H), 0)
        ImageDraw.Draw(ring).ellipse((at[0] - r, at[1] - r, at[0] + r, at[1] + r),
                                     outline=int(210 * (1 - age / .5)), width=width)
        frame.paste(PALE_GOLD, (0, 0), ring.filter(ImageFilter.GaussianBlur(4 * z)))


def speed_lines(frame, t):
    """Sparse edge streaks leave the characters' silhouettes and planted feet clear."""
    envelope = tl.ease((t - ac.SIDE) / .12) * (1 - tl.ease((t - 3.34) / .23))
    if envelope <= 0:
        return
    mask = Image.new("L", (W, H))
    draw = ImageDraw.Draw(mask)
    for i, y in enumerate((34, 64, 117, 155, 563, 613, 653, 691)):
        x = W - ((i * 117 + (t - ac.SIDE) * 360) % 350)
        draw.line((x, y, x - 80 - (i % 3) * 40, y - 12),
                  fill=round(envelope * (65 + (i % 3) * 19)), width=2 + i % 3)
    frame.paste((215, 235, 250), (0, 0), mask)


def impact_accent(frame, cam, t):
    age = (t - ac.HIT) * ac.FPS
    if not 0 <= age < 5:
        return
    farmer = ac.shadow_pose(t)
    x, y = cam.at((farmer.pelvis[0] - 45, farmer.pelvis[1] - 130))
    stroke = Image.new("L", (W, H))
    draw = ImageDraw.Draw(stroke)
    opacity = round(240 * (1 - age / 5))
    for i, angle in enumerate((-.78, -.38, .04, .38, .85)):
        near = 13 + age * 7
        far = near + (42 if i % 2 else 65)
        dx, dy = cos(angle), sin(angle)
        draw.line((x + near * dx, y + near * dy, x + far * dx, y + far * dy),
                  fill=opacity, width=3 if i % 2 else 5)
    frame.paste(PALE_GOLD, (0, 0), stroke)


# --- Shot ----------------------------------------------------------------------------------
class Setup:
    """One locked camera with rigs cut at its zoom."""

    def __init__(self, *view):
        self.cam = Camera(*view)
        self.kid, self.farmer = Kid(self.cam.zoom), Farmer(self.cam.zoom)


class Action:
    def __init__(self):
        self.valley = Image.open(rw.REFS / "valley.jpg").convert("RGB")
        self.wide = Setup(1.0)
        self.reaction = Setup(2.65, 448, 371)
        self.threat = Setup(2.35, 950, 377)
        self.side = Setup(1.2, 660, 420)
        self.regroup = Setup(1.62, 525, 429)
        self.close = Setup(2.27, 410, 441)
        self.shots = ((0, self.wide), (ac.REACTION, self.reaction), (ac.THREAT, self.threat),
                      (ac.SIDE, self.side), (ac.REGROUP, self.regroup),
                      (ac.CLOSE, self.close), (ac.WIDE, self.wide))
        self.back_fog = [rw.Fog(7, 215, 150, .34, 5, [(280, 0), (440, 1), (1040, 1), (1180, 0)]),
                         rw.Fog(11, 385, 130, .42, -8, [(300, 0), (520, 1), (1100, 1), (1279, 0)])]
        self.bank = rw.Fog(23, 130, 540, .98, -9, [(620, 0), (800, 1), (1279, 1)])
        self.mist = rw.Fog(31, 550, 140, .55, 10, [(380, 0), (560, 1), (1279, 1)])

    def setup_at(self, t):
        return next(setup for start, setup in reversed(self.shots) if t >= start)

    def frame(self, n):
        t = n / ac.FPS
        setup = self.setup_at(t)
        cam = setup.cam
        near_view = setup in (self.close, self.reaction)
        threat_view = setup is self.threat
        plate = self.valley.copy()
        for fog in self.back_fog:
            plate.paste(fog.COLOUR, (0, 0), fog_mask(fog, t, 1))
        frame = cam.view(plate)
        level = tl.keyed(t, ac.LIGHT)
        kid = ac.kid_pose(t)
        palm = ac.kid_hand(kid)
        light = palm[0] + 24, palm[1] - 5       # floats just ahead, so the hand stays readable

        if threat_view:
            frame = Image.blend(frame, Image.new("RGB", (W, H), (19, 35, 54)), .43)
        if setup is self.side:
            speed_lines(frame, t)
        eyes = [] if setup is self.reaction else self.draw_farmer(
            frame, setup, t, level, silhouette=threat_view)
        if near_view:                       # the shadow and valley fall out of focus
            frame = frame.filter(ImageFilter.GaussianBlur(5))
            if setup is self.close:
                frame = Image.blend(frame, Image.new("RGB", (W, H), (17, 24, 35)), .38)
        fog = ImageChops.lighter(fog_mask(self.bank, t, tl.keyed(t, ac.FRONT_FOG)),
                                 fog_mask(self.mist, t, 1))
        frame.paste(rw.Fog.COLOUR, (0, 0), cam.view(fog))
        for eye in eyes:
            glow(frame, eye, 11 * cam.zoom, EYE_LIGHT, tl.keyed(t, ac.EYE_GLINT))

        contact(frame, cam, kid)
        glow(frame, cam.at(light), 330 * cam.zoom, GOLD, .5 * level)
        if not threat_view:
            setup.kid.draw(frame, kid, cam, open_hand=t >= ac.CLOSE)  # hand art swaps on the cut
        dust(frame, cam, t)
        if level > 0:
            magic(frame, cam, light, t, level)
            impact_accent(frame, cam, t)
        if threat_view:
            # Overscan before a short Dutch angle so all four corners stay filled.
            margin_x, margin_y = 112, 63
            frame = frame.rotate(-5, resample=rw.BICUBIC).crop(
                (margin_x, margin_y, W - margin_x, H - margin_y)).resize((W, H), rw.BICUBIC)
        flash = tl.keyed(t, ac.FLASH)
        return Image.blend(frame, Image.new("RGB", (W, H), PALE_GOLD), flash) if flash else frame

    def draw_farmer(self, frame, setup, t, level, silhouette=False):
        """Draw the shadow and return its eye positions in the frame."""
        cam, farmer, pose = setup.cam, setup.farmer, ac.shadow_pose(t)
        if pose.alpha <= 0:
            return []
        smoke(frame, cam, t, pose.alpha)
        trail = tl.clamp((ac.shadow_speed(t) - 120) / 250)
        for back, strength in ((.125, .16), (.0625, .3)):      # re-posed echoes, not copies
            if trail > 0:
                ghost, at, _ = farmer.layer(ac.shadow_pose(t - back), cam)
                frame.paste(GHOST, at, scaled(ghost.getchannel("A"), strength * trail))
        hit = tl.ease((t - ac.HIT) / .15)
        image, at, eyes = farmer.layer(pose, cam, dark=.58 if silhouette else .55 * hit)
        alpha = image.getchannel("A")
        frame.paste(image, at, scaled(alpha, pose.alpha))
        if level > 0:                                          # golden rim on the kid's side
            edge = max(2, round((3 + 4 * hit) * cam.zoom))
            rim = ImageChops.subtract(alpha, ImageChops.offset(alpha, edge, 0))
            frame.paste(GOLD, at, scaled(rim, level * (.35 + .6 * hit) * pose.alpha))
        for eye in eyes:
            glow(frame, eye, 15 * cam.zoom, EYE_LIGHT, .9 * pose.alpha * (1 - .5 * hit))
        if ac.SWIPE[0] <= t < ac.SWIPE[1]:
            swipe(frame, cam, t)
        return eyes


# --- Output ----------------------------------------------------------------------------------
def contact_sheet(shot):
    """Every sixth frame (0.25 s), left to right."""
    cell, sheet = (320, 180), Image.new("RGB", (320 * 4, 180 * 8))
    for i, n in enumerate(range(0, ac.FRAMES, 6)):
        small = shot.frame(n).resize(cell, rw.LANCZOS)
        ImageDraw.Draw(small).text((6, 4), f"{n / ac.FPS:.2f}s  f{n}", fill=(255, 255, 255))
        sheet.paste(small, (i % 4 * cell[0], i // 4 * cell[1]))
    return sheet


def parts_sheet():
    """Cut lines over the two refs, then the finished shadow parts and open hand."""
    sheet = Image.new("RGB", (1240, 1560), (200, 0, 200))
    x = 10
    for path, shapes in ((HERE / "refs" / "shadow.png", (HEAD, TORSO, SLEEVE, THIGH, SHIN, BOOT, FORK)),
                         (rw.REFS / "kid-surprise.png", (OPEN_HAND,))):
        ref = Image.open(path).convert("RGBA")
        for shape, colour in zip(shapes, ("red", "cyan", "yellow", "white", "orange", "lime", "pink")):
            ImageDraw.Draw(ref).line(shape + shape[:1], fill=colour, width=2)
        sheet.paste(ref, (x, 10), ref)
        x += ref.width + 20
    farmer, kid = Farmer(1.0), Kid(1.0)
    x = 10
    for part in (farmer.head, farmer.torso, farmer.sleeve, farmer.claw, *farmer.legs["near"].values(),
                 farmer.fork, kid.fore[True]):
        sheet.paste(part.im, (x, 1060), part.im)
        x += part.im.width + 10
    return sheet


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, help="output file (default: out/ beside this script)")
    ap.add_argument("--ffmpeg", help="ffmpeg binary (default: PATH, then imageio-ffmpeg)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--still", type=float, metavar="SEC", help="write one PNG frame")
    mode.add_argument("--sheet", action="store_true", help="write a 32-frame contact sheet PNG")
    mode.add_argument("--parts", action="store_true", help="write the cut-line and parts PNG")
    mode.add_argument("--frames", type=Path, metavar="DIR", help="write 192 PNGs, no ffmpeg needed")
    args = ap.parse_args()

    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        shot = Action()
        for n in range(ac.FRAMES):
            shot.frame(n).save(args.frames / f"{n:04d}.png")
        return
    if args.still is None and not args.sheet and not args.parts:
        ffmpeg = rw.find_ffmpeg(args.ffmpeg)
        out = args.out or HERE / "out" / "shadow-action.mp4"
        tl.FRAMES, tl.DURATION = ac.FRAMES, ac.DURATION    # rw.encode and rw.verify read these
        rw.encode(Action(), out, ffmpeg)
        rw.verify(out, ffmpeg)
        return
    if args.parts:
        name, image = "parts", parts_sheet()
    elif args.sheet:
        name, image = "sheet", contact_sheet(Action())
    else:
        n = min(ac.FRAMES - 1, max(0, round(args.still * ac.FPS)))
        name, image = f"still-{args.still:.2f}", Action().frame(n)
    out = args.out or HERE / "out" / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    print(out)


if __name__ == "__main__":
    main()
