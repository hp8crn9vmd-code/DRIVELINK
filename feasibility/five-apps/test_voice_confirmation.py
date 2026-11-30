import unittest
from voice_confirmation import VoiceConfirmation
from policy import Motion
class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.v=VoiceConfirmation()
        self.s=self.v.begin(1,0)
    def answer(self,word,**kw):
        args=dict(motion=Motion.PARKED,parked_fresh=True,installed=True,resolved=True,display_granted=True,capture_allowed=True)
        args.update(kw)
        return self.v.answer(1,self.s,100,word,**args)
    def test_yes(self):
        for word in ("أوافق","اوك","تجاوز","OK","نعم","تمام"):
            self.setUp()
            self.assertEqual(self.answer(word),"eligible_for_attempt")
    def test_no(self):
        self.assertEqual(self.answer("لا"),"cancelled")
    def test_ambiguous(self):
        self.assertEqual(self.answer("لا أوافق"),"unclear")
    def test_moving(self):
        self.assertEqual(self.answer("تجاوز",motion=Motion.MOVING),"blocked_motion")
    def test_unknown(self):
        self.assertEqual(self.answer("ok",motion=Motion.UNKNOWN),"blocked_motion")
    def test_stale_parked(self):
        self.assertEqual(self.answer("ok",parked_fresh=False),"blocked_motion")
    def test_replay(self):
        self.answer("ok")
        self.assertEqual(self.answer("ok"),"stale")
    def test_expiry(self):
        self.assertEqual(self.v.answer(1,self.s,15000,"ok",motion=Motion.PARKED,parked_fresh=True,installed=True,resolved=True,display_granted=True,capture_allowed=True),"expired")
    def test_cancel(self):
        self.v.cancel()
        self.assertEqual(self.answer("ok"),"stale")
    def test_capture(self):
        self.assertEqual(self.answer("ok",capture_allowed=False),"blocked_projection")
