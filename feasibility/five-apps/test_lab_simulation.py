import unittest
from lab_simulation import simulate
from policy import Motion
class LabTests(unittest.TestCase):
    def test_accept_all_fixtures(self):
        for motion in Motion:
            self.assertEqual(simulate("أوافق",motion),{"fixture_motion":motion.name,"simulated_open":True,"actual_launch":False})
    def test_reject(self):
        for motion in Motion:
            self.assertFalse(simulate("لا",motion)["simulated_open"])
    def test_ambiguous(self):
        self.assertFalse(simulate("لا أوافق",Motion.MOVING)["simulated_open"])
    def test_invalid(self):
        with self.assertRaises(ValueError):
            simulate("ok","moving")
