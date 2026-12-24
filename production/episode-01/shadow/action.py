"""Acting and leg mechanics for the Shadow Farmer test. Pure maths: no Pillow, no ffmpeg.

Conventions come from walk/timeline.py: x right, y down, positive angles turn clockwise
on screen. Arms are (upper arm angle, elbow bend) from hanging straight down, positive
toward screen right. The kid stays screen left and faces right; the shadow stays screen
right and faces left.
"""
import sys
from dataclasses import dataclass
from math import acos, cos, hypot, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "walk"))
import timeline as tl  # noqa: E402

FPS, DURATION = tl.FPS, 8
FRAMES = FPS * DURATION
REACTION, THREAT, SIDE, REGROUP, CLOSE, WIDE = (f / FPS for f in (42, 54, 65, 100, 120, 153))
BURST, HIT = 6.25, 154 / FPS             # flash; its ring reaches the shadow just after the cut


@dataclass(frozen=True)
class Body:
    facing: int      # +1 looks screen right, -1 screen left
    thigh: float
    shin: float
    ankle_h: float
    ball: float      # foot pivots, px from the ankle toward the toes
    heel: float
    step: float      # how high a swinging foot is carried, px
    hips: dict       # leg -> hip offset from the pelvis

    @property
    def reach(self):
        return 0.995 * (self.thigh + self.shin)


KID = Body(1, tl.THIGH, tl.SHIN, tl.ANKLE_H, tl.BALL, tl.HEEL, 15,
           {leg: spec["hip"] for leg, spec in tl.LEGS.items()})

# Shadow joints in refs/shadow.png. Both legs use the screen-left leg, whose boot faces
# left; both sleeves use the free (screen-right) arm.
S_SCALE = 0.40                                    # shadow.png px -> frame px
S_PELVIS, S_NECK, S_CHIN = (345, 600), (330, 262), (330, 270)
S_HIP, S_KNEE, S_ANKLE, S_SOLE_Y = (268, 630), (272, 765), (290, 915), 992
S_SHOULDER, S_ELBOW = (505, 285), (558, 475)      # sleeve art
S_SHOULDERS = {"fork": (225, 300), "claw": (490, 292)}
S_NARROW = 0.88                                   # torso squeeze toward a side view
SHADOW = Body(-1, S_SCALE * hypot(4, 135), S_SCALE * hypot(18, 150),
              S_SCALE * (S_SOLE_Y - S_ANKLE[1]), 30, -14, 20,
              {"near": (-14.0, 1.0), "far": (14.0, -1.0)})

# Foot plants: (land, lift, x, ground y). Between plants the foot swings.
KID_PLANTS = {
    "near": [(-9, 2.88, 423, 648), (3.16, 99, 305, 688)],     # leads the side-step
    "far": [(-9, 3.20, 457, 640), (3.50, 99, 385, 680)],      # follows and plants
}


def shadow_ground(x):
    return 640 - 0.094 * (x - 560)


SHADOW_PLANTS = {leg: [(a, b, x, shadow_ground(x) + lane) for a, b, x in plants]
                 for leg, lane, plants in (
    ("near", 4, [(-9, .85, 1005), (1.20, 2.80, 945), (2.96, 3.13, 778), (3.26, 6.69, 610),
                 (6.97, 99, 765)]),
    ("far", -4, [(-9, 1.40, 970), (1.76, 2.91, 905), (3.08, 3.26, 705), (3.44, 3.95, 530),
                 (4.25, 6.47, 560), (6.69, 7.03, 690), (7.29, 99, 735)]))}

# Dirt kicked up as a foot lands: (plant, drift direction, size)
DUST_LIFE = 0.55
DUST = [(KID_PLANTS["near"][1], -1, .6), (KID_PLANTS["far"][1], -1, 1.0),       # side-step, landing
        (SHADOW_PLANTS["far"][3], -1, .8),                                     # brakes from the rush
        (SHADOW_PLANTS["far"][5], 1, .7), (SHADOW_PLANTS["near"][4], 1, .9)]   # staggers back

# --- Kid acting ------------------------------------------------------------------
# idle | hears step, turns 1.22-1.5 | crouch 2.78 | side-step 2.88 | leans clear 3.46 |
# lands 3.5, absorbs 3.63 | raises trembling hand 5.05-5.5 | flash 6.25
KID_X = [(0, 440), (1.5, 441), (1.85, 434), (2.25, 438), (2.78, 448), (3.18, 378), (3.53, 340),
         (3.80, 347), (5.2, 343), (6.2, 341), (6.36, 349), (8, 346)]
