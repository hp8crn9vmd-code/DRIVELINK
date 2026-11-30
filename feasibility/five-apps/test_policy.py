import unittest
from policy import App,Action,Motion,evaluate
class Tests(unittest.TestCase):
    def check(self,a,b,**kw):
        args=dict(installed=True,resolved=True,consent=True,motion=Motion.PARKED,parked_fresh=True,display_granted=True,capture_allowed=True,voice_ready=True)
        args.update(kw)
        return evaluate(a,b,**args)
    def test_phone(self): self.assertEqual(self.check(App.PHONE,Action.DIAL),"eligible_for_attempt")
    def test_share(self): self.assertEqual(self.check(App.WHATSAPP,Action.SHARE),"eligible_for_attempt")
    def test_maps(self): self.assertEqual(self.check(App.MAPS,Action.NAVIGATE),"eligible_for_attempt")
    def test_voice(self): self.assertEqual(self.check(App.ASSISTANT,Action.VOICE),"eligible_for_attempt")
    def test_video(self): self.assertEqual(self.check(App.YOUTUBE,Action.VIDEO),"eligible_for_attempt")
    def test_motion(self):
        for m in (Motion.UNKNOWN,Motion.MOVING,None):
            for a in (Action.LAUNCH,Action.VIDEO):
                self.assertEqual(self.check(App.YOUTUBE,a,motion=m),"blocked_motion")
    def test_stale(self): self.assertEqual(self.check(App.YOUTUBE,Action.VIDEO,parked_fresh=False),"blocked_motion")
    def test_capture(self): self.assertEqual(self.check(App.YOUTUBE,Action.VIDEO,capture_allowed=False),"blocked_projection")
    def test_grant(self): self.assertEqual(self.check(App.YOUTUBE,Action.VIDEO,display_granted=False),"blocked_projection")
    def test_missing(self): self.assertEqual(self.check(App.PHONE,Action.DIAL,installed=None),"unavailable")
    def test_resolver(self): self.assertEqual(self.check(App.MAPS,Action.NAVIGATE,resolved=False),"unavailable")
    def test_consent(self): self.assertEqual(self.check(App.WHATSAPP,Action.SHARE,consent=False),"blocked_consent")
    def test_voice_missing(self): self.assertEqual(self.check(App.ASSISTANT,Action.VOICE,voice_ready=False),"blocked_voice")
    def test_touch(self):
        for app in App: self.assertEqual(self.check(app,Action.TOUCH),"unsupported")
    def test_unknown(self): self.assertEqual(self.check("other",Action.LAUNCH),"unsupported")
    def test_no_auto_send(self): self.assertEqual(self.check(App.WHATSAPP,Action.DIAL),"unsupported")
