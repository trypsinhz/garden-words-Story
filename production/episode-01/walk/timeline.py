"""Acting and leg mechanics for shot 1.01. Pure maths: no Pillow, no ffmpeg.

Units: `src` = pixels of refs/kid.png, `px` = pixels of the 1280x720 frame.
Screen axes: x right, y down. Positive angles turn clockwise on screen, so a
positive torso angle leans toward the sign and a positive foot pitch lifts the
heel. Yaw runs from -1 (looking back, screen left) to +1 (toward the sign).
"""
from bisect import bisect_right
from dataclasses import dataclass
from math import acos, atan2, cos, degrees, hypot, pi, radians, sin, sqrt

WIDTH, HEIGHT, FPS, DURATION = 1280, 720, 24, 6
FRAMES = FPS * DURATION

SCALE = 0.322                    # kid.png px -> frame px (child is ~330 px tall)
STOP_X, GROUND_Y = 456.0, 690.0  # where the child stops, on the dirt path
PATH_SLOPE = 0.075               # path rises gently toward the right

# Leg joints in kid.png (screen-right leg; both legs are built from it).
HIP, KNEE, ANKLE = (262, 592), (312, 742), (346, 905)
SOLE_Y = 1008
THIGH = SCALE * hypot(KNEE[0] - HIP[0], KNEE[1] - HIP[1])
SHIN = SCALE * hypot(ANKLE[0] - KNEE[0], ANKLE[1] - KNEE[1])
ANKLE_H = SCALE * (SOLE_Y - ANKLE[1])
MAX_REACH = 0.995 * (THIGH + SHIN)   # never quite lock the knee
STAND = 100.0                        # preferred hip-to-ankle height, px
BALL, HEEL = 70 * SCALE, -28 * SCALE  # foot pivots, px from the ankle
TOE_OFF, STRIKE = 24.0, -10.0         # foot pitch, degrees

# Per leg: hip offset (dx, dy), lane depth (dy on the ground), and plants as
# (land time, lift time, x relative to STOP_X). Between plants the foot swings.
LEGS = {
    "near": dict(hip=(-11.3, 1.0), lane=4.0, plants=[
        (-9.0, -0.12, -263), (0.26, 0.80, -159), (1.18, 1.72, -55), (2.00, 99, -17)]),
    "far": dict(hip=(11.3, -1.0), lane=-4.0, plants=[
        (-9.0, 0.34, -191), (0.72, 1.28, -87), (1.64, 99, 17)]),
}

# Hip x relative to STOP_X. After the stop it carries the weight shifts:
# back foot while hesitating, then front foot when the sign is noticed.
HIP_X = [(-0.16, -227), (0.30, -175), (0.76, -123), (1.23, -71), (1.68, -20),
         (2.00, -3), (2.20, 0), (2.90, -5), (4.90, -4), (5.50, 6), (6.10, 7)]

HEAD_YAW = [(0, .85), (2.10, .85), (2.55, -1), (3.10, -1), (3.45, -.72), (3.80, -1),
            (4.20, -.8), (5.00, -.65), (5.35, 1)]
TORSO_YAW = [(0, .8), (2.15, .8), (2.70, -.55), (5.10, -.55), (5.60, .9)]
TORSO_LEAN = [(0, 3), (1.60, 3), (2.00, -1.5), (2.25, 0), (2.90, -3), (4.90, -2), (5.55, 4)]
HEAD_TILT = [(0, 3), (2.10, 2), (2.60, -3), (3.90, -3), (4.50, -7), (5.00, -5), (5.45, 2)]
DROOP = [(0, 0), (2.60, 0), (3.40, 4), (4.95, 4), (5.35, 0)]        # px, shoulders
NEAR_ELBOW = [(0, 0), (2.70, 0), (3.40, 34), (4.90, 40), (5.40, 4)]  # extra bend
FAR_ELBOW = [(0, 0), (5.15, 0), (5.60, 28)]
FAR_ARM = [(0, 0), (5.15, 0), (5.60, 14)]                            # reaches a little
NEAR_HEEL = [(0, 0), (5.25, 0), (5.60, 14), (6.00, 12)]              # half-step to sign