KID_GROUND = [(0, 644), (2.88, 644), (3.43, 684)]
KID_STAND = [(0, 100), (1.5, 100), (1.75, 94), (2.2, 96), (2.78, 66), (3.23, 62), (3.63, 54),
             (4.18, 86), (4.9, 89), (5.3, 85), (6.2, 86), (6.34, 93), (8, 94)]
KID_LEAN = [(0, 0), (1.5, 0), (1.8, -6), (2.25, 0), (2.78, 14), (3.18, -11), (3.46, -17),
            (3.54, -16), (3.80, 6), (4.28, 3), (4.9, 1), (5.3, -5), (6.21, -8), (6.30, 8),
            (6.7, 4), (8, 1)]
KID_HEAD_YAW = [(0, -.7), (1.22, -.7), (1.5, .9)]
KID_TORSO_YAW = [(0, -.2), (1.35, -.2), (1.75, .85)]
KID_HEAD_TILT = [(0, -4), (.7, -7), (1.2, -4), (1.55, 2), (2.78, -8), (3.28, 6), (3.5, 3),
                 (3.68, 4), (4.35, -2), (6.2, -3), (6.3, 2), (8, -2)]
KID_ARMS = {
    "near": ([(0, 4), (1.5, 4), (1.8, -14), (2.25, 0), (2.78, -48), (3.13, -78), (3.53, -64),
              (3.95, -30), (4.9, -25), (5.6, -40), (6.21, -36), (6.3, -52), (8, -30)],
             [(0, 14), (1.5, 14), (2.25, 32), (2.78, 45), (3.13, 28), (3.58, 40), (4.25, 55),
              (8, 42)]),
    "far": ([(0, 6), (1.5, 6), (1.8, 32), (2.25, 28), (2.78, 55), (3.13, 96), (3.36, 44), (3.54, 44),
             (3.75, 34), (4.1, 40), (4.9, 42), (5.05, 30), (5.5, 100), (6.1, 97), (6.21, 94),
             (6.27, 112), (8, 104)],
            [(0, 12), (1.5, 12), (1.8, 62), (2.78, 75), (3.13, 28), (3.36, 95), (3.54, 95),
             (3.75, 42), (4.1, 85), (4.9, 82), (5.05, 95), (5.5, 38), (6.1, 42), (6.21, 46),
             (6.27, 26), (8, 32)]),
}
KID_TREMBLE = [(5.3, 0), (5.7, .5), (6.2, 1.1), (6.25, 0)]      # raised arm, degrees at 7 Hz
KID_MOUTH = [(0, "closed"), (1.5, "small"), (2.95, "open"), (3.9, "small"), (5.6, "closed"),
             (6.25, "open"), (7.3, "small")]
KID_BLINKS = [(.4, .5), (3.6, 3.7), (5.25, 5.35), (7.6, 7.7)]

# --- Shadow acting -----------------------------------------------------------------
# still in fog | stir .8 | steps 1.2, 1.76 | coil, held 2.5-2.66 | rush | swipe misses 3.46 |
# gather 4.3 | recoil 6.42
SHADOW_X = [(0, 987), (.8, 985), (1.9, 915), (2.1, 915), (2.46, 950), (2.66, 954), (3.06, 770),
            (3.38, 600), (3.58, 565), (4.2, 590), (6.42, 588), (6.72, 668), (7.17, 735), (8, 752)]
SHADOW_STAND = [(0, 94), (.85, 94), (1.15, 100), (2.1, 100), (2.5, 79), (2.66, 77), (2.86, 92),
                (3.34, 88), (3.58, 76), (4.3, 99), (6.42, 100), (6.62, 84), (7.07, 92), (8, 86)]
SHADOW_LEAN = [(0, 0), (2.1, 0), (2.5, 13), (2.66, 14), (2.88, -22), (3.42, -28), (3.72, -18),
               (4.3, -4), (6.42, -7), (6.62, 24), (7.1, 15), (8, 10)]
SHADOW_HEAD = [(0, 9), (.8, 9), (1.05, -2), (2.1, 0), (2.55, 7), (2.88, -5), (3.5, 4), (4.3, 0),
               (6.42, 0), (6.6, 22), (8, 12)]
