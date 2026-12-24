"""Motion checks for the action test. Run: python3 test_action.py (no Pillow needed)"""
import unittest
from math import hypot

import action as ac

TIMES = [n / ac.FPS for n in range(ac.FRAMES)]
KID = [ac.kid_pose(t) for t in TIMES]
SHADOW = [ac.shadow_pose(t) for t in TIMES]


def at(poses, t):
    return poses[round(t * ac.FPS)]


class ActionTest(unittest.TestCase):
    def test_length_and_cuts_on_whole_frames(self):
        self.assertEqual((len(TIMES), ac.FPS), (192, 24))
        for cut in (ac.SIDE, ac.CLOSE, ac.WIDE):
            self.assertEqual(cut * ac.FPS, int(cut * ac.FPS))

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
        self.assertGreater(at(SHADOW, 2.45).pelvis[0], at(SHADOW, 2.0).pelvis[0] + 20)
        self.assertLess(at(SHADOW, 3.5).pelvis[0], at(SHADOW, 2.45).pelvis[0] - 300)
        self.assertGreater(at(SHADOW, 7.5).pelvis[0], at(SHADOW, ac.HIT).pelvis[0] + 100)
        self.assertGreater(at(SHADOW, 7.0).lean, 15)

    def test_hand_is_raised_for_the_light(self):
        for t in (5.7, 6.2, 7.0):
            pose = at(KID, t)
            x, y = ac.kid_hand(pose)
            self.assertGreater(x, pose.pelvis[0] + 60)
            self.assertLess(y, pose.pelvis[1] - 80)                    # above shoulder height

    def test_body_motion_has_no_pops(self):
        for poses, dx, dy in ((KID, 11, 14), (SHADOW, 24, 14)):
            for i, (a, b) in enumerate(zip(poses, poses[1:])):
                self.assertLess(abs(b.pelvis[0] - a.pelvis[0]), dx, i)
                self.assertLess(abs(b.pelvis[1] - a.pelvis[1]), dy, i)


if __name__ == "__main__":
    unittest.main()
