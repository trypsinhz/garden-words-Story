"""Motion checks for the action test. Run: python3 test_action.py (no Pillow needed)"""
import unittest
from math import hypot

import action as ac

TIMES = [n / ac.FPS for n in range(ac.FRAMES)]
KID = [ac.kid_pose(t) for t in TIMES]
SHADOW = [ac.shadow_pose(t) for t in TIMES]


def at(poses, t):
    return poses[round(t * ac.FPS)]


def kid_head(pose):
    """Middle of the head, about 60 px inside the hat brim; mirrors Child.draw."""
    x, y = ac.tl.rotate(0, -102, pose.torso_lean)
    dx, dy = ac.tl.rotate(0, -45, pose.torso_lean * .4 + pose.head_tilt)
    return pose.pelvis[0] + x + dx, pose.pelvis[1] + y + dy


class ActionTest(unittest.TestCase):
    def test_length_and_cuts_on_whole_frames(self):
        self.assertEqual((len(TIMES), ac.FPS), (192, 24))
        for cut in (ac.SIDE, ac.CLOSE, ac.WIDE, ac.BURST):
            self.assertEqual(cut * ac.FPS, int(cut * ac.FPS))

    def test_shadow_stirs_while_kid_looks_away(self):
        before, after = at(SHADOW, .75), at(SHADOW, 1.0)
        (ax, ay), (bx, by) = ac.shadow_claw(before), ac.shadow_claw(after)
        self.assertGreater(hypot(bx - ax, by - ay), 25)                # the claw lifts
        self.assertLess(abs(after.pelvis[0] - before.pelvis[0]), 10)   # but it stays put
        self.assertGreater(after.alpha, .5)
        self.assertTrue(all(p.head_yaw < -.6 for p in KID if p.t <= 1.2))

    def test_bones_keep_their_length(self):
        for body, poses in ((ac.KID, KID), (ac.SHADOW, SHADOW)):
            for t, pose in zip(TIMES, poses):
                for name, leg in pose.legs.items():
                    (hx, hy), (kx, ky), (ax, ay) = leg.hip, leg.knee, leg.foot.ankle
                    self.assertAlmostEqual(hypot(kx - hx, ky - hy), body.thigh, 3, (t, name))
                    self.assertAlmostEqual(hypot(ax - kx, ay - ky), body.shin, 3, (t, name))

    def test_planted_feet_do_not_slide(self):
        for poses in (KID, SHADOW):
            for a, b in zip(poses, poses[1:]):
                for name in a.legs:
                    fa, fb = a.legs[name].foot, b.legs[name].foot
                    if fa.planted and fb.planted and fa.pitch == fb.pitch == 0:
                        self.assertEqual(fa.ankle, fb.ankle)

    def test_kid_crouches_steps_then_plants(self):
        def height(t):
            pose = at(KID, t)
            return min(leg.foot.ground for leg in pose.legs.values()) - pose.pelvis[1]

        self.assertLess(height(2.7), height(2.1) - 20)                 # crouch
        for pose in KID:                                               # never both feet off
            self.assertTrue(any(leg.foot.planted for leg in pose.legs.values()), pose.t)
        for name in ("near", "far"):
            self.assertTrue(any(not p.legs[name].foot.planted for p in KID))
            self.assertLess(at(KID, 3.5).legs[name].foot.x, at(KID, 2.5).legs[name].foot.x - 60)
            self.assertTrue(all(p.legs[name].foot.planted for p in KID if p.t >= 3.5))

    def test_screen_axis_never_flips(self):
        for t, kid, shadow in zip(TIMES, KID, SHADOW):
            self.assertGreater(shadow.pelvis[0], kid.pelvis[0] + 150, t)
        self.assertTrue(all(p.head_yaw > .8 for p in KID if p.t >= ac.SIDE))

    def test_shadow_coils_rushes_and_recoils(self):
        coiled = at(SHADOW, 2.625).pelvis[0]
        self.assertGreater(coiled, at(SHADOW, 2.0).pelvis[0] + 30)
        self.assertLess(abs(coiled - at(SHADOW, 2.5).pelvis[0]), 5)    # holds before it goes
        self.assertLess(at(SHADOW, 3.5).pelvis[0], coiled - 340)
        self.assertGreater(at(SHADOW, ac.HIT + .25).pelvis[0], at(SHADOW, ac.HIT).pelvis[0] + 50)
        self.assertGreater(at(SHADOW, 7.5).pelvis[0], at(SHADOW, ac.HIT).pelvis[0] + 100)
        self.assertGreater(at(SHADOW, 6.625).lean, 15)

    def test_claw_misses_narrowly_then_kid_lands(self):
        gaps = []
        for t, kid, shadow in zip(TIMES, KID, SHADOW):
            (hx, hy), (cx, cy) = kid_head(kid), ac.shadow_claw(shadow)
            gaps.append((hypot(cx - hx, cy - hy), t, cx))
        gap, miss, claw_x = min(gaps)
        self.assertGreater(gap, 66)                                    # clear of the hat brim
        self.assertLess(gap, 96)                                       # but only just
        self.assertLess(claw_x, kid_head(at(KID, 2.75))[0] - 50)       # past where the head was
        landing = ac.KID_PLANTS["far"][1]
        self.assertTrue(0 < landing[0] - miss < .15, miss)
        self.assertIn(landing, [plant for plant, _, _ in ac.DUST])

    def test_dust_settles_before_the_next_cut(self):
        for (land, *_), _, _ in ac.DUST:
            start, end = (ac.SIDE, ac.CLOSE) if land < ac.CLOSE else (ac.WIDE, ac.DURATION)
            self.assertTrue(start <= land and land + ac.DUST_LIFE <= end, land)

    def test_light_builds_then_flashes_once_into_the_recoil(self):
        light = [ac.tl.keyed(t, ac.LIGHT) for t in TIMES]
        flash = [ac.tl.keyed(t, ac.FLASH) for t in TIMES]
        burst = round(ac.BURST * ac.FPS)
        self.assertLessEqual(max(light[:burst]), .3)
        self.assertEqual((light[burst], max(flash[:burst])), (1, 0))
        self.assertEqual(flash[burst:], sorted(flash[burst:], reverse=True))    # no strobing
        self.assertTrue(ac.BURST < ac.WIDE < ac.HIT <= ac.BURST + .2)

    def test_hand_trembles_before_the_flash(self):
        ys = [ac.kid_hand(p)[1] for p in KID if 5.75 <= p.t <= 6.2]
        steps = [b - a for a, b in zip(ys, ys[1:])]
        self.assertGreaterEqual(sum(a * b < 0 for a, b in zip(steps, steps[1:])), 3)
        self.assertLess(max(map(abs, steps)), 5)

    def test_hand_is_raised_for_the_light(self):
        for t in (5.7, 6.2, 7.0):
            pose = at(KID, t)
            x, y = ac.kid_hand(pose)
            self.assertGreater(x, pose.pelvis[0] + 60)
            self.assertLess(y, pose.pelvis[1] - 80)                    # above shoulder height

    def test_body_motion_has_no_pops(self):
        for poses, dx, dy in ((KID, 11, 14), (SHADOW, 28, 14)):       # the rush is meant to be fast
            for i, (a, b) in enumerate(zip(poses, poses[1:])):
                self.assertLess(abs(b.pelvis[0] - a.pelvis[0]), dx, i)
                self.assertLess(abs(b.pelvis[1] - a.pelvis[1]), dy, i)


if __name__ == "__main__":
    unittest.main()
