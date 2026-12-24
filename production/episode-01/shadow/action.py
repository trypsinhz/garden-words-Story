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
SIDE, CLOSE, WIDE = 2.0, 5.0, 6.625      # cut times, all on whole frames
BURST, PULSE, HIT = 6.125, 6.625, 6.75   # light flares; second pulse leaves; it lands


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
SHADOW = Body(-1, S_SCALE * hypot(4, 135), S_SCALE * hypot(18, 150),
              S_SCALE * (S_SOLE_Y - S_ANKLE[1]), 30, -14, 20,
              {"near": (-14.0, 1.0), "far": (14.0, -1.0)})

# Foot plants: (land, lift, x, ground y). Between plants the foot swings.
KID_PLANTS = {
    "near": [(-9, 2.80, 423, 648), (3.08, 99, 305, 688)],     # leads the side-step
    "far": [(-9, 3.12, 457, 640), (3.42, 99, 385, 680)],      # follows and plants
}


def shadow_ground(x):
    return 640 - 0.094 * (x - 560)


SHADOW_PLANTS = {leg: [(a, b, x, shadow_ground(x) + lane) for a, b, x in plants]
                 for leg, lane, plants in (
    ("near", 4, [(-9, .55, 1005), (.95, 2.62, 945), (2.82, 3.04, 778), (3.20, 7.02, 610),
                 (7.30, 99, 765)]),
    ("far", -4, [(-9, 1.10, 970), (1.50, 2.76, 905), (2.98, 3.20, 705), (3.42, 3.95, 530),
                 (4.25, 6.80, 560), (7.02, 7.36, 690), (7.62, 99, 735)]))}

# --- Kid acting ------------------------------------------------------------------
# idle | notice 1.2 | flinch 1.7 | crouch 2.7 | side-step 2.8-3.4 | absorb 3.55 | raise hand
KID_X = [(0, 440), (1.3, 441), (1.75, 434), (2.2, 438), (2.7, 448), (3.1, 378), (3.45, 340),
         (3.75, 347), (5.2, 343), (6.05, 341), (6.25, 349), (8, 346)]
KID_GROUND = [(0, 644), (2.80, 644), (3.35, 684)]
KID_STAND = [(0, 100), (1.3, 100), (1.6, 95), (2.15, 96), (2.7, 66), (3.15, 62), (3.55, 58),
             (4.1, 86), (4.9, 89), (5.3, 85), (6.05, 88), (6.2, 93), (8, 94)]
KID_LEAN = [(0, 0), (1.3, 0), (1.7, -6), (2.2, 0), (2.7, 14), (3.1, -9), (3.45, -13), (3.7, 7),
            (4.2, 3), (4.9, 1), (5.3, -5), (6.05, -7), (6.2, 7), (6.6, 4), (8, 1)]
KID_HEAD_YAW = [(0, -.7), (.95, -.7), (1.3, .9)]
KID_TORSO_YAW = [(0, -.2), (1.1, -.2), (1.65, .85)]
KID_HEAD_TILT = [(0, -4), (1.0, -4), (1.4, 2), (2.7, -8), (3.2, 6), (3.6, 4), (4.3, -2),
                 (6.05, -3), (6.2, 2), (8, -2)]
KID_ARMS = {
    "near": ([(0, 4), (1.4, 4), (1.7, -14), (2.2, 0), (2.7, -48), (3.05, -78), (3.45, -64),
              (3.9, -30), (4.9, -25), (5.6, -40), (6.2, -48), (8, -30)],
             [(0, 14), (1.4, 14), (2.2, 32), (2.7, 45), (3.05, 28), (3.5, 40), (4.2, 55), (8, 42)]),
    "far": ([(0, 6), (1.4, 6), (1.7, 32), (2.2, 28), (2.7, 55), (3.05, 96), (3.45, 72), (4.0, 40),
             (4.9, 42), (5.2, 26), (5.65, 106), (6.05, 98), (6.18, 110), (8, 104)],
            [(0, 12), (1.4, 12), (1.7, 62), (2.7, 75), (3.05, 28), (3.5, 50), (4.0, 85), (4.9, 82),
             (5.2, 100), (5.65, 34), (6.05, 42), (6.18, 26), (8, 32)]),
}
KID_MOUTH = [(0, "closed"), (1.35, "small"), (2.9, "open"), (3.9, "small"), (5.6, "closed"),
             (6.125, "open"), (7.3, "small")]