SHADOW_ARMS = {
    "claw": ([(0, 8), (.8, 8), (1.0, -10), (1.25, 6), (2.0, 8), (2.5, 66), (2.66, 70), (2.95, 24),
              (3.2, 20), (3.44, -78), (3.62, -116), (3.8, -100), (4.15, -30), (4.3, -22), (4.82, -57), (5.12, -42),
              (6.42, -35), (6.58, -128), (7.17, -112), (8, -95)],
             [(0, -18), (.8, -18), (1.0, -48), (1.25, -20), (2.0, -18), (2.5, -70), (3.2, -75),
              (3.44, -4), (3.62, -6), (3.8, -50), (4.15, -95), (4.5, -60), (6.42, -70),
              (6.58, -35), (7.17, -70), (8, -80)]),
    "fork": ([(0, -25), (2.1, -25), (2.5, 10), (2.66, 12), (2.92, -50), (3.48, -40), (3.74, -5),
              (4.3, -25), (6.42, -25), (6.62, 35), (7.17, 15), (8, 5)],
             [(0, -115), (6.42, -115), (6.62, -140), (8, -130)]),
}
SHADOW_FORK = [(0, 0), (2.1, 0), (2.5, 13), (2.66, 14), (2.92, -14), (3.58, -20), (4.3, -2),
               (6.42, 0), (6.64, 28), (7.17, 18), (8, 14)]      # carried upright, trailing the body
SHADOW_ALPHA = [(.2, 0), (.7, .55), (1.15, .62), (1.7, .9), (2.0, .95), (7.1, .95), (8, .15)]
EYE_GLINT = [(.7, 0), (.9, .8), (1.9, .4), (2.6, .8), (3.6, 0)]      # eyes showing through the fog
SWIPE = 3.25, 3.65                                                  # claw leaves a pale streak
FRONT_FOG = [(0, 1), (.2, 1), (.75, .62), (1.15, .55), (1.9, .32), (7.0, .32), (8, .95)]
# A point that swells, dips like a held breath, then flashes once.
LIGHT = [(5.4, 0), (5.6, .14), (5.95, .3), (6.12, .2), (6.21, .2), (BURST, 1), (6.5, 1), (7.4, .55),
         (8, .3)]
FLASH = [(6.21, 0), (BURST, .14), (WIDE, .07), (6.6, 0)]      # whole-frame wash; faint, so faces read


def ankle_at(body, x, y, pitch):
    """Ankle position with the ball (pitch > 0) or heel (pitch < 0) held on the ground."""
    pivot = (body.ball if pitch > 0 else body.heel) * body.facing
    dx, dy = tl.rotate(-pivot, -body.ankle_h, pitch * body.facing)
    return x + pivot + dx, y + dy


def foot_at(body, plants, t):
    for i, (land, lift, x, y) in enumerate(plants):
        if land <= t <= lift:
            pitch = 0.0
            if t - land < 0.08:
                pitch = tl.STRIKE * (1 - tl.ease((t - land) / 0.08))
            elif lift - t < 0.12:
                pitch = tl.TOE_OFF * tl.ease(1 - (lift - t) / 0.12)
            return tl.Foot(ankle_at(body, x, y, pitch), pitch * body.facing, True, x, y)
        if i + 1 < len(plants) and lift < t < plants[i + 1][0]:
            land1, _, x1, y1 = plants[i + 1]
            u = (t - lift) / (land1 - lift)
            e = tl.ease(u)
            ax, ay = ankle_at(body, x, y, tl.TOE_OFF)
            bx, by = ankle_at(body, x1, y1, tl.STRIKE)
            pitch = tl.TOE_OFF + (tl.STRIKE - tl.TOE_OFF) * e
            ankle = ax + (bx - ax) * e, ay + (by - ay) * e - body.step * sin(pi * u)
            return tl.Foot(ankle, pitch * body.facing, False, x + (x1 - x) * e, y + (y1 - y) * e)
    raise ValueError(f"no foot data at t={t}")


def knee_at(body, hip, ankle):
    """Two-bone IK, bending the knee toward the way the body faces."""
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    d = hypot(dx, dy)
    ux, uy, f = dx / d, dy / d, body.facing
    a = acos(tl.clamp((body.thigh**2 + d**2 - body.shin**2) / (2 * body.thigh * d), -1, 1))
    return (hip[0] + body.thigh * (ux * cos(a) + f * uy * sin(a)),
            hip[1] + body.thigh * (uy * cos(a) - f * ux * sin(a)))


