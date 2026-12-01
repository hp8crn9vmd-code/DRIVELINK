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


from policy import AppCapability, DiscoveryReport, Evidence, App, Action, Motion

class DiscoveryTests(unittest.TestCase):
    def test_missing_is_unknown(self):
        report=DiscoveryReport(1,())
        for app in App:
            self.assertIs(report.capability(app).installed,Evidence.UNKNOWN)
            self.assertEqual(report.evaluate(1,app,Action.LAUNCH,consent=True),"unavailable")
    def test_all_five_supported_launch_routes(self):
        report=DiscoveryReport(1,tuple(AppCapability(a,Evidence.SUPPORTED,((Action.LAUNCH,Evidence.SUPPORTED),)) for a in App))
        for app in App:
            self.assertEqual(report.evaluate(1,app,Action.LAUNCH,consent=True,motion=Motion.PARKED,parked_fresh=True),"eligible_for_attempt")
    def test_installation_alone_not_enough(self):
        report=DiscoveryReport(1,(AppCapability(App.MAPS,Evidence.SUPPORTED),))
        self.assertEqual(report.evaluate(1,App.MAPS,Action.NAVIGATE,consent=True),"unavailable")
    def test_absent_app(self):
        cap=AppCapability(App.PHONE,Evidence.UNSUPPORTED)
        self.assertIs(cap.status(Action.DIAL),Evidence.UNSUPPORTED)
    def test_inconsistent_evidence(self):
        for status in (Evidence.UNKNOWN,Evidence.UNSUPPORTED):
            with self.assertRaises(ValueError):
                AppCapability(App.PHONE,status,((Action.DIAL,Evidence.SUPPORTED),))
    def test_invalid_inventory(self):
        cap=AppCapability(App.MAPS,Evidence.SUPPORTED)
        for generation in (True,0,1.0,-1,2**63):
            with self.assertRaises(ValueError):
                DiscoveryReport(generation,(cap,))
        with self.assertRaises(ValueError):
            DiscoveryReport(1,(cap,cap))
    def test_invalid_routes(self):
        for routes in (((Action.TOUCH,Evidence.SUPPORTED),),((Action.DIAL,True),),((Action.DIAL,Evidence.UNKNOWN),(Action.DIAL,Evidence.UNKNOWN))):
            with self.assertRaises(ValueError):
                AppCapability(App.PHONE,Evidence.SUPPORTED,routes)
    def test_stale_and_no_override(self):
        report=DiscoveryReport(2,(AppCapability(App.PHONE,Evidence.SUPPORTED,((Action.DIAL,Evidence.SUPPORTED),)),))
        for generation in (1,True,2.0):
            self.assertEqual(report.evaluate(generation,App.PHONE,Action.DIAL,consent=True),"stale")
        with self.assertRaises(ValueError):
            report.evaluate(2,App.PHONE,Action.DIAL,installed=True)
    def test_discovery_does_not_override_motion_or_consent(self):
        report=DiscoveryReport(1,(AppCapability(App.YOUTUBE,Evidence.SUPPORTED,((Action.VIDEO,Evidence.SUPPORTED),)),))
        self.assertEqual(report.evaluate(1,App.YOUTUBE,Action.VIDEO,motion=Motion.MOVING,consent=True),"blocked_motion")
        self.assertEqual(report.evaluate(1,App.YOUTUBE,Action.VIDEO,motion=Motion.PARKED,parked_fresh=True),"blocked_consent")


from policy import LaunchEngine, LaunchRequest

class LaunchTests(unittest.TestCase):
    def setUp(self):
        self.engine=LaunchEngine()
        self.report=DiscoveryReport(1,(AppCapability(App.PHONE,Evidence.SUPPORTED,((Action.DIAL,Evidence.SUPPORTED),)),))
        self.engine.attach(self.report)
    def request(self):
        return self.engine.request(1,App.PHONE,Action.DIAL,consent=True)
    def test_single_pending(self):
        status,ticket=self.request()
        self.assertEqual(status,"eligible_for_attempt")
        self.assertEqual(self.request(),("busy",None))
        self.assertEqual(self.engine.complete(ticket,launched=True),"reported_launched")
    def test_failure_allows_new_request(self):
        _,ticket=self.request()
        self.assertEqual(self.engine.complete(ticket,launched=False),"launch_failed")
        self.assertIsNot(self.request()[1],ticket)
    def test_forged_ticket(self):
        _,ticket=self.request()
        copy=LaunchRequest(ticket.generation,ticket.serial,ticket.app,ticket.action)
        self.assertEqual(self.engine.complete(copy,launched=True),"stale")
        self.assertFalse(self.engine.cancel(copy))
        self.assertIs(self.engine.pending,ticket)
    def test_detach_invalidates(self):
        _,ticket=self.request()
        self.assertTrue(self.engine.detach(1))
        self.assertEqual(self.engine.complete(ticket,launched=True),"stale")
        self.assertFalse(self.engine.attach(self.report))
    def test_cancel_one_shot(self):
        _,ticket=self.request()
        self.assertTrue(self.engine.cancel(ticket))
        self.assertFalse(self.engine.cancel(ticket))
        self.assertEqual(self.engine.complete(ticket,launched=True),"stale")
    def test_consent_required(self):
        self.assertEqual(self.engine.request(1,App.PHONE,Action.DIAL),("blocked_consent",None))
    def test_invalid_completion(self):
        _,ticket=self.request()
        self.assertEqual(self.engine.complete(ticket,launched=1),"stale")
        self.assertIs(self.engine.pending,ticket)