KID_BLINKS = [(.4, .5), (3.5, 3.6), (5.25, 5.35), (7.6, 7.7)]

# --- Shadow acting -----------------------------------------------------------------
# emerge | coil 2.45 | rush | sweep 3.4 finds empty air | gather 4.3 | recoil 6.75
SHADOW_X = [(.5, 985), (1.8, 915), (2.1, 915), (2.45, 952), (2.95, 770), (3.35, 600), (3.6, 565),
            (4.2, 590), (6.75, 588), (7.05, 668), (7.5, 735), (8, 752)]
SHADOW_STAND = [(0, 100), (2.1, 100), (2.45, 82), (2.7, 92), (3.3, 88), (3.6, 76), (4.3, 99),
                (6.75, 100), (6.95, 84), (7.4, 92), (8, 86)]
SHADOW_LEAN = [(0, 0), (2.1, 0), (2.45, 11), (2.75, -20), (3.4, -26), (3.7, -18), (4.3, -4),
               (6.75, -7), (6.97, 21), (7.4, 14), (8, 10)]
SHADOW_HEAD = [(0, 4), (2.1, 0), (2.5, 7), (2.8, -5), (3.5, 4), (4.3, 0), (6.75, 0), (6.95, 22),
               (8, 12)]
SHADOW_ARMS = {
    "claw": ([(0, 8), (2.0, 8), (2.45, 64), (2.85, 20), (3.4, -94), (3.65, -78), (4.3, -22),
              (6.75, -35), (6.93, -125), (7.5, -112), (8, -95)],
             [(0, -18), (2.0, -18), (2.45, -70), (2.85, -75), (3.4, -8), (3.65, -25), (4.3, -60),
              (6.75, -70), (6.93, -35), (7.5, -70), (8, -80)]),
    "fork": ([(0, -25), (2.1, -25), (2.45, 10), (2.9, -50), (3.5, -40), (4.3, -25), (6.75, -25),
              (6.95, 35), (7.5, 15), (8, 5)],
             [(0, -115), (6.75, -115), (6.95, -140), (8, -130)]),
}
SHADOW_FORK = [(0, 0), (2.1, 0), (2.45, 12), (2.9, -14), (3.6, -20), (4.3, -2), (6.75, 0),
               (6.97, 28), (7.5, 18), (8, 14)]      # carried upright, trailing the body
SHADOW_ALPHA = [(.2, 0), (1.7, .85), (2.0, .95), (7.1, .95), (8, .2)]
FRONT_FOG = [(0, 1), (.5, 1), (1.9, .32), (7.0, .32), (8, .95)]
LIGHT = [(5.3, 0), (5.9, .5), (6.05, .38), (6.18, 1), (6.6, .8), (6.72, 1), (7.4, .6), (8, .35)]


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
    return tl.Pose(
        t=t, pelvis=pelvis, legs=legs, torso_yaw=tl.keyed(t, KID_TORSO_YAW),
        torso_lean=tl.keyed(t, KID_LEAN), breath=breath, droop=0.0, head_yaw=yaw,
        head_tilt=tl.keyed(t, KID_HEAD_TILT), head_dip=2.5 * (1 - min(1.0, abs(yaw) / 0.6)),
        arms={side: arm_pose(keys, t) for side, keys in KID_ARMS.items()},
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


def shadow_speed(t):
    """Horizontal px/s, used for the ghost trail."""
    return abs(tl.smooth(t + .02, SHADOW_X) - tl.smooth(t - .02, SHADOW_X)) / .04