def stance(body, plants, t, x, ground, stand):
    """Pelvis and legs: as tall as `stand`, but low enough for both feet to reach."""
    feet = {leg: foot_at(body, spec, t) for leg, spec in plants.items()}
    y = ground - body.ankle_h - stand
    for leg, foot in feet.items():
        hx, hy = body.hips[leg]
        across = foot.ankle[0] - x - hx
        y = max(y, foot.ankle[1] - sqrt(max(0.0, body.reach**2 - across**2)) - hy)
    legs = {}
    for leg, foot in feet.items():
        hip = x + body.hips[leg][0], y + body.hips[leg][1]
        legs[leg] = tl.Leg(hip, knee_at(body, hip, foot.ankle), foot)
    return (x, y), legs


def arm_pose(keys, t):
    return tuple(tl.keyed(t, k) for k in keys)


def kid_pose(t):
    """A walk Pose, so walk/render_walk.py's Child can draw it unchanged."""
    breath = sin(2 * pi * t / 2.6)
    pelvis, legs = stance(KID, KID_PLANTS, t, tl.smooth(t, KID_X), tl.keyed(t, KID_GROUND),
                          tl.keyed(t, KID_STAND) + 0.8 * breath)
    yaw = tl.keyed(t, KID_HEAD_YAW)
    arms = {side: arm_pose(keys, t) for side, keys in KID_ARMS.items()}
    shake = tl.keyed(t, KID_TREMBLE) * sin(2 * pi * 7 * t)
    arms["far"] = tuple(angle + shake for angle in arms["far"])
    return tl.Pose(
        t=t, pelvis=pelvis, legs=legs, torso_yaw=tl.keyed(t, KID_TORSO_YAW),
        torso_lean=tl.keyed(t, KID_LEAN), breath=breath, droop=0.0, head_yaw=yaw,
        head_tilt=tl.keyed(t, KID_HEAD_TILT), head_dip=2.5 * (1 - min(1.0, abs(yaw) / 0.6)),
        arms=arms,
        mouth=[m for start, m in KID_MOUTH if start <= t][-1],
        blink=abs(yaw) < 0.35 or any(a <= t < b for a, b in KID_BLINKS))


def kid_hand(pose):
    """Frame position of the raised (far) palm; mirrors the arm maths in Child.draw."""
    wide = 1 - 0.175 * abs(pose.torso_yaw)
    x, y = tl.rotate(94 * tl.SCALE * wide, -254 * tl.SCALE, pose.torso_lean)
    upper, bend = pose.arms["far"]
    a, f = radians(upper), radians(upper + bend)
    reach, fore = tl.SCALE * hypot(60, 93), tl.SCALE * 125
    return (pose.pelvis[0] + x + reach * sin(a) + fore * sin(f),
            pose.pelvis[1] + y + reach * cos(a) + fore * cos(f))


@dataclass
class ShadowPose:
    pelvis: tuple
    ground: float
    legs: dict
    lean: float
    head: float
    arms: dict
    fork: float
    alpha: float


def shadow_pose(t):
    x = tl.smooth(t, SHADOW_X)
    ground = shadow_ground(x)
    pelvis, legs = stance(SHADOW, SHADOW_PLANTS, t, x, ground,
                          tl.keyed(t, SHADOW_STAND) + 1.5 * sin(2 * pi * t / 1.9))
    return ShadowPose(pelvis, ground, legs, tl.keyed(t, SHADOW_LEAN), tl.keyed(t, SHADOW_HEAD),
                      {side: arm_pose(keys, t) for side, keys in SHADOW_ARMS.items()},
                      tl.keyed(t, SHADOW_FORK), tl.keyed(t, SHADOW_ALPHA))


def shadow_claw(pose):
    """Frame position of the claw's fingertips; mirrors the arm maths in Farmer._layer."""
    (sx, sy), (px, py) = S_SHOULDERS["claw"], S_PELVIS
    x, y = tl.rotate((sx - px) * S_SCALE * S_NARROW, (sy - py) * S_SCALE, pose.lean)
    upper, bend = pose.arms["claw"]
    a, f = radians(upper), radians(upper + bend)
    reach = S_SCALE * hypot(S_ELBOW[0] - S_SHOULDER[0], S_ELBOW[1] - S_SHOULDER[1])
    fore = S_SCALE * 266                          # drawn elbow to longest fingertip
    return (pose.pelvis[0] + x + reach * sin(a) + fore * sin(f),
            pose.pelvis[1] + y + reach * cos(a) + fore * cos(f))


def shadow_speed(t):
    """Horizontal px/s, used for the ghost trail."""
    return abs(tl.smooth(t + .02, SHADOW_X) - tl.smooth(t - .02, SHADOW_X)) / .04
