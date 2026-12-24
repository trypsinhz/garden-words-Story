"""Walk mechanics and acting beats. Run: python3 test_timeline.py"""
import unittest
from math import hypot

import timeline as tl

POSES = [tl.pose_at(n / tl.FPS) for n in range(tl.FRAMES)]


def pose(t):
    return POSES[round(t * tl.FPS)]


class WalkTest(unittest.TestCase):
    def test_exact_length(self):
        self.assertEqual((len(POSES), tl.WIDTH, tl.HEIGHT, tl.FPS), (144, 1280, 720, 24))

    def test_footfalls_alternate_and_one_foot_is_always_down(self):
        lands = sorted((p[0], leg) for leg, s in tl.LEGS.items() for p in s["plants"] if p[0] > 0)
        self.assertEqual([leg for _, leg in lands], ["near", "far", "near", "far", "near"])
        for p in POSES:
            self.assertTrue(any(leg.foot.planted for leg in p.legs.values()), p.t)

    def test_planted_feet_do_not_slide(self):
        for name in tl.LEGS:
            for a, b in zip(POSES, POSES[1:]):
                fa, fb = a.legs[name].foot, b.legs[name].foot
                if fa.planted and fb.planted:
                    self.assertEqual((fa.x, fa.ground), (fb.x, fb.ground))
                    if fa.pitch == fb.pitch == 0:
                        self.assertEqual(fa.ankle, fb.ankle)

    def test_bones_keep_their_length(self):
        for p in POSES:
            for leg in p.legs.values():
                (hx, hy), (kx, ky), (ax, ay) = leg.hip, leg.knee, leg.foot.ankle
                self.assertAlmostEqual(hypot(kx - hx, ky - hy), tl.THIGH, places=4)
                self.assertAlmostEqual(hypot(ax - kx, ay - ky), tl.SHIN, places=4)

    def test_knee_flexes_in_swing(self):
        for name in tl.LEGS:
            peak = max(p.legs[name].flexion() for p in POSES if not p.legs[name].foot.planted)
            self.assertGreater(peak, 35)
            self.assertLess(peak, 85)

    def test_arms_counter_swing(self):
        for p in POSES[:36]:
            offset = p.legs["near"].foot.x - p.legs["near"].hip[0]
            if abs(offset) > 5:
                self.assertLess(offset * p.arms["near"][0], 0)

    def test_body_motion_has_no_pops(self):
        for a, b in zip(POSES, POSES[1:]):
            self.assertLess(abs(b.pelvis[1] - a.pelvis[1]), 3)
            self.assertLess(abs(b.pelvis[0] - a.pelvis[0]), 8)

    def test_brief_beats(self):
        self.assertGreater(pose(1).head_yaw, 0.5)                     # walking right
        self.assertLess(abs(pose(2.5).pelvis[0] - pose(2.1).pelvis[0]), 4)  # stopped
        self.assertLess(pose(3).head_yaw, -0.9)                       # looks back
        self.assertLess(pose(3).torso_yaw, -0.4)
        self.assertIn(pose(4.05).mouth, ("small", "open"))            # speaks
        self.assertEqual(pose(3.9).mouth, "closed")
        self.assertGreater(pose(5.2).head_yaw, pose(5.2).torso_yaw)   # eyes lead body
        self.assertEqual(POSES[-1].head_yaw, 1)                       # faces the sign
        self.assertGreater(POSES[-1].torso_yaw, 0.85)
        self.assertGreater(POSES[-1].pelvis[0], pose(3).pelvis[0] + 8)  # weight forward


if __name__ == "__main__":
    unittest.main()