SPEECH = (4.0, 4.95)     # "ทางกลับอยู่ไหนนะ?", five syllables, no audio here
CAPTION_START, CAPTION_END = 3.75, 5.25
CAPTION = "ทางกลับอยู่ไหนนะ?"


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def keyed(t, keys):
    """Ease between (time, value) keys, holding the end values."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t < t1:
            return v0 + (v1 - v0) * ease((t - t0) / (t1 - t0))
    return keys[-1][1]


def smooth(t, keys):
    """Monotone cubic through keys: steady walking speed without overshoot."""
    t = clamp(t, keys[0][0], keys[-1][0])
    i = min(bisect_right([k[0] for k in keys], t), len(keys) - 1) - 1
    i = max(i, 0)

    def slope(j):
        return (keys[j + 1][1] - keys[j][1]) / (keys[j + 1][0] - keys[j][0])

    def tangent(j):
        if j == 0:
            return slope(0)
        if j == len(keys) - 1:
            return slope(j - 1)
        a, b = slope(j - 1), slope(j)
        return 0.0 if a * b <= 0 else 2 * a * b / (a + b)

    (t0, v0), (t1, v1) = keys[i], keys[i + 1]
    h = t1 - t0
    u = (t - t0) / h
    return ((2 * u**3 - 3 * u**2 + 1) * v0 + (u**3 - 2 * u**2 + u) * h * tangent(i)
            + (3 * u**2 - 2 * u**3) * v1 + (u**3 - u**2) * h * tangent(i + 1))


def ground(x):
    return GROUND_Y + PATH_SLOPE * (STOP_X - x)


def rotate(x, y, deg):
    c, s = cos(radians(deg)), sin(radians(deg))
    return c * x - s * y, s * x + c * y


@dataclass
class Foot:
    ankle: tuple
    pitch: float
    planted: bool
    x: float         # ground contact under the ankle
    ground: float


def _pivoted(x, lane, pitch):
    """Ankle position with the ball (heel up) or heel (toe up) held on the ground."""
    pivot = BALL if pitch > 0 else HEEL
    dx, dy = rotate(-pivot, -ANKLE_H, pitch)
    return x + pivot + dx, ground(x) + lane + dy


def foot_at(leg, t):
    spec = LEGS[leg]
    lane, plants = spec["lane"], [(a, b, STOP_X + x) for a, b, x in spec["plants"]]
    extra = keyed(t, NEAR_HEEL) if leg == "near" else 0.0
    for i, (land, lift, x) in enumerate(plants):
        if land <= t <= lift:
            pitch = extra
            if t - land < 0.08:
                pitch = STRIKE * (1 - ease((t - land) / 0.08))
            elif lift - t < 0.12:
                pitch = TOE_OFF * ease(1 - (lift - t) / 0.12)
            return Foot(_pivoted(x, lane, pitch), pitch, True, x, ground(x) + lane)
        if i + 1 < len(plants) and lift < t < plants[i + 1][0]:
            nxt, _, x1 = plants[i + 1]
            u = (t - lift) / (nxt - lift)
            ax, ay = _pivoted(x, lane, TOE_OFF)
            bx, by = _pivoted(x1, lane, STRIKE)
            e = ease(u)
            pitch = keyed(u, [(0, TOE_OFF), (.2, 26), (.55, 6), (1, STRIKE)])
            gx = x + (x1 - x) * e
            ankle = (ax + (bx - ax) * e, ay + (by - ay) * e - 9 * sin(pi * u))
            return Foot(ankle, pitch, False, gx, ground(gx) + lane)
    raise ValueError(f"no foot data at t={t}")


def solve_knee(hip, ankle):
    """Two-bone IK. The knee always bends toward the walking direction (+x)."""
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    d = clamp(hypot(dx, dy), abs(THIGH - SHIN) + 1e-3, THIGH + SHIN)
    ux, uy = dx / hypot(dx, dy), dy / hypot(dx, dy)
    a = acos(clamp((THIGH**2 + d**2 - SHIN**2) / (2 * THIGH * d), -1, 1))
    return (hip[0] + THIGH * (ux * cos(a) + uy * sin(a)),
            hip[1] + THIGH * (uy * cos(a) - ux * sin(a)))


@dataclass
class Leg:
    hip: tuple
    knee: tuple
    foot: Foot

    def flexion(self):
        """Knee bend in degrees; 0 is straight."""
        a = atan2(self.knee[1] - self.hip[1], self.knee[0] - self.hip[0])
        b = atan2(self.foot.ankle[1] - self.knee[1], self.foot.ankle[0] - self.knee[0])
        return abs(degrees(a - b))


@dataclass
class Pose:
    t: float
    pelvis: tuple
    legs: dict
    torso_yaw: float
    torso_lean: float
    breath: float
    droop: float
    head_yaw: float
    head_tilt: float
    head_dip: float
    arms: dict       # side -> (upper arm angle, elbow bend); + swings toward the sign
    mouth: str       # closed | small | open
    blink: bool


def mouth_at(t):
    if SPEECH[0] <= t < SPEECH[1]:
        beat = (t - SPEECH[0]) / (SPEECH[1] - SPEECH[0]) * 5
        if beat % 1 < 0.62:
            return "small" if int(beat) % 2 else "open"
        return "closed"
    return "small" if t >= 5.30 else "closed"


def pose_at(t):
    x = STOP_X + smooth(t, HIP_X)
    feet = {leg: foot_at(leg, t) for leg in LEGS}
    # Stand tall unless a leg would over-extend: this gives the walking bob
    # and guarantees a planted foot is never dragged or lifted by the body.
    y = ground(x) - ANKLE_H - STAND
    for leg, foot in feet.items():
        hx, hy = LEGS[leg]["hip"]
        dx = foot.ankle[0] - (x + hx)
        y = max(y, foot.ankle[1] - sqrt(max(0.0, MAX_REACH**2 - dx**2)) - hy)

    legs, swing = {}, {}
    for leg, foot in feet.items():
        hx, hy = LEGS[leg]["hip"]
        hip = (x + hx, y + hy)
        legs[leg] = Leg(hip, solve_knee(hip, foot.ankle), foot)
        swing[leg] = -0.7 * (foot.x - hip[0])   # arm counter-swings its own leg

    walking = 1 - ease((t - 1.6) / 0.5)
    # Shoulders roll over the supporting foot while walking.
    rise = {leg: f.ground - ANKLE_H - f.ankle[1] for leg, f in feet.items()}
    roll = 1.3 * walking * clamp((rise["near"] - rise["far"]) / 12, -1, 1)
    breath = sin(2 * pi * t / 2.8)
    near, far = swing["near"], swing["far"] + keyed(t, FAR_ARM)
    head_yaw = keyed(t, HEAD_YAW)
    return Pose(
        t=t, pelvis=(x, y), legs=legs,
        torso_yaw=keyed(t, TORSO_YAW), torso_lean=keyed(t, TORSO_LEAN) + roll,
        breath=breath, droop=keyed(t, DROOP),
        head_yaw=head_yaw, head_tilt=keyed(t, HEAD_TILT) - 0.6 * roll,
        head_dip=2.5 * (1 - min(1.0, abs(head_yaw) / 0.6)),
        arms={"near": (near, 12 + 0.5 * max(0.0, near) + keyed(t, NEAR_ELBOW)),
              "far": (far, 10 + 0.5 * max(0.0, far) + keyed(t, FAR_ELBOW))},
        mouth=mouth_at(t),
        blink=abs(head_yaw) < 0.35 or 3.55 <= t < 3.66,
    )
